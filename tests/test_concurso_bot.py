"""Testes de integracao para src/core/bot.py.

Foco no orquestrador — todos os subsistemas (scraper, IA, DB, notifier,
callback processor) sao substituidos por mocks para verificar o fluxo
de decisao por bloco.

As excecoes dizem isso na docstring da classe: umas poucas rodam sobre o
banco de verdade (`_banco_de_verdade`) e, na porta do MCP, uma roda com o
scraper de verdade lendo a resposta do servidor gravada em
tests/fixtures/pci_mcp/, com so a rede dublada.
"""
import json
import logging
import sqlite3
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from config.loader import load_monitor_targets
from src.core.bot import ConcursoBot
from src.database.manager import DatabaseManager as BancoReal
from src.intelligence.langchain_unit import IntelligenceUnit
from src.notifiers.telegram import TelegramNotifier
from src.scrapers.pci_mcp_scraper import URL_SERVIDOR
from src.utils import saude_fontes


@pytest.fixture
def mock_deps(mocker, tmp_path):
    """Substitui as dependencias do ConcursoBot antes da instanciacao."""
    # Marcadores de "alerta ja enviado hoje" vao pra um tmp por teste; no LOG_DIR
    # real eles persistiriam e o segundo teste do dia nao veria alerta nenhum.
    mocker.patch("src.core.bot.LOG_DIR", str(tmp_path))
    scraper_cls = mocker.patch("src.core.bot.GranScraper")
    db_cls = mocker.patch("src.core.bot.DatabaseManager")
    ai_cls = mocker.patch("src.core.bot.IntelligenceUnit")
    notifier_cls = mocker.patch("src.core.bot.TelegramNotifier")
    cb_proc_cls = mocker.patch("src.core.bot.TelegramCallbackProcessor")

    scraper = scraper_cls.return_value
    db = db_cls.return_value
    ai = ai_cls.return_value
    notifier = notifier_cls.return_value
    cb_proc = cb_proc_cls.return_value

    scraper.url = "https://example.com"
    # Default: LLM autenticada. Num MagicMock o atributo seria truthy.
    ai.falha_autenticacao = None
    ai.cota_volta_em = None
    ai.instrucao_login = "no notebook, <code>claude setup-token</code>"
    # Default: concurso nao existe no DB.
    db.buscar_registro.return_value = None
    # Default: upsert retorna id=42.
    db.atualizar_concurso.return_value = 42
    # Default: nenhuma colisao de identidade nesta rodada.
    db.colisoes_de_identidade = []

    return {
        "scraper": scraper, "db": db, "ai": ai, "notifier": notifier,
        "cb_proc": cb_proc,
    }


@pytest.fixture
def base_config():
    return {
        "url_alvo": "https://example.com",
        "ollama_model": "llama3.1",
        "token": "TOKEN",
        "chat_id": "111",
        "chat_ids": ["111"],
        "area": "TI",
        "display_name": "Tecnologia",
        "keywords_include": [],
        "keywords_exclude": [],
    }


def _amanha() -> str:
    return (date.today() + timedelta(days=1)).isoformat()


def _ontem() -> str:
    return (date.today() - timedelta(days=1)).isoformat()


def _dublar_o_dia(mocker, dia: date) -> None:
    """Dubla o relogio do bot: `date.today()` passa a devolver `dia`."""
    class _Data(date):
        @classmethod
        def today(cls):
            return cls(dia.year, dia.month, dia.day)

    mocker.patch("src.core.bot.date", _Data)


def _relogio_da_rodada(mocker, dia: date):
    """Como `_dublar_o_dia`, mas com o dia ajustavel no meio da rodada.

    Devolve um objeto cujo atributo `dia` e o que `date.today()` responde.
    Mudar ele no meio de uma chamada a `executar()` simula a rodada que
    comeca antes da meia-noite e termina depois.
    """
    relogio = SimpleNamespace(dia=dia)

    class _Data(date):
        @classmethod
        def today(cls):
            return cls(relogio.dia.year, relogio.dia.month, relogio.dia.day)

    mocker.patch("src.core.bot.date", _Data)
    return relogio


class TestKeywordPreFilter:
    def test_include_filter_accepts_matching_block(self, base_config):
        base_config["keywords_include"] = ["concurso"]
        bot = ConcursoBot(base_config)
        assert bot._passa_filtro_palavras("<p>edital de concurso</p>") is True

    def test_include_filter_rejects_non_matching(self, base_config):
        base_config["keywords_include"] = ["mega-sena"]
        bot = ConcursoBot(base_config)
        assert bot._passa_filtro_palavras("<p>edital de concurso</p>") is False

    def test_exclude_filter_rejects_matching(self, base_config):
        base_config["keywords_exclude"] = ["artes"]
        bot = ConcursoBot(base_config)
        assert bot._passa_filtro_palavras("<p>concurso de artes</p>") is False

    def test_empty_filters_accept_everything(self, base_config):
        bot = ConcursoBot(base_config)
        assert bot._passa_filtro_palavras("<p>qualquer coisa</p>") is True


class TestFiltroSobreTextoVisivel:
    """O filtro le o texto que o humano ve, nao o HTML cru.

    Casar substring no HTML tinha dois defeitos que este bloco trava.
    """

    BLOCO_TI_COM_SIDEBAR = """
        <h3>Concurso do TRE-PR: vagas para Analista de Sistemas</h3>
        <p>Edital publicado com vagas de tecnologia da informacao.</p>
        <aside class="relacionados">
          <a href="/concursos-artes/">Concursos de artes e sociologia</a>
        </aside>
    """

    def test_exclude_nao_derruba_edital_por_palavra_na_sidebar(self, base_config):
        """Regressao: edital de TI sumia porque a barra lateral citava artes."""
        base_config["keywords_exclude"] = ["artes", "sociologia"]
        bot = ConcursoBot(base_config)

        assert bot._passa_filtro_palavras(self.BLOCO_TI_COM_SIDEBAR) is True

    def test_exclude_ainda_derruba_quando_a_palavra_esta_no_corpo(self, base_config):
        base_config["keywords_exclude"] = ["artes"]
        bot = ConcursoBot(base_config)

        bloco = "<h3>Concurso para professor de artes</h3><p>Edital publicado.</p>"
        assert bot._passa_filtro_palavras(bloco) is False

    def test_include_nao_casa_dentro_de_atributo_html(self, base_config):
        """`ti` casava em class/href/alt e tornava o include inocuo."""
        base_config["keywords_include"] = ["ti"]
        bot = ConcursoBot(base_config)

        bloco = '<div class="noticia"><a href="/gestao/">Concurso para pedagogo</a></div>'
        assert bot._passa_filtro_palavras(bloco) is False

    def test_html_malformado_nao_explode(self, base_config):
        bot = ConcursoBot(base_config)
        assert bot._passa_filtro_palavras("<h3>sem fechar") is True


class TestPrazoEncerrado:
    def test_none_nao_encerrado(self):
        assert ConcursoBot._prazo_encerrado(None) is False

    def test_string_invalida_nao_encerrado(self):
        assert ConcursoBot._prazo_encerrado("invalido") is False

    def test_ontem_encerrado(self):
        assert ConcursoBot._prazo_encerrado(_ontem()) is True

    def test_hoje_ainda_aberto(self):
        assert ConcursoBot._prazo_encerrado(date.today().isoformat()) is False

    def test_amanha_aberto(self):
        assert ConcursoBot._prazo_encerrado(_amanha()) is False


class TestExecutarFlow:
    def test_new_concurso_triggers_notification_with_buttons(
        self, mock_deps, base_config
    ):
        mock_deps["scraper"].capturar_concursos.return_value = ["<h3>bloco</h3>"]
        mock_deps["ai"].extrair_dados.return_value = {
            "ignorar": False,
            "nome": "TRF1",
            "status": "edital publicado",
            "link": "https://example.com/trf1",
            "data_fim_inscricao": _amanha(),
        }
        mock_deps["db"].buscar_registro.return_value = None
        mock_deps["db"].atualizar_concurso.return_value = 99

        bot = ConcursoBot(base_config)
        bot.executar()

        # notificar_concurso foi chamado (com id interno para botoes).
        mock_deps["notifier"].notificar_concurso.assert_called_once()
        call = mock_deps["notifier"].notificar_concurso.call_args
        assert call.args[0] == 99
        assert "NOVO CONCURSO" in call.args[1]
        assert "TRF1" in call.args[1]
        mock_deps["db"].atualizar_concurso.assert_called_once()
        kwargs = mock_deps["db"].atualizar_concurso.call_args.kwargs
        assert kwargs["status_hash"]
        assert kwargs["data_fim_inscricao"] == _amanha()

    def test_new_concurso_com_prazo_encerrado_nao_notifica(
        self, mock_deps, base_config
    ):
        mock_deps["scraper"].capturar_concursos.return_value = ["<h3>bloco</h3>"]
        mock_deps["ai"].extrair_dados.return_value = {
            "ignorar": False,
            "nome": "TRF1",
            "status": "aberto",
            "link": "https://example.com/trf1",
            "data_fim_inscricao": _ontem(),
        }
        mock_deps["db"].buscar_registro.return_value = None

        bot = ConcursoBot(base_config)
        bot.executar()

        # NAO notifica o novo concurso (prazo encerrou).
        mock_deps["notifier"].notificar_concurso.assert_not_called()
        # Mas salva silenciosamente no DB.
        mock_deps["db"].atualizar_concurso.assert_called_once()
        # So envia o "Varredura Concluida".
        assert mock_deps["notifier"].notificar.call_count == 1
        assert "Varredura Conclu" in mock_deps["notifier"].notificar.call_args.args[0]

    def test_new_listagem_morta_nao_notifica(self, mock_deps, base_config):
        """Sem inscricao ativa e com evento ja passado (ex: 'provas previstas maio/2025')
        = listagem morta: salva silencioso, nunca notifica como NOVO."""
        mock_deps["scraper"].capturar_concursos.return_value = ["<h3>bloco</h3>"]
        mock_deps["ai"].extrair_dados.return_value = {
            "ignorar": False,
            "nome": "FUB",
            "status": "banca definida, provas previstas para maio de 2025",
            "link": "https://example.com/fub",
            "data_fim_inscricao": None,
            "data_referencia": _ontem(),
        }
        mock_deps["db"].buscar_registro.return_value = None

        bot = ConcursoBot(base_config)
        bot.executar()

        mock_deps["notifier"].notificar_concurso.assert_not_called()
        mock_deps["db"].atualizar_concurso.assert_called_once()

    def test_new_previsto_sem_data_notifica(self, mock_deps, base_config):
        """Concurso so 'previsto', sem data alguma, e oportunidade futura valida: notifica."""
        mock_deps["scraper"].capturar_concursos.return_value = ["<h3>bloco</h3>"]
        mock_deps["ai"].extrair_dados.return_value = {
            "ignorar": False,
            "nome": "PRODEPA",
            "status": "comissao formada, edital previsto em breve",
            "link": "https://example.com/prodepa",
            "data_fim_inscricao": None,
            "data_referencia": None,
        }
        mock_deps["db"].buscar_registro.return_value = None
        mock_deps["db"].atualizar_concurso.return_value = 7

        bot = ConcursoBot(base_config)
        bot.executar()

        mock_deps["notifier"].notificar_concurso.assert_called_once()
        assert "NOVO CONCURSO" in mock_deps["notifier"].notificar_concurso.call_args.args[1]

    def test_ignorar_block_is_skipped(self, mock_deps, base_config):
        mock_deps["scraper"].capturar_concursos.return_value = ["<h3>lixo</h3>"]
        mock_deps["ai"].extrair_dados.return_value = {"ignorar": True}

        bot = ConcursoBot(base_config)
        bot.executar()

        mock_deps["db"].atualizar_concurso.assert_not_called()
        mock_deps["notifier"].notificar_concurso.assert_not_called()
        # Zero concursos validos = varredura cega: alerta, nao heartbeat de sucesso.
        assert mock_deps["notifier"].notificar.call_count == 1
        msg = mock_deps["notifier"].notificar.call_args.args[0]
        assert "Atenção" in msg
        assert "Varredura Conclu" not in msg

    def test_scrape_vazio_envia_alerta_de_cegueira(self, mock_deps, base_config):
        """Scraper sem blocos (site fora do ar / layout mudou) -> alerta, nunca heartbeat verde."""
        mock_deps["scraper"].capturar_concursos.return_value = []

        bot = ConcursoBot(base_config)
        bot.executar()

        mock_deps["ai"].extrair_dados.assert_not_called()
        mock_deps["notifier"].notificar_concurso.assert_not_called()
        assert mock_deps["notifier"].notificar.call_count == 1
        msg = mock_deps["notifier"].notificar.call_args.args[0]
        assert "Atenção" in msg
        assert "Varredura Conclu" not in msg

    def test_alvo_filtrado_tudo_descartado_envia_heartbeat(self, mock_deps, base_config):
        """Alvo COM keywords_include em pagina generica: filtro descartar tudo e dia
        quieto normal -> heartbeat, nunca alerta de cegueira."""
        base_config["keywords_include"] = ["sociologia"]
        mock_deps["scraper"].capturar_concursos.return_value = [
            "<h3>Concurso PM SP</h3>", "<h3>Concurso Bombeiros MG</h3>",
        ]

        bot = ConcursoBot(base_config)
        bot.executar()

        mock_deps["ai"].extrair_dados.assert_not_called()
        assert mock_deps["notifier"].notificar.call_count == 1
        msg = mock_deps["notifier"].notificar.call_args.args[0]
        assert "Varredura Concluída" in msg
        assert "Atenção" not in msg

    def test_alvo_filtrado_ia_ignora_envia_heartbeat(self, mock_deps, base_config):
        """Alvo COM keywords_include: bloco passa no filtro mas a IA ignora
        (ex: 'artes marciais') -> ainda e dia quieto, heartbeat."""
        base_config["keywords_include"] = ["artes"]
        mock_deps["scraper"].capturar_concursos.return_value = [
            "<h3>Curso de artes marciais</h3>",
        ]
        mock_deps["ai"].extrair_dados.return_value = {"ignorar": True}

        bot = ConcursoBot(base_config)
        bot.executar()

        assert mock_deps["notifier"].notificar.call_count == 1
        msg = mock_deps["notifier"].notificar.call_args.args[0]
        assert "Varredura Concluída" in msg
        assert "Atenção" not in msg

    def test_heartbeat_sai_uma_vez_por_dia(self, mock_deps, base_config):
        """Uma area falhando (ex.: LLM sem login) faz o cron repetir de hora em
        hora, e cada rodada reenviava o 'Varredura Concluída' das areas que
        terminam bem: 45-48 por dia no chat de Educacao/Soc-Artes de 15 a
        22/10/2026. Agora o heartbeat sai 1 vez por dia, por area."""
        base_config["keywords_include"] = ["sociologia"]
        mock_deps["scraper"].capturar_concursos.return_value = [
            "<h3>Concurso PM SP</h3>",
        ]
        mock_deps["notifier"].notificar.return_value = True

        ConcursoBot(base_config).executar()
        segunda = ConcursoBot(base_config)
        segunda.executar()

        mensagens = [c.args[0] for c in mock_deps["notifier"].notificar.call_args_list]
        assert sum(1 for m in mensagens if "Varredura Concluída" in m) == 1
        # Suprimir o heartbeat nao pode virar falha: dia quieto segue sendo dia
        # quieto, senao o catch-up horario voltaria a rodar sem parar.
        assert segunda.falhou is False

    def test_alvo_filtrado_scrape_vazio_ainda_alerta(self, mock_deps, base_config):
        """Mesmo com keywords_include, zero blocos brutos = pagina quebrada -> alerta."""
        base_config["keywords_include"] = ["sociologia"]
        mock_deps["scraper"].capturar_concursos.return_value = []

        bot = ConcursoBot(base_config)
        bot.executar()

        assert mock_deps["notifier"].notificar.call_count == 1
        msg = mock_deps["notifier"].notificar.call_args.args[0]
        assert "Atenção" in msg
        assert "Varredura Conclu" not in msg

    def test_estado_ignorado_pula_completamente(self, mock_deps, base_config):
        """Concurso marcado ❌ pelo usuario nao e notificado nem atualizado."""
        mock_deps["scraper"].capturar_concursos.return_value = ["<h3>bloco</h3>"]
        mock_deps["ai"].extrair_dados.return_value = {
            "ignorar": False,
            "nome": "TRF1",
            "status": "novissimo status",
            "link": "https://example.com/trf1",
            "data_fim_inscricao": _amanha(),
        }
        mock_deps["db"].buscar_registro.return_value = {
            "id": 5, "area": "TI", "nome": "TRF1", "status": "antigo",
            "status_hash": "aaaa", "estado_usuario": "ignorado",
            "data_fim_inscricao": None, "link": "https://example.com/trf1",
        }

        bot = ConcursoBot(base_config)
        bot.executar()

        mock_deps["notifier"].notificar_concurso.assert_not_called()
        mock_deps["db"].atualizar_concurso.assert_not_called()

    def test_legacy_row_sem_fase_backfill_silencioso(self, mock_deps, base_config):
        """Linhas legadas (fase=NULL) sao backfilled sem notificar na 1a varredura."""
        mock_deps["scraper"].capturar_concursos.return_value = ["<h3>bloco</h3>"]
        mock_deps["ai"].extrair_dados.return_value = {
            "ignorar": False,
            "nome": "TRF1",
            # Texto completamente DIFERENTE do armazenado — mesmo assim nao notifica.
            "status": "reformulacao totalmente nova",
            "link": "https://example.com/trf1",
            "data_fim_inscricao": None,
            "fase": "edital_publicado",
        }
        mock_deps["db"].buscar_registro.return_value = {
            "id": 5, "area": "TI", "nome": "TRF1",
            "status": "texto armazenado ha 24h",
            "status_hash": "qualquer", "fase": None,  # legado: sem fase
            "estado_usuario": "ativo", "data_fim_inscricao": None,
            "link": "https://example.com/trf1",
        }

        bot = ConcursoBot(base_config)
        bot.executar()

        mock_deps["notifier"].notificar_concurso.assert_not_called()
        # Backfill: faz update (preenche a fase).
        mock_deps["db"].atualizar_concurso.assert_called_once()

    def test_reescrita_mesma_fase_nao_notifica(self, mock_deps, base_config):
        """O bug central: a IA reformula o status (e ate adiciona detalhe), mas a
        FASE e a mesma -> nada de notificacao. Mata o falso positivo ATI PE/BNDES."""
        mock_deps["scraper"].capturar_concursos.return_value = ["<h3>bloco</h3>"]
        mock_deps["ai"].extrair_dados.return_value = {
            "ignorar": False,
            "nome": "ATI PE",
            "status": "Concurso da ATI-PE com 82 vagas. Banca ainda em definicao.",
            "link": "https://example.com/atipe",
            "data_fim_inscricao": None,
            "fase": "previsto",
        }
        mock_deps["db"].buscar_registro.return_value = {
            "id": 5, "area": "TI", "nome": "ATI PE",
            "status": "Concurso para Analista em Gestao de TI. Banca em definicao.",
            "status_hash": "old", "fase": "previsto",
            "estado_usuario": "ativo", "data_fim_inscricao": None,
            "link": "https://example.com/atipe",
        }

        bot = ConcursoBot(base_config)
        bot.executar()

        mock_deps["notifier"].notificar_concurso.assert_not_called()

    def test_fase_regressao_nao_notifica(self, mock_deps, base_config):
        """Flapping da LLM: fase classificada como menos avancada que a salva
        nao notifica (e a fase avancada e preservada)."""
        mock_deps["scraper"].capturar_concursos.return_value = ["<h3>bloco</h3>"]
        mock_deps["ai"].extrair_dados.return_value = {
            "ignorar": False,
            "nome": "TRF1",
            "status": "texto",
            "link": "https://example.com/trf1",
            "data_fim_inscricao": _amanha(),
            "fase": "banca_definida",  # regressao vs inscricoes_abertas
        }
        mock_deps["db"].buscar_registro.return_value = {
            "id": 5, "area": "TI", "nome": "TRF1", "status": "antigo",
            "status_hash": "old", "fase": "inscricoes_abertas",
            "estado_usuario": "ativo", "data_fim_inscricao": _amanha(),
            "link": "https://example.com/trf1",
        }

        bot = ConcursoBot(base_config)
        bot.executar()

        mock_deps["notifier"].notificar_concurso.assert_not_called()
        # Preserva a fase mais avancada ja vista.
        assert mock_deps["db"].atualizar_concurso.call_args.kwargs["fase"] == "inscricoes_abertas"

    def test_fase_avancou_prazo_aberto_notifica(self, mock_deps, base_config):
        """Avanco real de fase com inscricao aberta -> notifica com a transicao."""
        mock_deps["scraper"].capturar_concursos.return_value = ["<h3>bloco</h3>"]
        mock_deps["ai"].extrair_dados.return_value = {
            "ignorar": False,
            "nome": "TRF1",
            "status": "edital publicado",
            "link": "https://example.com/trf1",
            "data_fim_inscricao": _amanha(),
            "fase": "edital_publicado",
        }
        mock_deps["db"].buscar_registro.return_value = {
            "id": 5, "area": "TI", "nome": "TRF1", "status": "banca definida",
            "status_hash": "old", "fase": "banca_definida",
            "estado_usuario": "ativo", "data_fim_inscricao": _amanha(),
            "link": "https://example.com/trf1",
        }
        mock_deps["db"].atualizar_concurso.return_value = 5

        bot = ConcursoBot(base_config)
        bot.executar()

        mock_deps["notifier"].notificar_concurso.assert_called_once()
        call = mock_deps["notifier"].notificar_concurso.call_args
        assert "ATUALIZA" in call.args[1]
        assert "Banca definida" in call.args[1] and "Edital publicado" in call.args[1]

    def test_data_fim_muda_mesma_fase_notifica(self, mock_deps, base_config):
        """Mudanca de data de fim de inscricao (mesma fase) e relevante -> notifica."""
        mock_deps["scraper"].capturar_concursos.return_value = ["<h3>bloco</h3>"]
        mock_deps["ai"].extrair_dados.return_value = {
            "ignorar": False,
            "nome": "TRF1",
            "status": "inscricoes prorrogadas",
            "link": "https://example.com/trf1",
            "data_fim_inscricao": _amanha(),
            "fase": "inscricoes_abertas",
        }
        mock_deps["db"].buscar_registro.return_value = {
            "id": 5, "area": "TI", "nome": "TRF1", "status": "inscricoes abertas",
            "status_hash": "old", "fase": "inscricoes_abertas",
            "estado_usuario": "ativo", "data_fim_inscricao": _ontem(),
            "link": "https://example.com/trf1",
        }
        mock_deps["db"].atualizar_concurso.return_value = 5

        bot = ConcursoBot(base_config)
        bot.executar()

        mock_deps["notifier"].notificar_concurso.assert_called_once()
        assert "Inscrições até" in mock_deps["notifier"].notificar_concurso.call_args.args[1]

    def test_fase_avancou_pos_prazo_ativo_atualiza_silencioso(
        self, mock_deps, base_config
    ):
        """estado 'ativo' + avanco de fase mas concurso inativo = atualiza DB sem notificar."""
        mock_deps["scraper"].capturar_concursos.return_value = ["<h3>bloco</h3>"]
        mock_deps["ai"].extrair_dados.return_value = {
            "ignorar": False,
            "nome": "TRF1",
            "status": "resultado publicado",
            "link": "https://example.com/trf1",
            "data_fim_inscricao": _ontem(),
            "fase": "concluido",
        }
        mock_deps["db"].buscar_registro.return_value = {
            "id": 5, "area": "TI", "nome": "TRF1", "status": "antigo",
            "status_hash": "old", "fase": "inscricoes_encerradas",
            "estado_usuario": "ativo", "data_fim_inscricao": _ontem(),
            "link": "https://example.com/trf1",
        }

        bot = ConcursoBot(base_config)
        bot.executar()

        mock_deps["db"].atualizar_concurso.assert_called_once()
        mock_deps["notifier"].notificar_concurso.assert_not_called()

    def test_fase_avancou_pos_prazo_seguindo_notifica(
        self, mock_deps, base_config
    ):
        """estado 'seguindo' ignora o prazo — usuario quer updates sempre."""
        mock_deps["scraper"].capturar_concursos.return_value = ["<h3>bloco</h3>"]
        mock_deps["ai"].extrair_dados.return_value = {
            "ignorar": False,
            "nome": "TRF1",
            "status": "resultado publicado",
            "link": "https://example.com/trf1",
            "data_fim_inscricao": _ontem(),
            "fase": "concluido",
        }
        mock_deps["db"].buscar_registro.return_value = {
            "id": 5, "area": "TI", "nome": "TRF1", "status": "antigo",
            "status_hash": "old", "fase": "inscricoes_encerradas",
            "estado_usuario": "seguindo", "data_fim_inscricao": _ontem(),
            "link": "https://example.com/trf1",
        }
        mock_deps["db"].atualizar_concurso.return_value = 5

        bot = ConcursoBot(base_config)
        bot.executar()

        mock_deps["notifier"].notificar_concurso.assert_called_once()

    def test_keyword_prefilter_blocks_llm_call(self, mock_deps, base_config):
        base_config["keywords_include"] = ["concurso"]
        mock_deps["scraper"].capturar_concursos.return_value = [
            "<p>texto sem palavras relevantes</p>"
        ]

        bot = ConcursoBot(base_config)
        bot.executar()

        mock_deps["ai"].extrair_dados.assert_not_called()

    def test_scraper_exception_is_caught(self, mock_deps, base_config):
        mock_deps["scraper"].capturar_concursos.side_effect = RuntimeError("boom")

        bot = ConcursoBot(base_config)
        bot.executar()  # nao deve levantar

    def test_callback_processor_e_invocado_no_inicio(self, mock_deps, base_config):
        mock_deps["scraper"].capturar_concursos.return_value = []

        bot = ConcursoBot(base_config)
        bot.executar()

        mock_deps["cb_proc"].processar_pendentes.assert_called_once()

    def test_falha_no_callback_processor_nao_trava_varredura(
        self, mock_deps, base_config
    ):
        mock_deps["cb_proc"].processar_pendentes.side_effect = RuntimeError("telegram down")
        mock_deps["scraper"].capturar_concursos.return_value = []

        bot = ConcursoBot(base_config)
        bot.executar()  # nao deve levantar

        # Varredura ainda enviou a mensagem de conclusao.
        assert mock_deps["notifier"].notificar.call_count == 1


