"""Módulo orquestrador do sistema de monitoramento de concursos.

Contém a classe :class:`ConcursoBot`, que coordena o fluxo completo:
Scraping (HTML) → Extração via IA (JSON) → Banco de Dados → Notificação
(Telegram) com botoes de interesse.

Fontes (11/2026): cada area pode ler de mais de um lugar. O blog do Gran
devolve blocos de HTML que precisam da LLM para virar dados; o PCI Concursos
devolve dados ja estruturados e nao passa pela LLM — pela pagina de cargo,
pela lista nacional ou pelo servidor MCP, a porta nova que substitui as duas
de HTML e nao precisa de `enriquecer` porque ja traz o prazo (ADR-0001). O
loop trata todos como "candidatos" e so muda o caminho ate obter o dict de
dados — dali pra frente (matriz de decisao, dedup, botoes) tudo e igual.
"""

import html
import json
import logging
import os
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

from bs4 import BeautifulSoup

from src.core import resumo_filtrados
from src.core.elegibilidade import Candidato, Decisao, Politica, decidir
from src.core.filtro_cargo import NENHUM_CARGO_ACEITO, decidir_cargos, filtro_de_config
from src.database.manager import DatabaseManager
from src.intelligence.langchain_unit import IntelligenceUnit
from src.notifiers.telegram import TelegramNotifier
from src.notifiers.telegram_callbacks import TelegramCallbackProcessor
from src.scrapers.gran_scraper import GranScraper
from src.scrapers.pci_mcp_scraper import PciMcpScraper
from src.scrapers.pci_nacional_scraper import PciNacionalScraper
from src.scrapers.pci_scraper import PciScraper
from src.utils import memoria_json, saude_fontes
from src.utils.esfera import esfera_de
from src.utils.fases import (
    sanitizar_fase,
    fase_avancou,
    fase_mais_avancada,
    label as fase_label,
)
from src.utils.logger import LOG_DIR
from src.utils.salario import teto_de
from src.utils.text import extrair_uf, status_fingerprint

# Acima desta fracao de blocos perdidos na extracao, a varredura da area deixa
# de reportar "concluida" e passa a alertar. Perder 1 bloco em 45 e ruido de
# rede; perder metade significa que o resultado do dia nao vale nada.
LIMITE_ERRO_EXTRACAO = 0.20

# Quantas linhas colididas o alerta de fim de rodada nomeia. As demais so
# entram na contagem: a lista inteira esta no log do servidor, com o link.
LIMITE_COLISOES_NO_ALERTA = 5

# Freio de renotificacao (SPEC-003, R-95): quantos cards um mesmo concurso
# (mesmo `id` do banco) pode receber por dia. Com identidade correta, um
# concurso legitimo quase nunca passa de um; tres dao folga para avanco de fase
# e mudanca de prazo no mesmo dia. E rede de seguranca, nao conserto: no limite
# o card fica retido e sai um aviso, e a causa do laco fica para outro ticket.
LIMITE_CARDS_POR_CONCURSO_DIA = 3

# Marcadores de classe CSS que indicam conteudo lateral, nao o edital em si.
# Blocos com essas classes sao descartados antes do filtro de palavras.
_CLASSES_LATERAIS = (
    "relacionad", "sidebar", "widget", "menu", "rodape", "footer",
    "compartilh", "share", "leia-tambem", "leia_tambem", "veja-tambem",
    "veja_tambem", "recomend", "tags", "breadcrumb", "banner", "publicidade",
)

# Estado dos itens da pagina nacional ja julgados fora da area pela LLM, para
# nao pagar uma chamada por dia pelo mesmo "nao e TI". Ver `_nacional_ja_descartado`.
ARQUIVO_DESCARTES = "pci_nacional_descartados"
DIAS_REJULGAR_DESCARTE = 30
DIAS_MANTER_DESCARTE = 120

# Modos de primeira carga do PCI (config `pci_primeira_carga` por alvo).
CARGA_INDIVIDUAL = "individual"   # um card por edital, com botoes
CARGA_RESUMO_UF = "resumo_uf"     # uma mensagem por estado
CARGA_SILENCIOSA = "silencioso"   # so semeia o banco


@dataclass(frozen=True)
class ResultadoFonte:
    """O que uma fonte contribuiu para os contadores da rodada."""

    validos: int
    erros: int
    novos: int
    atualizados: int
    diagnostico: saude_fontes.Diagnostico