class TestFalhaPropaga:
    """Uma varredura quebrada nao pode se passar por varredura limpa.

    Ate 08/2026 o `except` do loop logava e seguia, o main.py devolvia 0, o
    run_daily.sh gravava o marker de sucesso e o dia seguinte parecia saudavel.
    O bot ficou morto 23 dias assim.
    """

    def test_excecao_no_scraper_marca_falha(self, mock_deps, base_config):
        mock_deps["scraper"].capturar_concursos.side_effect = RuntimeError("site fora")

        bot = ConcursoBot(base_config)
        bot.executar()

        assert bot.falhou is True

    def test_alerta_de_excecao_sai_uma_vez_por_dia(self, mock_deps, base_config):
        mock_deps["scraper"].capturar_concursos.side_effect = RuntimeError("site fora")
        mock_deps["notifier"].notificar.return_value = True

        ConcursoBot(base_config).executar()
        ConcursoBot(base_config).executar()

        mensagens = [c.args[0] for c in mock_deps["notifier"].notificar.call_args_list]
        assert sum(1 for m in mensagens if "Falha na varredura" in m) == 1

    def test_varredura_limpa_nao_marca_falha(self, mock_deps, base_config):
        """Concurso extraido e sem novidade: dia quieto de verdade, nao falha."""
        mock_deps["scraper"].capturar_concursos.return_value = ["<h3>bloco</h3>"]
        mock_deps["ai"].extrair_dados.return_value = {
            "ignorar": False, "nome": "TRF1", "status": "edital publicado",
            "link": "https://example.com/trf1", "data_fim_inscricao": _amanha(),
            "data_referencia": None, "fase": "edital_publicado",
        }
        mock_deps["db"].buscar_registro.return_value = {
            "id": 1, "fase": "edital_publicado", "estado_usuario": "ativo",
            "data_fim_inscricao": _amanha(), "nome": "TRF1",
        }
        mock_deps["notifier"].notificar.return_value = True

        bot = ConcursoBot(base_config)
        bot.executar()

        assert bot.falhou is False

    def test_varredura_cega_marca_falha(self, mock_deps, base_config):
        mock_deps["scraper"].capturar_concursos.return_value = []
        mock_deps["notifier"].notificar.return_value = True

        bot = ConcursoBot(base_config)
        bot.executar()

        assert bot.falhou is True

    def test_telegram_nao_entregue_marca_falha(self, mock_deps, base_config):
        mock_deps["scraper"].capturar_concursos.return_value = ["<h3>bloco</h3>"]
        mock_deps["ai"].extrair_dados.return_value = {"ignorar": True}
        mock_deps["notifier"].notificar.return_value = False  # nao entregou

        bot = ConcursoBot(base_config)
        bot.executar()

        assert bot.falhou is True


class TestErroDeExtracao:
    """Bloco perdido pela LLM e contado, nao confundido com bloco irrelevante."""

    def _blocos(self, n):
        return [f"<h3>bloco {i}</h3>" for i in range(n)]

    def test_muitos_erros_alertam_em_vez_de_reportar_sucesso(self, mock_deps, base_config):
        mock_deps["scraper"].capturar_concursos.return_value = self._blocos(10)
        # 5 perdidos, 5 irrelevantes: metade da pagina se perdeu.
        mock_deps["ai"].extrair_dados.side_effect = (
            [{"ignorar": True, "erro": True}] * 5 + [{"ignorar": True}] * 5
        )
        mock_deps["notifier"].notificar.return_value = True

        bot = ConcursoBot(base_config)
        bot.executar()

        assert bot.falhou is True
        texto = mock_deps["notifier"].notificar.call_args.args[0]
        assert "incompleta" in texto.lower()

    def test_poucos_erros_nao_disparam_alerta(self, mock_deps, base_config):
        mock_deps["scraper"].capturar_concursos.return_value = self._blocos(20)
        # 1 perdido em 20 validos = 5%, abaixo do limite de 20%.
        mock_deps["ai"].extrair_dados.side_effect = (
            [{"ignorar": True, "erro": True}]
            + [{"ignorar": False, "nome": f"Orgao {i}", "status": "s",
                "link": "https://example.com/x", "data_fim_inscricao": None,
                "data_referencia": None} for i in range(19)]
        )
        mock_deps["db"].buscar_registro.return_value = {
            "id": 1, "fase": "edital_publicado", "estado_usuario": "ativo",
            "data_fim_inscricao": None, "nome": "Orgao",
        }
        mock_deps["notifier"].notificar.return_value = True

        bot = ConcursoBot(base_config)
        bot.executar()

        assert bot.falhou is False

    def test_alerta_de_degradado_sai_uma_vez_por_dia(self, mock_deps, base_config):
        """Causa persistente + catch-up horario rendiam 24 alertas iguais por dia."""
        mock_deps["scraper"].capturar_concursos.return_value = self._blocos(10)
        mock_deps["ai"].extrair_dados.return_value = {"ignorar": True, "erro": True}
        mock_deps["notifier"].notificar.return_value = True

        primeira = ConcursoBot(base_config)
        primeira.executar()
        segunda = ConcursoBot(base_config)
        segunda.executar()

        mensagens = [c.args[0] for c in mock_deps["notifier"].notificar.call_args_list]
        assert sum(1 for m in mensagens if "incompleta" in m.lower()) == 1
        # Silenciar o aviso nao pode silenciar a falha: o catch-up depende dela.
        assert segunda.falhou is True


class TestLlmSemLogin:
    """OAuth do `claude` expirado: de 14/10 a 22/10/2026 isso chegou como
    "Varredura incompleta" de hora em hora, sem pista nenhuma da causa."""

    def _preparar(self, mock_deps, base_config):
        mock_deps["scraper"].capturar_concursos.return_value = ["<h3>a</h3>", "<h3>b</h3>"]
        mock_deps["ai"].extrair_dados.return_value = {"ignorar": True, "erro": True}
        mock_deps["ai"].falha_autenticacao = "claude -p sem autenticacao: OAuth expirado"
        mock_deps["notifier"].notificar.return_value = True

    def test_alerta_diz_que_e_login_e_nao_varredura_incompleta(self, mock_deps, base_config):
        self._preparar(mock_deps, base_config)

        bot = ConcursoBot(base_config)
        bot.executar()

        mensagens = [c.args[0] for c in mock_deps["notifier"].notificar.call_args_list]
        assert len(mensagens) == 1
        assert "sem acesso" in mensagens[0]
        assert "setup-token" in mensagens[0]
        assert not any("incompleta" in m.lower() for m in mensagens)

    def test_continua_marcando_falha_para_o_catch_up(self, mock_deps, base_config):
        self._preparar(mock_deps, base_config)

        bot = ConcursoBot(base_config)
        bot.executar()

        assert bot.falhou is True

    def test_alerta_e_um_so_por_dia_para_todas_as_areas(self, mock_deps, base_config):
        """O login e da maquina: Educacao e Soc/Artes nao repetem o aviso do TI."""
        self._preparar(mock_deps, base_config)

        ConcursoBot(base_config).executar()
        ConcursoBot({**base_config, "area": "EDUCACAO", "display_name": "Educação"}).executar()
        ConcursoBot(base_config).executar()

        mensagens = [c.args[0] for c in mock_deps["notifier"].notificar.call_args_list]
        assert sum(1 for m in mensagens if "sem acesso" in m) == 1


class TestCotaDaLlmEsgotada:
    """25/11/2026: a cota semanal acabou e o aviso foi so "Varredura incompleta".

    A ``IntelligenceUnit`` aqui e a de verdade; so a chamada a LLM e dublada.
    """

    # Mensagem real do provedor, copiada do log de producao de 25/11/2026.
    MENSAGEM = (
        "litellm.RateLimitError: RateLimitError: ZaiException - Weekly/Monthly Limit "
        "Exhausted. Your limit will reset at 2026-11-26 08:11:28"
    )

    def _bot(self, mocker, config, respostas=None):
        """Bot cuja LLM esgota a cota depois de entregar as ``respostas``."""
        mocker.patch.object(IntelligenceUnit, "_create_ollama", return_value=mocker.MagicMock())
        ai = IntelligenceUnit(model_name="llama3.1", retries=2, retry_delay_s=0)
        ai.chain_extracao = mocker.MagicMock()
        ai.chain_extracao.invoke.side_effect = (
            list(respostas or []) + [RuntimeError(self.MENSAGEM)] * 100
        )
        bot = ConcursoBot(config)
        bot.ai = ai
        return bot

    def _preparar(self, mock_deps, blocos=2):
        mock_deps["scraper"].capturar_concursos.return_value = ["<h3>bloco</h3>"] * blocos
        mock_deps["notifier"].notificar.return_value = True

    def _mensagens(self, mock_deps):
        return [c.args[0] for c in mock_deps["notifier"].notificar.call_args_list]

    def test_alerta_de_cota_nomeia_a_causa_e_a_hora_de_volta(
        self, mock_deps, base_config, mocker
    ):
        self._preparar(mock_deps)

        self._bot(mocker, base_config).executar()

        mensagens = self._mensagens(mock_deps)
        assert len(mensagens) == 1
        assert "cota" in mensagens[0].lower()
        assert "26/11/2026" in mensagens[0]
        assert "08:11:28" in mensagens[0]
        assert "sem fuso" in mensagens[0]
        assert "incompleta" not in mensagens[0].lower()
        # Cota nao e credencial: nada de mandar relogar.
        assert "setup-token" not in mensagens[0]
        assert "credencial" not in mensagens[0].lower()

    def test_alerta_de_cota_sai_uma_vez_por_dia(self, mock_deps, base_config, mocker):
        """A cota e uma so para as tres areas e o catch-up repete de hora em hora."""
        self._preparar(mock_deps)
        educacao = {**base_config, "area": "EDUCACAO", "display_name": "Educação"}

        self._bot(mocker, base_config).executar()
        self._bot(mocker, educacao).executar()
        repetida = self._bot(mocker, base_config)
        repetida.executar()

        mensagens = self._mensagens(mock_deps)
        assert sum(1 for m in mensagens if "cota" in m.lower()) == 1
        assert len(mensagens) == 1
        # Silenciar o aviso nao pode silenciar a falha: o catch-up depende dela.
        assert repetida.falhou is True

    def test_alerta_de_cota_nao_e_calado_pelo_alerta_de_login_do_mesmo_dia(
        self, mock_deps, base_config, mocker
    ):
        self._preparar(mock_deps)
        mock_deps["ai"].extrair_dados.return_value = {"ignorar": True, "erro": True}
        mock_deps["ai"].falha_autenticacao = "claude -p sem autenticacao: OAuth expirado"
        ConcursoBot(base_config).executar()

        self._bot(mocker, base_config).executar()

        mensagens = self._mensagens(mock_deps)
        assert sum(1 for m in mensagens if "sem acesso" in m) == 1
        assert sum(1 for m in mensagens if "cota" in m.lower()) == 1

    def test_cota_marca_falha_mesmo_com_perda_abaixo_do_limite(
        self, mock_deps, base_config, mocker
    ):
        """A cota acaba no ultimo bloco: 1 perdido em 20 ficaria abaixo dos 20%."""
        self._preparar(mock_deps, blocos=20)
        valido = (
            '{"ignorar": false, "nome": "Orgao", "status": "s", '
            '"link": "https://example.com/x", "fase": "edital_publicado"}'
        )
        # Ja conhecido e sem mudanca: os 19 validos nao geram card.
        mock_deps["db"].buscar_registro.return_value = {
            "id": 1, "fase": "edital_publicado", "estado_usuario": "ativo",
            "data_fim_inscricao": None, "nome": "Orgao",
        }

        bot = self._bot(mocker, base_config, respostas=[valido] * 19)
        bot.executar()

        assert bot.falhou is True
        mensagens = self._mensagens(mock_deps)
        assert len(mensagens) == 1
        assert "cota" in mensagens[0].lower()


# ---------------------------------------------------------------------------
# R-97: a colisao de identidade que o codigo nao resolve chega ao alerta do dia
# ---------------------------------------------------------------------------
#
# O banco e o de verdade, num arquivo temporario: o sinal nasce na escrita real
# e o bot le o que o manager acumulou. A colisao e fabricada como no teste do
# log nomeado do proprio manager, com um gatilho SQLite no papel do outro
# escritor, que grava o mesmo edital logo antes do INSERT. Se a regra de
# identidade esta correta nao entra aqui.
#
# Oraculo: literais escritos a mao. SETE_COLISOES tem sete linhas mesmo, e o
# alerta lista as cinco primeiras, na ordem em que a porta devolve.

CAUSA_DA_COLISAO = "Colisão de identidade"
DIA_DA_COLISAO = date(2026, 11, 26)
DIA_SEGUINTE = date(2026, 11, 27)

# O alerta de excecao de sempre, escrito a mao a partir do texto que o bot
# manda quando a varredura morre. Tem de sair igual nas rodadas interrompidas.
ALERTA_DE_EXCECAO = (
    "⚠️ <b>Falha na varredura - Tecnologia</b>\n\n"
    "A varredura foi interrompida por um erro: lista nacional fora\n\n"
    "<i>O bot segue tentando de hora em hora; este aviso não se repete hoje.</i>"
)

# (nome, pci_id) de cada item da porta do MCP.
GASPAR_SC = ("Prefeitura de Gaspar - SC", "296001")
BLUMENAU_SC = ("Prefeitura de Blumenau - SC", "296002")
TRE_PR = ("Tribunal Regional Eleitoral do Paraná - PR", "296654")

SETE_COLISOES = [
    ("TRF4 - Tribunal Regional Federal da 4ª Região", "296101"),
    ("Prefeitura de Tubarão - SC", "296102"),
    ("TJSC - Tribunal de Justiça de Santa Catarina", "296103"),
    ("UFSC - Universidade Federal de Santa Catarina", "296104"),
    ("Prefeitura de Criciúma - SC", "296105"),
    ("Instituto Federal de Santa Catarina", "296106"),
    ("Prefeitura de Jaraguá do Sul - SC", "296107"),
]


def _item_da_porta(concurso: tuple[str, str]) -> dict:
    """Item da porta do MCP para o `(nome, pci_id)`, escrito a mao.

    Formato da SPEC-001, secao 3.1. O prazo fica em 2099 para o item nunca
    constar de inscricao encerrada, em qualquer dia que o teste simule.
    """
    nome, pci_id = concurso
    return {
        "ignorar": False,
        "nome": nome,
        "status": f"{nome} abre concurso",
        "link": f"https://www.pciconcursos.com.br/noticias/concurso-{pci_id}",
        "fase": "inscricoes_abertas",
        "data_fim_inscricao": "2099-12-31",
        "data_referencia": None,
        "pci_id": pci_id,
        "uf": "SC",
        "cargos": ["ANALISTA DE SISTEMAS"],
        "fonte": "pci_mcp",
        "regiao": "SUL",
        "cargos_total": 3,
        "vagas_salario": "10 vagas ate R$ 5.000,00",
        "termos_origem": ["analista de sistemas"],
    }


def _outro_escritor(caminho_banco: str) -> None:
    """Gatilho que grava a mesma linha logo antes de cada INSERT.

    E o papel do outro escritor: aquele que a regra de identidade nao ve,
    porque grava entre a busca e a escrita. O INSERT do bot entao bate na
    unicidade, e cada item novo da rodada vira uma colisao de verdade.
    """
    conn = sqlite3.connect(caminho_banco)
    conn.execute(
        """
        CREATE TRIGGER outro_escritor BEFORE INSERT ON editais
        BEGIN
            INSERT INTO editais (area, nome, status, link, pci_id, fonte)
            VALUES (NEW.area, NEW.nome, 'gravado por outro processo', NEW.link,
                    NEW.pci_id, NEW.fonte);
        END
        """
    )
    conn.commit()
    conn.close()


def _validacao_que_aborta(caminho_banco: str) -> None:
    """Gatilho que aborta cada INSERT com erro de integridade, sem unicidade.

    O `RAISE(ABORT, ...)` chega ao Python como `sqlite3.IntegrityError`, a
    mesma classe da colisao de identidade, mas a mensagem nao acusa
    unicidade nenhuma: e outra causa, como um NOT NULL ou um CHECK, vestindo
    a mesma excecao.
    """
    conn = sqlite3.connect(caminho_banco)
    conn.execute(
        """
        CREATE TRIGGER validacao BEFORE INSERT ON editais
        BEGIN
            SELECT RAISE(ABORT, 'falha de validacao');
        END
        """
    )
    conn.commit()
    conn.close()


def _plantar_linhas(caminho_banco: str, linhas) -> None:
    """Monta no banco um estado que a escrita de hoje nao produz sozinha.

    Cada linha e (id, area, nome, status, link, pci_id), do blog do Gran.
    """
    conn = sqlite3.connect(caminho_banco)
    conn.executemany(
        "INSERT INTO editais (id, area, nome, status, link, fonte, pci_id)"
        " VALUES (?, ?, ?, ?, ?, 'gran', ?)",
        linhas,
    )
    conn.commit()
    conn.close()


class TestAlertaDeColisaoDeIdentidade:
    """R-97: a escrita que bate na unicidade tambem chega ao alerta do dia.

    Ate aqui ela ficava so no log do servidor. O alerta nomeia a causa, conta
    as linhas e identifica ate cinco, para dar no que agir.
    """

    def _montar(self, mock_deps, base_config, mocker, tmp_path, itens):
        """Rodada com a porta do MCP devolvendo `itens` e o banco de verdade.

        O duble do banco do `mock_deps` sai de cena: a colisao nasce na escrita
        real, e o bot le o sinal do manager real. O Gran devolve um bloco que a
        LLM ignora, para a rodada nao ter alerta de fonte nem card a mais.

        Returns:
            O caminho do banco e o duble da porta do MCP, para trocar os itens
            entre rodadas.
        """
        mcp_cls = mocker.patch("src.core.bot.PciMcpScraper")
        mcp = mcp_cls.return_value
        mcp.url = URL_SERVIDOR
        mcp.capturar_concursos.return_value = itens

        mock_deps["scraper"].capturar_concursos.return_value = ["<h3>bloco</h3>"]
        mock_deps["ai"].extrair_dados.return_value = {"ignorar": True}
        mock_deps["notifier"].notificar.return_value = True
        mock_deps["notifier"].notificar_concurso.return_value = True

        base_config["pci_mcp"] = True
        base_config["pci_mcp_cargos"] = ["analista de sistemas"]

        caminho_banco = str(tmp_path / "concursos.db")
        mocker.patch(
            "src.core.bot.DatabaseManager",
            side_effect=lambda area: BancoReal(area=area, db_path=caminho_banco),
        )
        # O schema nasce com o primeiro manager. Cria ja, para o teste poder
        # plantar estado no arquivo antes da rodada.
        BancoReal(area="TI", db_path=caminho_banco).fechar_conexao()
        return caminho_banco, mcp

    @staticmethod
    def _alertas(mock_deps):
        """So os alertas de colisao; card de concurso novo sai por outra chamada."""
        return [
            c.args[0] for c in mock_deps["notifier"].notificar.call_args_list
            if CAUSA_DA_COLISAO in c.args[0]
        ]

    @staticmethod
    def _mensagens(mock_deps):
        return [c.args[0] for c in mock_deps["notifier"].notificar.call_args_list]

    def test_colisao_de_identidade_entra_no_alerta_do_dia(
        self, mock_deps, base_config, mocker, tmp_path, caplog
    ):
        """Uma colisao na rodada vira um alerta, e a linha de log de sempre fica.

        O alerta e adicional, nao substituto: o erro nomeado no log sai como
        sempre, e o alerta e o que leva a colisao ate o Telegram.
        """
        _outro_escritor(
            self._montar(mock_deps, base_config, mocker, tmp_path, [_item_da_porta(GASPAR_SC)])[0]
        )

        bot = ConcursoBot(base_config)
        try:
            with caplog.at_level("ERROR", logger="DatabaseManager"):
                bot.executar()
        finally:
            bot.db.fechar_conexao()

        mensagens = self._mensagens(mock_deps)
        assert len(mensagens) == 1
        alerta = mensagens[0]
        assert alerta.splitlines()[0] == f"🧩 <b>{CAUSA_DA_COLISAO} - Tecnologia</b>"
        assert "<b>1</b> concurso <b>não foi gravado nesta rodada</b>" in alerta
        assert "• TI · Prefeitura de Gaspar - SC · pci_id 296001" in alerta
        assert "Este aviso não se repete hoje." in alerta

        erros = [r.getMessage() for r in caplog.records if r.levelname == "ERROR"]
        assert any(
            "COLISAO DE IDENTIDADE nao resolvida na area TI: "
            "nome='Prefeitura de Gaspar - SC' pci_id='296001'" in m
            for m in erros
        )

    def test_alerta_de_colisao_nomeia_area_e_concurso(
        self, mock_deps, base_config, mocker, tmp_path
    ):
        """O alerta traz area, nome e pci_id de cada linha afetada.

        O item do Gran nao tem pci_id: a linha dele diz isso, em vez de esconder
        o campo.
        """
        _outro_escritor(
            self._montar(mock_deps, base_config, mocker, tmp_path, [_item_da_porta(TRE_PR)])[0]
        )
        mock_deps["ai"].extrair_dados.return_value = {
            "ignorar": False,
            "nome": "TRE-PR - Tribunal Regional Eleitoral do Paraná",
            "status": "edital publicado",
            "link": "https://example.com/tre-pr",
            "data_fim_inscricao": "2099-12-31",
            "data_referencia": None,
            "fase": "inscricoes_abertas",
        }

        bot = ConcursoBot(base_config)
        try:
            bot.executar()
        finally:
            bot.db.fechar_conexao()

        alertas = self._alertas(mock_deps)
        assert len(alertas) == 1
        alerta = alertas[0]
        assert f"<b>{CAUSA_DA_COLISAO} - Tecnologia</b>" in alerta
        assert "<b>2</b> concursos <b>não foram gravados nesta rodada</b>" in alerta
        assert "• TI · TRE-PR - Tribunal Regional Eleitoral do Paraná · sem pci_id" in alerta
        assert "• TI · Tribunal Regional Eleitoral do Paraná - PR · pci_id 296654" in alerta

    def test_alerta_de_colisao_conta_e_corta_em_cinco(
        self, mock_deps, base_config, mocker, tmp_path
    ):
        """Com sete colisoes, o alerta diz sete e nomeia cinco."""
        itens = [_item_da_porta(concurso) for concurso in SETE_COLISOES]
        _outro_escritor(self._montar(mock_deps, base_config, mocker, tmp_path, itens)[0])

        bot = ConcursoBot(base_config)
        try:
            bot.executar()
        finally:
            bot.db.fechar_conexao()

        alertas = self._alertas(mock_deps)
        assert len(alertas) == 1
        alerta = alertas[0]
        assert "<b>7</b> concursos <b>não foram gravados nesta rodada</b>" in alerta
        assert alerta.count("\n• ") == 5
        for nome, pci_id in SETE_COLISOES[:5]:
            assert f"• TI · {nome} · pci_id {pci_id}" in alerta
        for nome, _ in SETE_COLISOES[5:]:
            assert nome not in alerta
        assert "mais <b>2</b> não listados" in alerta

    def test_rodada_sem_colisao_nao_alerta(self, mock_deps, base_config, mocker, tmp_path):
        """Guarda: sem colisao nao sai alerta novo, e o que ja existia fica igual.

        A primeira rodada grava o concurso e manda so o card. A segunda o acha
        sem mudanca e manda so o heartbeat, com o texto de sempre.
        """
        self._montar(mock_deps, base_config, mocker, tmp_path, [_item_da_porta(GASPAR_SC)])
        _dublar_o_dia(mocker, DIA_DA_COLISAO)

        primeiro = ConcursoBot(base_config)
        try:
            primeiro.executar()
        finally:
            primeiro.db.fechar_conexao()

        assert self._mensagens(mock_deps) == []
        assert mock_deps["notifier"].notificar_concurso.call_count == 1

        segundo = ConcursoBot(base_config)
        try:
            segundo.executar()
        finally:
            segundo.db.fechar_conexao()

        assert self._mensagens(mock_deps) == [
            "✅ <b>Varredura Concluída</b>\n\n"
            "📚 <b>Área:</b> Tecnologia\n"
            "🔍 Analisei <b>1</b> concursos e não encontrei nenhuma alteração "
            "relevante desde a última consulta.\n\n"
            "🕒 <i>Próxima verificação agendada.</i>"
        ]
        assert mock_deps["notifier"].notificar_concurso.call_count == 1

    def test_alerta_de_colisao_sai_uma_vez_por_dia(
        self, mock_deps, base_config, mocker, tmp_path
    ):
        """Duas rodadas no mesmo dia, um alerta so; no dia seguinte ele volta.

        A colisao persiste, com o gatilho la, como persiste uma causa que retry
        nao conserta: sem o limite diario, o catch-up de hora em hora renderia
        24 alertas iguais.
        """
        _outro_escritor(
            self._montar(mock_deps, base_config, mocker, tmp_path, [_item_da_porta(GASPAR_SC)])[0]
        )
        _dublar_o_dia(mocker, DIA_DA_COLISAO)

        for _ in range(2):
            bot = ConcursoBot(base_config)
            try:
                bot.executar()
            finally:
                bot.db.fechar_conexao()

        assert len(self._alertas(mock_deps)) == 1

        _dublar_o_dia(mocker, DIA_SEGUINTE)
        bot = ConcursoBot(base_config)
        try:
            bot.executar()
        finally:
            bot.db.fechar_conexao()

        assert len(self._alertas(mock_deps)) == 2

    def test_contador_de_colisao_zera_entre_rodadas(
        self, mock_deps, base_config, mocker, tmp_path
    ):
        """Rodada com colisao seguida de rodada limpa nao alerta na segunda.

        O mesmo bot roda as tres rodadas, com o mesmo manager: e o unico jeito
        de o sinal de uma rodada sobreviver ate a seguinte. E o dia muda entre
        a segunda e a terceira, para o limite diario nao ser o que cala o
        alerta: o que o cala e a rodada comecar com o sinal zerado.
        """
        caminho_banco, mcp = self._montar(
            mock_deps, base_config, mocker, tmp_path, [_item_da_porta(GASPAR_SC)]
        )
        _dublar_o_dia(mocker, DIA_DA_COLISAO)
        bot = ConcursoBot(base_config)
        try:
            bot.executar()      # grava o Gaspar, sem colisao

            _outro_escritor(caminho_banco)
            mcp.capturar_concursos.return_value = [
                _item_da_porta(GASPAR_SC), _item_da_porta(BLUMENAU_SC),
            ]
            bot.executar()      # o Gaspar e so refresh; o Blumenau colide
            assert len(self._alertas(mock_deps)) == 1

            _dublar_o_dia(mocker, DIA_SEGUINTE)
            mcp.capturar_concursos.return_value = [_item_da_porta(GASPAR_SC)]
            bot.executar()      # rodada limpa, no dia seguinte
        finally:
            bot.db.fechar_conexao()

        assert len(self._alertas(mock_deps)) == 1
        assert self._mensagens(mock_deps)[-1].startswith("✅ <b>Varredura Concluída</b>")

    def test_alerta_de_colisao_e_por_area_nao_global(
        self, mock_deps, base_config, mocker, tmp_path
    ):
        """A colisao e dado de uma area: cada area avisa no seu chat, no mesmo dia.

        De proposito diferente do alerta de cota da LLM, que e global.
        """
        _outro_escritor(
            self._montar(mock_deps, base_config, mocker, tmp_path, [_item_da_porta(GASPAR_SC)])[0]
        )
        _dublar_o_dia(mocker, DIA_DA_COLISAO)
        educacao = {**base_config, "area": "EDUCACAO", "display_name": "Educação"}

        for config in (base_config, educacao):
            bot = ConcursoBot(config)
            try:
                bot.executar()
            finally:
                bot.db.fechar_conexao()

        alertas = self._alertas(mock_deps)
        assert [a.splitlines()[0] for a in alertas] == [
            f"🧩 <b>{CAUSA_DA_COLISAO} - Tecnologia</b>",
            f"🧩 <b>{CAUSA_DA_COLISAO} - Educação</b>",
        ]
        assert "• TI · Prefeitura de Gaspar - SC · pci_id 296001" in alertas[0]
        assert "• EDUCACAO · Prefeitura de Gaspar - SC · pci_id 296001" in alertas[1]

    @staticmethod
    def _lista_nacional_fora(mocker, base_config) -> None:
        """Derruba a rodada na fonte seguinte a porta do MCP: a lista nacional.

        E a falha na fronteira depois da colisao: a porta do MCP ja entregou os
        itens, um deles colidiu, e a rodada morre antes do fim normal.
        """
        base_config["pci_nacional"] = True
        nacional_cls = mocker.patch("src.core.bot.PciNacionalScraper")
        nacional_cls.return_value.capturar_concursos.side_effect = RuntimeError(
            "lista nacional fora"
        )

    def _rodada_interrompida(self, mock_deps, base_config, mocker, tmp_path, concurso=GASPAR_SC):
        """Banco com o gatilho do outro escritor e a lista nacional fora.

        Returns:
            O duble da porta do MCP, para trocar qual concurso colida em cada
            rodada.
        """
        caminho_banco, mcp = self._montar(
            mock_deps, base_config, mocker, tmp_path, [_item_da_porta(concurso)]
        )
        _outro_escritor(caminho_banco)
        self._lista_nacional_fora(mocker, base_config)
        return mcp

    def test_colisao_de_identidade_avisa_mesmo_em_rodada_interrompida(
        self, mock_deps, base_config, mocker, tmp_path
    ):
        """A colisao ja aconteceu quando a rodada morre: ela ainda chega ao alerta.

        A colisao e de verdade (o gatilho do outro escritor) e a falha vem de
        uma fronteira, a lista nacional do PCI. Sem o alerta a colisao ficaria
        so no log, que e o que o R-97 existe para nao deixar acontecer. O
        alerta de excecao sai como sempre, com o texto de sempre: a excecao
        nao e engolida e a rodada fica marcada como falha.
        """
        self._rodada_interrompida(mock_deps, base_config, mocker, tmp_path)

        bot = ConcursoBot(base_config)
        try:
            bot.executar()
        finally:
            bot.db.fechar_conexao()

        assert bot.falhou is True
        alertas = self._alertas(mock_deps)
        assert len(alertas) == 1, "a colisao da rodada interrompida nao chegou ao alerta"
        assert alertas[0].splitlines()[0] == f"🧩 <b>{CAUSA_DA_COLISAO} - Tecnologia</b>"
        assert "<b>1</b> concurso <b>não foi gravado nesta rodada</b>" in alertas[0]
        assert "• TI · Prefeitura de Gaspar - SC · pci_id 296001" in alertas[0]
        assert "Este aviso não se repete hoje." in alertas[0]
        # Primeiro a falha, que e a manchete; depois a colisao, que e o detalhe.
        assert self._mensagens(mock_deps) == [ALERTA_DE_EXCECAO, alertas[0]]

    def test_alertas_da_rodada_interrompida_saem_uma_vez_por_dia(
        self, mock_deps, base_config, mocker, tmp_path
    ):
        """Os dois alertas da rodada interrompida nao se repetem no mesmo dia.

        A rodada interrompida marca a area como falha, entao o catch-up de hora
        em hora a repete, e a colisao volta com ela: cada rodada traz um
        concurso novo que colide. Sem o limite diario seriam dois alertas por
        hora.
        """
        mcp = self._rodada_interrompida(mock_deps, base_config, mocker, tmp_path)
        _dublar_o_dia(mocker, DIA_DA_COLISAO)

        for concurso in (BLUMENAU_SC, TRE_PR):
            mcp.capturar_concursos.return_value = [_item_da_porta(concurso)]
            bot = ConcursoBot(base_config)
            try:
                bot.executar()
            finally:
                bot.db.fechar_conexao()

        assert len(self._mensagens(mock_deps)) == 2, "um alerta de excecao e um de colisao por dia"

        _dublar_o_dia(mocker, DIA_SEGUINTE)
        mcp.capturar_concursos.return_value = [_item_da_porta(SETE_COLISOES[0])]
        bot = ConcursoBot(base_config)
        try:
            bot.executar()
        finally:
            bot.db.fechar_conexao()

        mensagens = self._mensagens(mock_deps)
        assert [m.splitlines()[0] for m in mensagens] == [
            "⚠️ <b>Falha na varredura - Tecnologia</b>",
            f"🧩 <b>{CAUSA_DA_COLISAO} - Tecnologia</b>",
        ] * 2
        assert "• TI · TRF4 - Tribunal Regional Federal da 4ª Região · pci_id 296101" in mensagens[3]

    def test_alerta_de_colisao_que_falha_nao_derruba_o_fim_da_rodada(
        self, mock_deps, base_config, mocker, tmp_path, caplog
    ):
        """Se o alerta de colisao nao sai, a queda fica no log e nada mais cai.

        O Telegram entrega o alerta de excecao e cai no de colisao. A excecao
        nao pode passar dai: o `MultiAreaRunner` roda as areas em sequencia sem
        isolar uma da outra, e ela derrubaria as seguintes. O alerta de excecao
        ja tinha saido, e a queda deste fica registrada, em vez de silencio.
        """
        self._rodada_interrompida(mock_deps, base_config, mocker, tmp_path)
        mock_deps["notifier"].notificar.side_effect = [True, RuntimeError("telegram fora")]

        bot = ConcursoBot(base_config)
        try:
            with caplog.at_level("ERROR", logger="ConcursoBot"):
                bot.executar()
        finally:
            bot.db.fechar_conexao()

        assert bot.falhou is True
        # O que chegou ao Telegram, na ordem: primeiro o alerta de excecao,
        # que foi entregue; depois a tentativa do de colisao, e ali o Telegram
        # caiu. A chamada que levanta tambem fica registrada pelo duble.
        tentativas = [c.args[0] for c in mock_deps["notifier"].notificar.call_args_list]
        assert len(tentativas) == 2, "o alerta de colisao nem chegou a ser tentado"
        assert tentativas[0] == ALERTA_DE_EXCECAO
        assert CAUSA_DA_COLISAO in tentativas[1]
        erros = [r.getMessage() for r in caplog.records if r.levelname == "ERROR"]
        assert any(
            "o alerta de colisao de identidade nao saiu" in m and "telegram fora" in m
            for m in erros
        )

    def test_erro_generico_do_banco_nao_vira_alerta_de_colisao(
        self, mock_deps, base_config, mocker, tmp_path, caplog
    ):
        """Guarda: falha de escrita que nao e de unicidade e outra causa.

        O banco vira so de leitura, como num disco com problema, e a escrita do
        item falha com erro generico. O log acusa o erro e o alerta de colisao
        nao sai: confundir os dois esconde problema de disco atras de problema
        de dado.
        """
        self._montar(mock_deps, base_config, mocker, tmp_path, [_item_da_porta(GASPAR_SC)])

        bot = ConcursoBot(base_config)
        try:
            bot.db.conn.execute("PRAGMA query_only = ON")
            with caplog.at_level("ERROR", logger="DatabaseManager"):
                bot.executar()
        finally:
            bot.db.fechar_conexao()

        erros = [r.getMessage() for r in caplog.records if r.levelname == "ERROR"]
        assert any("erro ao salvar dados no banco" in m.lower() for m in erros)
        assert not any("colisao de identidade" in m.lower() for m in erros)
        assert self._alertas(mock_deps) == []

    def test_erro_de_integridade_sem_unicidade_nao_vira_alerta_de_colisao(
        self, mock_deps, base_config, mocker, tmp_path, caplog
    ):
        """Guarda: `IntegrityError` que nao e de unicidade e outra causa.

        O gatilho aborta a escrita com erro de integridade, sem violacao de
        unicidade nenhuma: nao houve colisao, o concurso nao foi gravado por
        outro motivo. O log nomeado de sempre sai para todo erro de
        integridade, e o alerta de colisao nao sai: ele avisaria uma
        duplicidade que nao aconteceu.
        """
        _validacao_que_aborta(
            self._montar(mock_deps, base_config, mocker, tmp_path, [_item_da_porta(GASPAR_SC)])[0]
        )

        bot = ConcursoBot(base_config)
        try:
            with caplog.at_level("ERROR", logger="DatabaseManager"):
                bot.executar()
        finally:
            bot.db.fechar_conexao()

        erros = [r.getMessage() for r in caplog.records if r.levelname == "ERROR"]
        assert any(
            "COLISAO DE IDENTIDADE nao resolvida na area TI: "
            "nome='Prefeitura de Gaspar - SC' pci_id='296001'" in m
            and "falha de validacao" in m
            for m in erros
        )
        assert self._alertas(mock_deps) == []

    def test_conflito_de_nome_resolvido_nao_vira_alerta_de_colisao(
        self, mock_deps, base_config, mocker, tmp_path, caplog
    ):
        """Guarda: so a colisao de identidade alerta. Conflito de nome e resolvido.

        Dois editais do mesmo orgao (chaves que discordam) ja estao no banco, e
        o bloco do Gran chega com o nome de um pelo link do outro. A linha
        casada fica com o nome que tinha, a escrita acontece e nada ficou sem
        gravar.
        """
        caminho_banco, _ = self._montar(mock_deps, base_config, mocker, tmp_path, [])
        _plantar_linhas(caminho_banco, [
            (1, "TI", "IFSP - SP", "antes", "https://example.com/ifsp-sp", "296538"),
            (2, "TI", "IFSP", "antes", "https://example.com/ifsp", "296044"),
        ])
        mock_deps["ai"].extrair_dados.return_value = {
            "ignorar": False,
            "nome": "IFSP",
            "status": "edital publicado",
            "link": "https://example.com/ifsp-sp",
            "data_fim_inscricao": "2099-12-31",
            "data_referencia": None,
            "fase": "inscricoes_abertas",
        }

        bot = ConcursoBot(base_config)
        try:
            with caplog.at_level("WARNING", logger="DatabaseManager"):
                bot.executar()
        finally:
            bot.db.fechar_conexao()

        avisos = [
            r.getMessage() for r in caplog.records if r.levelno >= logging.WARNING
        ]
        assert any("COLISAO DE NOME" in m for m in avisos)
        assert not any("COLISAO DE IDENTIDADE" in m for m in avisos)
        assert self._alertas(mock_deps) == []


class TestPrimeiraCargaPci:
    def _config_pci(self, base_config, modo):
        base_config["pci_slugs"] = ["analista-de-sistemas"]
        base_config["pci_primeira_carga"] = modo
        return base_config

    def _itens(self, n):
        return [{
            "ignorar": False, "nome": f"Prefeitura {i} - MG", "status": "abre concurso",
            "link": f"https://pci/{i}", "fase": "edital_publicado",
            "data_fim_inscricao": "2099-01-01", "data_referencia": None,
            "pci_id": str(i), "uf": "MG" if i % 2 else "SP", "cargos": [],
            "fonte": "pci",
        } for i in range(n)]

    def test_resumo_uf_agrupa_em_vez_de_um_ping_por_edital(
        self, mock_deps, base_config, mocker
    ):
        pci_cls = mocker.patch("src.core.bot.PciScraper")
        pci = pci_cls.return_value
        pci.capturar_concursos.return_value = self._itens(6)
        pci.enriquecer.side_effect = lambda i: i
        mock_deps["scraper"].capturar_concursos.return_value = []
        mock_deps["db"].contar_por_fonte.return_value = 0   # PCI nunca rodou
        mock_deps["db"].buscar_registro.return_value = None
        mock_deps["notifier"].notificar.return_value = True

        bot = ConcursoBot(self._config_pci(base_config, "resumo_uf"))
        bot.executar()

        # Nenhum card individual; so o aviso de abertura + 1 mensagem por UF.
        # O teste zera o Gran de proposito pra isolar o PCI, entao o aviso de
        # "fonte gran sem retorno" tambem sai — e esperado e nao conta aqui.
        mock_deps["notifier"].notificar_concurso.assert_not_called()
        da_carga = [
            chamada.args[0]
            for chamada in mock_deps["notifier"].notificar.call_args_list
            if "Fonte sem retorno" not in chamada.args[0]
        ]
        assert len(da_carga) == 3   # intro + MG + SP

    def test_silencioso_nao_manda_nada(self, mock_deps, base_config, mocker):
        pci_cls = mocker.patch("src.core.bot.PciScraper")
        pci = pci_cls.return_value
        pci.capturar_concursos.return_value = self._itens(4)
        pci.enriquecer.side_effect = lambda i: i
        mock_deps["scraper"].capturar_concursos.return_value = []
        mock_deps["db"].contar_por_fonte.return_value = 0
        mock_deps["db"].buscar_registro.return_value = None
        mock_deps["notifier"].notificar.return_value = True

        bot = ConcursoBot(self._config_pci(base_config, "silencioso"))
        bot.executar()

        mock_deps["notifier"].notificar_concurso.assert_not_called()
        # Semeou os 4 no banco mesmo sem notificar.
        assert mock_deps["db"].atualizar_concurso.call_count == 4

    def test_individual_manda_um_card_por_edital(self, mock_deps, base_config, mocker):
        pci_cls = mocker.patch("src.core.bot.PciScraper")
        pci = pci_cls.return_value
        pci.capturar_concursos.return_value = self._itens(4)
        pci.enriquecer.side_effect = lambda i: i
        mock_deps["scraper"].capturar_concursos.return_value = []
        mock_deps["db"].contar_por_fonte.return_value = 0
        mock_deps["db"].buscar_registro.return_value = None
        # Cada edital entra como linha propria, com id proprio, como devolve o
        # INSERT do banco real. Um id so para os quatro seria um mesmo
        # concurso recebendo quatro cards, e o freio de renotificacao o segura.
        ids = iter(range(101, 105))
        mock_deps["db"].atualizar_concurso.side_effect = lambda *_, **__: next(ids)
        mock_deps["notifier"].notificar_concurso.return_value = True

        bot = ConcursoBot(self._config_pci(base_config, "individual"))
        bot.executar()

        assert mock_deps["notifier"].notificar_concurso.call_count == 4

    def test_segunda_rodada_nao_e_primeira_carga(self, mock_deps, base_config, mocker):
        pci_cls = mocker.patch("src.core.bot.PciScraper")
        pci = pci_cls.return_value
        pci.capturar_concursos.return_value = self._itens(3)
        pci.enriquecer.side_effect = lambda i: i
        mock_deps["scraper"].capturar_concursos.return_value = []
        mock_deps["db"].contar_por_fonte.return_value = 50   # PCI ja rodou
        mock_deps["db"].buscar_registro.return_value = None
        mock_deps["notifier"].notificar_concurso.return_value = True

        bot = ConcursoBot(self._config_pci(base_config, "resumo_uf"))
        bot.executar()

        # Fora da primeira carga, edital novo sai como card, mesmo em resumo_uf.
        assert mock_deps["notifier"].notificar_concurso.call_count == 3

    def test_pci_nao_enriquece_o_que_ja_esta_no_banco(self, mock_deps, base_config, mocker):
        pci_cls = mocker.patch("src.core.bot.PciScraper")
        pci = pci_cls.return_value
        pci.capturar_concursos.return_value = self._itens(3)
        mock_deps["scraper"].capturar_concursos.return_value = []
        mock_deps["db"].contar_por_fonte.return_value = 10
        mock_deps["db"].buscar_registro.return_value = {
            "id": 1, "fase": "edital_publicado", "estado_usuario": "ativo",
            "data_fim_inscricao": "2099-01-01", "nome": "Prefeitura 0 - MG",
        }
        mock_deps["notifier"].notificar.return_value = True

        bot = ConcursoBot(self._config_pci(base_config, "individual"))
        bot.executar()

        # Ja conhecido = nao gasta uma requisicao na noticia.
        pci.enriquecer.assert_not_called()


class TestDryRun:
    def test_dry_run_nao_escreve_nem_notifica(self, mock_deps, base_config):
        mock_deps["scraper"].capturar_concursos.return_value = ["<h3>bloco</h3>"]
        mock_deps["ai"].extrair_dados.return_value = {
            "ignorar": False, "nome": "TRF1", "status": "edital publicado",
            "link": "https://example.com/trf1", "data_fim_inscricao": _amanha(),
            "data_referencia": None,
        }
        mock_deps["db"].buscar_registro.return_value = None
        base_config["dry_run"] = True

        bot = ConcursoBot(base_config)
        bot.executar()

        # Escrever em dry-run marcaria os editais como vistos e a rodada real
        # seguinte nao notificaria nada.
        mock_deps["db"].atualizar_concurso.assert_not_called()
        mock_deps["notifier"].notificar_concurso.assert_not_called()
        mock_deps["notifier"].notificar.assert_not_called()