class ConcursoBot:
    """Orquestrador principal do pipeline de monitoramento de concursos.

    Integra todos os subsistemas do projeto:

    - :class:`GranScraper` — fatia a página HTML em blocos brutos.
    - :class:`IntelligenceUnit` — extrai JSON dos blocos e analisa mudanças.
    - :class:`DatabaseManager` — persiste o estado de cada concurso.
    - :class:`TelegramNotifier` — envia alertas para o usuário.
    - :class:`TelegramCallbackProcessor` — aplica cliques de ⭐/❌ feitos
      pelo usuario desde a ultima varredura.

    Args:
        config: Dicionário com as chaves ``url_alvo``, ``ollama_model``,
                ``token`` e ``chat_id``.
    """

    def __init__(self, config: dict):
        self.logger = logging.getLogger(self.__class__.__name__)
        self.area_slug = config.get('area', 'TI')
        self.area_name = config.get('display_name', self.area_slug)
        self.keywords_include = [k.lower() for k in config.get('keywords_include', [])]
        self.keywords_exclude = [k.lower() for k in config.get('keywords_exclude', [])]
        self.token = config.get('token', '')
        self.dry_run = bool(config.get('dry_run'))

        self.scraper = GranScraper(config['url_alvo'])
        self.pci_slugs = [s for s in (config.get('pci_slugs') or []) if s]
        self.pci_scraper = PciScraper(self.pci_slugs) if self.pci_slugs else None
        # Terceira fonte: a lista de concursos NACIONAIS do PCI. E o unico lugar
        # onde estatal federal aparece — nem o artigo do Gran nem os slugs de
        # cargo listaram a Dataprev com as inscricoes abertas (ver o docstring
        # do PciNacionalScraper).
        self.nacional_scraper = (
            PciNacionalScraper() if config.get('pci_nacional') else None
        )
        # Quarta fonte: o servidor MCP do PCI Concursos, a porta que substitui
        # as duas de HTML (ADR-0001). Os termos de busca vem em
        # `pci_mcp_cargos`; a limpeza de termo vazio e do PciMcpScraper.
        self.mcp_scraper = (
            PciMcpScraper(config.get('pci_mcp_cargos') or [])
            if config.get('pci_mcp')
            else None
        )
        self.dias_fonte_parada = int(
            config.get('dias_fonte_parada') or saude_fontes.DIAS_PARADA_PADRAO
        )
        self.modo_primeira_carga = config.get('pci_primeira_carga', CARGA_INDIVIDUAL)
        # Filtro salarial da area (SPEC-001, secao 3.6). Imutavel e vindo da
        # config: monta uma vez aqui, nao a cada item.
        self.politica = self._politica_de(config)
        # Filtro de cargo da area (SPEC-005, secao 3.2), irmao do de cima:
        # `None` e area sem a chave `cargos_aceitos`, que nao recusa cargo
        # nenhum. Imutavel, montado uma vez, e sem rede nem LLM.
        self.filtro_cargo = filtro_de_config(config.get('cargos_aceitos'))
        # `resumo_filtrados` (SPEC-001, secao 4.4): "semanal" liga o resumo do
        # que o filtro silenciou; qualquer outro valor e "nunca".
        self.resumo_semanal = config.get('resumo_filtrados') == 'semanal'

        # Setado quando qualquer etapa da varredura falha. O MultiAreaRunner
        # agrega e o main.py devolve exit != 0, para o run_daily.sh nao gravar o
        # marker de sucesso e o catch-up horario tentar de novo. Antes disso, um
        # crash no meio da area virava "varredura concluida" e o dia seguinte
        # parecia saudavel.
        self.falhou = False
        # Quando nao e None, editais novos sao acumulados aqui em vez de
        # notificados um a um (primeira carga do PCI).
        self._coletor_carga: list[dict] | None = None
        # Cards de concurso que a rodada reteve sem enviar (escrita que nao
        # gravou, freio de renotificacao). So o log e o alerta falam deles; a
        # conta serve para o fim da rodada nao mandar heartbeat de "nenhuma
        # alteracao relevante".
        self._cards_retidos = 0
        # Freio de renotificacao (SPEC-003, R-95). Valor invalido na config cai
        # no padrao: config quebrada nunca desliga o freio.
        self.limite_cards_por_concurso_dia = self._limite_de_cards_do_dia(config)
        # Cards entregues no dia `_dia_do_freio`, por `id` de concurso. O par
        # e recarregado quando o dia muda, a cada consulta; ver
        # `_cards_de_hoje`.
        self._contador_do_freio: dict[int, int] = {}
        self._dia_do_freio = ""
        self.db = DatabaseManager(area=self.area_slug)
        self.ai = IntelligenceUnit(
            model_name=config['ollama_model'],
            base_url=config.get('ollama_base_url', 'http://127.0.0.1:11434'),
            timeout_s=config.get('ollama_timeout_s', 120.0),
            retries=config.get('ollama_retries', 2),
            retry_delay_s=config.get('ollama_retry_delay_s', 2.0),
            area_context=self.area_name,
            include_keywords=self.keywords_include,
            exclude_keywords=self.keywords_exclude,
            api_base=config.get('llm_api_base'),
            api_key=config.get('llm_api_key'),
            reasoning_effort=config.get('llm_reasoning_effort'),
        )
        self.notifier = TelegramNotifier(
            self.token,
            chat_id=config.get('chat_id'),
            chat_ids=config.get('chat_ids', []),
        )

    def executar(self) -> None:
        """Executa um ciclo completo de monitoramento.

        Fluxo:
            1. Zera o sinal de colisao de identidade: o alerta do fim e so
               desta rodada.
            2. Processa callbacks pendentes do Telegram (cliques em ⭐/❌).
            3. Cada fonte configurada devolve candidatos. O Gran devolve blocos
               de HTML, que passam pelo filtro de palavras e pela extracao da
               ``IntelligenceUnit``; o PCI devolve dados ja estruturados.
            4. Matriz de decisao por concurso — ver ``_decidir_e_notificar``.
               O card de NOVO ou de ATUALIZACAO sai por
               ``_enviar_card_de_concurso``, que o retem quando a escrita nao
               gravou (R-102) ou quando o concurso ja recebeu no dia o limite
               de cards (R-95). Card retido devolve ``'skip'``: nao saiu, nao
               entra na conta de enviados.
            5. Mensagem final: alerta se a varredura ficou cega ou se muitos
               blocos se perderam na extracao; caso contrario heartbeat. A
               cegueira por falta de materia-prima (0 blocos do Gran) so vale
               quando nem a pagina de cargo nem a porta do MCP estao ligadas.
               Rodada que reteve algum card nao manda heartbeat: houve
               concurso que nao chegou ao usuario.
            6. Alerta de colisao de identidade, se alguma escrita bateu na
               unicidade do banco — ver ``_alertar_colisoes_de_identidade``.
            7. Aviso por fonte doente, quando o agregado ficou quieto.
            8. Com ``resumo_filtrados == "semanal"``, o resumo do que o filtro
               salarial silenciou nos ultimos 7 dias, uma vez por semana ISO
               — ver ``_enviar_resumo_semanal``.

        Essa ordem vale para a rodada que termina normal. Se ela morre por
        excecao no meio, sai o alerta de excecao e, tendo havido colisao ate
        ali, o de colisao logo depois — ver
        ``_alertar_colisoes_da_rodada_interrompida``.
        """
        self.logger.info(f"🔍 Iniciando captura de novos editais para area [{self.area_name}]...")

        # Retencao e da rodada que comeca, como o sinal de colisao abaixo.
        self._cards_retidos = 0

        # O sinal de colisao de identidade e da rodada que comeca: nada vaza
        # da rodada anterior para o alerta do fim.
        self.db.zerar_colisoes_de_identidade()

        # Processa cliques pendentes antes do scraping — nao deve travar a varredura.
        self._processar_callbacks_telegram()

        novos_cont = 0
        atualizados_cont = 0
        validos = 0
        erros_extracao = 0
        total_blocos_gran = 0
        diagnosticos: list[saude_fontes.Diagnostico] = []
        links_pci_vistos: set[str] = set()

        try:
            primeira_carga_pci = self._preparar_primeira_carga()

            # --- Fonte 1: blog do Gran (HTML bruto, precisa da LLM) ---
            blocos_html = self.scraper.capturar_concursos()
            total_blocos_gran = len(blocos_html)
            self.logger.info(
                f"📊 Gran retornou {total_blocos_gran} blocos HTML para análise da IA."
            )
            # Assinatura pelo TEXTO VISIVEL, nao pelo HTML: id de anuncio e
            # token de sessao mudam a cada request e fariam uma pagina
            # congelada parecer viva para sempre.
            diagnosticos.append(
                self._avaliar_fonte("gran", (self._texto_visivel(b) for b in blocos_html))
            )

            for indice, bloco in enumerate(blocos_html, start=1):
                self.logger.info(f"🧩 Processando bloco {indice}/{total_blocos_gran}...")

                if not self._passa_filtro_palavras(bloco):
                    self.logger.debug("🧹 Bloco descartado por filtro rápido de palavras-chave.")
                    continue

                dados = self.ai.extrair_dados(bloco)
                if dados.get("erro"):
                    erros_extracao += 1
                    continue
                if dados.get("ignorar"):
                    continue

                validos += 1
                dados["fonte"] = "gran"
                resultado = self._decidir_e_notificar(dados, url_indice=self.scraper.url)
                novos_cont += resultado == "novo"
                atualizados_cont += resultado == "atualizado"

            # --- Fonte 2: PCI Concursos por slug de cargo (ja estruturado, sem LLM) ---
            if self.pci_scraper:
                itens_pci = self.pci_scraper.capturar_concursos()
                diagnosticos.append(self._avaliar_fonte(
                    "pci", (f"{i['pci_id']}|{i['status']}" for i in itens_pci)
                ))

                for item in itens_pci:
                    # Enriquecer custa uma requisicao na noticia, entao so vale
                    # pra quem ainda nao esta no banco. A pagina de cargo nunca
                    # traz o prazo, e o prazo e o que define se o edital esta ativo.
                    if not self.db.buscar_registro(
                        item["nome"], link=item["link"], pci_id=item["pci_id"]
                    ):
                        self.pci_scraper.enriquecer(item)

                    validos += 1
                    links_pci_vistos.add(item["link"])
                    resultado = self._decidir_e_notificar(item, url_indice=item["link"])
                    novos_cont += resultado == "novo"
                    atualizados_cont += resultado == "atualizado"

            # --- Fonte 2.5: PCI Concursos pelo servidor MCP (estruturado, sem LLM) ---
            # Roda entre a pagina de cargo e a lista nacional de proposito:
            # esta fonte alimenta o conjunto de links do PCI ja vistos nesta
            # rodada e a lista nacional, logo abaixo, e quem o LE — entrando
            # depois dela, os links do MCP chegariam tarde. Diferente da
            # pagina de cargo, nao ha `enriquecer`: o MCP ja devolve
            # `data_fim_inscricao` (ADR-0001).
            if self.mcp_scraper:
                try:
                    itens_mcp = self.mcp_scraper.capturar_concursos()
                except Exception as e:
                    # O PciMcpScraper so levanta quando TODOS os termos
                    # falharam. Conta como falha da area — o main.py sai com
                    # codigo != 0 e o catch-up horario tenta de novo — mas nao
                    # derruba a rodada: as fontes seguintes seguem.
                    self.falhou = True
                    self.logger.error(
                        f"❌ [{self.area_name}] porta do MCP falhou: {e}. "
                        f"As outras fontes seguem nesta rodada."
                    )
                else:
                    diagnosticos.append(self._avaliar_fonte(
                        "pci_mcp", (f"{i['pci_id']}|{i['status']}" for i in itens_mcp)
                    ))

                    for item in itens_mcp:
                        validos += 1
                        links_pci_vistos.add(item["link"])
                        resultado = self._decidir_e_notificar(item, url_indice=item["link"])
                        novos_cont += resultado == "novo"
                        atualizados_cont += resultado == "atualizado"

            # --- Fonte 3: PCI Concursos, lista NACIONAL (estatal federal) ---
            if self.nacional_scraper:
                parcial = self._varrer_nacional(links_pci_vistos)
                validos += parcial.validos
                erros_extracao += parcial.erros
                novos_cont += parcial.novos
                atualizados_cont += parcial.atualizados
                diagnosticos.append(parcial.diagnostico)

            if primeira_carga_pci:
                novos_cont += self._entregar_primeira_carga()

            # O diagnostico agregado tem precedencia: quando ele ja alertou
            # (varredura degradada ou cega), o aviso por fonte seria uma segunda
            # mensagem sobre o mesmo problema. O caso que importa e o inverso —
            # uma fonte morta enquanto o agregado parece um dia normal.
            alertou_agregado = self._mensagem_final(
                total_blocos_gran, validos, erros_extracao, novos_cont, atualizados_cont
            )
            self._alertar_colisoes_de_identidade()
            self._alertar_fontes_doentes(diagnosticos, silenciar=alertou_agregado)
            self._enviar_resumo_semanal()
            self.logger.info("🏁 Ciclo finalizado.")

        except Exception as e:
            # Marca a falha: sem isso o main.py devolvia 0, o run_daily.sh
            # gravava o marker e o dia seguinte parecia saudavel.
            self.falhou = True
            self.logger.error(f"❌ Erro crítico durante o loop de execução: {e}", exc_info=True)
            self._alerta_uma_vez_por_dia(
                "excecao",
                f"⚠️ <b>Falha na varredura - {self.area_name}</b>\n\n"
                f"A varredura foi interrompida por um erro: {html.escape(str(e)[:300])}\n\n"
                f"<i>O bot segue tentando de hora em hora; este aviso não se repete hoje.</i>"
            )
            self._alertar_colisoes_da_rodada_interrompida()

    @staticmethod
    def _politica_de(config: dict) -> Politica:
        """Monta a ``Politica`` do filtro salarial a partir da config do alvo.

        O ``config/loader.py`` ja normaliza e valida as chaves; aqui so se cai
        no padrao da ``Politica`` quando a chave nao veio (alvo montado a mao).
        Lista vazia explicita em ``ufs_sem_corte``/``esferas_sem_corte`` e
        respeitada, como no loader.
        """
        padrao = Politica()

        def valor(chave: str, valor_padrao):
            bruto = config.get(chave)
            return valor_padrao if bruto is None else bruto

        return Politica(
            modo=valor('filtro_salarial', padrao.modo),
            corte_fora_sul=float(valor('corte_fora_sul', padrao.corte_fora_sul)),
            ufs_sem_corte=tuple(valor('ufs_sem_corte', padrao.ufs_sem_corte)),
            esferas_sem_corte=tuple(valor('esferas_sem_corte', padrao.esferas_sem_corte)),
            cargos_total_inflado=int(
                valor('cargos_total_inflado', padrao.cargos_total_inflado)
            ),
        )

    def _preparar_primeira_carga(self) -> bool:
        """Liga o modo de coleta quando o PCI nunca rodou nesta area.

        Detectado pelo banco (zero linhas com fonte='pci'), sem flag em arquivo.
        No modo `individual` nao ha coleta: cada edital sai como card normal.
        """
        if not self.pci_scraper or self.db.contar_por_fonte("pci") > 0:
            return False

        if self.modo_primeira_carga == CARGA_INDIVIDUAL:
            self.logger.info(
                f"📦 Primeira carga do PCI em [{self.area_name}]: notificando individualmente."
            )
            return False

        self.logger.info(
            f"📦 Primeira carga do PCI em [{self.area_name}]: modo "
            f"{self.modo_primeira_carga!r}, acumulando em vez de notificar um a um."
        )
        self._coletor_carga = []
        return True

    def _entregar_primeira_carga(self) -> int:
        """Envia o resultado acumulado da primeira carga. Devolve quantos entraram."""
        coletados = self._coletor_carga or []
        self._coletor_carga = None
        if not coletados:
            return 0

        if self.modo_primeira_carga == CARGA_SILENCIOSA:
            self.logger.info(
                f"🤫 Primeira carga: {len(coletados)} edital(is) semeados sem notificar."
            )
            return 0

        por_uf: dict[str, list[dict]] = {}
        for item in coletados:
            por_uf.setdefault(item.get("uf") or "Outros", []).append(item)

        self.logger.info(
            f"📬 Primeira carga: {len(coletados)} edital(is) em {len(por_uf)} grupo(s) de UF."
        )
        self._notificar(
            f"📦 <b>{self.area_name}: acervo inicial</b>\n\n"
            f"Encontrei <b>{len(coletados)}</b> concursos com inscrição em aberto, "
            f"em <b>{len(por_uf)}</b> estados. Vou mandar um resumo por estado.\n\n"
            f"<i>A partir da próxima varredura você recebe um aviso por edital novo.</i>"
        )

        for uf in sorted(por_uf):
            itens = sorted(por_uf[uf], key=lambda i: i.get("nome", ""))
            linhas = []
            for item in itens:
                nome = html.escape(item.get("nome", "?"))
                prazo = item.get("data_fim_inscricao")
                sufixo = f" — até {html.escape(prazo)}" if prazo else ""
                linhas.append(f"• <a href='{item.get('link', '')}'>{nome}</a>{sufixo}")
            self._notificar(
                f"📍 <b>{uf}</b> — {len(itens)} concurso(s)\n\n" + "\n".join(linhas)
            )

        return len(coletados)

    def _varrer_nacional(self, ja_vistos: set[str]) -> ResultadoFonte:
        """Le a lista de concursos NACIONAIS do PCI e separa o que e da area.

        Esta e a fonte que existe por causa da Dataprev: nem o artigo do Gran
        nem os slugs de cargo a listaram enquanto as inscricoes estavam
        abertas. Ver o docstring de :mod:`src.scrapers.pci_nacional_scraper`.

        Custo: a listagem tem uma dezena de itens. So o que ainda NAO esta no
        banco — e que nao foi julgado fora da area nos ultimos
        ``DIAS_REJULGAR_DESCARTE`` dias — abre a noticia e gasta uma chamada de
        LLM. Em regime, isso e zero chamada por dia.
        """
        itens = self.nacional_scraper.capturar_concursos()
        diagnostico = self._avaliar_fonte(
            "pci_nacional",
            (f"{i['link']}|{i['status']}|{i['data_fim_inscricao']}" for i in itens),
        )

        validos = erros = novos = atualizados = 0
        descartes = memoria_json.carregar(ARQUIVO_DESCARTES)
        descartes_mudou = False
        url_indice = self.nacional_scraper.url

        for item in itens:
            # O mesmo edital pode ter chegado pelo slug de cargo nesta rodada.
            # Reprocessar so geraria um refresh silencioso a toa.
            if item["link"] in ja_vistos:
                continue

            if self.db.buscar_registro(item["nome"], link=item["link"], url_indice=url_indice):
                # Ja conhecido: prazo e fase vem da propria listagem, sem LLM.
                validos += 1
                resultado = self._decidir_e_notificar(item, url_indice=url_indice)
                novos += resultado == "novo"
                atualizados += resultado == "atualizado"
                continue

            if self._nacional_ja_descartado(descartes, item):
                continue

            self.nacional_scraper.detalhar(item)
            dados = self.ai.extrair_dados(self.nacional_scraper.bloco_para_ia(item))

            if dados.get("erro"):
                erros += 1
                continue

            if dados.get("ignorar"):
                self._marcar_descarte_nacional(descartes, item)
                descartes_mudou = True
                self.logger.info(
                    f"🧹 [NACIONAL] {item['nome']}: fora de [{self.area_name}]; "
                    f"nao reavalia por {DIAS_REJULGAR_DESCARTE} dias."
                )
                continue

            # A LLM decide UMA coisa: se o concurso e da area. Identidade e
            # calendario continuam vindo da listagem, que e fato datado e
            # estavel entre rodadas — deixar a LLM escolher o link e
            # exatamente o que duplica linha no banco.
            #
            # `nome` tambem fica com o da listagem, e nao so por estabilidade:
            # ele vem no formato "SIGLA - Nome por extenso", o mesmo das
            # paginas de cargo, que e para o que `mesma_entidade` foi ajustado.
            # A LLM devolve coisas como "DATAPREV - Concurso 2026", que casa
            # pior com uma linha vinda do Gran para o mesmo orgao.
            # So o `status` vem da LLM: e o texto do card no Telegram e nao
            # participa de identidade nem de deteccao de mudanca.
            item["status"] = dados.get("status") or item["status"]
            item["data_fim_inscricao"] = (
                item["data_fim_inscricao"] or dados.get("data_fim_inscricao")
            )
            item["fase"] = item["fase"] or sanitizar_fase(dados.get("fase"))
            item["data_referencia"] = dados.get("data_referencia")

            validos += 1
            resultado = self._decidir_e_notificar(item, url_indice=url_indice)
            novos += resultado == "novo"
            atualizados += resultado == "atualizado"

        # Em dry-run nao persiste o descarte, pela mesma razao que nao escreve
        # no banco: marcaria itens como ja julgados e a rodada real seguinte
        # pularia a avaliacao deles.
        if descartes_mudou and not self.dry_run:
            memoria_json.salvar(ARQUIVO_DESCARTES, self._podar_descartes(descartes))

        return ResultadoFonte(validos, erros, novos, atualizados, diagnostico)

    def _chave_descarte(self, item: dict) -> str:
        """Descarte e por area: o mesmo edital pode servir a TI e nao a Educacao."""
        return f"{self.area_slug}::{item.get('link', '')}"

    def _nacional_ja_descartado(self, descartes: dict, item: dict) -> bool:
        """Ja julgado fora da area, e sem nada novo desde entao?"""
        registro = descartes.get(self._chave_descarte(item))
        if not registro:
            return False

        # Prazo diferente pode ser edital novo do mesmo orgao: vale reavaliar.
        if registro.get("prazo") != item.get("data_fim_inscricao"):
            return False

        try:
            dias = (date.today() - date.fromisoformat(registro.get("em", ""))).days
        except (TypeError, ValueError):
            return False
        return 0 <= dias < DIAS_REJULGAR_DESCARTE

    def _marcar_descarte_nacional(self, descartes: dict, item: dict) -> None:
        descartes[self._chave_descarte(item)] = {
            "em": date.today().isoformat(),
            "prazo": item.get("data_fim_inscricao"),
            "nome": item.get("nome"),
        }

    @staticmethod
    def _podar_descartes(descartes: dict) -> dict:
        """Descarte antigo nao decide mais nada e nao pode crescer sem fim."""
        limite = date.today() - timedelta(days=DIAS_MANTER_DESCARTE)
        vivos = {}
        for chave, registro in descartes.items():
            try:
                if date.fromisoformat(registro.get("em", "")) >= limite:
                    vivos[chave] = registro
            except (TypeError, ValueError):
                continue          # registro corrompido morre na poda
        return vivos

    def _avaliar_fonte(self, fonte: str, assinaturas) -> saude_fontes.Diagnostico:
        """Registra a materia-prima desta fonte e devolve o diagnostico."""
        return saude_fontes.avaliar(
            self.area_slug, fonte, assinaturas, dias_parada=self.dias_fonte_parada
        )

    def _url_da_fonte(self, fonte: str) -> str:
        """URL que o alerta oferece pro Lucas abrir e conferir com o olho."""
        if fonte == "gran":
            return self.scraper.url
        if fonte == "pci_mcp" and self.mcp_scraper:
            return self.mcp_scraper.url
        if fonte == "pci_nacional" and self.nacional_scraper:
            return self.nacional_scraper.url
        return "https://www.pciconcursos.com.br/cargos/"

    def _alertar_fontes_doentes(self, diagnosticos, silenciar: bool = False) -> None:
        """Avisa quando UMA fonte adoece, mesmo com as outras saudaveis.

        Este e o alerta que faltava. O de cegueira era agregado —
        ``total_blocos == 0 and not self.pci_scraper`` — entao, depois que o
        PCI entrou como segunda fonte, o Gran podia devolver zero (ou devolver
        sempre a mesma coisa) para sempre sem ninguem perceber. Foi o que
        aconteceu: o alvo de TI esta congelado desde 12/06/2026.

        NAO marca ``self.falhou``, de proposito. Fonte vazia ou parada nao se
        conserta com retry: repetir de hora em hora so gastaria LLM nas outras
        fontes e nunca gravaria o marker do dia. O conserto e humano — trocar a
        URL do alvo — e por isso o alerta sai uma vez por dia, por fonte.

        Args:
            silenciar: ``True`` quando a mensagem final ja alertou sobre a
                varredura inteira. A condicao persiste, entao a fonte doente
                volta a ser cobrada amanha, sem duplicar aviso hoje.
        """
        if silenciar:
            return

        for diagnostico in diagnosticos:
            if diagnostico.saudavel:
                continue

            fonte = diagnostico.fonte
            url = self._url_da_fonte(fonte)

            if diagnostico.vazia:
                self.logger.warning(
                    f"🕳️ [{self.area_name}] fonte {fonte!r} nao devolveu nada nesta rodada."
                )
                self._alerta_uma_vez_por_dia(
                    f"fonte_vazia_{fonte}",
                    f"🕳️ <b>Fonte sem retorno - {self.area_name}</b>\n\n"
                    f"A fonte <b>{fonte}</b> não devolveu nenhum item nesta varredura. "
                    f"As outras seguiram normalmente, então a rodada não conta como falha "
                    f"— mas se repetir, é queda do site ou mudança de layout.\n\n"
                    f"🔗 <a href='{url}'>Abrir a fonte</a>"
                )
                continue

            self.logger.warning(
                f"🧊 [{self.area_name}] fonte {fonte!r} devolve conteudo identico ha "
                f"{diagnostico.dias_sem_mudanca} dias ({diagnostico.itens} itens)."
            )
            self._alerta_uma_vez_por_dia(
                f"fonte_parada_{fonte}",
                f"🧊 <b>Fonte parada - {self.area_name}</b>\n\n"
                f"A fonte <b>{fonte}</b> devolve exatamente o mesmo conteúdo há "
                f"<b>{diagnostico.dias_sem_mudanca} dias</b> "
                f"({diagnostico.itens} itens).\n\n"
                f"Nenhum concurso publicado nesse período pode chegar por ela. "
                f"Costuma ser página curada que o site parou de atualizar — o conserto "
                f"é trocar a URL do alvo, não esperar.\n\n"
                f"🔗 <a href='{url}'>Abrir a fonte</a>"
            )

    def _mensagem_final(
        self, total_blocos: int, validos: int, erros: int, novos: int, atualizados: int
    ) -> bool:
        """Decide entre alerta e heartbeat no fim da varredura da area.

        O heartbeat tambem e diario (1 por area por dia): o catch-up horario
        so roda quando alguma area falhou, e a area sadia nao precisa reconfirmar
        "nada novo" a cada tentativa das outras.

        Returns:
            bool: ``True`` se enviou um alerta sobre a varredura inteira
            (LLM sem credencial ou sem cota, degradada ou cega). Quem chama usa
            isso para nao empilhar o aviso por fonte em cima do mesmo problema.
        """
        # Erro de extracao acima do limite invalida o resultado do dia, mesmo
        # que alguns editais tenham passado. Antes isso saia como sucesso.
        base = validos + erros
        taxa_erro = (erros / base) if base else 0.0
        extracao_degradada = erros > 0 and taxa_erro >= LIMITE_ERRO_EXTRACAO

        # Credencial da LLM recusada vem antes de tudo: e a causa dos erros, e o
        # alerta generico de "varredura incompleta" escondia isso — foi o que o
        # Lucas recebeu de hora em hora de 14/10 a 22/10/2026 sem pista do motivo
        # (OAuth do `claude` expirado). Continua marcando `falhou`, para o
        # catch-up horario recuperar a area na primeira hora depois do conserto.
        if self.ai.falha_autenticacao:
            self.falhou = True
            self.logger.error(
                f"🔑 [{self.area_name}] LLM recusou a credencial; {erros} item(ns) "
                f"ficaram sem leitura."
            )
            # Global, nao por area: a credencial e uma so para as tres, e o aviso
            # e operacional. Por area, os chats de Educacao e Sociologia/Artes
            # receberiam duas copias de uma instrucao de terminal.
            self._alerta_uma_vez_por_dia(
                "llm_sem_login",
                f"🔑 <b>IA sem acesso no monitor de concursos</b>\n\n"
                f"O provedor de IA recusou a credencial (login vencido, chave inválida "
                f"ou saldo zerado). Tudo que depende de IA (blog do Gran e lista "
                f"nacional do PCI) parou em todas as áreas; só em {self.area_name} "
                f"foram <b>{erros}</b> publicações sem leitura nesta varredura. O PCI "
                f"por cargo segue normal, porque não usa IA.\n\n"
                f"Conserto: {self.ai.instrucao_login}.\n\n"
                f"<i>O que ainda estiver publicado entra na primeira varredura depois "
                f"do conserto. Este aviso não se repete hoje.</i>",
                por_area=False,
            )
            return True

        # Cota esgotada, pela mesma razao: nomear a causa. Nao e credencial (o
        # conserto e esperar, nao relogar), entao tem texto e chave proprios; e
        # global porque a cota tambem e uma so para as tres areas.
        volta = self.ai.cota_volta_em
        if volta:
            self.falhou = True
            self.logger.error(
                f"⏳ [{self.area_name}] cota da LLM esgotada, volta em {volta}; "
                f"{erros} item(ns) ficaram sem leitura."
            )
            fuso = (
                f"UTC{volta:%z}" if volta.tzinfo
                else "horário como o provedor informou, sem fuso declarado"
            )
            self._alerta_uma_vez_por_dia(
                "llm_sem_cota",
                f"⏳ <b>Cota da IA esgotada no monitor de concursos</b>\n\n"
                f"A cota do provedor de IA volta em "
                f"<b>{volta:%d/%m/%Y} às {volta:%H:%M:%S}</b> ({fuso}). "
                f"Até lá, o que depende de IA (blog do Gran e lista nacional do PCI) "
                f"fica sem leitura em todas as áreas; só em {self.area_name} foram "
                f"<b>{erros}</b> publicações nesta varredura. O PCI via MCP e por cargo "
                f"segue normal, porque não usa IA.\n\n"
                f"<i>Não há o que consertar: é esperar a cota voltar. O que ainda estiver "
                f"publicado entra na primeira varredura depois disso. Este aviso não se "
                f"repete hoje.</i>",
                por_area=False,
            )
            return True

        # Degradado e checado ANTES de cegueira: 10 blocos dos quais 5 se
        # perderam na LLM nao e cegueira, e perda. Sao diagnosticos diferentes
        # e o alerta precisa dizer qual dos dois foi.
        if extracao_degradada:
            self.falhou = True
            self.logger.error(
                f"🚨 [{self.area_name}] perdeu {erros}/{base} blocos na extracao "
                f"({taxa_erro:.0%}); resultado do dia nao e confiavel."
            )
            # Uma vez por dia, como a cegueira: a falha marca `falhou`, o
            # catch-up roda de hora em hora, e sem o limite uma causa
            # persistente rendia 24 alertas identicos por dia.
            self._alerta_uma_vez_por_dia(
                "degradado",
                f"🚨 <b>Varredura incompleta - {self.area_name}</b>\n\n"
                f"Perdi <b>{erros}</b> de <b>{base}</b> publicações na extração "
                f"({taxa_erro:.0%}). Pode ter escapado edital.\n\n"
                f"<i>Sigo tentando de hora em hora; este aviso não se repete hoje.</i>"
            )
            return True

        # Varredura cega = nao entregou NADA, nem valido nem perdido, e isso nao
        # se explica pela configuracao do alvo:
        # - 0 blocos brutos e nenhuma fonte alternativa: site fora, bloqueio ou layout mudou.
        #   Fonte alternativa e a pagina de cargo OU a porta do MCP: com a porta do
        #   MCP como unica porta do PCI, `pci_slugs` sai e o Gran vazio num dia
        #   qualquer nao pode virar cegueira (a saude por fonte pega o Gran parado).
        # - 0 candidatos SEM keywords_include: pagina dedicada que sempre lista dezenas.
        # - 0 candidatos COM keywords_include: dia quieto e o caso NORMAL (heartbeat).
        sem_materia_prima = (
            total_blocos == 0 and not self.pci_scraper and not self.mcp_scraper
        )
        varredura_cega = sem_materia_prima or (base == 0 and not self.keywords_include)

        if varredura_cega:
            self.falhou = True
            self.logger.warning(
                f"🚫 Nenhum concurso valido extraido para [{self.area_name}] "
                f"({total_blocos} bloco(s) brutos). Possivel falha de rede ou mudanca no site."
            )
            # Uma vez por dia: a falha marca `falhou`, entao o catch-up horario
            # roda de novo. Se o site mudou de layout, repetir o mesmo aviso a
            # cada hora so ensina o Lucas a ignorar alerta do bot.
            self._alerta_uma_vez_por_dia(
                "cegueira",
                f"⚠️ <b>Atenção - {self.area_name}</b>\n\n"
                f"Não consegui extrair nenhum concurso da página nesta varredura.\n"
                f"Costuma ser instabilidade do site (tente mais tarde) ou mudança no layout "
                f"(o monitor pode precisar de ajuste).\n\n"
                f"🔗 <a href='{self.scraper.url}'>Abrir a página manualmente</a>"
            )
            return True

        if erros:
            self.logger.warning(
                f"⚠️ [{self.area_name}]: {erros} bloco(s) perdidos na extracao "
                f"({taxa_erro:.0%}), abaixo do limite de alerta."
            )

        if novos or atualizados:
            self.logger.info(
                f"📊 Ciclo finalizado: {novos} novos e {atualizados} atualizações enviadas."
            )
            return False

        # A rodada reteve card: houve concurso que nao chegou ao usuario, e o
        # log (ou o aviso do freio) ja disse qual e por que. O heartbeat de
        # "nenhuma alteracao relevante" negaria o que acabou de acontecer.
        if self._cards_retidos:
            self.logger.info(
                f"🚫 Ciclo finalizado: {self._cards_retidos} card(s) retido(s); sem heartbeat."
            )
            return False

        if validos == 0:
            self.logger.info(
                f"📭 Nenhum concurso de [{self.area_name}] entre os {total_blocos} blocos "
                "da pagina (alvo filtrado, dia quieto). Enviando heartbeat..."
            )
            # Mesmo limite diario dos alertas: enquanto uma area falha e o cron
            # repete de hora em hora, este heartbeat saia a cada rodada para as
            # areas que terminam bem (45-48/dia no chat de Educacao/Soc-Artes,
            # 15-22/10/2026).
            self._alerta_uma_vez_por_dia(
                "heartbeat",
                f"✅ <b>Varredura Concluída</b>\n\n"
                f"📚 <b>Área:</b> {self.area_name}\n"
                f"🔍 Verifiquei <b>{total_blocos}</b> publicações e nenhuma é da sua área hoje.\n\n"
                f"🕒 <i>Próxima verificação agendada.</i>"
            )
            return False

        self.logger.info("📭 Nenhuma novidade relevante encontrada. Enviando status para o Telegram...")
        self._alerta_uma_vez_por_dia(
            "heartbeat",
            f"✅ <b>Varredura Concluída</b>\n\n"
            f"📚 <b>Área:</b> {self.area_name}\n"
            f"🔍 Analisei <b>{validos}</b> concursos e não encontrei nenhuma alteração "
            f"relevante desde a última consulta.\n\n"
            f"🕒 <i>Próxima verificação agendada.</i>"
        )
        return False

    def _alertar_colisoes_de_identidade(self) -> None:
        """Avisa, no fim da rodada, as escritas que bateram na unicidade.

        O erro nomeado de cada colisao e do banco (SPEC-003, R-86) e fica no
        log do servidor, que ninguem le todo dia. Este alerta e a outra metade
        do requisito (R-97): leva ao Telegram a colisao que o codigo nao
        resolveu, dizendo quantas linhas ficaram sem gravar e quais sao.

        Por area, e nao global como o alerta de cota da LLM: a colisao e dado
        de uma area, e quem for agir precisa saber qual. Nao marca ``falhou``:
        retry nao conserta conflito de identidade, e marcar faria o catch-up
        repetir a rodada inteira a cada hora por um problema de dado.

        Entra na lista so a escrita que o erro do banco acusa como violacao de
        unicidade (ver ``DatabaseManager.atualizar_concurso``). Chamada nos
        dois fins de rodada: na que termina normal, logo depois da mensagem
        final; na que morre por excecao, pela
        :meth:`_alertar_colisoes_da_rodada_interrompida`.
        """
        colisoes = self.db.colisoes_de_identidade
        if not colisoes:
            return

        total = len(colisoes)
        linhas = [
            f"• {colisao['area']} · {html.escape(colisao['nome'])} · "
            + (f"pci_id {colisao['pci_id']}" if colisao['pci_id'] else "sem pci_id")
            for colisao in colisoes[:LIMITE_COLISOES_NO_ALERTA]
        ]
        nao_listados = total - LIMITE_COLISOES_NO_ALERTA
        if nao_listados > 0:
            linhas.append(f"… e mais <b>{nao_listados}</b> não listados.")

        if total == 1:
            unidade, verbo = "concurso", "não foi gravado"
        else:
            unidade, verbo = "concursos", "não foram gravados"

        self._alerta_uma_vez_por_dia(
            "colisao_de_identidade",
            f"🧩 <b>Colisão de identidade - {self.area_name}</b>\n\n"
            f"<b>{total}</b> {unidade} <b>{verbo} nesta rodada</b>: na hora de "
            f"escrever cada um, o banco recusou por duplicidade de identidade "
            f"(área, nome e pci_id). É conflito de dado, não falha de disco. "
            f"Cada um está no log do servidor como "
            f"<code>COLISAO DE IDENTIDADE</code>, com o link.\n\n"
            + "\n".join(linhas)
            + "\n\n<i>Este aviso não se repete hoje.</i>",
            por_area=True,
        )

    def _alertar_colisoes_da_rodada_interrompida(self) -> None:
        """Avisa a colisao de uma rodada que morreu por excecao.

        A colisao ja aconteceu quando a rodada morre: o banco recusou a escrita
        e o log nomeado do R-86 ja saiu. Sem este aviso ela ficaria so nesse
        log, que e o que o R-97 existe para impedir, e a linha afetada passaria
        a rodada sem gravar sem ninguem saber.

        Vem depois do alerta de excecao, que nao depende deste, e nunca
        levanta: o `MultiAreaRunner` roda as areas em sequencia sem isolar uma
        da outra, entao uma excecao aqui derrubaria as seguintes. Se o envio
        falhar, a falha vai para o log, com as colisoes, em vez de silencio.
        """
        try:
            self._alertar_colisoes_de_identidade()
        except Exception as e:
            self.logger.error(
                f"❌ [{self.area_name}] o alerta de colisao de identidade nao saiu "
                f"na rodada interrompida: {e}. As colisoes desta rodada estao no "
                f"log do servidor, como COLISAO DE IDENTIDADE.",
                exc_info=True,
            )

    def _alerta_uma_vez_por_dia(self, tipo: str, mensagem: str, por_area: bool = True) -> None:
        """Envia a mensagem no maximo uma vez por dia, por area e por tipo.

        Vale para alertas e para o heartbeat de "Varredura Concluida".
        Necessario porque o cron passou a rodar de hora em hora: sem isso, um
        problema estrutural (site mudou de layout) renderia ate 24 mensagens
        identicas no mesmo dia — e uma area falhando faz TODAS as rodadas do
        dia repetirem, nao so a primeira.

        O marcador do dia so e gravado depois de o Telegram aceitar a
        mensagem (SPEC-003, R-103). Envio recusado nao grava, e a rodada
        seguinte do mesmo dia tenta de novo, como em
        :meth:`_enviar_resumo_semanal`. Gravar sem olhar o resultado fazia uma
        recusa do Telegram apagar o alerta daquele dia inteiro em silencio.

        Args:
            por_area: ``False`` para problema da maquina, nao da area (ex.: login
                da LLM). O primeiro bot da rodada avisa no proprio chat e os
                demais so registram no log.
        """
        if self.dry_run:
            self.logger.info(f"[DRY-RUN] alerta {tipo!r} suprimido.")
            return

        escopo = self.area_slug if por_area else "global"
        marcador = os.path.join(LOG_DIR, f".alerta_{escopo}_{tipo}")
        hoje = date.today().isoformat()
        try:
            if os.path.exists(marcador):
                with open(marcador, encoding="utf-8") as f:
                    if f.read().strip() == hoje:
                        self.logger.info(
                            f"🔁 Alerta {tipo!r} de [{self.area_name}] ja enviado hoje; nao repete."
                        )
                        return
        except OSError:
            pass  # marcador ilegivel nunca pode impedir o alerta

        if not self._notificar(mensagem):
            self.logger.warning(
                f"Alerta {tipo!r} de [{self.area_name}] nao foi entregue; "
                f"a proxima rodada tenta de novo."
            )
            return

        try:
            os.makedirs(LOG_DIR, exist_ok=True)
            with open(marcador, "w", encoding="utf-8") as f:
                f.write(hoje)
        except OSError as e:
            self.logger.warning(f"Nao consegui gravar o marcador de alerta {tipo!r}: {e}")

    def _enviar_resumo_semanal(self) -> None:
        """Manda, uma vez por semana por area, o que o filtro salarial silenciou.

        O controle de "uma vez por semana" e um marcador em ``LOG_DIR``, ao
        lado dos de ``_alerta_uma_vez_por_dia``, com a chave da semana ISO: a
        primeira rodada da semana manda e as outras nao, caia o cron no dia que
        cair. Semana sem filtrado nao manda nada e nao grava o marcador, para
        o primeiro filtrado da semana ainda sair. Em dry-run nada sai e nada
        se grava.

        O resumo e informativo; a rodada e o trabalho. Falha aqui (banco,
        montagem ou Telegram) e logada e nao marca ``falhou``: o catch-up
        horario nao deve repetir a rodada inteira por causa dele. Envio
        recusado tambem nao grava o marcador, e a rodada seguinte tenta de novo.
        """
        if not self.resumo_semanal:
            return
        if self.dry_run:
            self.logger.info("[DRY-RUN] resumo semanal de filtrados suprimido.")
            return

        try:
            semana = resumo_filtrados.marcador_da_semana(date.today())
            marcador = os.path.join(LOG_DIR, f".resumo_{self.area_slug}_filtrados")
            try:
                if os.path.exists(marcador):
                    with open(marcador, encoding="utf-8") as f:
                        if f.read().strip() == semana:
                            self.logger.info(
                                f"🔁 Resumo de filtrados de [{self.area_name}] ja "
                                f"enviado na semana {semana}; nao repete."
                            )
                            return
            except OSError:
                pass  # marcador ilegivel nunca pode impedir o resumo

            # `ultima_atualizacao` e CURRENT_TIMESTAMP do SQLite: UTC, no
            # formato AAAA-MM-DD HH:MM:SS. O corte sai no mesmo fuso e formato.
            desde = (datetime.now(timezone.utc) - timedelta(days=7)).strftime(
                "%Y-%m-%d %H:%M:%S"
            )
            texto = resumo_filtrados.montar(
                self.db.listar_filtrados(desde), self.area_name
            )
            if not texto:
                self.logger.info(
                    f"🔇 [{self.area_name}] nada filtrado nos ultimos 7 dias; sem resumo."
                )
                return

            if not self.notifier.notificar(texto):
                self.logger.warning(
                    f"Resumo de filtrados de [{self.area_name}] nao foi entregue; "
                    f"a proxima rodada tenta de novo."
                )
                return

            try:
                os.makedirs(LOG_DIR, exist_ok=True)
                with open(marcador, "w", encoding="utf-8") as f:
                    f.write(semana)
            except OSError as e:
                self.logger.warning(f"Nao consegui gravar o marcador do resumo semanal: {e}")
        except Exception as e:
            self.logger.error(
                f"❌ [{self.area_name}] falha no resumo semanal de filtrados: {e}. "
                f"A rodada nao e afetada.",
                exc_info=True,
            )

    def _notificar(self, mensagem: str, id_interno: int | None = None) -> bool:
        """Envia (ou apenas registra, em dry-run) uma mensagem no Telegram.

        Returns:
            ``True`` se o Telegram aceitou a mensagem. Em dry-run nada foi
            enviado nem recusado, e devolve ``True``. ``False`` quando algum
            chat nao recebeu (depois das retentativas do notifier) ou quando
            o Telegram nao esta configurado: nos dois casos a rodada fica
            marcada como ``falhou``.
        """
        if self.dry_run:
            self.logger.info(f"[DRY-RUN] mensagem suprimida: {mensagem.splitlines()[0][:90]}")
            return True
        if id_interno is not None:
            entregue = self.notifier.notificar_concurso(id_interno, mensagem)
        else:
            entregue = self.notifier.notificar(mensagem)
        if not entregue:
            self.falhou = True
        return bool(entregue)

    def _decidir_e_notificar(self, dados: dict, url_indice: str = "") -> str:
        """Aplica a matriz de decisao para um concurso ja extraido.

        Um concurso e considerado `inativo` quando a inscricao ja encerrou
        (`data_fim_inscricao` passada) OU quando e uma listagem morta — sem
        janela de inscricao conhecida e com o ultimo evento citado no passado
        (ex: "provas previstas para maio de 2025"). Concursos so "previstos",
        sem data alguma, NAO sao inativos.

        A deteccao de mudanca compara a `fase` (vocabulario controlado) e a
        `data_fim_inscricao` — NAO o texto livre do status, que a LLM reformula
        a cada extracao (fonte dos antigos falsos positivos). So avanco de fase
        ou mudanca de data geram notificacao; reescrita e regressao de fase nao.

        Filtro salarial (SPEC-001, secoes 4.2 e 4.3): so o item de porta que
        carrega `regiao` (hoje, a do MCP) e avaliado por
        `elegibilidade.decidir`, com a `Politica` da area. Item do Gran, da
        pagina de cargo ou da lista nacional segue a matriz sem avaliacao, sem
        selo e sem gravar `elegibilidade`. Item avaliado grava as sete colunas
        do v6 (`uf`, `regiao`, `esfera`, `cargos_total`, `salario_teto`,
        `elegibilidade`, `motivo_filtro`) em toda gravacao. Com
        `filtro_salarial` desligado a decisao e sempre `filtro_desligado` e
        nada muda para o usuario.

        O cargo que a porta devolveu (`cargos` do item) vai para a escrita em
        toda gravacao, nas tres portas do PCI, avaliado ou nao (SPEC-005,
        R-124). Porta sem a chave, como o Gran, grava ausencia, e isso nao e
        falha: nenhum erro nem aviso por isso.

        Filtro de cargo (SPEC-005, secao 3.2): area com a chave
        `cargos_aceitos` decide, depois da elegibilidade e nas tres portas
        do PCI, pelo nome de cada cargo que a porta devolveu — nunca pelo
        termo buscado —, por palavra inteira (`src/core/filtro_cargo.py`),
        sem rede nem LLM. Concurso cuja lista tem nome e nenhum nome casa
        nao gera card e e gravado como `elegibilidade='filtrado'` com o
        motivo do filtro, e os nomes recusados vao no log; lista vazia ou
        ausente passa pelo filtro, com o card de hoje. Area sem a chave nao
        recusa cargo nenhum, tambem com o card de hoje. Config invalida o
        loader ja devolveu sem filtro, com aviso. E o segundo crivo, com
        pergunta propria: o teto decide sozinho quando a area nao tem
        filtro de cargo, e o filtro de cargo decide sozinho quando a area
        nao tem teto; item recusado por um nunca e notificado pelo outro.

        Matriz:
            - estado 'ignorado' → skip total (nem atualiza DB, nem avalia)
            - item filtrado, pelo teto ou pelo cargo → salva silencioso com
              `elegibilidade='filtrado'` e o motivo; nunca notifica, nem para
              linha que antes entrava (nada se apaga nem se renotifica). O
              teto e consultado primeiro: item que ele recusa grava o motivo
              do teto, e o filtro de cargo nem chega a ser consultado
            - item avaliado que entra → `elegibilidade='elegivel'` e segue:
            - registro None (ou linha que estava 'filtrado' e que o item de
              agora faz voltar a entrar, que o usuario nunca viu) + inativo →
              salva silencioso
            - idem + ativo → notifica NOVO + salva; o selo da decisao
              (`⚠️ salario nao verificado`) entra como linha do card
            - registro legado (fase NULL) → backfill silencioso da fase
            - sem avanco de fase e sem mudanca de data → refresh silencioso
            - transicao real (fase avancou e/ou data mudou):
                - estado 'seguindo' → notifica sempre
                - inativo (e nao 'seguindo') → atualiza silencioso
                - caso contrario → notifica ATUALIZACAO

        Linha que volta a entrar (SPEC-005, R-130): o usuario nunca viu a
        linha que foi filtrada, entao ela sai como NOVO quando passa a
        entrar, e so uma vez. Item avaliado pelo teto reescreve a decisao da
        linha em toda rodada, e basta. Item de porta sem `regiao` nao avalia
        o teto e, em regra, nao reescreve a decisao gravada; a unica
        excecao e a recusa que o proprio filtro de cargo gravou
        (`motivo_filtro='nenhum_cargo_aceito'`), que ele desfaz ao passar,
        gravando `elegibilidade='elegivel'`. Recusa do teto ele nao desfaz:
        a pagina de cargo nao sabe se o concurso passaria no corte.

        Card de concurso (SPEC-003, secao 3.4): as duas linhas que notificam
        entregam o card a ``_enviar_card_de_concurso``, que o retem — e aqui
        devolve ``'skip'`` — quando a escrita nao gravou (R-102) ou quando o
        concurso ja recebeu no dia o limite de cards (R-95 e R-96). Com
        filtro de cargo e algum cargo aceito, os dois cards ganham a linha
        de cargo (``_linha_de_cargos``), logo depois do Status, com os nomes
        que passaram; sem filtro ou sem cargo aceito a linha e vazia e o
        card sai identico ao de hoje (SPEC-005, R-125).

        Returns:
            'novo' | 'atualizado' | 'skip' — para contabilidade do ciclo. Card
            retido tambem devolve 'skip': nao saiu, nao conta como enviado.
        """
        url_indice = url_indice or self.scraper.url
        nome_raw = dados.get('nome', 'Nome não identificado')
        status_raw = dados.get('status', 'Status não detalhado')
        link = dados.get('link') or url_indice
        data_fim = dados.get('data_fim_inscricao')
        fase_nova = sanitizar_fase(dados.get('fase'))
        pci_id = dados.get('pci_id') or None
        fonte = dados.get('fonte') or None

        nome_esc = html.escape(nome_raw)
        status_esc = html.escape(status_raw)
        hash_novo = status_fingerprint(status_raw)
        # As sete colunas do v6. Ficam vazias para item que nao e avaliado:
        # `None` no `atualizar_concurso` preserva o que ja esta gravado.
        colunas_v6: dict = {}

        def salvar(fase_para_gravar):
            """Persiste este edital. Em dry-run nao escreve nada.

            Escrever em dry-run seria pior que inutil: marcaria os editais como
            ja vistos e a rodada real seguinte nao notificaria nada.
            """
            if self.dry_run:
                return 0
            # O cargo vem do item, nao de `colunas_v6`: as tres portas do PCI
            # o trazem, e so a do MCP e avaliada. Porta sem a chave (o Gran)
            # passa `None`, que grava a ausencia e preserva o que ja esta.
            return self.db.atualizar_concurso(
                nome_raw, status_raw, link,
                url_indice=url_indice,
                status_hash=hash_novo,
                data_fim_inscricao=data_fim,
                fase=fase_para_gravar,
                fonte=fonte,
                pci_id=pci_id,
                cargos=dados.get("cargos"),
                **colunas_v6,
            )

        registro = self.db.buscar_registro(
            nome_raw, link=link, url_indice=url_indice, pci_id=pci_id or ""
        )

        if registro and registro.get('estado_usuario') == 'ignorado':
            self.logger.debug(f"🚫 [IGNORADO] {nome_raw} marcado pelo usuario; skip.")
            return "skip"

        # --- Elegibilidade (filtro salarial) ---
        # Depois do `ignorado` (que nem toca o banco) e antes de qualquer
        # decisao de novo, inativo ou transicao.
        avaliacao = self._avaliar_elegibilidade(dados, nome_raw, registro)
        decisao = None
        if avaliacao is not None:
            candidato, decisao = avaliacao
            colunas_v6.update(
                uf=candidato.uf,
                regiao=candidato.regiao,
                esfera=candidato.esfera,
                cargos_total=candidato.cargos_total,
                salario_teto=candidato.teto,
                elegibilidade="elegivel" if decisao.entra else "filtrado",
                motivo_filtro=decisao.motivo,
            )
            if not decisao.entra:
                # Novo ou ja conhecido, filtrado nao notifica: so grava a
                # decisao. Linha que entrava e passa a filtrada nao se apaga
                # nem se renotifica; a fase vista nao regride.
                self.logger.info(
                    f"🔇 [FILTRADO] {nome_raw}: {decisao.motivo} "
                    f"(teto={candidato.teto}); salvando silencioso."
                )
                fase_antiga = registro.get('fase') if registro else None
                salvar(fase_mais_avancada(fase_antiga, fase_nova))
                return "skip"

        # --- Filtro de cargo (SPEC-005, secao 3.2) ---
        # Depois do `ignorado` e depois da elegibilidade: item que o teto
        # recusou grava o motivo do teto e sai, como hoje, e o filtro de
        # cargo so decide o que chegou ate aqui. Ele le os nomes que a porta
        # devolveu (`cargos` do item), nunca o termo buscado, e nao chama
        # rede nem LLM. So recusa concurso cuja lista tem nome e nenhum nome
        # casa; lista vazia ou ausente passa pelo filtro.
        veredito_cargo = decidir_cargos(self.filtro_cargo, dados.get("cargos"))
        if not veredito_cargo.entra:
            colunas_v6.update(
                elegibilidade="filtrado", motivo_filtro=veredito_cargo.motivo,
            )
            self.logger.info(
                f"🔇 [FILTRADO] {nome_raw}: {veredito_cargo.motivo} "
                f"(cargos recusados: {'; '.join(veredito_cargo.recusados)}); "
                f"salvando silencioso."
            )
            fase_antiga = registro.get('fase') if registro else None
            salvar(fase_mais_avancada(fase_antiga, fase_nova))
            return "skip"
        # Linha que o filtro de cargo recusou e que agora passa volta a
        # entrar, e sai como NOVO: o usuario nunca a viu. Item avaliado pelo
        # teto ja reescreve a decisao acima; item de porta sem `regiao` so
        # desfaz recusa que o proprio filtro de cargo gravou, nunca a do teto.
        recusa_de_cargo_desfeita = (
            decisao is None
            and bool(registro)
            and registro.get('elegibilidade') == 'filtrado'
            and registro.get('motivo_filtro') == NENHUM_CARGO_ACEITO
        )
        if recusa_de_cargo_desfeita:
            colunas_v6.update(
                elegibilidade="elegivel", motivo_filtro=veredito_cargo.motivo,
            )
        # A linha de cargo dos dois cards: os nomes que passaram o filtro, e
        # so eles. Vazia quando a area nao tem filtro ou a porta nao informou
        # cargo; com ela vazia o card sai identico ao de hoje (R-125).
        linha_de_cargo = self._linha_de_cargos(veredito_cargo.aceitos)

        prazo_encerrado = self._prazo_encerrado(data_fim)
        # Listagem morta: sem janela de inscricao conhecida E o ultimo evento citado
        # ja passou (ex: "provas previstas para maio de 2025"). Distinto de um
        # "previsto" legitimo, que nao traz data alguma (data_referencia = None).
        listagem_morta = data_fim is None and self._prazo_encerrado(
            dados.get('data_referencia')
        )
        inativo = prazo_encerrado or listagem_morta

        # --- Caso A: inedito ---
        # Linha gravada como `filtrado` existe no banco, mas o usuario nunca a
        # viu: se agora entra, sai como NOVO, nao como atualizacao. So vale
        # para item avaliado: o nao avaliado nao reescreve a elegibilidade, e
        # a linha continuaria `filtrado` e sairia como NOVO a cada rodada. A
        # unica excecao e a recusa do filtro de cargo desfeita por ele mesmo
        # acima, que tambem reescreve a decisao da linha.
        inedito = registro is None or (
            registro.get('elegibilidade') == 'filtrado'
            and (decisao is not None or recusa_de_cargo_desfeita)
        )
        if inedito:
            if inativo:
                motivo = "inscricao encerrada" if prazo_encerrado else "evento ja passou (listagem antiga)"
                self.logger.info(
                    f"🔕 [NOVO+INATIVO] {nome_raw}: {motivo}; salvando silencioso."
                )
                salvar(fase_nova)
                return "skip"

            id_interno = salvar(fase_nova)

            # Primeira carga em modo agrupado: acumula pra sair como resumo por
            # UF no fim da varredura, em vez de um ping por edital.
            if self._coletor_carga is not None:
                self._coletor_carga.append({
                    "nome": nome_raw,
                    "link": link,
                    "uf": dados.get("uf"),
                    "data_fim_inscricao": data_fim,
                })
                self.logger.info(f"📥 [CARGA] {nome_raw} acumulado para o resumo.")
                return "skip"

            self.logger.info(f"✨ [NOVO] {nome_raw} detectado pela primeira vez.")
            msg = (
                f"<b>🆕 NOVO CONCURSO - {self.area_name}</b>\n\n"
                f"🏛 <b>Instituição:</b> {nome_esc}\n"
                f"📝 <b>Status:</b> {status_esc}\n"
                f"{linha_de_cargo}"
                + (f"📊 <b>Fase:</b> {fase_label(fase_nova)}\n" if fase_nova else "")
                + (f"📅 <b>Inscrições até:</b> {html.escape(data_fim)}\n" if data_fim else "")
                + (f"{html.escape(decisao.selo)}\n" if decisao and decisao.selo else "")
                + f"\n🔗 <a href='{link}'>Clique aqui para ver os detalhes</a>"
            )
            if not self._enviar_card_de_concurso(msg, id_interno, nome_raw, "NOVO"):
                return "skip"
            self.logger.info(f"✅ {nome_raw} salvo no banco de dados (id={id_interno}).")
            return "novo"

        # --- Caso B.1: linha legada sem fase → backfill silencioso ---
        # Linhas anteriores ao schema v4 nao tem `fase`. Como a LLM reformula o
        # status, comparar texto daria falso positivo. Estrategia: na 1a varredura
        # apenas popula a fase, sem notificar. A partir do proximo ciclo a
        # comparacao por fase funciona normalmente.
        fase_antiga = registro.get('fase')
        if fase_antiga is None:
            self.logger.info(f"🧮 [BACKFILL] {nome_raw}: populando fase (legado); sem notificacao.")
            salvar(fase_nova)
            return "skip"

        data_antiga = registro.get('data_fim_inscricao')
        avancou = fase_avancou(fase_antiga, fase_nova)
        # Data so conta como mudanca quando uma data NOVA aparece e difere da antiga.
        # Data sumindo (nova None) e quase sempre falha de extracao, nao mudanca real.
        data_mudou = data_fim is not None and data_fim != data_antiga

        # --- Caso B.2: sem transicao real → refresh silencioso ---
        # Reescrita do status ou regressao de fase (flapping da LLM) nao notificam.
        # Preserva a fase mais avancada ja vista para nao oscilar.
        if not avancou and not data_mudou:
            self.logger.debug(f"😴 {nome_raw}: sem avanco de fase nem mudanca de data; sem notificacao.")
            salvar(fase_mais_avancada(fase_antiga, fase_nova))
            return "skip"

        # --- Caso C: transicao real (fase avancou e/ou data mudou) ---
        fase_final = fase_mais_avancada(fase_antiga, fase_nova)
        estado = registro.get('estado_usuario', 'ativo')
        if estado != 'seguindo' and inativo:
            self.logger.info(
                f"🔕 [TRANSICAO+INATIVO] {nome_raw}: avanco real mas concurso inativo; atualiza silencioso."
            )
            salvar(fase_final)
            return "skip"

        self.logger.info(
            f"🔔 [TRANSICAO] {nome_raw}: {fase_label(fase_antiga)} → {fase_label(fase_nova)} "
            f"(data_mudou={data_mudou})."
        )
        id_interno = salvar(fase_final)
        linhas_transicao = []
        if avancou:
            linhas_transicao.append(f"📈 <b>{fase_label(fase_antiga)} → {fase_label(fase_nova)}</b>")
        if data_mudou:
            linhas_transicao.append(f"📅 <b>Inscrições até:</b> {html.escape(data_fim)}")
        bloco_transicao = ("\n".join(linhas_transicao) + "\n\n") if linhas_transicao else ""
        msg = (
            f"<b>🔔 ATUALIZAÇÃO - {self.area_name}: {nome_esc}</b>\n\n"
            f"{bloco_transicao}"
            f"📝 <b>Status:</b> {status_esc}\n"
            f"{linha_de_cargo}"
            f"\n🔗 <a href='{link}'>Clique aqui para ver os detalhes</a>"
        )
        if not self._enviar_card_de_concurso(msg, id_interno, nome_raw, "ATUALIZACAO"):
            return "skip"
        self.logger.info(f"✅ Banco de dados atualizado para {nome_raw}.")
        return "atualizado"

    @staticmethod
    def _linha_de_cargos(aceitos) -> str:
        """A linha de cargo do card, com os nomes que passaram o filtro.

        `aceitos` vem do veredito do filtro de cargo e so tem nome quando a
        area tem filtro e algum cargo passou; nos outros casos e vazio e a
        linha e vazia, que e o que deixa o card identico ao de hoje (R-125).
        Os nomes entram como a porta escreveu, escapados para o HTML, na
        ordem em que ela devolveu, separados por ponto e virgula.
        """
        if not aceitos:
            return ""
        rotulo = "Cargo" if len(aceitos) == 1 else "Cargos"
        nomes = "; ".join(html.escape(nome) for nome in aceitos)
        return f"🎯 <b>{rotulo}:</b> {nomes}\n"

    def _card_de_linha_nao_gravada(self, id_interno: int, nome: str, card: str) -> bool:
        """Diz se o card de `nome` fica retido porque a escrita nao gravou.

        O card de concurso carrega o `id` da linha nos botoes. Quando
        ``atualizar_concurso`` devolve ``0``, a linha nao existe (ou nao foi
        atualizada) e o card anunciaria um concurso que nao esta no banco,
        com botoes apontando para um id que nao existe (SPEC-003, R-102). Ele
        fica retido e a causa nao se perde: o erro nomeado ja saiu no log do
        servidor (R-86) e, na colisao de identidade, no alerta do dia (R-97).

        Em dry-run a escrita nem acontece e ``0`` e o combinado, nao falha:
        nada muda la.

        Args:
            id_interno: o que a escrita devolveu.
            nome: o nome do concurso, para o log.
            card: ``"NOVO"`` ou ``"ATUALIZACAO"``, para o log.
        """
        if self.dry_run or id_interno > 0:
            return False
        self._cards_retidos += 1
        self.logger.warning(
            f"🚫 [NAO GRAVADO] {nome}: a escrita no banco nao gravou "
            f"(id={id_interno}); o card de {card} nao saiu. A causa esta no "
            f"log do servidor, logo acima."
        )
        return True

    def _enviar_card_de_concurso(
        self, mensagem: str, id_interno: int, nome: str, card: str
    ) -> bool:
        """Entrega o card de um concurso ja escrito, se ele pode sair.

        Duas coisas seguram o card, e nenhuma o conta como notificacao:

        - a escrita nao gravou (SPEC-003, R-102): ver
          :meth:`_card_de_linha_nao_gravada`;
        - o freio de renotificacao (R-95 e R-96): o concurso ja recebeu hoje
          o limite de cards: ver :meth:`_reter_no_freio`.

        So conta para o freio o card que o Telegram aceitou. O recusado nao
        notificou ninguem: marca ``falhou`` (em ``_notificar``), o catch-up
        tenta de novo, e o freio nao conta.

        O corte e a contagem olham o mesmo instante: o dia do contador e
        conferido na decisao, e o card aceito fica no dia em que ela foi
        tomada, ainda que o envio termine depois da meia-noite. Rodada que
        atravessa a meia-noite ja decide o card seguinte pelo dia novo
        (:meth:`_cards_de_hoje`).

        Em dry-run nada e consultado nem gravado: o card so entra no log,
        como sempre.

        Args:
            mensagem: o texto do card.
            id_interno: o `id` da linha, que vai nos botoes.
            nome: o nome do concurso, para o log e o aviso.
            card: ``"NOVO"`` ou ``"ATUALIZACAO"``, para o log.

        Returns:
            ``True`` se o card foi passado ao Telegram, aceito ou recusado;
            ``False`` se ficou retido.
        """
        if self._card_de_linha_nao_gravada(id_interno, nome, card):
            return False
        if self.dry_run:
            self._notificar(mensagem, id_interno=id_interno)
            return True

        contador, dia = self._cards_de_hoje()
        ja_recebidos = contador.get(id_interno, 0)
        if ja_recebidos >= self.limite_cards_por_concurso_dia:
            self._reter_no_freio(id_interno, nome, ja_recebidos)
            return False
        if self._notificar(mensagem, id_interno=id_interno):
            contador[id_interno] = ja_recebidos + 1
            self._gravar_contador_do_freio(contador, dia)
        return True

    def _limite_de_cards_do_dia(self, config: dict) -> int:
        """Limite de cards por concurso e por dia: o da config, ou o padrao.

        Aceita numero inteiro, ou o texto de um (valor vem de variavel de
        ambiente no modo legado). Zero, negativo, fracionario, booleano e
        qualquer outra coisa caem em :data:`LIMITE_CARDS_POR_CONCURSO_DIA`,
        com erro no log: config quebrada nunca desliga o freio.
        """
        bruto = config.get('limite_cards_por_concurso_dia')
        if bruto is None:
            return LIMITE_CARDS_POR_CONCURSO_DIA
        try:
            numero = float(bruto)
            valido = not isinstance(bruto, bool) and numero.is_integer() and numero >= 1
        except (TypeError, ValueError):
            valido = False
        if valido:
            return int(numero)
        self.logger.error(
            f"limite_cards_por_concurso_dia invalido para [{self.area_name}]: "
            f"{bruto!r}. Usando {LIMITE_CARDS_POR_CONCURSO_DIA}."
        )
        return LIMITE_CARDS_POR_CONCURSO_DIA

    def _reter_no_freio(self, id_interno: int, nome: str, ja_recebidos: int) -> None:
        """Segura o card de um concurso que ja recebeu o limite do dia.

        O freio suspende e avisa; nunca apaga (SPEC-003, R-95). O aviso nomeia
        o concurso e diz quantos cards ele recebeu, e sai uma vez por dia por
        concurso, pelo mesmo marcador dos outros alertas
        (:meth:`_alerta_uma_vez_por_dia`). Nao marca ``falhou``: retry nao
        conserta laco de notificacao, e marcar faria o catch-up repetir a
        rodada inteira a cada hora.
        """
        limite = self.limite_cards_por_concurso_dia
        self._cards_retidos += 1
        self.logger.warning(
            f"🛑 [FREIO] {nome}: {ja_recebidos} cards hoje, o limite do dia "
            f"({limite}); card retido."
        )
        self._alerta_uma_vez_por_dia(
            f"freio_{id_interno}",
            f"🛑 <b>Freio de notificação - {self.area_name}</b>\n\n"
            f"O concurso <b>{html.escape(nome)}</b> recebeu <b>{ja_recebidos}</b> "
            f"cards hoje e tentou receber mais um. O limite é de <b>{limite}</b> por "
            f"concurso por dia: os próximos cards dele ficam retidos até amanhã.\n\n"
            f"<i>Pode ser mudança legítima, como fase que avançou ou prazo novo. "
            f"Se não for, algo está fazendo o mesmo concurso se repetir. Este aviso "
            f"não se repete hoje.</i>",
        )

    def _marcador_do_freio(self) -> str:
        """Caminho do contador do freio, ao lado dos marcadores de alerta."""
        return os.path.join(LOG_DIR, f".freio_{self.area_slug}")

    def _cards_de_hoje(self) -> tuple[dict[int, int], str]:
        """Cards entregues hoje, por `id` de concurso: o contador do freio, e
        o dia a que ele se refere.

        Confere o relogio a cada consulta, como os marcadores de alerta fazem
        no momento do envio, e so le o marcador quando o dia muda. Rodada que
        atravessa a meia-noite (o catch-up comeca a cada hora, existe o das
        23h5x) passa ao contador do dia novo, que comeca do zero, em vez de
        seguir contando no dia velho e prender um concurso que ainda nao
        recebeu card nenhum hoje.

        Cada decisao de card consulta uma vez so e usa o par devolvido ate o
        fim: o corte e a gravacao olham o mesmo instante. Se a meia-noite
        cair no meio de um envio, o card fica no dia em que foi decidido.

        Returns:
            O contador do dia e o dia, no formato dos marcadores de alerta.
        """
        hoje = date.today().isoformat()
        if hoje != self._dia_do_freio:
            self._dia_do_freio = hoje
            self._contador_do_freio = self._ler_contador_do_freio(hoje)
        return self._contador_do_freio, hoje

    def _ler_contador_do_freio(self, hoje: str) -> dict[int, int]:
        """Contagem do marcador, se for do dia `hoje`. Senao, comeca do zero.

        Arquivo ausente, de outro dia ou ilegivel vira contagem vazia, com
        aviso no log quando ha algo errado: marcador quebrado nunca pode
        segurar card (fail-open).
        """
        try:
            with open(self._marcador_do_freio(), encoding="utf-8") as f:
                estado = json.load(f)
            if estado.get("dia") != hoje:
                return {}
            return {int(id_): int(n) for id_, n in estado["cards"].items()}
        except FileNotFoundError:
            return {}
        except (OSError, ValueError, TypeError, KeyError, AttributeError) as e:
            self.logger.warning(
                f"⚠️ Contador do freio de [{self.area_name}] ilegivel ({e}); "
                f"comecando do zero."
            )
            return {}

    def _gravar_contador_do_freio(self, contador: dict[int, int], dia: str) -> None:
        """Grava o contador do freio do dia `dia`, tal como a decisao o viu.

        Recebe o par de :meth:`_cards_de_hoje` em vez de consulta-lo de novo:
        no marcador vai o estado em que o corte foi decidido, mesmo que o
        relogio tenha virado durante o envio.

        A troca e atomica, como em `memoria_json.salvar`: rodada interrompida
        no meio da escrita nao deixa um arquivo pela metade. Falha ao gravar e
        logada e nao para a rodada: nesta rodada o freio segue contando em
        memoria, e na proxima vale o que estava gravado.
        """
        estado = {
            "dia": dia,
            "cards": {str(id_): n for id_, n in contador.items()},
        }
        caminho = self._marcador_do_freio()
        try:
            os.makedirs(LOG_DIR, exist_ok=True)
            with open(f"{caminho}.tmp", "w", encoding="utf-8") as f:
                json.dump(estado, f)
            os.replace(f"{caminho}.tmp", caminho)
        except OSError as e:
            self.logger.warning(
                f"⚠️ Não consegui gravar o contador do freio de [{self.area_name}]: "
                f"{e}. Nesta rodada o freio segue contando; na próxima vale o que "
                f"estava gravado."
            )

    def _avaliar_elegibilidade(
        self, dados: dict, nome: str, registro: dict | None
    ) -> tuple[Candidato, Decisao] | None:
        """Monta o ``Candidato`` do item e decide com a ``Politica`` da area.

        So item de porta que carrega ``regiao`` e avaliado (hoje, a do MCP):
        o blog do Gran, a pagina de cargo e a lista nacional nao trazem
        ``regiao``, ``cargos_total`` nem o teto, e avalia-los poria o selo de
        "nao verificado" em todo card deles. Para esses devolve ``None`` e o
        item segue a matriz como sempre seguiu.

        A UF vem do campo ``uf`` do item, ou do sufixo do nome quando o item
        nao traz. A estrela do usuario (``seguindo``) vem do registro no banco.
        """
        if "regiao" not in dados:
            return None
        candidato = Candidato(
            uf=dados.get("uf") or extrair_uf(nome),
            regiao=dados.get("regiao"),
            esfera=esfera_de(nome),
            teto=teto_de(dados.get("vagas_salario")),
            cargos_total=dados.get("cargos_total"),
            seguindo=bool(registro) and registro.get("estado_usuario") == "seguindo",
        )
        return candidato, decidir(candidato, self.politica)

    @staticmethod
    def _prazo_encerrado(data_fim_iso: str | None) -> bool:
        """True se `data_fim_iso` (ISO YYYY-MM-DD) ja e estritamente passada.

        None ou string invalida -> False (sem prazo conhecido = permite notificar).
        Dia do encerramento ainda conta como aberto (comparacao com `>`).
        """
        if not data_fim_iso:
            return False
        try:
            return date.today() > date.fromisoformat(data_fim_iso)
        except ValueError:
            return False

    def _processar_callbacks_telegram(self) -> None:
        """Aplica cliques em ⭐/❌ feitos desde a ultima varredura.

        Falha silenciosa — problemas de rede/Telegram nao podem impedir
        o scraping seguir.
        """
        if not self.token:
            return
        try:
            processor = TelegramCallbackProcessor(self.token, self.db)
            processor.processar_pendentes()
        except Exception as e:
            self.logger.warning(f"⚠️ Falha ao processar callbacks do Telegram: {e}")

    def __del__(self):
        """Garante que a conexão com o banco seja fechada ao destruir o objeto."""
        # Sem log aqui: __del__ roda em ordem nao-deterministica no shutdown do
        # interpretador, e logar de dentro dele produzia as tres linhas
        # "🔌 Conexão encerrada" no rodape de todo log, sem informar nada.
        if hasattr(self, 'db'):
            self.db.fechar_conexao()

    def _passa_filtro_palavras(self, bloco_html: str) -> bool:
        """Filtro textual barato antes da chamada da IA.

        Roda sobre o TEXTO VISIVEL, nao sobre o HTML cru. Casar substring no
        HTML tinha dois defeitos serios:

        - `keywords_exclude` derrubava edital legitimo por causa de palavra em
          sidebar, link de "posts relacionados", `alt` de imagem ou nome de
          classe CSS. Um edital de TI sumia porque a barra lateral citava artes.
        - `keywords_include=["ti", ...]` era inocuo, porque "ti" casa dentro de
          "notícia", "gestão", "Justiça" e de meia duzia de atributos HTML.

        Com o texto visivel os dois lados passam a olhar o que o leitor le.
        """
        texto = self._texto_visivel(bloco_html).lower()

        if self.keywords_include and not any(keyword in texto for keyword in self.keywords_include):
            return False

        if self.keywords_exclude and any(keyword in texto for keyword in self.keywords_exclude):
            return False

        return True

    @staticmethod
    def _texto_visivel(bloco_html: str) -> str:
        """Texto do EDITAL: sem marcacao, sem atributos e sem conteudo lateral.

        Descartar o lateral e o ponto principal. So tirar as tags nao bastava:
        o texto do link de "posts relacionados" tambem e visivel, e era ele que
        derrubava um edital de TI por citar artes numa chamada de rodape.
        """
        if not bloco_html:
            return ""
        try:
            soup = BeautifulSoup(bloco_html, "html.parser")
            for tag in soup(["script", "style", "nav", "aside", "footer", "form"]):
                tag.decompose()
            for tag in soup.find_all(attrs={"class": True}):
                classes = " ".join(tag.get("class", [])).lower()
                if any(m in classes for m in _CLASSES_LATERAIS):
                    tag.decompose()
            return soup.get_text(" ", strip=True)
        except Exception:
            return bloco_html