class TestFonteNacional:
    """Terceira fonte: a lista de concursos NACIONAIS do PCI.

    Existe por causa da Dataprev — 1.823 vagas, 1.793 de TI, inscricoes de
    06/07 a 06/08/2026 — que nem o artigo do Gran nem os slugs de cargo do PCI
    listaram enquanto estavam abertas.
    """

    LINK = "https://www.pciconcursos.com.br/noticias/dataprev-abre-concurso"

    def _item(self, **extra):
        base = {
            "ignorar": False,
            "nome": "DATAPREV - Empresa de Tecnologia e Informações da Previdência",
            "status": "Dataprev abre concurso público com 1.823 vagas",
            "link": self.LINK,
            "fase": "inscricoes_abertas",
            "data_fim_inscricao": _amanha(),
            "data_referencia": None,
            "pci_id": None,
            "uf": None,
            "cargos": ["Vários Cargos"],
            "nivel": "Superior",
            "vagas": "1823 vagas",
            "inicio_inscricao": None,
            "fonte": "pci_nacional",
        }
        base.update(extra)
        return base

    def _montar(self, mock_deps, base_config, mocker, itens):
        nacional_cls = mocker.patch("src.core.bot.PciNacionalScraper")
        nacional = nacional_cls.return_value
        nacional.url = "https://www.pciconcursos.com.br/concursos/nacional/"
        nacional.capturar_concursos.return_value = itens
        nacional.detalhar.side_effect = lambda i: i
        nacional.bloco_para_ia.side_effect = lambda i: f"<h3>{i['nome']}</h3>"

        mock_deps["scraper"].capturar_concursos.return_value = []
        mock_deps["notifier"].notificar.return_value = True
        mock_deps["notifier"].notificar_concurso.return_value = True

        base_config["pci_nacional"] = True
        return nacional

    def test_concurso_da_area_vira_notificacao_de_novo(
        self, mock_deps, base_config, mocker
    ):
        self._montar(mock_deps, base_config, mocker, [self._item()])
        mock_deps["ai"].extrair_dados.return_value = {
            "ignorar": False, "nome": "Concurso Dataprev", "status": "1823 vagas de TI",
            "link": self.LINK, "fase": "inscricoes_abertas",
            "data_fim_inscricao": _amanha(), "data_referencia": None,
        }

        bot = ConcursoBot(base_config)
        bot.executar()

        mock_deps["notifier"].notificar_concurso.assert_called_once()
        assert "NOVO" in mock_deps["notifier"].notificar_concurso.call_args.args[1]

    def test_o_link_vem_da_listagem_nao_do_que_a_llm_devolveu(
        self, mock_deps, base_config, mocker
    ):
        """A LLM decide UMA coisa: se e da area. Deixar ela escolher o link e
        exatamente o que duplica linha no banco entre uma rodada e outra."""
        self._montar(mock_deps, base_config, mocker, [self._item()])
        mock_deps["ai"].extrair_dados.return_value = {
            "ignorar": False, "nome": "Concurso Dataprev", "status": "s",
            "link": "https://site-inventado-pela-llm.com/x",
            "fase": "inscricoes_abertas", "data_fim_inscricao": _amanha(),
            "data_referencia": None,
        }

        bot = ConcursoBot(base_config)
        bot.executar()

        assert mock_deps["db"].atualizar_concurso.call_args.args[2] == self.LINK

    def test_o_nome_vem_da_listagem_nao_da_llm(self, mock_deps, base_config, mocker):
        """"SIGLA - Nome por extenso" e o formato que `mesma_entidade` casa com
        o que vem do Gran. A LLM devolve "DATAPREV - Concurso 2026"."""
        item = self._item()
        self._montar(mock_deps, base_config, mocker, [item])
        mock_deps["ai"].extrair_dados.return_value = {
            "ignorar": False, "nome": "DATAPREV - Concurso 2026", "status": "s",
            "link": self.LINK, "fase": "inscricoes_abertas",
            "data_fim_inscricao": _amanha(), "data_referencia": None,
        }

        bot = ConcursoBot(base_config)
        bot.executar()

        assert mock_deps["db"].atualizar_concurso.call_args.args[0] == item["nome"]

    def test_prazo_da_listagem_vence_o_da_llm(self, mock_deps, base_config, mocker):
        prazo_listagem = _amanha()
        self._montar(
            mock_deps, base_config, mocker,
            [self._item(data_fim_inscricao=prazo_listagem)],
        )
        mock_deps["ai"].extrair_dados.return_value = {
            "ignorar": False, "nome": "X", "status": "s", "link": self.LINK,
            "fase": "inscricoes_abertas", "data_fim_inscricao": "2099-12-31",
            "data_referencia": None,
        }

        bot = ConcursoBot(base_config)
        bot.executar()

        kwargs = mock_deps["db"].atualizar_concurso.call_args.kwargs
        assert kwargs["data_fim_inscricao"] == prazo_listagem

    def test_fora_da_area_nao_notifica_e_nao_grava(
        self, mock_deps, base_config, mocker
    ):
        self._montar(mock_deps, base_config, mocker, [self._item()])
        mock_deps["ai"].extrair_dados.return_value = {"ignorar": True}

        bot = ConcursoBot(base_config)
        bot.executar()

        mock_deps["notifier"].notificar_concurso.assert_not_called()
        mock_deps["db"].atualizar_concurso.assert_not_called()

    def test_descartado_nao_volta_pra_llm_no_dia_seguinte(
        self, mock_deps, base_config, mocker
    ):
        """Sem o memo de descarte, cada item fora da area custaria uma chamada
        de LLM por dia, para sempre, pra chegar sempre na mesma conclusao."""
        self._montar(mock_deps, base_config, mocker, [self._item()])
        mock_deps["ai"].extrair_dados.return_value = {"ignorar": True}

        ConcursoBot(base_config).executar()
        assert mock_deps["ai"].extrair_dados.call_count == 1

        ConcursoBot(base_config).executar()          # rodada seguinte
        assert mock_deps["ai"].extrair_dados.call_count == 1

    def test_prazo_novo_reabre_o_julgamento(self, mock_deps, base_config, mocker):
        """Prazo diferente pode ser edital novo do mesmo orgao."""
        nacional = self._montar(mock_deps, base_config, mocker, [self._item()])
        mock_deps["ai"].extrair_dados.return_value = {"ignorar": True}

        ConcursoBot(base_config).executar()

        nacional.capturar_concursos.return_value = [
            self._item(data_fim_inscricao="2099-01-01")
        ]
        ConcursoBot(base_config).executar()

        assert mock_deps["ai"].extrair_dados.call_count == 2

    def test_ja_no_banco_nao_abre_a_noticia_nem_chama_a_llm(
        self, mock_deps, base_config, mocker
    ):
        nacional = self._montar(mock_deps, base_config, mocker, [self._item()])
        mock_deps["db"].buscar_registro.return_value = {
            "id": 7, "fase": "inscricoes_abertas", "estado_usuario": "ativo",
            "data_fim_inscricao": _amanha(), "nome": "Dataprev",
        }

        bot = ConcursoBot(base_config)
        bot.executar()

        nacional.detalhar.assert_not_called()
        mock_deps["ai"].extrair_dados.assert_not_called()

    def test_item_ja_visto_pelo_slug_de_cargo_e_pulado(
        self, mock_deps, base_config, mocker
    ):
        """O mesmo link pode chegar pelas duas portas do PCI na mesma rodada."""
        nacional = self._montar(mock_deps, base_config, mocker, [self._item()])

        pci_cls = mocker.patch("src.core.bot.PciScraper")
        pci_cls.return_value.capturar_concursos.return_value = [{
            "ignorar": False, "nome": "Dataprev", "status": "s", "link": self.LINK,
            "fase": "inscricoes_abertas", "data_fim_inscricao": _amanha(),
            "data_referencia": None, "pci_id": "999", "uf": None, "cargos": [],
            "fonte": "pci",
        }]
        pci_cls.return_value.enriquecer.side_effect = lambda i: i
        base_config["pci_slugs"] = ["tecnologia-da-informacao"]
        mock_deps["db"].contar_por_fonte.return_value = 5   # nao e primeira carga

        bot = ConcursoBot(base_config)
        bot.executar()

        nacional.detalhar.assert_not_called()
        mock_deps["ai"].extrair_dados.assert_not_called()
        assert mock_deps["notifier"].notificar_concurso.call_count == 1

    def test_dry_run_nao_persiste_descarte(self, mock_deps, base_config, mocker):
        """Persistir em dry-run faria a rodada real seguinte pular o item."""
        self._montar(mock_deps, base_config, mocker, [self._item()])
        mock_deps["ai"].extrair_dados.return_value = {"ignorar": True}
        base_config["dry_run"] = True

        ConcursoBot(base_config).executar()
        base_config["dry_run"] = False
        ConcursoBot(base_config).executar()

        assert mock_deps["ai"].extrair_dados.call_count == 2

    def test_desligado_por_padrao(self, mock_deps, base_config, mocker):
        nacional_cls = mocker.patch("src.core.bot.PciNacionalScraper")
        mock_deps["scraper"].capturar_concursos.return_value = ["<h3>b</h3>"]
        mock_deps["ai"].extrair_dados.return_value = {"ignorar": True}
        mock_deps["notifier"].notificar.return_value = True

        ConcursoBot(base_config).executar()

        nacional_cls.assert_not_called()


class TestFonteMcp:
    """Quarta fonte: a porta do PCI pelo servidor MCP (estruturada, sem LLM).

    A porta entra ENTRE a pagina de cargo e a lista nacional, de proposito:
    e a lista nacional quem le o conjunto de links do PCI ja vistos na rodada,
    e o MCP o alimenta — entrando depois dela, os links chegariam tarde
    (ADR-0001). Sem filtro ainda; o filtro e do ticket seguinte.
    """

    TERMO = "analista de sistemas"

    def _item(self, i=1, **extra):
        """Item no formato da SPEC-001, secao 3.1, escrito a mao."""
        base = {
            "ignorar": False,
            "nome": f"Orgao {i} - MG",
            "status": f"Concurso {i} com inscricoes abertas",
            "link": f"https://www.pciconcursos.com.br/noticias/orgao-{i}",
            "fase": "inscricoes_abertas",
            "data_fim_inscricao": _amanha(),
            "data_referencia": None,
            "pci_id": str(296653 + i),
            "uf": "MG",
            "cargos": ["ANALISTA DE SISTEMAS"],
            "fonte": "pci_mcp",
            "regiao": "SUDESTE",
            "cargos_total": 3,
            "vagas_salario": "10 vagas ate R$ 5.000,00",
            "termos_origem": [self.TERMO],
        }
        base.update(extra)
        return base

    def _montar(self, mock_deps, base_config, mocker, itens):
        """Liga a porta do MCP com o duble devolvendo `itens`; Gran zerado."""
        mcp_cls = mocker.patch("src.core.bot.PciMcpScraper")
        mcp = mcp_cls.return_value
        mcp.url = URL_SERVIDOR
        mcp.capturar_concursos.return_value = itens

        mock_deps["scraper"].capturar_concursos.return_value = []
        mock_deps["notifier"].notificar.return_value = True
        mock_deps["notifier"].notificar_concurso.return_value = True

        base_config["pci_mcp"] = True
        base_config["pci_mcp_cargos"] = [self.TERMO]
        return mcp

    def test_mcp_desligado_nao_instancia_scraper(
        self, mock_deps, base_config, mocker
    ):
        mcp_cls = mocker.patch("src.core.bot.PciMcpScraper")
        avaliar = mocker.patch("src.core.bot.saude_fontes.avaliar")
        mock_deps["scraper"].capturar_concursos.return_value = []

        bot = ConcursoBot(base_config)
        bot.executar()

        assert bot.mcp_scraper is None
        mcp_cls.assert_not_called()
        # Diagnostico de saude rodou na costura e nao inclui a porta desligada.
        fontes = [c.args[1] for c in avaliar.call_args_list]
        assert "gran" in fontes
        assert "pci_mcp" not in fontes

    def test_mcp_ligado_instancia_com_os_termos(
        self, mock_deps, base_config, mocker
    ):
        mcp_cls = mocker.patch("src.core.bot.PciMcpScraper")
        base_config["pci_mcp"] = True
        base_config["pci_mcp_cargos"] = [
            "tecnico em informatica", "analista de sistemas",
        ]

        bot = ConcursoBot(base_config)

        mcp_cls.assert_called_once_with(
            ["tecnico em informatica", "analista de sistemas"]
        )
        assert bot.mcp_scraper is mcp_cls.return_value

    def test_itens_do_mcp_passam_pela_decisao(
        self, mock_deps, base_config, mocker
    ):
        itens = [self._item(i) for i in (1, 2, 3)]
        self._montar(mock_deps, base_config, mocker, itens)
        mock_deps["db"].buscar_registro.return_value = None

        bot = ConcursoBot(base_config)
        decisao = mocker.spy(bot, "_decidir_e_notificar")
        bot.executar()

        assert decisao.call_count == 3
        assert [c.kwargs["url_indice"] for c in decisao.call_args_list] == [
            i["link"] for i in itens
        ]
        # Tres itens novos: tres cards de NOVO (o contador de novos fecha 3).
        cards = mock_deps["notifier"].notificar_concurso.call_args_list
        assert len(cards) == 3
        assert all("NOVO CONCURSO" in c.args[1] for c in cards)

    def test_mcp_nao_chama_enriquecer(self, mock_deps, base_config, mocker):
        mcp = self._montar(mock_deps, base_config, mocker, [self._item(1)])
        mock_deps["db"].buscar_registro.return_value = None

        ConcursoBot(base_config).executar()

        # O MCP ja devolve `data_fim_inscricao`: nada de abrir a noticia por
        # item novo (ADR-0001) — a requisicao extra era o custo da pagina de
        # cargo, metade do motivo da troca de porta.
        mcp.enriquecer.assert_not_called()

    def test_mcp_registra_a_fonte_na_saude(
        self, mock_deps, base_config, mocker
    ):
        itens = [self._item(1), self._item(2)]
        self._montar(mock_deps, base_config, mocker, itens)
        # O Gran entrega um bloco ja conhecido: sem cegueira agregada, para o
        # alerta por fonte nao ser silenciado pelo agregado.
        mock_deps["scraper"].capturar_concursos.return_value = ["<h3>b</h3>"]
        mock_deps["ai"].extrair_dados.return_value = {
            "ignorar": False, "nome": "Orgao X", "status": "s",
            "link": "https://example.com/x", "fase": "previsto",
            "data_fim_inscricao": None, "data_referencia": None,
        }
        mock_deps["db"].buscar_registro.return_value = {
            "id": 1, "fase": "previsto", "estado_usuario": "ativo",
            "data_fim_inscricao": None, "nome": "Orgao X",
        }

        capturadas = {}

        def avaliar_fake(area, fonte, assinaturas, **kw):
            capturadas[fonte] = list(assinaturas)
            doente = fonte == "pci_mcp"
            return saude_fontes.Diagnostico(
                fonte, 45, 89 if doente else 0, False, doente
            )

        mocker.patch("src.core.bot.saude_fontes.avaliar", side_effect=avaliar_fake)

        ConcursoBot(base_config).executar()

        # Assinatura no mesmo formato da fonte 2: `pci_id|status`.
        assert capturadas.get("pci_mcp") == [
            "296654|Concurso 1 com inscricoes abertas",
            "296655|Concurso 2 com inscricoes abertas",
        ]
        mensagens = [
            c.args[0] for c in mock_deps["notifier"].notificar.call_args_list
        ]
        alerta = [m for m in mensagens if "Fonte parada" in m]
        assert len(alerta) == 1
        assert "pci_mcp" in alerta[0]
        assert URL_SERVIDOR in alerta[0]

    def test_url_da_fonte_do_mcp(self, mock_deps, base_config):
        # Sem dublar o PciMcpScraper (instanciar nao faz rede): o endereco
        # afirmado e o do servidor real, o mesmo da ADR-0001.
        base_config["pci_mcp"] = True
        base_config["pci_mcp_cargos"] = ["analista de sistemas"]

        bot = ConcursoBot(base_config)

        assert bot._url_da_fonte("pci_mcp") == "https://mcp.pciconcursos.com.br/mcp"

    def test_links_do_mcp_entram_no_conjunto_de_vistos(
        self, mock_deps, base_config, mocker
    ):
        """A lista nacional roda DEPOIS e le o conjunto: mesmo link nao
        reprocessa (sem abrir noticia, sem LLM)."""
        item_mcp = self._item(1)
        self._montar(mock_deps, base_config, mocker, [item_mcp])
        mock_deps["db"].buscar_registro.return_value = None

        nacional_cls = mocker.patch("src.core.bot.PciNacionalScraper")
        nacional = nacional_cls.return_value
        nacional.url = "https://www.pciconcursos.com.br/concursos/nacional/"
        nacional.capturar_concursos.return_value = [{
            "ignorar": False,
            "nome": "Orgao 1",
            "status": "Concurso com inscricoes abertas",
            "link": item_mcp["link"],
            "fase": "inscricoes_abertas",
            "data_fim_inscricao": _amanha(),
            "data_referencia": None,
            "pci_id": None,
            "uf": "MG",
            "cargos": ["Vários Cargos"],
            "nivel": "Superior",
            "vagas": "10 vagas",
            "inicio_inscricao": None,
            "fonte": "pci_nacional",
        }]
        nacional.detalhar.side_effect = lambda i: i
        nacional.bloco_para_ia.side_effect = lambda i: f"<h3>{i['nome']}</h3>"
        base_config["pci_nacional"] = True

        ConcursoBot(base_config).executar()

        nacional.detalhar.assert_not_called()
        mock_deps["ai"].extrair_dados.assert_not_called()
        # O item do MCP, ele sim, virou card.
        assert mock_deps["notifier"].notificar_concurso.call_count == 1

    def test_falha_total_do_mcp_marca_a_area_e_segue(
        self, mock_deps, base_config, mocker
    ):
        mcp = self._montar(mock_deps, base_config, mocker, [])
        mcp.capturar_concursos.side_effect = RuntimeError(
            "MCP: todos os 1 termo(s) falharam; a fonte pode estar parada."
        )
        # O Gran e varrido na frente e a nacional roda depois: a rodada nao
        # pode parar no meio por causa da porta nova.
        mock_deps["scraper"].capturar_concursos.return_value = ["<h3>bloco</h3>"]
        mock_deps["ai"].extrair_dados.return_value = {
            "ignorar": False, "nome": "TRF1", "status": "edital publicado",
            "link": "https://example.com/trf1", "data_fim_inscricao": _amanha(),
            "data_referencia": None,
        }
        mock_deps["db"].buscar_registro.return_value = None

        nacional_cls = mocker.patch("src.core.bot.PciNacionalScraper")
        nacional = nacional_cls.return_value
        nacional.url = "https://www.pciconcursos.com.br/concursos/nacional/"
        nacional.capturar_concursos.return_value = []
        base_config["pci_nacional"] = True

        bot = ConcursoBot(base_config)
        bot.executar()  # nao levanta para fora

        mock_deps["ai"].extrair_dados.assert_called_once()   # o Gran foi varrido
        nacional.capturar_concursos.assert_called_once()     # a fonte seguinte seguiu
        assert bot.falhou is True                            # ...mas conta como falha

    def test_gran_vazio_com_mcp_trazendo_item_nao_e_cegueira(
        self, mock_deps, base_config, mocker
    ):
        """Gran com 0 blocos, pagina de cargo desligada e a porta do MCP com item.

        E o deploy da porta do MCP como unica porta do PCI: `pci_slugs` sai,
        e um dia em que o blog do Gran nao devolve nada nao e rodada cega
        enquanto o MCP trouxe materia-prima.
        """
        self._montar(mock_deps, base_config, mocker, [self._item(1)])
        base_config["keywords_include"] = ["ti"]
        mock_deps["db"].buscar_registro.return_value = None

        bot = ConcursoBot(base_config)
        bot.executar()

        assert bot.pci_scraper is None
        assert bot.falhou is False
        mensagens = [c.args[0] for c in mock_deps["notifier"].notificar.call_args_list]
        assert not any("Atenção" in m for m in mensagens)

    def test_mcp_e_gran_na_mesma_rodada_somam_contadores(
        self, mock_deps, base_config, mocker
    ):
        self._montar(mock_deps, base_config, mocker, [self._item(1), self._item(2)])
        mock_deps["scraper"].capturar_concursos.return_value = ["<h3>bloco</h3>"]
        mock_deps["ai"].extrair_dados.return_value = {
            "ignorar": False, "nome": "TRF1", "status": "edital publicado",
            "link": "https://example.com/trf1", "data_fim_inscricao": _amanha(),
            "data_referencia": None, "fase": "edital_publicado",
        }
        mock_deps["db"].buscar_registro.return_value = None

        ConcursoBot(base_config).executar()

        # 1 novo do Gran + 2 novos do MCP: os contadores somam as duas fontes.
        cards = mock_deps["notifier"].notificar_concurso.call_args_list
        assert len(cards) == 3
        assert sum("TRF1" in c.args[1] for c in cards) == 1
        assert sum("Orgao" in c.args[1] for c in cards) == 2

    def test_contadores_do_mcp_e_do_gran_aparecem_no_resumo_final(
        self, mock_deps, base_config, mocker, caplog
    ):
        """Os acumuladores `novos_cont` e `atualizados_cont` somam Gran e MCP
        no texto do resumo final de `_mensagem_final`."""
        self._montar(mock_deps, base_config, mocker, [self._item(1), self._item(2)])
        mock_deps["scraper"].capturar_concursos.return_value = ["<h3>bloco</h3>"]
        mock_deps["ai"].extrair_dados.return_value = {
            "ignorar": False, "nome": "TRF1", "status": "edital publicado",
            "link": "https://example.com/trf1", "data_fim_inscricao": _amanha(),
            "data_referencia": None, "fase": "edital_publicado",
        }

        def _buscar(nome, **_kw):
            if nome == "Orgao 2 - MG":
                return {
                    "id": 10, "fase": "banca_definida", "estado_usuario": "ativo",
                    "data_fim_inscricao": _amanha(), "nome": nome,
                }
            return None

        mock_deps["db"].buscar_registro.side_effect = _buscar

        with caplog.at_level("INFO"):
            ConcursoBot(base_config).executar()

        # 1 novo do Gran + 1 novo do MCP = 2 novos; 1 avanco de fase do MCP = 1 atualizacao.
        logs = [r.getMessage() for r in caplog.records if r.levelname == "INFO"]
        assert any("2 novos e 1 atualizações enviadas" in msg for msg in logs)

    def test_validos_do_mcp_e_do_gran_aparecem_no_heartbeat(
        self, mock_deps, base_config, mocker
    ):
        """Sem novidades, o acumulador `validos` soma Gran e MCP no heartbeat."""
        self._montar(mock_deps, base_config, mocker, [self._item(1), self._item(2)])
        mock_deps["scraper"].capturar_concursos.return_value = ["<h3>bloco</h3>"]
        mock_deps["ai"].extrair_dados.return_value = {
            "ignorar": False, "nome": "TRF1", "status": "edital publicado",
            "link": "https://example.com/trf1", "data_fim_inscricao": _amanha(),
            "data_referencia": None, "fase": "edital_publicado",
        }

        def _buscar(nome, **_kw):
            fase = "edital_publicado" if nome == "TRF1" else "inscricoes_abertas"
            return {
                "id": 10, "fase": fase, "estado_usuario": "ativo",
                "data_fim_inscricao": _amanha(), "nome": nome,
            }

        mock_deps["db"].buscar_registro.side_effect = _buscar

        ConcursoBot(base_config).executar()

        mock_deps["notifier"].notificar_concurso.assert_not_called()
        mensagens = [c.args[0] for c in mock_deps["notifier"].notificar.call_args_list]
        assert any("Analisei <b>3</b> concursos" in m for m in mensagens)

    def test_dedup_entre_mcp_e_gran_pelo_pci_id(
        self, mock_deps, base_config, mocker, tmp_path
    ):
        """O mesmo concurso chega pelo Gran e pelo MCP: grava uma linha so.

        Banco de verdade em disco temporario — o casamento entre fontes e do
        DatabaseManager (`mesma_entidade`), e a costura precisa atravessa-lo.
        """
        from src.database.manager import DatabaseManager as BancoReal

        self._montar(mock_deps, base_config, mocker, [self._item(
            1,
            nome="Tribunal Regional Eleitoral do Paraná - PR",
            status="Inscrições abertas para o TRE-PR",
            link="https://www.pciconcursos.com.br/noticias/tre-pr",
            pci_id="296654",
        )])
        mock_deps["scraper"].capturar_concursos.return_value = ["<h3>bloco</h3>"]
        mock_deps["ai"].extrair_dados.return_value = {
            "ignorar": False,
            "nome": "TRE-PR - Tribunal Regional Eleitoral do Paraná",
            "status": "edital publicado",
            "link": "https://example.com/tre-pr",
            "data_fim_inscricao": _amanha(),
            "data_referencia": None,
            "fase": "inscricoes_abertas",
        }

        caminho_banco = tmp_path / "concursos.db"
        mocker.patch(
            "src.core.bot.DatabaseManager",
            side_effect=lambda area: BancoReal(area=area, db_path=str(caminho_banco)),
        )

        bot = ConcursoBot(base_config)
        bot.executar()

        # Um card so: o item do MCP encontrou a linha que o Gran gravou.
        assert mock_deps["notifier"].notificar_concurso.call_count == 1

        conferencia = BancoReal(area="TI", db_path=str(caminho_banco))
        try:
            linha_do_gran = conferencia.buscar_registro(
                "TRE-PR - Tribunal Regional Eleitoral do Paraná"
            )
            linha_do_mcp = conferencia.buscar_registro(
                "Tribunal Regional Eleitoral do Paraná - PR", pci_id="296654"
            )
            assert linha_do_gran is not None and linha_do_mcp is not None
            assert linha_do_gran["id"] == linha_do_mcp["id"]   # uma linha so
            # E o dado do MCP chegou nela: so a porta nova conhece o pci_id.
            assert linha_do_gran["pci_id"] == "296654"
        finally:
            conferencia.fechar_conexao()
            bot.db.fechar_conexao()


class TestAlertaPorFonte:
    """Uma fonte pode estar morta enquanto o agregado parece um dia normal."""

    def test_fonte_parada_alerta_mesmo_com_a_outra_viva(
        self, mock_deps, base_config, mocker
    ):
        """O caso Dataprev: `concursos-ti/` congelado em 12/06/2026 enquanto o
        PCI trazia novidade todo dia, e o bot reportava sucesso."""
        mocker.patch(
            "src.core.bot.saude_fontes.avaliar",
            side_effect=lambda area, fonte, ass, **kw: saude_fontes.Diagnostico(
                fonte, 45, 89, False, fonte == "gran"
            ),
        )
        mock_deps["scraper"].capturar_concursos.return_value = ["<h3>b</h3>"]
        mock_deps["ai"].extrair_dados.return_value = {
            "ignorar": False, "nome": "Orgao", "status": "s",
            "link": "https://example.com/x", "fase": "previsto",
            "data_fim_inscricao": None, "data_referencia": None,
        }
        mock_deps["db"].buscar_registro.return_value = {
            "id": 1, "fase": "previsto", "estado_usuario": "ativo",
            "data_fim_inscricao": None, "nome": "Orgao",
        }
        mock_deps["notifier"].notificar.return_value = True

        bot = ConcursoBot(base_config)
        bot.executar()

        mensagens = [c.args[0] for c in mock_deps["notifier"].notificar.call_args_list]
        assert any("Fonte parada" in m and "89 dias" in m for m in mensagens)

    def test_fonte_parada_nao_marca_falha_da_rodada(
        self, mock_deps, base_config, mocker
    ):
        """Retry nao conserta pagina congelada; marcar falha so faria o
        catch-up horario queimar LLM nas outras fontes o dia inteiro."""
        mocker.patch(
            "src.core.bot.saude_fontes.avaliar",
            return_value=saude_fontes.Diagnostico("gran", 45, 89, False, True),
        )
        mock_deps["scraper"].capturar_concursos.return_value = ["<h3>b</h3>"]
        mock_deps["ai"].extrair_dados.return_value = {
            "ignorar": False, "nome": "Orgao", "status": "s",
            "link": "https://example.com/x", "fase": "previsto",
            "data_fim_inscricao": None, "data_referencia": None,
        }
        mock_deps["db"].buscar_registro.return_value = {
            "id": 1, "fase": "previsto", "estado_usuario": "ativo",
            "data_fim_inscricao": None, "nome": "Orgao",
        }
        mock_deps["notifier"].notificar.return_value = True

        bot = ConcursoBot(base_config)
        bot.executar()

        assert bot.falhou is False

    def test_alerta_agregado_tem_precedencia(self, mock_deps, base_config):
        """Varredura cega ja explica o problema; nao manda a segunda mensagem."""
        mock_deps["scraper"].capturar_concursos.return_value = []
        mock_deps["notifier"].notificar.return_value = True

        bot = ConcursoBot(base_config)
        bot.executar()

        mensagens = [c.args[0] for c in mock_deps["notifier"].notificar.call_args_list]
        assert len(mensagens) == 1
        assert "Atenção" in mensagens[0]

    def test_alerta_de_fonte_sai_uma_vez_por_dia(self, mock_deps, base_config, mocker):
        mocker.patch(
            "src.core.bot.saude_fontes.avaliar",
            return_value=saude_fontes.Diagnostico("gran", 0, 0, True, False),
        )
        mock_deps["scraper"].capturar_concursos.return_value = []
        mock_deps["ai"].extrair_dados.return_value = {"ignorar": True}
        mock_deps["notifier"].notificar.return_value = True
        base_config["keywords_include"] = ["ti"]

        pci_cls = mocker.patch("src.core.bot.PciScraper")
        pci_cls.return_value.capturar_concursos.return_value = []
        base_config["pci_slugs"] = ["x"]
        mock_deps["db"].contar_por_fonte.return_value = 5

        ConcursoBot(base_config).executar()
        ConcursoBot(base_config).executar()

        mensagens = [c.args[0] for c in mock_deps["notifier"].notificar.call_args_list]
        assert sum(1 for m in mensagens if "Fonte sem retorno" in m) == 1


# ---------------------------------------------------------------------------
# Filtro salarial na matriz de decisao (SPEC-001, secoes 4.2 e 4.3)
# ---------------------------------------------------------------------------

SELO = "salario nao verificado"   # texto do selo, SPEC-001 secao 4.2


def _item_mcp(nome, uf, regiao, vagas_salario, cargos_total, pci_id="1", **extra):
    """Item da porta do MCP no formato da SPEC-001, secao 3.1, escrito a mao.

    Os valores dos testes abaixo vem de concursos reais das fixtures em
    tests/fixtures/pci_mcp/ (orgao, UF, regiao, teto, cargos_total).
    """
    base = {
        "ignorar": False,
        "nome": nome,
        "status": f"{nome} abre concurso",
        "link": f"https://www.pciconcursos.com.br/noticias/concurso-{pci_id}",
        "fase": "inscricoes_abertas",
        "data_fim_inscricao": _amanha(),
        "data_referencia": None,
        "pci_id": pci_id,
        "uf": uf,
        "cargos": ["ANALISTA DE SISTEMAS"],
        "fonte": "pci_mcp",
        "regiao": regiao,
        "cargos_total": cargos_total,
        "vagas_salario": vagas_salario,
        "termos_origem": ["analista de sistemas"],
    }
    base.update(extra)
    return base


# Vereditos decididos a mao pela tabela da SPEC-001 secao 4.2, com corte 10000.
SANTA_LUZIA_MG = dict(   # municipal, MG, teto < corte -> regra 5, abaixo_do_corte
    nome="Prefeitura de Santa Luzia - MG", uf="MG", regiao="SUDESTE",
    vagas_salario="454 vagas até R$ 8.628,87", cargos_total=72, pci_id="295546",
)
GUARATINGUETA_SP = dict(  # municipal, SP, teto > corte, 86 cargos -> regra 6
    nome="Prefeitura da Estância Turística de Guaratinguetá - SP", uf="SP",
    regiao="SUDESTE", vagas_salario="107 vagas até R$ 18.540,71",
    cargos_total=86, pci_id="296373",
)
LUIZ_ALVES_SC = dict(     # SC -> regra 3, sul
    nome="Prefeitura de Luiz Alves - SC", uf="SC", regiao="SUL",
    vagas_salario="10 vagas até R$ 8.889,30", cargos_total=56, pci_id="296100",
)
UFMS_MS = dict(           # federal -> regra 4
    nome="UFMS - Fundação Universidade Federal de Mato Grosso do Sul - MS",
    uf="MS", regiao="CENTRO-OESTE", vagas_salario="154 vagas até R$ 5.215,39",
    cargos_total=49, pci_id="296303",
)
SEM_LOCAL = dict(         # uf e regiao nulas -> regra 2, nao_verificado, com selo
    nome="Concurso Nacional Unificado", uf=None, regiao=None,
    vagas_salario="900 vagas até R$ 9.000,00", cargos_total=40, pci_id="296999",
)
TJMG = dict(              # estadual, MG, teto > corte, poucos cargos -> regra 8
    nome="Tribunal de Justiça de Minas Gerais - MG", uf="MG", regiao="SUDESTE",
    vagas_salario="30 vagas até R$ 15.000,00", cargos_total=3, pci_id="296500",
)
SEM_TETO = dict(          # estadual, MG, teto desconhecido -> regra 7, sem_evidencia, com selo
    nome="Tribunal de Justiça de Minas Gerais - MG", uf="MG", regiao="SUDESTE",
    vagas_salario="30 vagas - salário a combinar", cargos_total=3, pci_id="296501",
)


class TestFiltroSalarial:
    """O filtro salarial ligado na matriz de decisao, pela rodada inteira.

    O erro aqui e silencio: um concurso que devia chegar e nao chega nao
    quebra nada. Cada regra de borda tem teste proprio.
    """

    def _montar(self, mock_deps, base_config, mocker, itens, filtro="ativo"):
        mcp_cls = mocker.patch("src.core.bot.PciMcpScraper")
        mcp = mcp_cls.return_value
        mcp.url = URL_SERVIDOR
        mcp.capturar_concursos.return_value = itens

        mock_deps["scraper"].capturar_concursos.return_value = []
        mock_deps["notifier"].notificar.return_value = True
        mock_deps["notifier"].notificar_concurso.return_value = True

        base_config["pci_mcp"] = True
        base_config["pci_mcp_cargos"] = ["analista de sistemas"]
        if filtro is not None:
            base_config["filtro_salarial"] = filtro
            base_config["corte_fora_sul"] = 10000.0
            base_config["cargos_total_inflado"] = 10
        return mcp

    @staticmethod
    def _cards(mock_deps):
        return [c.args[1] for c in mock_deps["notifier"].notificar_concurso.call_args_list]

    @staticmethod
    def _gravacao(mock_deps):
        """Os argumentos nomeados da ultima gravacao no banco."""
        return mock_deps["db"].atualizar_concurso.call_args.kwargs

    def test_filtrado_nao_notifica_e_salva_em_silencio(
        self, mock_deps, base_config, mocker
    ):
        self._montar(mock_deps, base_config, mocker, [_item_mcp(**SANTA_LUZIA_MG)])

        ConcursoBot(base_config).executar()

        mock_deps["notifier"].notificar_concurso.assert_not_called()
        gravado = self._gravacao(mock_deps)
        assert gravado["elegibilidade"] == "filtrado"
        assert gravado["motivo_filtro"] == "abaixo_do_corte"
        # As sete colunas do v6 vao junto.
        assert gravado["uf"] == "MG"
        assert gravado["regiao"] == "SUDESTE"
        assert gravado["esfera"] == "municipal"
        assert gravado["cargos_total"] == 72
        assert gravado["salario_teto"] == 8628.87
        # Contador de novos fecha em 0: a rodada termina no heartbeat de
        # "nenhuma alteracao", que so sai quando novos e atualizados sao 0.
        # (A outra mensagem possivel e o aviso de fonte do Gran vazio.)
        mensagens = [c.args[0] for c in mock_deps["notifier"].notificar.call_args_list]
        assert any("não encontrei nenhuma alteração" in m for m in mensagens)

    def test_municipal_inflado_nao_notifica(self, mock_deps, base_config, mocker):
        self._montar(mock_deps, base_config, mocker, [_item_mcp(**GUARATINGUETA_SP)])

        ConcursoBot(base_config).executar()

        mock_deps["notifier"].notificar_concurso.assert_not_called()
        gravado = self._gravacao(mock_deps)
        assert gravado["elegibilidade"] == "filtrado"
        assert gravado["motivo_filtro"] == "municipal_inflado"
        assert gravado["salario_teto"] == 18540.71
        assert gravado["cargos_total"] == 86

    def test_do_sul_notifica_mesmo_com_teto_baixo(self, mock_deps, base_config, mocker):
        self._montar(mock_deps, base_config, mocker, [_item_mcp(**LUIZ_ALVES_SC)])

        ConcursoBot(base_config).executar()

        cards = self._cards(mock_deps)
        assert len(cards) == 1 and "NOVO CONCURSO" in cards[0]
        gravado = self._gravacao(mock_deps)
        assert gravado["elegibilidade"] == "elegivel"
        assert gravado["motivo_filtro"] == "sul"
        assert gravado["uf"] == "SC"
        assert gravado["regiao"] == "SUL"
        assert gravado["esfera"] == "municipal"
        assert gravado["cargos_total"] == 56
        assert gravado["salario_teto"] == 8889.30

    def test_federal_notifica_mesmo_abaixo_do_corte(
        self, mock_deps, base_config, mocker
    ):
        self._montar(mock_deps, base_config, mocker, [_item_mcp(**UFMS_MS)])

        ConcursoBot(base_config).executar()

        assert len(self._cards(mock_deps)) == 1
        gravado = self._gravacao(mock_deps)
        assert gravado["elegibilidade"] == "elegivel"
        assert gravado["motivo_filtro"] == "federal"
        assert gravado["esfera"] == "federal"

    def test_estrelado_notifica_mesmo_filtravel(self, mock_deps, base_config, mocker):
        # A fase avancou: com a estrela, transicao real sempre chega.
        self._montar(mock_deps, base_config, mocker, [_item_mcp(**SANTA_LUZIA_MG)])
        mock_deps["db"].buscar_registro.return_value = {
            "id": 7, "estado_usuario": "seguindo", "fase": "edital_publicado",
            "data_fim_inscricao": _amanha(), "elegibilidade": "elegivel",
        }

        ConcursoBot(base_config).executar()

        cards = self._cards(mock_deps)
        assert len(cards) == 1
        gravado = self._gravacao(mock_deps)
        assert gravado["elegibilidade"] == "elegivel"
        assert gravado["motivo_filtro"] == "seguindo"

    def test_ignorado_continua_saindo_antes_do_filtro(
        self, mock_deps, base_config, mocker
    ):
        # Item filtravel: se o filtro rodasse antes do `ignorado`, ele gravaria
        # `filtrado` no banco de um concurso que o usuario descartou.
        self._montar(mock_deps, base_config, mocker, [_item_mcp(**SANTA_LUZIA_MG)])
        mock_deps["db"].buscar_registro.return_value = {
            "id": 7, "estado_usuario": "ignorado", "fase": "edital_publicado",
            "data_fim_inscricao": _amanha(), "elegibilidade": None,
        }

        ConcursoBot(base_config).executar()

        mock_deps["db"].atualizar_concurso.assert_not_called()
        mock_deps["notifier"].notificar_concurso.assert_not_called()

    def test_item_do_gran_nao_e_avaliado(self, mock_deps, base_config, mocker):
        # Avaliado, este item cairia em `sem_evidencia` (MG, sem teto) e levaria selo.
        self._montar(mock_deps, base_config, mocker, [])
        mock_deps["scraper"].capturar_concursos.return_value = ["<h3>bloco</h3>"]
        mock_deps["ai"].extrair_dados.return_value = {
            "ignorar": False, "nome": "Prefeitura de Santa Luzia - MG",
            "status": "edital publicado", "link": "https://example.com/santa-luzia",
            "data_fim_inscricao": _amanha(), "data_referencia": None,
            "fase": "inscricoes_abertas",
        }

        ConcursoBot(base_config).executar()

        cards = self._cards(mock_deps)
        assert len(cards) == 1 and "NOVO CONCURSO" in cards[0]
        assert SELO not in cards[0] and "⚠️" not in cards[0]
        gravado = self._gravacao(mock_deps)
        for coluna in ("uf", "regiao", "esfera", "cargos_total", "salario_teto",
                       "elegibilidade", "motivo_filtro"):
            assert gravado.get(coluna) is None, coluna

    def test_item_da_pagina_de_cargo_nao_e_avaliado(
        self, mock_deps, base_config, mocker
    ):
        self._montar(mock_deps, base_config, mocker, [])
        pci_cls = mocker.patch("src.core.bot.PciScraper")
        pci_cls.return_value.capturar_concursos.return_value = [{
            "ignorar": False, "nome": "Prefeitura de Santa Luzia - MG",
            "status": "Concurso aberto", "link": "https://www.pciconcursos.com.br/noticias/x",
            "fase": "inscricoes_abertas", "data_fim_inscricao": _amanha(),
            "data_referencia": None, "pci_id": "295546", "uf": "MG",
            "cargos": ["ANALISTA DE SISTEMAS"], "fonte": "pci",
        }]
        base_config["pci_slugs"] = ["analista-de-sistemas"]
        mock_deps["db"].contar_por_fonte.return_value = 5   # nao e primeira carga

        ConcursoBot(base_config).executar()

        cards = self._cards(mock_deps)
        assert len(cards) == 1 and "⚠️" not in cards[0]
        gravado = self._gravacao(mock_deps)
        assert gravado.get("elegibilidade") is None
        assert gravado.get("motivo_filtro") is None

    def test_filtrado_que_passa_a_entrar_sai_como_novo(
        self, mock_deps, base_config, mocker
    ):
        # Mesma fase e mesma data: sem a regra, seria refresh silencioso.
        item = _item_mcp(**LUIZ_ALVES_SC)
        self._montar(mock_deps, base_config, mocker, [item])
        mock_deps["db"].buscar_registro.return_value = {
            "id": 7, "estado_usuario": "ativo", "fase": "inscricoes_abertas",
            "data_fim_inscricao": item["data_fim_inscricao"],
            "elegibilidade": "filtrado", "motivo_filtro": "abaixo_do_corte",
        }

        ConcursoBot(base_config).executar()

        cards = self._cards(mock_deps)
        assert len(cards) == 1
        assert "NOVO CONCURSO" in cards[0]
        assert "ATUALIZAÇÃO" not in cards[0]
        assert self._gravacao(mock_deps)["elegibilidade"] == "elegivel"

    def test_elegivel_que_passa_a_filtrado_nao_renotifica(
        self, mock_deps, base_config, mocker
    ):
        # A fase avancou: sem o filtro, sairia uma ATUALIZACAO.
        self._montar(mock_deps, base_config, mocker, [_item_mcp(**SANTA_LUZIA_MG)])
        mock_deps["db"].buscar_registro.return_value = {
            "id": 7, "estado_usuario": "ativo", "fase": "edital_publicado",
            "data_fim_inscricao": None, "elegibilidade": "elegivel",
            "motivo_filtro": "acima_do_corte",
        }

        ConcursoBot(base_config).executar()

        mock_deps["notifier"].notificar_concurso.assert_not_called()
        gravado = self._gravacao(mock_deps)
        assert gravado["elegibilidade"] == "filtrado"
        assert gravado["motivo_filtro"] == "abaixo_do_corte"

    def test_selo_aparece_no_card(self, mock_deps, base_config, mocker):
        self._montar(mock_deps, base_config, mocker, [_item_mcp(**SEM_LOCAL)])

        ConcursoBot(base_config).executar()

        cards = self._cards(mock_deps)
        assert len(cards) == 1
        assert "⚠️ " + SELO in cards[0]
        assert self._gravacao(mock_deps)["motivo_filtro"] == "nao_verificado"

    def test_selo_sem_evidencia_aparece_no_card(self, mock_deps, base_config, mocker):
        self._montar(mock_deps, base_config, mocker, [_item_mcp(**SEM_TETO)])

        ConcursoBot(base_config).executar()

        cards = self._cards(mock_deps)
        assert len(cards) == 1
        assert "⚠️ " + SELO in cards[0]
        gravado = self._gravacao(mock_deps)
        assert gravado["elegibilidade"] == "elegivel"
        assert gravado["motivo_filtro"] == "sem_evidencia"
        assert gravado["salario_teto"] is None

    def test_sem_selo_nao_poe_linha_extra(self, mock_deps, base_config, mocker):
        self._montar(mock_deps, base_config, mocker, [_item_mcp(**TJMG)])

        ConcursoBot(base_config).executar()

        cards = self._cards(mock_deps)
        assert len(cards) == 1
        assert "⚠️" not in cards[0]
        assert self._gravacao(mock_deps)["motivo_filtro"] == "acima_do_corte"

    def test_uf_sai_do_nome_quando_o_item_nao_traz(
        self, mock_deps, base_config, mocker
    ):
        # Sem uf no campo e sem regiao, o sufixo "- SC" do nome decide: Sul.
        item = _item_mcp(**dict(LUIZ_ALVES_SC, uf=None, regiao=None))
        self._montar(mock_deps, base_config, mocker, [item])

        ConcursoBot(base_config).executar()

        cards = self._cards(mock_deps)
        assert len(cards) == 1 and "⚠️" not in cards[0]
        gravado = self._gravacao(mock_deps)
        assert gravado["motivo_filtro"] == "sul"
        assert gravado["uf"] == "SC"

    def test_area_com_filtro_desligado_nao_filtra_nada(
        self, mock_deps, base_config, mocker
    ):
        itens = [_item_mcp(**SANTA_LUZIA_MG), _item_mcp(**GUARATINGUETA_SP),
                 _item_mcp(**SEM_LOCAL)]
        self._montar(mock_deps, base_config, mocker, itens, filtro=None)

        ConcursoBot(base_config).executar()

        cards = self._cards(mock_deps)
        assert len(cards) == 3
        assert all("NOVO CONCURSO" in c for c in cards)
        assert not any("⚠️" in c for c in cards)
        gravacoes = [c.kwargs for c in mock_deps["db"].atualizar_concurso.call_args_list]
        assert all(g["elegibilidade"] == "elegivel" for g in gravacoes)
        assert all(g["motivo_filtro"] == "filtro_desligado" for g in gravacoes)


# ---------------------------------------------------------------------------
# Resumo semanal dos filtrados (SPEC-001, secao 4.4)
# ---------------------------------------------------------------------------

# Linha como `listar_filtrados` devolve (SPEC-001, secao 3.5).
FILTRADO_SANTA_LUZIA = {
    "nome": "Prefeitura de Santa Luzia - MG", "uf": "MG",
    "salario_teto": 8628.87, "motivo_filtro": "abaixo_do_corte",
    "link": "https://www.pciconcursos.com.br/noticias/concurso-295546",
}

SEGUNDA = date(2026, 11, 23)        # semana ISO 2026-S48
SEXTA = date(2026, 11, 27)          # mesma semana
SEGUNDA_SEGUINTE = date(2026, 11, 30)  # semana ISO 2026-S49


class TestResumoSemanal:
    """Uma vez por semana por area, o que o filtro silenciou vira uma mensagem."""

    _hoje = staticmethod(_dublar_o_dia)

    def _montar(self, mock_deps, base_config, mocker, filtrados, resumo="semanal"):
        """Rodada saudavel: Gran vazio e a porta do MCP com um item do Sul."""
        mcp_cls = mocker.patch("src.core.bot.PciMcpScraper")
        mcp = mcp_cls.return_value
        mcp.url = URL_SERVIDOR
        mcp.capturar_concursos.return_value = [_item_mcp(**LUIZ_ALVES_SC)]

        mock_deps["scraper"].capturar_concursos.return_value = []
        mock_deps["notifier"].notificar.return_value = True
        mock_deps["notifier"].notificar_concurso.return_value = True
        mock_deps["db"].listar_filtrados.return_value = filtrados

        base_config["pci_mcp"] = True
        base_config["pci_mcp_cargos"] = ["analista de sistemas"]
        if resumo is not None:
            base_config["resumo_filtrados"] = resumo

    @staticmethod
    def _resumos(mock_deps):
        return [
            c.args[0] for c in mock_deps["notifier"].notificar.call_args_list
            if "Santa Luzia" in c.args[0]
        ]

    def test_resumo_semanal_sai_uma_vez_na_semana(
        self, mock_deps, base_config, mocker
    ):
        self._montar(mock_deps, base_config, mocker, [FILTRADO_SANTA_LUZIA])

        self._hoje(mocker, SEGUNDA)
        ConcursoBot(base_config).executar()
        ConcursoBot(base_config).executar()      # mesmo dia
        self._hoje(mocker, SEXTA)
        ConcursoBot(base_config).executar()      # outro dia, mesma semana

        resumos = self._resumos(mock_deps)
        assert len(resumos) == 1
        assert "abaixo do corte" in resumos[0]

    def test_resumo_semanal_volta_na_semana_seguinte(
        self, mock_deps, base_config, mocker
    ):
        self._montar(mock_deps, base_config, mocker, [FILTRADO_SANTA_LUZIA])

        self._hoje(mocker, SEGUNDA)
        ConcursoBot(base_config).executar()      # grava o marcador desta semana
        self._hoje(mocker, SEGUNDA_SEGUINTE)
        ConcursoBot(base_config).executar()

        assert len(self._resumos(mock_deps)) == 2

    def test_semana_sem_filtrados_nao_manda_nem_marca(
        self, mock_deps, base_config, mocker
    ):
        self._montar(mock_deps, base_config, mocker, [])
        self._hoje(mocker, SEGUNDA)

        ConcursoBot(base_config).executar()
        assert self._resumos(mock_deps) == []

        # Sem marcador, o primeiro filtrado da mesma semana ainda sai.
        mock_deps["db"].listar_filtrados.return_value = [FILTRADO_SANTA_LUZIA]
        ConcursoBot(base_config).executar()
        assert len(self._resumos(mock_deps)) == 1

    def test_resumo_desligado_nao_consulta_o_banco(
        self, mock_deps, base_config, mocker
    ):
        self._montar(mock_deps, base_config, mocker, [FILTRADO_SANTA_LUZIA], resumo=None)

        ConcursoBot(base_config).executar()

        mock_deps["db"].listar_filtrados.assert_not_called()
        assert self._resumos(mock_deps) == []

    def test_dry_run_nao_manda_resumo_nem_marca(self, mock_deps, base_config, mocker):
        self._montar(mock_deps, base_config, mocker, [FILTRADO_SANTA_LUZIA])
        self._hoje(mocker, SEGUNDA)

        ConcursoBot(dict(base_config, dry_run=True)).executar()
        mock_deps["notifier"].notificar.assert_not_called()

        # Sem marcador gravado no dry-run, a rodada real da mesma semana manda.
        ConcursoBot(base_config).executar()
        assert len(self._resumos(mock_deps)) == 1

    def test_falha_no_resumo_nao_derruba_a_rodada(
        self, mock_deps, base_config, mocker, caplog
    ):
        # Teto ilegivel vindo do banco faz o `montar` levantar.
        linha_quebrada = dict(FILTRADO_SANTA_LUZIA, salario_teto="8.628,87")
        self._montar(mock_deps, base_config, mocker, [linha_quebrada])

        bot = ConcursoBot(base_config)
        with caplog.at_level("ERROR"):
            bot.executar()

        assert bot.falhou is False
        assert any("resumo" in r.getMessage().lower() for r in caplog.records
                   if r.levelname == "ERROR")
        # A rodada fez o trabalho dela: o item do Sul saiu.
        assert len(mock_deps["notifier"].notificar_concurso.call_args_list) == 1

    def test_envio_do_resumo_que_falha_nao_marca_a_rodada_e_tenta_de_novo(
        self, mock_deps, base_config, mocker
    ):
        self._montar(mock_deps, base_config, mocker, [FILTRADO_SANTA_LUZIA])
        self._hoje(mocker, SEGUNDA)
        # O Telegram recusa so o resumo; o resto da rodada entrega.
        mock_deps["notifier"].notificar.side_effect = (
            lambda msg: "Santa Luzia" not in msg
        )

        bot = ConcursoBot(base_config)
        bot.executar()
        assert bot.falhou is False

        # Nao entregue, nao marca: a rodada seguinte da semana tenta de novo.
        mock_deps["notifier"].notificar.side_effect = None
        ConcursoBot(base_config).executar()
        assert len(self._resumos(mock_deps)) == 2   # a recusada e a entregue

    def test_o_resumo_semanal_pede_sete_dias_ao_banco(
        self, mock_deps, base_config, mocker
    ):
        """O argumento `desde` vai em UTC no formato AAAA-MM-DD HH:MM:SS, 7 dias atras."""
        self._montar(mock_deps, base_config, mocker, [FILTRADO_SANTA_LUZIA])
        self._hoje(mocker, SEGUNDA)

        class _Agora(datetime):
            @classmethod
            def now(cls, tz=None):
                assert tz == timezone.utc
                return cls(2026, 11, 23, 14, 30, 45, tzinfo=timezone.utc)

        mocker.patch("src.core.bot.datetime", _Agora)

        ConcursoBot(base_config).executar()

        # 2026-11-23 menos 7 dias = 2026-11-16 (calculado a mao).
        mock_deps["db"].listar_filtrados.assert_called_once_with("2026-11-16 14:30:45")


# ---------------------------------------------------------------------------
# Freio de renotificacao (SPEC-003, secao 3.4: R-95, R-96 e R-102)
# ---------------------------------------------------------------------------

# Um dos orgaos de 25/11/2026. O IFSP recebeu 24 cards no dia, dois por rodada.
IFSP = "IFSP - Instituto Federal de São Paulo - SP"
UNESP = "UNESP - Universidade Estadual Paulista - SP"

# Primeira linha do aviso do freio, como o usuario le no Telegram.
TITULO_DO_FREIO = "Freio de notificação"


def _concurso_em_laco(nome: str, id_: int) -> dict:
    """Um concurso preso no laco de 25/11/2026: dois editais numa linha so.

    A linha do banco guarda um prazo e a fonte traz outro, com a fase mais
    avancada: e transicao real, e sai card. Como o duble do banco devolve
    sempre a mesma linha, toda rodada ve a mesma transicao de novo.
    """
    return {
        "bloco": f"<h3>{nome}</h3>",
        "item": {
            "ignorar": False,
            "nome": nome,
            "status": "Inscrições abertas",
            "link": f"https://example.com/{id_}",
            "data_fim_inscricao": "2099-12-31",
            "data_referencia": None,
            "fase": "inscricoes_abertas",
        },
        "linha": {
            "id": id_,
            "nome": nome,
            "fase": "edital_publicado",
            "data_fim_inscricao": "2099-12-30",
            "estado_usuario": "ativo",
        },
    }


IFSP_EM_LACO = _concurso_em_laco(IFSP, 7)
UNESP_EM_LACO = _concurso_em_laco(UNESP, 9)

# O card de ATUALIZACAO de sempre, escrito a mao a partir do texto do bot.
CARD_DO_IFSP = (
    "<b>🔔 ATUALIZAÇÃO - Tecnologia: IFSP - Instituto Federal de São Paulo - SP</b>\n\n"
    "📈 <b>Edital publicado → Inscrições abertas</b>\n"
    "📅 <b>Inscrições até:</b> 2099-12-31\n\n"
    "📝 <b>Status:</b> Inscrições abertas\n\n"
    "🔗 <a href='https://example.com/7'>Clique aqui para ver os detalhes</a>"
)


def _montar_laco(mock_deps, base_config, *concursos):
    """Rodada pelo blog do Gran, lida pela LLM dublada, com `concursos`.

    O duble do banco responde pelo nome do concurso, entao cada concurso
    de `concursos` (saida de `_concurso_em_laco`) cai sempre na sua linha.
    """
    por_bloco = {c["bloco"]: c["item"] for c in concursos}
    por_nome = {c["item"]["nome"]: c["linha"] for c in concursos}
    mock_deps["scraper"].capturar_concursos.return_value = list(por_bloco)
    mock_deps["ai"].extrair_dados.side_effect = por_bloco.__getitem__
    mock_deps["db"].buscar_registro.side_effect = lambda nome, **_: por_nome[nome]
    mock_deps["db"].atualizar_concurso.side_effect = (
        lambda nome, *_, **__: por_nome[nome]["id"]
    )
    mock_deps["notifier"].notificar.return_value = True
    mock_deps["notifier"].notificar_concurso.return_value = True


def _cards(mock_deps) -> list[tuple]:
    """`(id, mensagem)` de cada card de concurso que saiu."""
    return [c.args for c in mock_deps["notifier"].notificar_concurso.call_args_list]


def _rodar(base_config, rodadas: int) -> None:
    """Uma rodada por `ConcursoBot`, como o cron faz: uma por processo.

    A contagem do freio tem de sobreviver de uma a outra, entao cada rodada
    e um bot novo, sobre os mesmos dubles.
    """
    for _ in range(rodadas):
        ConcursoBot(base_config).executar()


def _alertas_de_freio(mock_deps) -> list[str]:
    return [
        c.args[0] for c in mock_deps["notifier"].notificar.call_args_list
        if TITULO_DO_FREIO in c.args[0]
    ]


def _logs_do_freio(caplog) -> list[str]:
    """A linha de log de cada card retido pelo freio, na ordem."""
    return [r.getMessage() for r in caplog.records if "[FREIO]" in r.getMessage()]


def _banco_de_verdade(mocker, tmp_path) -> str:
    """Tira o duble do banco: o manager real, em arquivo proprio.

    So o manager real falha a escrita por causa propria (unicidade, disco) e
    loga essa causa. Devolve o caminho do banco, ja com o schema.
    """
    caminho = str(tmp_path / "concursos.db")
    mocker.patch(
        "src.core.bot.DatabaseManager",
        side_effect=lambda area: BancoReal(area=area, db_path=caminho),
    )
    BancoReal(area="TI", db_path=caminho).fechar_conexao()
    return caminho


class TestCardDeLinhaNaoGravada:
    """R-102: card de concurso cuja escrita no banco nao gravou nao sai.

    Ate aqui o card de NOVO ou de ATUALIZACAO saia mesmo quando
    `atualizar_concurso` devolvia `0`: anunciava um concurso que nao esta no
    banco, com botoes para um id que nao existe, e repetia a cada rodada
    enquanto a causa persistisse. Suprimir o card nao cria silencio: a causa
    continua no log do banco e, na colisao de identidade, no alerta do dia.
    """

    def test_card_de_linha_que_nao_gravou_nao_sai(
        self, mock_deps, base_config, mocker, tmp_path, caplog
    ):
        """A escrita bateu na unicidade e devolveu 0: o card de NOVO nao sai."""
        _montar_laco(mock_deps, base_config, IFSP_EM_LACO)
        _outro_escritor(_banco_de_verdade(mocker, tmp_path))

        bot = ConcursoBot(base_config)
        try:
            with caplog.at_level("ERROR", logger="DatabaseManager"):
                bot.executar()
        finally:
            bot.db.fechar_conexao()

        assert _cards(mock_deps) == []
        # A causa nao some com o card: o log nomeado do banco...
        erros = [r.getMessage() for r in caplog.records if r.levelname == "ERROR"]
        assert any("COLISAO DE IDENTIDADE nao resolvida na area TI" in m for m in erros)
        # ... e o alerta do dia (R-97), que e a unica mensagem da rodada: com
        # um card retido nao cabe heartbeat de "nenhuma alteracao relevante".
        avisos = [c.args[0] for c in mock_deps["notifier"].notificar.call_args_list]
        assert len(avisos) == 1
        assert CAUSA_DA_COLISAO in avisos[0]

    def test_card_cuja_escrita_o_banco_recusou_nao_sai(
        self, mock_deps, base_config, mocker, tmp_path, caplog
    ):
        """Vale para toda escrita que nao gravou, nao so para a colisao.

        O banco so de leitura, como num disco com problema: a escrita devolve
        0 por erro generico. O card nao sai, e o erro do banco segue no log.
        """
        _montar_laco(mock_deps, base_config, IFSP_EM_LACO)
        _banco_de_verdade(mocker, tmp_path)

        bot = ConcursoBot(base_config)
        try:
            bot.db.conn.execute("PRAGMA query_only = ON")
            with caplog.at_level("ERROR", logger="DatabaseManager"):
                bot.executar()
        finally:
            bot.db.fechar_conexao()

        assert _cards(mock_deps) == []
        erros = [r.getMessage() for r in caplog.records if r.levelname == "ERROR"]
        assert any("erro ao salvar dados no banco" in m.lower() for m in erros)
        # Houve concurso que nao chegou ao usuario: a rodada nao diz que nao
        # achou nada relevante.
        mock_deps["notifier"].notificar.assert_not_called()


class TestCargosDaPortaAteALinha:
    """O nome de cargo que a porta devolveu chega a linha do banco (SPEC-005, R-124).

    Pelo banco de verdade: prova-se o que ficou gravado, lido de volta pela
    interface do banco. O Gran nao informa cargo, e isso nao e falha: a
    linha nasce sem cargo e a rodada segue sem erro nem aviso.
    """

    NOME = "Prefeitura de Teste - SC"
    # Medidos do servidor do PCI em 02/12/2026; fora de ordem alfabetica.
    CARGOS = ["PROFESSOR - SOCIOLOGIA", "DOCENTE - ARTES VISUAIS", "ARTESAO"]
    LINK = "https://www.pciconcursos.com.br/noticias/prefeitura-teste"

    def _rodada(self, mock_deps, base_config, mocker, tmp_path, caplog):
        """Uma rodada sobre o banco de verdade; devolve o bot e a linha gravada."""
        _banco_de_verdade(mocker, tmp_path)
        mock_deps["notifier"].notificar.return_value = True
        mock_deps["notifier"].notificar_concurso.return_value = True

        bot = ConcursoBot(base_config)
        try:
            with caplog.at_level("WARNING", logger="ConcursoBot"):
                bot.executar()
            return bot, bot.db.buscar_registro(self.NOME)
        finally:
            bot.db.fechar_conexao()

    def test_porta_sem_cargo_grava_ausencia_e_nao_registra_falha(
        self, mock_deps, base_config, mocker, tmp_path, caplog
    ):
        """O Gran nao informa cargo: a linha nasce sem cargo, e nada registra falha.

        Sem cargo e ausencia (`None`), nao lista vazia: o Gran nao disse que
        nao havia cargo, nao disse nada sobre cargo.
        """
        mock_deps["scraper"].capturar_concursos.return_value = ["<h3>bloco</h3>"]
        mock_deps["ai"].extrair_dados.return_value = {
            "ignorar": False, "nome": self.NOME, "status": "edital publicado",
            "link": "https://example.com/prefeitura-teste",
            "data_fim_inscricao": _amanha(), "data_referencia": None,
            "fase": "inscricoes_abertas",
        }

        bot, registro = self._rodada(mock_deps, base_config, mocker, tmp_path, caplog)

        assert registro is not None
        assert registro["cargos"] is None
        assert bot.falhou is False
        # O card sai como hoje.
        cards = _cards(mock_deps)
        assert len(cards) == 1 and "NOVO CONCURSO" in cards[0][1]
        # Nem erro nem aviso na rodada.
        problemas = [
            r.getMessage() for r in caplog.records if r.levelno >= logging.WARNING
        ]
        assert problemas == []

    @pytest.mark.parametrize(
        "porta", ["pagina_de_cargo", "servidor_mcp", "lista_nacional"]
    )
    def test_cargo_que_a_porta_devolveu_chega_a_linha(
        self, mock_deps, base_config, mocker, tmp_path, caplog, porta
    ):
        """Nas tres portas do PCI, a lista do item e a lista da linha."""
        mock_deps["scraper"].capturar_concursos.return_value = []
        item = {
            "ignorar": False, "nome": self.NOME, "status": "Concurso aberto",
            "link": self.LINK, "fase": "inscricoes_abertas",
            "data_fim_inscricao": _amanha(), "data_referencia": None,
            "cargos": list(self.CARGOS),
        }

        if porta == "pagina_de_cargo":
            pci_cls = mocker.patch("src.core.bot.PciScraper")
            pci_cls.return_value.capturar_concursos.return_value = [
                {**item, "pci_id": "296538", "uf": "SC", "fonte": "pci"}
            ]
            pci_cls.return_value.enriquecer.side_effect = lambda i: i
            base_config["pci_slugs"] = ["professor"]
        elif porta == "servidor_mcp":
            mcp_cls = mocker.patch("src.core.bot.PciMcpScraper")
            mcp = mcp_cls.return_value
            mcp.url = URL_SERVIDOR
            mcp.capturar_concursos.return_value = [{
                **item, "pci_id": "296538", "uf": "SC", "fonte": "pci_mcp",
                "regiao": "SUL", "cargos_total": 49,
                "vagas_salario": "10 vagas até R$ 5.000,00",
                "termos_origem": ["professor"],
            }]
            base_config["pci_mcp"] = True
            base_config["pci_mcp_cargos"] = ["professor"]
        else:
            nacional_cls = mocker.patch("src.core.bot.PciNacionalScraper")
            nacional = nacional_cls.return_value
            nacional.url = "https://www.pciconcursos.com.br/concursos/nacional/"
            nacional.capturar_concursos.return_value = [{
                **item, "pci_id": None, "uf": None, "nivel": "Superior",
                "vagas": "10 vagas", "inicio_inscricao": None,
                "fonte": "pci_nacional",
            }]
            nacional.detalhar.side_effect = lambda i: i
            nacional.bloco_para_ia.side_effect = lambda i: f"<h3>{i['nome']}</h3>"
            mock_deps["ai"].extrair_dados.return_value = {
                "ignorar": False, "nome": self.NOME, "status": "Concurso aberto",
            }
            base_config["pci_nacional"] = True

        _, registro = self._rodada(mock_deps, base_config, mocker, tmp_path, caplog)

        assert registro is not None
        assert registro["cargos"] == self.CARGOS


class TestAcordoDaChaveDeCargoEntreAPortaMcpEAEscrita:
    """A chave de cargo que a porta do MCP escreve e a que a escrita le (R-124).

    `TestCargosDaPortaAteALinha` escreve o item a mao, ja com a chave
    `cargos`: prova o encanamento, nao o acordo de nomes entre as duas pontas.
    Se a porta passasse a gravar o cargo sob outro nome, o teste da porta
    seguiria verde (afirma a chave dele), o do bot tambem (planta a chave que
    espera), e a producao gravaria ausencia de cargo em todo concurso, calada.

    Aqui ninguem escreve o item. Ele sai do `PciMcpScraper` de verdade, que le
    a resposta gravada do servidor em `tests/fixtures/pci_mcp/`, e segue pela
    rodada ate a linha do banco de verdade. Na porta, a rede e a unica
    fronteira dublada. Vale em todo caminho da rodada: item que vira card ou
    que e gravado em silencio leva o cargo do mesmo jeito.
    """

    # Resposta real do servidor para o termo "analista de sistemas",
    # capturada em 23/11/2026: nove concursos, JSON direto no corpo.
    RESPOSTA_GRAVADA = (
        Path(__file__).parent / "fixtures" / "pci_mcp"
        / "tools_call_analista_de_sistemas.json"
    )
    # pci_id -> (nome do item, cargos da linha). Lidos a mao da resposta
    # gravada, um a um; nenhum sai do mapeador.
    LINHAS = {
        "295546": ("Prefeitura de Santa Luzia - MG", ["ANALISTA DE SISTEMAS"]),
        "296158": (
            "DPDF - Defensoria Pública do Distrito Federal - DF",
            [
                "ANALISTA DE APOIO À ASSISTÊNCIA JUDICIÁRIA"
                " - INFORMÁTICA - DESENVOLVIMENTO DE SISTEMAS"
            ],
        ),
        "296654": ("Prefeitura de Italva - RJ", ["ANALISTA DE SISTEMAS"]),
        "296373": (
            "Prefeitura da Estância Turística de Guaratinguetá - SP",
            ["ANALISTA DE SISTEMAS"],
        ),
        "296537": (
            "CETESB - Companhia Ambiental do Estado de São Paulo - SP",
            ["ANALISTA DE TECNOLOGIA DA INFORMAÇÃO - SISTEMAS"],
        ),
        "296594": (
            "Banestes - Banco do Estado do Espírito Santo - ES",
            [
                "ANALISTA DE TECNOLOGIA DA INFORMAÇÃO"
                " - DESENVOLVIMENTO DE SISTEMAS"
            ],
        ),
        "296303": (
            "UFMS - Fundação Universidade Federal de Mato Grosso do Sul - MS",
            [
                "ANALISTA DE TECNOLOGIA DA INFORMAÇÃO"
                " - SISTEMAS EMBARCADOS E IOT"
            ],
        ),
        "294732": (
            "Câmara de Unaí - MG",
            ["ANALISTA DE ATIVIDADES DA SECRETARIA - ANALISTA DE SISTEMAS"],
        ),
        # Nacional: sem UF, o nome do item e so o titulo.
        "296157": (
            "TRF3 - Tribunal Regional Federal da 3ª Região",
            ["ANALISTA JUDICIÁRIO - ANÁLISE DE SISTEMAS DE INFORMAÇÃO"],
        ),
    }

    def test_cargo_do_servidor_chega_a_linha_pela_porta_do_mcp(
        self, mock_deps, base_config, mocker, tmp_path
    ):
        """Cada concurso da resposta gravada fica com o cargo que o servidor lhe deu."""
        corpo = self.RESPOSTA_GRAVADA.read_text(encoding="utf-8")
        mocker.patch(
            "src.scrapers.pci_mcp_scraper.requests.post",
            return_value=SimpleNamespace(status_code=200, text=corpo),
        )
        _banco_de_verdade(mocker, tmp_path)
        mock_deps["scraper"].capturar_concursos.return_value = []
        mock_deps["notifier"].notificar.return_value = True
        mock_deps["notifier"].notificar_concurso.return_value = True
        base_config["pci_mcp"] = True
        base_config["pci_mcp_cargos"] = ["analista de sistemas"]

        bot = ConcursoBot(base_config)
        try:
            bot.executar()

            for pci_id, (nome, cargos) in self.LINHAS.items():
                registro = bot.db.buscar_registro(nome, pci_id=pci_id)
                assert registro is not None, f"o concurso {pci_id} nao foi gravado"
                assert registro["cargos"] == cargos, f"concurso {pci_id}"
        finally:
            bot.db.fechar_conexao()


# Os quatro cruzamentos do filtro de cargo com a elegibilidade (SPEC-005,
# R-132), decididos a mao. Teto = `filtro_salarial` da area; cargo =
# `cargos_aceitos` da area; concurso = item da porta do MCP, `SC` (o teto
# aceita, `sul`), `MG` (o teto recusa, `abaixo_do_corte`) ou `SEM_LOCAL`
# (o teto aceita com selo, `nao_verificado`), com cargo que `artes` aceita
# (`PEB II - ARTES`) ou recusa (`ARTESAO`).
ACEITA_POR_ARTES = "PEB II - ARTES"
RECUSADA_POR_ARTES = "ARTESAO"
CRUZAMENTOS = [
    # id, filtro_salarial, cargos_aceitos, concurso, cargo, cards, selo, elegibilidade, motivo
    ("nenhum-dos-dois", None, None, "SC", ACEITA_POR_ARTES, 1, False, "elegivel", "filtro_desligado"),
    ("so-o-teto", "ativo", None, "SC", ACEITA_POR_ARTES, 1, False, "elegivel", "sul"),
    ("so-o-teto-recusa", "ativo", None, "MG", ACEITA_POR_ARTES, 0, False, "filtrado", "abaixo_do_corte"),
    ("so-o-cargo", None, ["artes"], "SC", ACEITA_POR_ARTES, 1, False, "elegivel", "filtro_desligado"),
    ("so-o-cargo-recusa", None, ["artes"], "SC", RECUSADA_POR_ARTES, 0, False, "filtrado", "nenhum_cargo_aceito"),
    ("os-dois", "ativo", ["artes"], "SC", ACEITA_POR_ARTES, 1, False, "elegivel", "sul"),
    ("os-dois-o-teto-recusa", "ativo", ["artes"], "MG", ACEITA_POR_ARTES, 0, False, "filtrado", "abaixo_do_corte"),
    ("os-dois-o-cargo-recusa", "ativo", ["artes"], "SC", RECUSADA_POR_ARTES, 0, False, "filtrado", "nenhum_cargo_aceito"),
    ("os-dos-com-selo", "ativo", ["artes"], "SEM_LOCAL", ACEITA_POR_ARTES, 1, True, "elegivel", "nao_verificado"),
    ("os-dos-com-selo-e-cargo-recusado", "ativo", ["artes"], "SEM_LOCAL", RECUSADA_POR_ARTES, 0, False, "filtrado", "nenhum_cargo_aceito"),
]
CONCURSOS_DO_TETO = {"SC": LUIZ_ALVES_SC, "MG": SANTA_LUZIA_MG, "SEM_LOCAL": SEM_LOCAL}


class TestFiltroDeCargo:
    """O filtro de cargo na matriz de decisao (SPEC-005, secao 3.2).

    O erro aqui e silencio: vaga que devia chegar e nao chega nao quebra
    nada. Cada comportamento do aceite tem teste proprio, com o esperado
    escrito a mao. Os nomes de cargo sao os reais, medidos do servidor do
    PCI em 02/12/2026; `artes` e a palavra da area nestes testes, so para
    haver um filtro.
    """

    RECUSADOS = ["ARTESAO", "ARTETERAPEUTA", "INSTRUTOR DE ARTESANATO"]
    ACEITO = "PEB II - ARTES"
    RECUSA = "nenhum_cargo_aceito"

    @staticmethod
    def _gravacao(mock_deps):
        """Os argumentos nomeados da ultima gravacao no banco."""
        return mock_deps["db"].atualizar_concurso.call_args.kwargs

    @staticmethod
    def _cards_de_concurso(mock_deps):
        """O texto de cada card de concurso que saiu."""
        return [card[1] for card in _cards(mock_deps)]

    @staticmethod
    def _montar_mcp(mock_deps, base_config, mocker, itens, salarial=None):
        """Rodada so pela porta do MCP, como `TestFiltroSalarial._montar`."""
        mcp_cls = mocker.patch("src.core.bot.PciMcpScraper")
        mcp = mcp_cls.return_value
        mcp.url = URL_SERVIDOR
        mcp.capturar_concursos.return_value = itens

        mock_deps["scraper"].capturar_concursos.return_value = []
        mock_deps["notifier"].notificar.return_value = True
        mock_deps["notifier"].notificar_concurso.return_value = True

        base_config["pci_mcp"] = True
        base_config["pci_mcp_cargos"] = ["arte"]
        if salarial is not None:
            base_config["filtro_salarial"] = salarial
            base_config["corte_fora_sul"] = 10000.0
            base_config["cargos_total_inflado"] = 10
        return mcp

    @staticmethod
    def _item_da_pagina_de_cargo(cargos, pci_id="296538"):
        """Item da pagina de cargo (porta que nao traz `regiao`), com `cargos`."""
        return {
            "ignorar": False, "nome": "Prefeitura de Teste - SC",
            "status": "Concurso aberto",
            "link": f"https://www.pciconcursos.com.br/noticias/concurso-{pci_id}",
            "fase": "inscricoes_abertas", "data_fim_inscricao": _amanha(),
            "data_referencia": None, "pci_id": pci_id, "uf": "SC",
            "cargos": list(cargos), "fonte": "pci",
        }

    @staticmethod
    def _montar_pagina_de_cargo(mock_deps, base_config, mocker, itens):
        """Rodada so pela pagina de cargo do PCI, que nao avalia o teto."""
        pci_cls = mocker.patch("src.core.bot.PciScraper")
        pci_cls.return_value.capturar_concursos.return_value = itens
        pci_cls.return_value.enriquecer.side_effect = lambda item: item
        base_config["pci_slugs"] = ["arte"]
        mock_deps["db"].contar_por_fonte.return_value = 5   # nao e primeira carga

        mock_deps["scraper"].capturar_concursos.return_value = []
        mock_deps["notifier"].notificar.return_value = True
        mock_deps["notifier"].notificar_concurso.return_value = True
        return pci_cls.return_value

    def test_concurso_sem_cargo_aceito_nao_gera_card_e_grava_o_motivo(
        self, mock_deps, base_config, mocker, tmp_path, caplog
    ):
        """Nenhum cargo casa: sem card, e a linha guarda o motivo e o que recusou.

        O concurso entrou pelo termo largo `arte`; o filtro leu os nomes que
        a porta devolveu, nao o termo (R-127). Pelo banco de verdade, lido de
        volta pela interface do banco, e pelo log do descarte.
        """
        item = _item_mcp(
            **LUIZ_ALVES_SC, cargos=list(self.RECUSADOS), termos_origem=["arte"]
        )
        self._montar_mcp(mock_deps, base_config, mocker, [item], salarial="ativo")
        base_config["cargos_aceitos"] = ["artes"]
        _banco_de_verdade(mocker, tmp_path)

        bot = ConcursoBot(base_config)
        try:
            with caplog.at_level("INFO", logger="ConcursoBot"):
                bot.executar()
            registro = bot.db.buscar_registro(item["nome"])
        finally:
            bot.db.fechar_conexao()

        assert _cards(mock_deps) == []
        assert registro is not None
        assert registro["elegibilidade"] == "filtrado"
        assert registro["motivo_filtro"] == self.RECUSA
        # O rastro diz o que o filtro recusou: a lista que a porta devolveu.
        assert registro["cargos"] == self.RECUSADOS
        # O teto passou e foi gravado junto: a recusa e do cargo, nao do teto.
        assert registro["salario_teto"] == 8889.30
        assert registro["uf"] == "SC"
        assert bot.falhou is False
        descartes = [
            r.getMessage() for r in caplog.records if "[FILTRADO]" in r.getMessage()
        ]
        assert len(descartes) == 1
        assert self.RECUSA in descartes[0]
        for nome in self.RECUSADOS:
            assert nome in descartes[0]

    @pytest.mark.parametrize(
        "salarial, aceitos, concurso, cargo, cards, selo, elegibilidade, motivo",
        [pytest.param(*linha[1:], id=linha[0]) for linha in CRUZAMENTOS],
    )
    def test_filtro_de_cargo_e_elegibilidade_sao_independentes(
        self, mock_deps, base_config, mocker,
        salarial, aceitos, concurso, cargo, cards, selo, elegibilidade, motivo,
    ):
        """Os dois crivos, um, o outro, os dois ou nenhum: um nao muda o veredito do outro.

        O que o teto decide e o mesmo com e sem filtro de cargo (as linhas
        `so-o-teto` contra `os-dois`), e o que o cargo decide e o mesmo com e
        sem teto (`so-o-cargo` contra `os-dois`). Quando os dois recusam,
        grava-se o motivo do teto, que e o primeiro a ser consultado.
        """
        item = _item_mcp(**CONCURSOS_DO_TETO[concurso], cargos=[cargo])
        self._montar_mcp(mock_deps, base_config, mocker, [item], salarial=salarial)
        if aceitos is not None:
            base_config["cargos_aceitos"] = aceitos

        ConcursoBot(base_config).executar()

        textos = self._cards_de_concurso(mock_deps)
        assert len(textos) == cards
        assert any("⚠️" in texto for texto in textos) is selo
        gravado = self._gravacao(mock_deps)
        assert gravado["elegibilidade"] == elegibilidade
        assert gravado["motivo_filtro"] == motivo

    def test_pagina_de_cargo_passa_pelo_filtro_sem_passar_pelo_teto(
        self, mock_deps, base_config, mocker
    ):
        """A pagina de cargo nao avalia o teto, e e filtrada pelo cargo do mesmo jeito.

        O mesmo concurso, visto por uma porta sem `regiao`: a decisao do
        filtro de cargo e a mesma da porta do MCP, sem selo e sem as colunas
        do teto. Item que passa segue sem gravar `elegibilidade`, como hoje.
        """
        aceito = self._item_da_pagina_de_cargo([self.ACEITO], pci_id="1")
        recusado = self._item_da_pagina_de_cargo([RECUSADA_POR_ARTES], pci_id="2")
        self._montar_pagina_de_cargo(mock_deps, base_config, mocker, [aceito, recusado])
        base_config["cargos_aceitos"] = ["artes"]

        ConcursoBot(base_config).executar()

        textos = self._cards_de_concurso(mock_deps)
        assert len(textos) == 1 and aceito["nome"] in textos[0]
        assert not any("⚠️" in texto for texto in textos)
        gravacoes = [
            c.kwargs for c in mock_deps["db"].atualizar_concurso.call_args_list
        ]
        assert len(gravacoes) == 2
        # Item que passa: nada gravado da decisao, como hoje na pagina de cargo.
        assert gravacoes[0].get("elegibilidade") is None
        assert gravacoes[0].get("motivo_filtro") is None
        # Item recusado: a decisao do filtro de cargo, sem as colunas do teto.
        assert gravacoes[1]["elegibilidade"] == "filtrado"
        assert gravacoes[1]["motivo_filtro"] == self.RECUSA
        for coluna in ("uf", "regiao", "esfera", "cargos_total", "salario_teto"):
            assert gravacoes[1].get(coluna) is None, coluna

    @pytest.mark.parametrize("porta", ["pagina_de_cargo", "servidor_mcp"])
    def test_recusado_pelo_filtro_que_passa_a_entrar_sai_como_novo_uma_vez(
        self, mock_deps, base_config, mocker, tmp_path, porta
    ):
        """Lista do dono corrigida: o concurso que ela recusava sai como NOVO, uma vez.

        Tres rodadas, tres bots, sobre o banco de verdade, como o cron roda.
        Na primeira a lista recusa; na segunda, ja corrigida, o concurso
        entra e o card e de NOVO, nao de ATUALIZACAO (mesma fase, mesma
        data); na terceira nao sai card nenhum. Vale nas duas portas: na do
        MCP o teto reescreve a decisao; na pagina de cargo e o filtro de
        cargo quem desfaz a recusa que e dele.
        """
        motivo_da_entrada = {"pagina_de_cargo": "cargo_aceito", "servidor_mcp": "sul"}[porta]
        if porta == "servidor_mcp":
            item = _item_mcp(**LUIZ_ALVES_SC, cargos=[RECUSADA_POR_ARTES])
            self._montar_mcp(mock_deps, base_config, mocker, [item], salarial="ativo")
        else:
            item = self._item_da_pagina_de_cargo([RECUSADA_POR_ARTES])
            self._montar_pagina_de_cargo(mock_deps, base_config, mocker, [item])
        base_config["cargos_aceitos"] = ["artes"]
        _banco_de_verdade(mocker, tmp_path)

        def rodada():
            bot = ConcursoBot(base_config)
            try:
                bot.executar()
                return bot.db.buscar_registro(item["nome"])
            finally:
                bot.db.fechar_conexao()

        registro = rodada()
        assert _cards(mock_deps) == []
        assert registro["elegibilidade"] == "filtrado"
        assert registro["motivo_filtro"] == self.RECUSA

        base_config["cargos_aceitos"] = ["artes", "artesao"]   # lista corrigida
        registro = rodada()
        textos = self._cards_de_concurso(mock_deps)
        assert len(textos) == 1
        assert "NOVO CONCURSO" in textos[0] and "ATUALIZAÇÃO" not in textos[0]
        assert registro["elegibilidade"] == "elegivel"
        assert registro["motivo_filtro"] == motivo_da_entrada

        rodada()
        assert len(self._cards_de_concurso(mock_deps)) == 1

    def test_linha_recusada_pelo_teto_nao_e_desfeita_pelo_filtro_de_cargo(
        self, mock_deps, base_config, mocker
    ):
        """Concurso que o teto recusou nao volta so porque o cargo passa.

        A pagina de cargo nao avalia o teto. Se ela gravasse `elegivel` ao
        passar pelo filtro de cargo, furaria o teto por outra porta. So se
        desfaz recusa que o proprio filtro de cargo gravou.
        """
        item = self._item_da_pagina_de_cargo([self.ACEITO])
        self._montar_pagina_de_cargo(mock_deps, base_config, mocker, [item])
        base_config["cargos_aceitos"] = ["artes"]
        mock_deps["db"].buscar_registro.return_value = {
            "id": 7, "estado_usuario": "ativo", "fase": "inscricoes_abertas",
            "data_fim_inscricao": item["data_fim_inscricao"],
            "elegibilidade": "filtrado", "motivo_filtro": "abaixo_do_corte",
        }

        ConcursoBot(base_config).executar()

        assert _cards(mock_deps) == []
        gravado = self._gravacao(mock_deps)
        assert gravado.get("elegibilidade") is None
        assert gravado.get("motivo_filtro") is None

    @pytest.mark.parametrize("porta", ["pagina_de_cargo", "servidor_mcp"])
    def test_recusado_cuja_lista_de_cargo_ficou_vazia_passa_pelo_filtro(
        self, mock_deps, base_config, mocker, porta
    ):
        """Lista sem nome passa: nao ha o que o filtro recusar, e o card sai.

        Decisao do arquiteto de 03/12/2026: na porta do MCP, chave ausente e
        lista vazia chegam iguais, e resposta incompleta do servidor nao
        pode virar vaga perdida. A linha que o filtro recusou volta a entrar,
        e o motivo gravado nunca diz que o filtro recusou: ou e do teto, ou
        diz que a porta nao informou cargo.
        """
        motivo_da_entrada = {"pagina_de_cargo": "porta_sem_cargo", "servidor_mcp": "sul"}[porta]
        if porta == "servidor_mcp":
            item = _item_mcp(**LUIZ_ALVES_SC, cargos=[])
            self._montar_mcp(mock_deps, base_config, mocker, [item], salarial="ativo")
        else:
            item = self._item_da_pagina_de_cargo([])
            self._montar_pagina_de_cargo(mock_deps, base_config, mocker, [item])
        base_config["cargos_aceitos"] = ["artes"]
        mock_deps["db"].buscar_registro.return_value = {
            "id": 7, "estado_usuario": "ativo", "fase": item["fase"],
            "data_fim_inscricao": item["data_fim_inscricao"],
            "elegibilidade": "filtrado", "motivo_filtro": self.RECUSA,
        }

        ConcursoBot(base_config).executar()

        textos = self._cards_de_concurso(mock_deps)
        assert len(textos) == 1 and "NOVO CONCURSO" in textos[0]
        gravado = self._gravacao(mock_deps)
        assert gravado["elegibilidade"] == "elegivel"
        assert gravado["motivo_filtro"] == motivo_da_entrada

    def test_porta_que_nao_informou_cargo_passa_pelo_filtro(
        self, mock_deps, base_config, mocker, caplog
    ):
        """Gran sem cargo e porta com lista vazia seguem o fluxo de hoje, com filtro ligado.

        Nada e recusado, nada e gravado como recusa, e o motivo que o teto
        grava e o do teto: ausencia de cargo nao vira silencio (R-125).
        """
        sem_lista = _item_mcp(**LUIZ_ALVES_SC, cargos=[])
        self._montar_mcp(mock_deps, base_config, mocker, [sem_lista], salarial="ativo")
        base_config["cargos_aceitos"] = ["artes"]
        mock_deps["scraper"].capturar_concursos.return_value = ["<h3>bloco</h3>"]
        mock_deps["ai"].extrair_dados.return_value = {
            "ignorar": False, "nome": "Concurso do Gran", "status": "edital publicado",
            "link": "https://example.com/gran", "fase": "inscricoes_abertas",
            "data_fim_inscricao": _amanha(), "data_referencia": None,
        }

        with caplog.at_level("INFO", logger="ConcursoBot"):
            ConcursoBot(base_config).executar()

        assert len(self._cards_de_concurso(mock_deps)) == 2
        gravacoes = [
            c.kwargs for c in mock_deps["db"].atualizar_concurso.call_args_list
        ]
        assert all(g.get("elegibilidade") != "filtrado" for g in gravacoes)
        assert all(g.get("motivo_filtro") != self.RECUSA for g in gravacoes)
        assert not [r for r in caplog.records if "[FILTRADO]" in r.getMessage()]

    def test_ignorado_sai_antes_do_filtro_de_cargo(
        self, mock_deps, base_config, mocker
    ):
        """Concurso que o usuario descartou nao e gravado nem avaliado pelo filtro."""
        item = _item_mcp(**LUIZ_ALVES_SC, cargos=[RECUSADA_POR_ARTES])
        self._montar_mcp(mock_deps, base_config, mocker, [item])
        base_config["cargos_aceitos"] = ["artes"]
        mock_deps["db"].buscar_registro.return_value = {
            "id": 7, "estado_usuario": "ignorado", "fase": "edital_publicado",
            "data_fim_inscricao": _amanha(), "elegibilidade": None,
        }

        ConcursoBot(base_config).executar()

        mock_deps["db"].atualizar_concurso.assert_not_called()
        assert _cards(mock_deps) == []

    def test_chave_do_json_chega_ao_bot_no_mesmo_carregamento(
        self, mock_deps, base_config, mocker, monkeypatch
    ):
        """Do MONITOR_TARGETS_JSON ao card, com o loader de verdade no meio.

        Duas areas veem a mesma pagina de cargo e o mesmo concurso, de cargo
        que so uma delas aceita. Ninguem escreve o alvo a mao: o loader
        entrega `cargos_aceitos` de cada area e o bot de cada area usa o seu.
        """
        monkeypatch.setenv("MONITOR_TARGETS_JSON", json.dumps([
            {"area": "ARTES", "url": "https://e.com/artes", "chat_ids": ["1"],
             "pci_slugs": ["arte"], "cargos_aceitos": ["artes"]},
            {"area": "SOCIOLOGIA", "url": "https://e.com/soc", "chat_ids": ["2"],
             "pci_slugs": ["arte"]},
        ]))
        monkeypatch.delenv("TELEGRAM_TOKEN", raising=False)
        item = self._item_da_pagina_de_cargo([RECUSADA_POR_ARTES])
        self._montar_pagina_de_cargo(mock_deps, base_config, mocker, [item])
        alvos = load_monitor_targets(logging.getLogger("teste_filtro_de_cargo"))

        for alvo in alvos:
            # Como o main.py monta: a base da maquina mais o alvo da area.
            ConcursoBot({**base_config, **alvo}).executar()

        textos = self._cards_de_concurso(mock_deps)
        assert len(textos) == 1
        assert "NOVO CONCURSO - SOCIOLOGIA" in textos[0]
        gravacoes = [
            c.kwargs for c in mock_deps["db"].atualizar_concurso.call_args_list
        ]
        # A area ARTES viu o concurso primeiro; as duas gravaram a linha.
        assert len(gravacoes) == 2
        assert gravacoes[0]["elegibilidade"] == "filtrado"
        assert gravacoes[0]["motivo_filtro"] == self.RECUSA
        assert gravacoes[1].get("elegibilidade") is None

    @pytest.mark.parametrize(
        "cargos_aceitos, pelo_loader",
        [
            pytest.param(["中"], True, id="pelo-loader-isolado"),
            pytest.param(["artes", "中"], True, id="pelo-loader-misto"),
            pytest.param(["中"], False, id="direto-ao-bot"),
        ],
    )
    def test_cargos_aceitos_sem_palavra_nenhuma_nao_suprime_o_card(
        self, mock_deps, base_config, mocker, monkeypatch, caplog,
        cargos_aceitos, pelo_loader,
    ):
        """Item que e letra mas some no `normalizar_nome` nao silencia a area: o card sai.

        Pelo loader, o item invalida a chave e a area fica sem filtro, com
        aviso; escrito direto na config do bot, o proprio filtro nao monta
        filtro sem molde. Nos dois caminhos o concurso de cargo nomeado gera
        o card de hoje, sem linha de cargo, em vez de cair no filtro que
        recusa todo cargo calado.
        """
        if pelo_loader:
            monkeypatch.setenv("MONITOR_TARGETS_JSON", json.dumps([{
                "area": "TI", "display_name": "Tecnologia",
                "url": "https://e.com", "chat_ids": ["111"],
                "pci_mcp": True, "pci_mcp_cargos": ["arte"],
                "filtro_salarial": "ativo",
                "cargos_aceitos": cargos_aceitos,
            }]))
            monkeypatch.delenv("TELEGRAM_TOKEN", raising=False)
        item = _item_mcp(**LUIZ_ALVES_SC, cargos=[self.ACEITO])
        self._montar_mcp(mock_deps, base_config, mocker, [item], salarial="ativo")

        with caplog.at_level(logging.WARNING):
            if pelo_loader:
                (alvo,) = load_monitor_targets(logging.getLogger("teste_filtro_de_cargo"))
                ConcursoBot({**base_config, **alvo}).executar()
            else:
                base_config["cargos_aceitos"] = cargos_aceitos
                ConcursoBot(base_config).executar()

        textos = self._cards_de_concurso(mock_deps)
        assert len(textos) == 1
        assert textos[0] == self.CARD_NOVO.format(data=_amanha(), cargo="")
        avisos = [
            rec.getMessage() for rec in caplog.records
            if rec.levelno == logging.WARNING and "cargos_aceitos" in rec.getMessage()
        ]
        # Pelo loader o aviso sai; direto ao bot, o filtro e puro e nao avisa.
        assert len(avisos) == (1 if pelo_loader else 0)

    # Os cards de NOVO e de ATUALIZACAO, escritos a mao a partir do texto do
    # bot. `{data}` e o prazo que o item traz; `{cargo}` e a linha do cargo,
    # e vazia e o card de hoje, palavra por palavra.
    CARD_NOVO = (
        "<b>🆕 NOVO CONCURSO - Tecnologia</b>\n\n"
        "🏛 <b>Instituição:</b> Prefeitura de Luiz Alves - SC\n"
        "📝 <b>Status:</b> Prefeitura de Luiz Alves - SC abre concurso\n"
        "{cargo}"
        "📊 <b>Fase:</b> Inscrições abertas\n"
        "📅 <b>Inscrições até:</b> {data}\n\n"
        "🔗 <a href='https://www.pciconcursos.com.br/noticias/concurso-296100'>"
        "Clique aqui para ver os detalhes</a>"
    )
    CARD_ATUALIZACAO = (
        "<b>🔔 ATUALIZAÇÃO - Tecnologia: Prefeitura de Luiz Alves - SC</b>\n\n"
        "📈 <b>Edital publicado → Inscrições abertas</b>\n"
        "📅 <b>Inscrições até:</b> {data}\n\n"
        "📝 <b>Status:</b> Prefeitura de Luiz Alves - SC abre concurso\n"
        "{cargo}"
        "\n🔗 <a href='https://www.pciconcursos.com.br/noticias/concurso-296100'>"
        "Clique aqui para ver os detalhes</a>"
    )

    @pytest.mark.parametrize("caso", ["area-sem-a-chave", "lista-sem-nome", "gran"])
    def test_card_sem_filtro_sai_identico_ao_de_hoje(
        self, mock_deps, base_config, mocker, caso
    ):
        """Sem filtro na area, ou sem cargo na linha, o card e o de hoje, palavra por palavra.

        Area sem a chave nao despeja a lista no card (R-125): um concurso de
        41 cargos devolve ate 15 nomes. Lista sem nome passa pelo filtro e
        sai sem linha de cargo; o Gran, que nao informa cargo, idem.
        """
        card_do_gran = (
            "<b>🆕 NOVO CONCURSO - Tecnologia</b>\n\n"
            "🏛 <b>Instituição:</b> Concurso do Gran\n"
            "📝 <b>Status:</b> edital publicado\n"
            "📊 <b>Fase:</b> Inscrições abertas\n"
            "📅 <b>Inscrições até:</b> {data}\n\n"
            "🔗 <a href='https://example.com/gran'>Clique aqui para ver os detalhes</a>"
        )
        # De um caso para o outro mudam a chave da area, o que a porta trouxe
        # e o card esperado; o item da porta do MCP traz dois nomes, um que
        # `artes` aceitaria e outro que recusaria.
        montagem = {
            "area-sem-a-chave": (
                None,
                [_item_mcp(**LUIZ_ALVES_SC, cargos=["TECNICO EM ARTES PLASTICAS", "ARTESAO"])],
                self.CARD_NOVO,
            ),
            "lista-sem-nome": (["artes"], [_item_mcp(**LUIZ_ALVES_SC, cargos=[])], self.CARD_NOVO),
            "gran": (["artes"], [], card_do_gran),
        }
        aceitos, itens, card = montagem[caso]
        self._montar_mcp(mock_deps, base_config, mocker, itens, salarial="ativo")
        if aceitos is not None:
            base_config["cargos_aceitos"] = aceitos
        if caso == "gran":
            mock_deps["scraper"].capturar_concursos.return_value = ["<h3>bloco</h3>"]
            mock_deps["ai"].extrair_dados.return_value = {
                "ignorar": False, "nome": "Concurso do Gran",
                "status": "edital publicado", "link": "https://example.com/gran",
                "fase": "inscricoes_abertas", "data_fim_inscricao": _amanha(),
                "data_referencia": None,
            }

        ConcursoBot(base_config).executar()

        textos = self._cards_de_concurso(mock_deps)
        assert len(textos) == 1
        # Linha de cargo vazia: o card de hoje, palavra por palavra.
        assert textos[0] == card.format(data=_amanha(), cargo="")

    @pytest.mark.parametrize("caso", ["area-sem-a-chave", "lista-sem-nome", "gran"])
    def test_card_de_atualizacao_sem_filtro_sai_identico_ao_de_hoje(
        self, mock_deps, base_config, mocker, caso
    ):
        """Sem filtro na area, ou sem cargo na linha, o card de ATUALIZACAO e o de hoje.

        Os mesmos tres casos do card de NOVO, no card que tambem recebe a
        linha de cargo. Com a linha vazia, o Status e o link ficam colados
        como antes: `Status` mais quebra de linha, nada, e quebra de linha
        antes do link dao o espaco em branco de sempre, palavra por palavra.
        """
        card_do_gran = (
            "<b>🔔 ATUALIZAÇÃO - Tecnologia: Concurso do Gran</b>\n\n"
            "📈 <b>Edital publicado → Inscrições abertas</b>\n"
            "📅 <b>Inscrições até:</b> {data}\n\n"
            "📝 <b>Status:</b> edital publicado\n"
            "{cargo}"
            "\n🔗 <a href='https://example.com/gran'>Clique aqui para ver os detalhes</a>"
        )
        montagem = {
            "area-sem-a-chave": (
                None,
                [_item_mcp(**LUIZ_ALVES_SC, cargos=["TECNICO EM ARTES PLASTICAS", "ARTESAO"])],
                self.CARD_ATUALIZACAO,
            ),
            "lista-sem-nome": (
                ["artes"], [_item_mcp(**LUIZ_ALVES_SC, cargos=[])], self.CARD_ATUALIZACAO
            ),
            "gran": (["artes"], [], card_do_gran),
        }
        aceitos, itens, card = montagem[caso]
        self._montar_mcp(mock_deps, base_config, mocker, itens, salarial="ativo")
        if aceitos is not None:
            base_config["cargos_aceitos"] = aceitos
        if caso == "gran":
            mock_deps["scraper"].capturar_concursos.return_value = ["<h3>bloco</h3>"]
            mock_deps["ai"].extrair_dados.return_value = {
                "ignorar": False, "nome": "Concurso do Gran",
                "status": "edital publicado", "link": "https://example.com/gran",
                "fase": "inscricoes_abertas", "data_fim_inscricao": _amanha(),
                "data_referencia": None,
            }
        # A linha ja existe, vista por ultimo em `edital_publicado` e sem
        # prazo: a rodada traz fase mais avancada e prazo novo, transicao real.
        mock_deps["db"].buscar_registro.return_value = {
            "id": 7, "estado_usuario": "ativo", "fase": "edital_publicado",
            "data_fim_inscricao": None, "elegibilidade": "elegivel",
            "motivo_filtro": "sul",
        }

        ConcursoBot(base_config).executar()

        textos = self._cards_de_concurso(mock_deps)
        assert len(textos) == 1
        assert textos[0] == card.format(data=_amanha(), cargo="")

    @pytest.mark.parametrize(
        "cargos, linha",
        [
            pytest.param(
                ["TECNICO EM ARTES PLASTICAS", "ARTESAO", "PEB II - ARTES"],
                "🎯 <b>Cargos:</b> TECNICO EM ARTES PLASTICAS; PEB II - ARTES\n",
                id="so-os-que-passaram-na-ordem-da-porta",
            ),
            pytest.param(
                ["PEB II - ARTES"],
                "🎯 <b>Cargo:</b> PEB II - ARTES\n",
                id="um-cargo-no-singular",
            ),
            pytest.param(
                ["PROFESSOR DE EDUCAÇÃO & ARTES"],
                "🎯 <b>Cargo:</b> PROFESSOR DE EDUCAÇÃO &amp; ARTES\n",
                id="nome-escapado-para-o-html",
            ),
        ],
    )
    def test_card_nomeia_o_cargo_que_passou(
        self, mock_deps, base_config, mocker, cargos, linha
    ):
        """O card ganha uma linha so com os cargos que o filtro aceitou; o resto e o de sempre."""
        item = _item_mcp(**LUIZ_ALVES_SC, cargos=cargos)
        self._montar_mcp(mock_deps, base_config, mocker, [item], salarial="ativo")
        base_config["cargos_aceitos"] = ["artes"]

        ConcursoBot(base_config).executar()

        textos = self._cards_de_concurso(mock_deps)
        assert len(textos) == 1
        assert textos[0] == self.CARD_NOVO.format(data=_amanha(), cargo=linha)
        assert "ARTESAO" not in textos[0]

    def test_card_de_atualizacao_tambem_nomeia_o_cargo(
        self, mock_deps, base_config, mocker
    ):
        """O card de ATUALIZACAO, que tambem e card do concurso, nomeia o cargo aceito."""
        item = _item_mcp(**LUIZ_ALVES_SC, cargos=[self.ACEITO])
        self._montar_mcp(mock_deps, base_config, mocker, [item], salarial="ativo")
        base_config["cargos_aceitos"] = ["artes"]
        mock_deps["db"].buscar_registro.return_value = {
            "id": 7, "estado_usuario": "ativo", "fase": "edital_publicado",
            "data_fim_inscricao": None, "elegibilidade": "elegivel",
            "motivo_filtro": "sul",
        }

        ConcursoBot(base_config).executar()

        textos = self._cards_de_concurso(mock_deps)
        assert len(textos) == 1
        assert textos[0] == self.CARD_ATUALIZACAO.format(
            data=_amanha(),
            cargo="🎯 <b>Cargo:</b> PEB II - ARTES\n",
        )

    def test_filtro_nao_chama_llm_nem_rede(
        self, mock_deps, base_config, mocker, caplog
    ):
        """O filtro le a lista que ja chegou: rede e LLM estao bloqueadas e o card sai.

        Os dois dubles falham se forem chamados. Um filtro que precisasse de
        algum deles derrubaria a rodada (o bot marca `falhou`) e o card nao
        sairia com o cargo.
        """
        rede = mocker.patch(
            "requests.sessions.Session.request",
            side_effect=AssertionError("o filtro de cargo nao pode chamar a rede"),
        )
        mock_deps["ai"].extrair_dados.side_effect = AssertionError(
            "o filtro de cargo nao pode chamar a LLM"
        )
        item = _item_mcp(**LUIZ_ALVES_SC, cargos=[self.ACEITO, "ARTESAO"])
        self._montar_mcp(mock_deps, base_config, mocker, [item], salarial="ativo")
        base_config["cargos_aceitos"] = ["artes"]

        bot = ConcursoBot(base_config)
        bot.executar()

        assert bot.falhou is False
        textos = self._cards_de_concurso(mock_deps)
        assert len(textos) == 1
        assert "🎯 <b>Cargo:</b> PEB II - ARTES\n" in textos[0]
        rede.assert_not_called()


class TestFreioDeRenotificacao:
    """Rede de seguranca contra laco de notificacao (R-95 e R-96).

    Em 25/11/2026 um mesmo concurso recebeu 24 cards no dia, e ninguem percebeu
    por treze horas. O freio conta os cards por `id` do banco e por dia; no
    limite ele suspende o card e avisa uma unica vez. Nao apaga nada: a causa
    do laco e assunto de outro ticket.
    """

    _hoje = staticmethod(_dublar_o_dia)

    def test_concurso_para_de_notificar_depois_do_limite_do_dia(
        self, mock_deps, base_config
    ):
        _montar_laco(mock_deps, base_config, IFSP_EM_LACO)

        _rodar(base_config, rodadas=5)

        # Padrao conservador: 3 cards por concurso e por dia (SPEC-003, secao 4, item 3).
        assert [id_ for id_, _ in _cards(mock_deps)] == [7, 7, 7]

    def test_dois_cards_do_mesmo_concurso_na_mesma_rodada_contam(
        self, mock_deps, base_config
    ):
        """O laco de 25/11 dava dois cards por rodada: a contagem e por card.

        Contar por rodada deixaria passar seis cards antes de travar.
        """
        _montar_laco(mock_deps, base_config, IFSP_EM_LACO)
        # Dois blocos da pagina, dois editais do mesmo orgao, uma linha no banco.
        mock_deps["scraper"].capturar_concursos.return_value = [
            f"<h3>{IFSP}</h3>", f"<h3>{IFSP} (retificação)</h3>",
        ]
        mock_deps["ai"].extrair_dados.side_effect = None
        mock_deps["ai"].extrair_dados.return_value = IFSP_EM_LACO["item"]

        _rodar(base_config, rodadas=3)

        assert [id_ for id_, _ in _cards(mock_deps)] == [7, 7, 7]
        assert len(_alertas_de_freio(mock_deps)) == 1

    def test_freio_dispara_um_alerta_so_com_o_nome_e_a_contagem(
        self, mock_deps, base_config
    ):
        _montar_laco(mock_deps, base_config, IFSP_EM_LACO)

        _rodar(base_config, rodadas=6)    # tres passam; tres ficam retidos

        alertas = _alertas_de_freio(mock_deps)
        assert len(alertas) == 1
        assert f"<b>{IFSP}</b>" in alertas[0]
        assert "recebeu <b>3</b> cards hoje" in alertas[0]

    def test_freio_conta_por_id_e_nao_por_area(self, mock_deps, base_config):
        base_config["limite_cards_por_concurso_dia"] = 2
        _montar_laco(mock_deps, base_config, IFSP_EM_LACO, UNESP_EM_LACO)
        # Tres rodadas so do IFSP (o limite e 2); depois tres so do UNESP.
        mock_deps["scraper"].capturar_concursos.side_effect = (
            [[IFSP_EM_LACO["bloco"]]] * 3 + [[UNESP_EM_LACO["bloco"]]] * 3
        )

        _rodar(base_config, rodadas=6)

        # O UNESP comeca do zero: o freio de um nao cala o outro, na mesma area.
        assert [id_ for id_, _ in _cards(mock_deps)] == [7, 7, 9, 9]
        alertas = _alertas_de_freio(mock_deps)
        assert len(alertas) == 2
        assert f"<b>{IFSP}</b>" in alertas[0] and UNESP not in alertas[0]
        assert f"<b>{UNESP}</b>" in alertas[1] and IFSP not in alertas[1]

    def test_concurso_dentro_do_limite_notifica_como_hoje(self, mock_deps, base_config):
        """Guarda: abaixo do limite o card sai igual, e nada mais acontece."""
        base_config["limite_cards_por_concurso_dia"] = 3
        _montar_laco(mock_deps, base_config, IFSP_EM_LACO)

        _rodar(base_config, rodadas=2)

        assert _cards(mock_deps) == [(7, CARD_DO_IFSP), (7, CARD_DO_IFSP)]
        assert _alertas_de_freio(mock_deps) == []

    def test_contagem_do_freio_vira_o_dia(self, mock_deps, base_config, mocker):
        _montar_laco(mock_deps, base_config, IFSP_EM_LACO)

        self._hoje(mocker, date(2026, 11, 25))
        _rodar(base_config, rodadas=4)
        self._hoje(mocker, date(2026, 11, 26))
        _rodar(base_config, rodadas=4)

        # Dia novo, contagem zerada, como os marcadores de alerta: tres cards e
        # um aviso em cada dia.
        assert [id_ for id_, _ in _cards(mock_deps)] == [7, 7, 7, 7, 7, 7]
        assert len(_alertas_de_freio(mock_deps)) == 2

    def _extracao_termina_nos_dias(self, mocker, mock_deps, *dias: date):
        """Uma rodada com um bloco por dia de `dias`, todos do IFSP.

        A extracao de cada bloco termina no dia indicado, e o relogio dublado
        e levado ate ali: e a rodada que comeca antes da meia-noite e a
        atravessa entre um bloco e outro. Devolve o relogio, para mudar o dia
        entre uma rodada e outra.
        """
        relogio = _relogio_da_rodada(mocker, dias[0])
        fim_de_cada_extracao = iter(dias)
        mock_deps["scraper"].capturar_concursos.return_value = (
            [IFSP_EM_LACO["bloco"]] * len(dias)
        )

        def extrair(_bloco):
            relogio.dia = next(fim_de_cada_extracao)
            return IFSP_EM_LACO["item"]

        mock_deps["ai"].extrair_dados.side_effect = extrair
        return relogio

    def _envio_termina_nos_dias(self, mock_deps, relogio, *dias: date):
        """Cada envio de card e aceito e termina no dia indicado."""
        fim_de_cada_envio = iter(dias)

        def enviar(_id, _mensagem):
            relogio.dia = next(fim_de_cada_envio)
            return True

        mock_deps["notifier"].notificar_concurso.side_effect = enviar

    def test_rodada_que_atravessa_a_meia_noite_conta_o_card_no_dia_novo(
        self, mock_deps, base_config, mocker, caplog
    ):
        """O dia do freio e o de cada card, nao o do comeco da rodada.

        O catch-up roda de hora em hora, entao existe rodada que comeca as
        23h5x. Se ela atravessa a meia-noite, o concurso que ja recebeu o
        limite ontem ficaria retido hoje, dia em que ele ainda nao recebeu
        card nenhum: o contrario do que o freio existe para fazer.
        """
        _montar_laco(mock_deps, base_config, IFSP_EM_LACO)
        self._extracao_termina_nos_dias(
            mocker, mock_deps,
            date(2026, 11, 25), date(2026, 11, 25), date(2026, 11, 25),
            date(2026, 11, 26),
        )

        with caplog.at_level("WARNING", logger="ConcursoBot"):
            ConcursoBot(base_config).executar()

        # Tres cards no dia 25 e um no dia 26, que comeca do zero: sem freio.
        assert [id_ for id_, _ in _cards(mock_deps)] == [7, 7, 7, 7]
        assert _alertas_de_freio(mock_deps) == []
        assert _logs_do_freio(caplog) == []

    def test_card_depois_da_meia_noite_e_contado_e_gravado_no_dia_novo(
        self, mock_deps, base_config, mocker, caplog
    ):
        """O card que sai depois da virada e do dia novo, na conta e no marcador.

        Seguir contando no dia velho faria o aviso somar os dois dias e
        gravaria os cards de hoje sob ontem: a rodada seguinte, ja no dia
        novo, nao encontraria a contagem de hoje.
        """
        _montar_laco(mock_deps, base_config, IFSP_EM_LACO)
        relogio = self._extracao_termina_nos_dias(
            mocker, mock_deps,
            date(2026, 11, 25), date(2026, 11, 25),
            date(2026, 11, 26), date(2026, 11, 26),
            date(2026, 11, 26), date(2026, 11, 26),
        )

        with caplog.at_level("WARNING", logger="ConcursoBot"):
            ConcursoBot(base_config).executar()

        # Dois no dia 25 e tres no dia 26; o sexto bloco e o quarto do dia 26.
        assert [id_ for id_, _ in _cards(mock_deps)] == [7, 7, 7, 7, 7]
        # O log e o aviso falam do dia de agora: tres, e nao os cinco da rodada.
        assert _logs_do_freio(caplog) == [
            f"🛑 [FREIO] {IFSP}: 3 cards hoje, o limite do dia (3); card retido."
        ]
        alertas = _alertas_de_freio(mock_deps)
        assert len(alertas) == 1
        assert "recebeu <b>3</b> cards hoje" in alertas[0]

        # Os tres do dia 26 estao gravados no dia 26: a rodada seguinte, ainda
        # no dia 26, encontra o concurso no limite e nao repete o aviso...
        _montar_laco(mock_deps, base_config, IFSP_EM_LACO)
        _rodar(base_config, rodadas=1)
        assert len(_cards(mock_deps)) == 5
        assert len(_alertas_de_freio(mock_deps)) == 1

        # ... e no dia 27 ele comeca do zero.
        relogio.dia = date(2026, 11, 27)
        _rodar(base_config, rodadas=1)
        assert len(_cards(mock_deps)) == 6

    def test_meia_noite_no_meio_do_envio_deixa_o_card_no_dia_em_que_foi_decidido(
        self, mock_deps, base_config, mocker, caplog
    ):
        """O corte e a gravacao de um card olham o mesmo instante.

        O freio deixou o terceiro card do dia 25 passar olhando a conta do
        dia 25. Se o envio dele termina depois da meia-noite, ele continua
        do dia 25: grava-lo no dia 26 faria o aviso dizer que o concurso
        recebeu tres cards hoje tendo recebido um, e o prenderia o dia inteiro.
        """
        _montar_laco(mock_deps, base_config, IFSP_EM_LACO)
        relogio = self._extracao_termina_nos_dias(
            mocker, mock_deps,
            date(2026, 11, 25), date(2026, 11, 25), date(2026, 11, 25),
            date(2026, 11, 26), date(2026, 11, 26),
            date(2026, 11, 26), date(2026, 11, 26),
        )
        # O envio do terceiro card comeca antes da meia-noite e termina depois.
        self._envio_termina_nos_dias(
            mock_deps, relogio,
            date(2026, 11, 25), date(2026, 11, 25), date(2026, 11, 26),
            date(2026, 11, 26), date(2026, 11, 26), date(2026, 11, 26),
        )

        with caplog.at_level("WARNING", logger="ConcursoBot"):
            ConcursoBot(base_config).executar()

        # O card que atravessou a meia-noite e do dia 25. O dia 26 comeca do
        # zero: recebe tres, e so o quarto dele fica retido.
        assert [id_ for id_, _ in _cards(mock_deps)] == [7, 7, 7, 7, 7, 7]
        assert _logs_do_freio(caplog) == [
            f"🛑 [FREIO] {IFSP}: 3 cards hoje, o limite do dia (3); card retido."
        ]

    @pytest.mark.parametrize("invalido", [0, -1, 2.5, True, "muitos", "", None, [3]])
    def test_limite_invalido_na_config_cai_no_padrao(
        self, mock_deps, base_config, invalido
    ):
        base_config["limite_cards_por_concurso_dia"] = invalido
        _montar_laco(mock_deps, base_config, IFSP_EM_LACO)

        _rodar(base_config, rodadas=5)

        # Config quebrada nunca desliga o freio: cai no padrao conservador.
        assert [id_ for id_, _ in _cards(mock_deps)] == [7, 7, 7]

    @pytest.mark.parametrize("caminho", ["novo", "atualizacao"])
    def test_card_suprimido_nao_conta_no_freio(
        self, mock_deps, base_config, caminho
    ):
        """R-102 com R-95: card que nao saiu nao notificou ninguem, nao conta.

        Tres rodadas com a escrita falhando, e o card retido. Se o freio
        contasse esses cards, ele travaria na primeira rodada boa e o aviso
        mentiria, dizendo que tres cards tinham saido.
        """
        _montar_laco(mock_deps, base_config, IFSP_EM_LACO)
        if caminho == "novo":
            mock_deps["db"].buscar_registro.side_effect = None
            mock_deps["db"].buscar_registro.return_value = None
        mock_deps["db"].atualizar_concurso.side_effect = None
        mock_deps["db"].atualizar_concurso.return_value = 0

        _rodar(base_config, rodadas=3)
        assert _cards(mock_deps) == []

        mock_deps["db"].atualizar_concurso.return_value = 7
        _rodar(base_config, rodadas=4)

        # Os tres cards que saem cabem no limite; o quarto fica retido, e o
        # aviso diz a verdade: tres sairam.
        assert [id_ for id_, _ in _cards(mock_deps)] == [7, 7, 7]
        alertas = _alertas_de_freio(mock_deps)
        assert len(alertas) == 1
        assert "recebeu <b>3</b> cards hoje" in alertas[0]

    def test_card_que_o_telegram_recusou_nao_conta_no_freio(
        self, mock_deps, base_config
    ):
        """So conta o card que chegou.

        Telegram fora por algumas rodadas nao pode ligar o freio: ninguem
        recebeu nada, e o aviso do freio tambem nao sairia, com o Telegram
        ainda fora. Nao entregue, nao conta, e a rodada seguinte tenta de novo.
        """
        _montar_laco(mock_deps, base_config, IFSP_EM_LACO)

        mock_deps["notifier"].notificar_concurso.return_value = False
        _rodar(base_config, rodadas=3)      # o Telegram recusa os tres primeiros
        mock_deps["notifier"].notificar_concurso.return_value = True
        _rodar(base_config, rodadas=4)      # tres chegam; o quarto fica retido

        # Tres tentativas recusadas e tres cards entregues: so os tres contam.
        assert [id_ for id_, _ in _cards(mock_deps)] == [7, 7, 7, 7, 7, 7]
        alertas = _alertas_de_freio(mock_deps)
        assert len(alertas) == 1
        assert "recebeu <b>3</b> cards hoje" in alertas[0]


# ---------------------------------------------------------------------------
# Alerta que nao foi entregue nao conta como entregue (SPEC-003, secao 3.4: R-103)
# ---------------------------------------------------------------------------
#
# Todo alerta do bot sai por `_alerta_uma_vez_por_dia`, que gravava o marcador
# do dia logo depois de chamar o envio, sem olhar o resultado: uma recusa do
# Telegram apagava o alerta daquele dia inteiro, em silencio. O marcador so
# pode ser gravado depois de o envio dar certo.
#
# Oraculo: o que chega ao Telegram, contado do lado de la por um duble da
# fronteira; relogio dublado, para o "mesmo dia" ser um dia de verdade.

# O dia do laco de 25/11/2026 e o seguinte.
DIA_DO_LACO = date(2026, 11, 25)
DIA_DEPOIS_DO_LACO = date(2026, 11, 26)


class TelegramDuble:
    """Duble da fronteira do Telegram, do lado de la.

    Recusa as primeiras `recusas` tentativas do alerta (zero: entrega tudo);
    o que nao e o alerta em questao passa na hora. Conta o que o bot tentou
    mandar e o que chegou: tentativa recusada nao chegou a ninguem.
    """

    def __init__(self, alerta: str, recusas: int = 0):
        self.alerta = alerta
        self.recusas = recusas
        self.tentativas = 0
        self.entregues = 0

    def __call__(self, mensagem: str, *_, **__) -> bool:
        if self.alerta not in mensagem:
            return True
        self.tentativas += 1
        if self.recusas > 0:
            self.recusas -= 1
            return False
        self.entregues += 1
        return True


def _rodada_sem_novidade(mock_deps) -> None:
    """Rodada quieta: a pagina traz um concurso ja conhecido, que nao gera card."""
    mock_deps["scraper"].capturar_concursos.return_value = ["<h3>b</h3>"]
    mock_deps["ai"].extrair_dados.return_value = {
        "ignorar": False, "nome": "Orgao", "status": "s",
        "link": "https://example.com/x", "fase": "previsto",
        "data_fim_inscricao": None, "data_referencia": None,
    }
    mock_deps["db"].buscar_registro.return_value = {
        "id": 1, "fase": "previsto", "estado_usuario": "ativo",
        "data_fim_inscricao": None, "nome": "Orgao",
    }


def _heartbeat(mock_deps, base_config, mocker) -> None:
    """Rodada quieta de verdade: nada novo, e o heartbeat de sempre no fim."""
    _rodada_sem_novidade(mock_deps)


def _varredura_cega(mock_deps, base_config, mocker) -> None:
    """A pagina nao devolve bloco nenhum e nao ha outra porta ligada."""
    mock_deps["scraper"].capturar_concursos.return_value = []


def _varredura_incompleta(mock_deps, base_config, mocker) -> None:
    """A LLM perde a pagina inteira na extracao."""
    mock_deps["scraper"].capturar_concursos.return_value = ["<h3>bloco</h3>"] * 10
    mock_deps["ai"].extrair_dados.return_value = {"ignorar": True, "erro": True}


def _rodada_que_morre(mock_deps, base_config, mocker) -> None:
    mock_deps["scraper"].capturar_concursos.side_effect = RuntimeError("site fora")


def _credencial_da_llm(mock_deps, base_config, mocker) -> None:
    mock_deps["scraper"].capturar_concursos.return_value = ["<h3>a</h3>", "<h3>b</h3>"]
    mock_deps["ai"].extrair_dados.return_value = {"ignorar": True, "erro": True}
    mock_deps["ai"].falha_autenticacao = "claude -p sem autenticacao: OAuth expirado"


def _cota_da_llm(mock_deps, base_config, mocker) -> None:
    mock_deps["scraper"].capturar_concursos.return_value = ["<h3>a</h3>", "<h3>b</h3>"]
    mock_deps["ai"].extrair_dados.return_value = {"ignorar": True, "erro": True}
    mock_deps["ai"].cota_volta_em = datetime(2026, 11, 26, 8, 11, 28)


def _fonte_parada(mock_deps, base_config, mocker) -> None:
    """O agregado parece um dia normal, mas o Gran esta congelado ha 89 dias."""
    _rodada_sem_novidade(mock_deps)
    mocker.patch(
        "src.core.bot.saude_fontes.avaliar",
        return_value=saude_fontes.Diagnostico("gran", 45, 89, vazia=False, parada=True),
    )


def _colisao_de_identidade(mock_deps, base_config, mocker) -> None:
    """O banco acusa, em toda rodada, uma escrita que bateu na unicidade."""
    _rodada_sem_novidade(mock_deps)
    mock_deps["db"].colisoes_de_identidade = [
        {"area": "TI", "nome": "Prefeitura de Gaspar - SC", "pci_id": "296001"},
    ]


def _freio_de_renotificacao(mock_deps, base_config, mocker) -> None:
    """O IFSP preso no laco de 25/11/2026: o quarto card do dia fica retido."""
    _montar_laco(mock_deps, base_config, IFSP_EM_LACO)


# Um caso por chamada do `_alerta_uma_vez_por_dia`: a causa que provoca o
# alerta, um trecho do texto que o usuario le e quantas rodadas a causa leva
# para o alerta ser tentado pela primeira vez. Nos alertas do R-103 a causa
# esta la desde a primeira rodada; no freio, tres cards passam antes de o
# quarto ficar retido.
ALERTAS_QUE_NAO_SE_REPETEM_NO_DIA = [
    pytest.param(_varredura_cega, "Não consegui extrair nenhum concurso", 1,
                 id="varredura_cega"),
    pytest.param(_varredura_incompleta, "Varredura incompleta", 1,
                 id="varredura_incompleta"),
    pytest.param(_rodada_que_morre, "Falha na varredura", 1, id="excecao"),
    pytest.param(_credencial_da_llm, "IA sem acesso", 1, id="credencial"),
    pytest.param(_cota_da_llm, "Cota da IA esgotada", 1, id="cota"),
    pytest.param(_fonte_parada, "Fonte parada", 1, id="fonte_doente"),
    pytest.param(_colisao_de_identidade, "Colisão de identidade", 1,
                 id="colisao_de_identidade"),
    pytest.param(_heartbeat, "Varredura Concluída", 1, id="heartbeat"),
    pytest.param(_freio_de_renotificacao, TITULO_DO_FREIO, 4, id="freio"),
]


class TestAlertaNaoEntregueNaoContaComoEntregue:
    """R-103: o marcador de "uma vez por dia" so e gravado depois da entrega.

    Ate aqui o marcador era gravado logo depois da chamada de envio, sem olhar
    o resultado. Uma recusa do Telegram apagava o alerta daquele dia inteiro,
    e aviso que pode se perder e silencio: um freio cujo aviso nao chegou
    trava os cards sem ninguem saber por que.
    """

    _hoje = staticmethod(_dublar_o_dia)

    @pytest.mark.parametrize(
        "provocar, trecho, rodadas_ate_o_alerta", ALERTAS_QUE_NAO_SE_REPETEM_NO_DIA
    )
    def test_alerta_recusado_pelo_telegram_tenta_de_novo_na_rodada_seguinte(
        self, mock_deps, base_config, mocker, provocar, trecho, rodadas_ate_o_alerta
    ):
        """Primeiro envio recusado; a rodada seguinte do mesmo dia entrega."""
        provocar(mock_deps, base_config, mocker)
        telegram = TelegramDuble(trecho, recusas=1)
        mock_deps["notifier"].notificar.side_effect = telegram
        self._hoje(mocker, DIA_DO_LACO)

        # O Telegram recusa a primeira tentativa do alerta.
        _rodar(base_config, rodadas=rodadas_ate_o_alerta)
        assert (telegram.tentativas, telegram.entregues) == (1, 0)

        # Nao entregue, nao marca: a rodada seguinte, no mesmo dia, tenta de
        # novo, e agora entrega.
        _rodar(base_config, rodadas=1)
        assert (telegram.tentativas, telegram.entregues) == (2, 1)

        # So entao, com o alerta entregue, ele para de repetir.
        _rodar(base_config, rodadas=2)
        assert (telegram.tentativas, telegram.entregues) == (2, 1)

    @pytest.mark.parametrize(
        "provocar, trecho, rodadas_ate_o_alerta", ALERTAS_QUE_NAO_SE_REPETEM_NO_DIA
    )
    def test_alerta_entregue_nao_repete_no_mesmo_dia(
        self, mock_deps, base_config, mocker, provocar, trecho, rodadas_ate_o_alerta
    ):
        """Guarda: quando o envio da certo, o comportamento e o de sempre.

        Um alerta por dia enquanto a causa persiste, e de novo no dia seguinte.
        """
        provocar(mock_deps, base_config, mocker)
        telegram = TelegramDuble(trecho)
        mock_deps["notifier"].notificar.side_effect = telegram

        self._hoje(mocker, DIA_DO_LACO)
        _rodar(base_config, rodadas=rodadas_ate_o_alerta + 2)
        assert (telegram.tentativas, telegram.entregues) == (1, 1)

        self._hoje(mocker, DIA_DEPOIS_DO_LACO)
        _rodar(base_config, rodadas=rodadas_ate_o_alerta + 1)
        assert (telegram.tentativas, telegram.entregues) == (2, 2)

    @pytest.mark.parametrize(
        "config_do_telegram",
        [
            pytest.param({"token": ""}, id="sem_token"),
            pytest.param({"chat_id": None, "chat_ids": []}, id="sem_chat"),
        ],
    )
    def test_telegram_nao_configurado_nao_grava_marcador_e_nao_manda_nada(
        self, mock_deps, base_config, mocker, config_do_telegram
    ):
        """Guarda: sem token ou sem chat, nada sai, nada fica marcado e falha.

        O Telegram nao configurado recusa todo envio, e envio recusado nao
        grava o marcador do dia (R-103). Entao, num dia quieto, as rodadas
        tentam o heartbeat de novo e nenhuma entrega: nao sai mensagem,
        ninguem marca o dia e todas ficam `falhou`. E o efeito aceito de o
        notifier nao distinguir "recusado" de "nao configurado": nessa
        configuracao o bot nao avisa nada de qualquer jeito. A guarda impede
        que isso mude sem alguem decidir.
        """
        # O notifier e o de verdade: quem recusa por nao estar configurado e
        # o `TelegramNotifier`, e o duble do `mock_deps` entregaria tudo.
        mocker.patch("src.core.bot.TelegramNotifier", TelegramNotifier)
        # A fronteira do Telegram, observada dos dois lados: o que o bot
        # entregou ao notifier e o que chegou a API.
        tentativas = mocker.spy(TelegramNotifier, "notificar")
        post = mocker.patch("src.notifiers.telegram.requests.post")
        _heartbeat(mock_deps, base_config, mocker)
        base_config.update(config_do_telegram)
        self._hoje(mocker, DIA_DO_LACO)

        # Uma rodada por bot, como o cron faz (ver `_rodar`); o `falhou` e
        # lido no bot de cada rodada.
        falhou_por_rodada = []
        for _ in range(2):
            bot = ConcursoBot(base_config)
            bot.executar()
            falhou_por_rodada.append(bot.falhou)

        # Nenhuma mensagem chegou ao Telegram...
        post.assert_not_called()
        # ...mas as duas rodadas tentaram: se a primeira tivesse gravado o
        # marcador, a segunda nem tentaria.
        assert tentativas.call_count == 2
        # E as duas ficam marcadas como falha.
        assert falhou_por_rodada == [True, True]
