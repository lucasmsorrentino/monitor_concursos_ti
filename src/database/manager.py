"""Persistencia SQLite para o monitor de concursos.

Schema v8 (atual):
    editais(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        area TEXT NOT NULL,
        nome TEXT NOT NULL,
        status TEXT NOT NULL,
        link TEXT,
        data_fim_inscricao TEXT,       -- ISO YYYY-MM-DD ou NULL
        status_hash TEXT,              -- fingerprint do status (legado; ver fase)
        fase TEXT,                     -- fase do concurso (vocabulario controlado)
        estado_usuario TEXT NOT NULL DEFAULT 'ativo',  -- ativo|ignorado|seguindo
        fonte TEXT,                    -- 'gran' | 'pci'  (v5)
        pci_id TEXT,                   -- id da noticia no PCI, chave canonica (v5)
        uf TEXT,                       -- sigla da UF do orgao (v6)
        regiao TEXT,                   -- Sul | NACIONAL | ... (v6)
        esfera TEXT,                   -- federal|estadual|distrital|municipal|conselho_profissional (v6)
        cargos_total INTEGER,          -- quantos cargos o edital inteiro tem (v6)
        salario_teto REAL,             -- teto do concurso, o maior salario do edital (v6)
        elegibilidade TEXT,            -- decisao do bot: 'filtrado' | 'elegivel' | NULL = pre-v6 (v6)
        motivo_filtro TEXT,            -- motivo do corte, conjunto fechado (v6)
        cargos TEXT,                   -- nomes de cargo que a porta devolveu (v8); tres estados
        ultima_atualizacao TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    UNIQUE INDEX idx_editais_identidade ON editais(area, nome, COALESCE(pci_id, ''))
    INDEX idx_editais_pci ON editais(area, pci_id)

Historico de migracoes:
    v1: PK em `nome` apenas (modo single-area).
    v2: PK composta `(area, nome)` — linhas v1 taggueadas como `TI`.
    v3: adiciona `id AUTOINCREMENT` (necessario para callback_data do Telegram),
        `data_fim_inscricao`, `status_hash`, `estado_usuario`.
        `(area, nome)` mantem uniqueness via UNIQUE constraint.
    v4: adiciona `fase` (vocabulario controlado). A deteccao de mudanca passa a
        comparar fase + data_fim_inscricao em vez do hash do texto livre, que
        variava a cada reescrita da LLM e gerava falsos positivos. Linhas
        legadas (fase NULL) sao backfilled silenciosamente na 1a varredura.
    v5: adiciona `fonte` e `pci_id`, quando o PCI Concursos entrou como segunda
        fonte ao lado do blog do Gran. Linhas anteriores sao backfilled com
        fonte='gran', que e de fato a unica origem que existia ate entao.
    v6: adiciona `uf`, `regiao`, `esfera`, `cargos_total`, `salario_teto`,
        `elegibilidade` e `motivo_filtro`. Aditiva e SEM backfill: linha
        anterior ao v6 fica com `elegibilidade` NULL e conta como elegivel —
        ja foi notificada, nao se renotifica, nao se reavalia e nao se apaga.
    v7: a unicidade sai do UNIQUE(area, nome) de tabela para o indice unico
        (area, nome, COALESCE(pci_id, '')), para que dois editais do mesmo
        orgao na mesma area coexistam. Unica migracao que recria a tabela
        (decisao do dono, ADR-0005): uma transacao, todas as colunas copiadas
        com o `id`, `sqlite_sequence` preservado, nenhuma linha apagada,
        fundida ou dividida. O COALESCE mantem barrado o nome repetido entre
        linhas sem `pci_id` (Gran e portas de HTML).
    v8: adiciona `cargos`, os nomes de cargo que a porta do PCI devolveu, na
        ordem em que vieram (SPEC-005, R-121). Aditiva e SEM backfill, como o
        v6: linha anterior fica com NULL e nao se renotifica, nao se reavalia
        e nao se apaga. A coluna guarda texto e distingue tres estados: NULL
        e ausencia («a porta nao informou»); `[]` e a porta informou e nao
        havia nenhum cargo; o resto e uma lista JSON de nomes. Quem le pela
        interface (`buscar_registro`) recebe a lista ou `None`, nunca o
        texto. Nesta versao so o encanamento: nada filtra nem mostra cargo.

Ordem de identidade (do mais forte pro mais fraco, ADR-0005):
    1. `pci_id` — id da noticia no PCI, estavel entre rodadas.
    2. link especifico (diferente da URL-indice do scraper).
    3. `(area, nome)` COLLATE NOCASE.
    4. `mesma_entidade` sobre os tokens do nome — e o unico passo que cruza
       fontes, porque Gran e PCI escrevem o mesmo orgao de formas diferentes
       ("Prefeitura de Ponta Grossa - PR" x "Concurso Prefeitura Ponta Grossa").

A chave canonica que discorda vence o nome: item com `pci_id` so casa nos
passos 2 a 4 com linha SEM `pci_id` (e a rechaveia); linha com outro `pci_id`
e outro edital, ainda que do mesmo orgao e com o mesmo nome. Item sem
`pci_id` segue a ordem acima sem restricao. `pci_id` vazio conta como nulo em
toda parte (busca, escrita, indice) e e gravado como NULL.

Na troca de nome, a regra e a tabela de decisao da ADR-0005 (SPEC-003,
R-100), executada por `_decidir_nome` sobre o dicionario de casos
`_VEREDITO_DO_CONFLITO`. Quando nenhuma outra linha da area tem o nome novo
(sem diferenca de caixa), ele vence e nada se funde. Quando ha linhas com
ele, elas se fundem na linha casada so se sao o mesmo orgao (pela
`mesma_entidade`, com o veto do numero: dois nomes com numeros isolados
diferentes, como "TRF 2" e "TRF_6", nao fundem; o numero isolado sai da
mesma normalizacao da entidade, `normalizar_nome`) e as chaves nao discordam
nem da chave efetiva do item nem entre si; so entao o nome novo vence. Em
qualquer outro caso nada se funde, a linha mantem o nome atual e o conflito
e logado como `COLISAO DE NOME`, com o motivo. Invariante: o nome novo nunca fica ao lado de um conflito
que nao foi fundido. A fusao (`_fundir_na_casada`) preserva a estrela pela
prioridade, a fase mais avancada e o que falta a linha casada, o nome e a
chave finais entram no mesmo UPDATE, e o `Fundido` so vai para o log depois
do commit, inclusive quando quem falha e o proprio commit. Nenhum outro
caminho apaga linha.
Escrita que, mesmo assim, bate na unicidade e logada como
`COLISAO DE IDENTIDADE` (R-86) e entra em `colisoes_de_identidade`, a lista
que o bot le no fim da rodada para levar a colisao ao alerta do dia (R-97).
O bot zera a lista no comeco de cada rodada. Nunca engolida.
O log nomeado sai para todo `sqlite3.IntegrityError`, que o SQLite levanta
tambem por NOT NULL, CHECK e gatilho; a lista e mais estreita que o log: so
entra a escrita que o proprio erro acusa como violacao de unicidade, porque
o alerta fala de duplicidade de identidade.

A decisao de identidade e a escrita que dela decorre acontecem na mesma
transacao, e ela pede o cadeado de escrita ANTES da busca (`BEGIN IMMEDIATE`,
R-98). Entre a busca e o UPDATE nao ha janela para outra conexao: quem chega
nesse meio espera (ate `timeout`, 10 s) e so busca depois do commit, e a
busca dela ve a chave que esta conexao gravou. Sem isso, a busca lia uma
linha sem chave, outra conexao a rechaveava, e o UPDATE gravava pelo id ja
escolhido pisando na chave que o outro acabou de por na linha. E garantia
para o segundo escritor (servico residente do Telegram, varredura com
thread, outro processo no mesmo arquivo); hoje ha um escritor so, por
construcao. O cadeado e da conexao: conexao compartilhada entre threads nao
e esse caso. A janela que produzia a colisao de identidade (linha gravada
por outro escritor entre a busca e a escrita) fechou com ela; o log e a
lista ficam como guarda.
A transacao e sempre deste metodo. Se a conexao ja esta em transacao que
ele nao abriu, ele recusa: loga `TRANSACAO JA ABERTA`, com area, nome,
`pci_id` e link, devolve 0 e nao grava nada; a transacao do chamador segue
dele, com o trabalho pendente intacto. E que a API do `sqlite3` nao
distingue a transacao deferred que ja pegou o cadeado de escrita da que nao
pegou (`in_transaction` e True nas duas), e supor que a de fora protege
deixava a busca correr sem o cadeado. Chamador que um dia precise de
transacao propria em volta desta escrita resolve primeiro como o metodo vai
reconhecer uma transacao protegida: hoje ele nao reconhece nenhuma.
Quem espera o cadeado alem da espera falha com `BANCO BLOQUEADO` no log,
com o nome, o `pci_id` e o link da linha que ficou sem gravar: bloqueio tem
nome proprio e nao se confunde com falha de disco nem com colisao. Fica
fora de `colisoes_de_identidade`, porque nao e duplicidade.

Preservar o `id` importa: ele vai no `callback_data` dos botoes do Telegram,
entao trocar de id invalida os botoes de mensagens ja enviadas.
"""
import json
import logging
import os
import sqlite3
from dataclasses import dataclass

from src.utils.fases import fase_mais_avancada
from src.utils.text import mesma_entidade, normalizar_nome

_ESTADOS_VALIDOS = ("ativo", "ignorado", "seguindo")

# Prioridade do estado do usuario numa fusao: a marca feita a mao vence.
_PRIORIDADE_ESTADO = {"ativo": 0, "ignorado": 1, "seguindo": 2}

# Unicidade da tabela editais desde o v7: (area, nome, COALESCE(pci_id, '')).
_INDICE_IDENTIDADE = "idx_editais_identidade"

# Mensagem com que o SQLite relata toda escrita recusada por unicidade, em
# indice unico ou em chave primaria. E a evidencia que separa a colisao de
# identidade das outras causas que chegam na mesma `sqlite3.IntegrityError`
# (NOT NULL, CHECK, tipo errado, `RAISE` de gatilho). Vem da mensagem e nao do
# codigo do erro (`sqlite_errorcode`), que o modulo `sqlite3` so expoe a partir
# do Python 3.11, e o projeto suporta o 3.10. O SQLite nao traduz a mensagem.
_MENSAGEM_DE_UNICIDADE = "UNIQUE constraint failed"

# O que o SQLite diz quando outro escritor segura o banco por mais tempo do
# que a conexao espera (`timeout`, 10 s). Chega em `sqlite3.OperationalError`,
# que e tambem a classe de "attempt to write a readonly database" (disco com
# problema) e de outros erros de execucao: por isso a assinatura esta na
# mensagem, e nao na classe. Bloqueio tem nome proprio no log (R-98) e nao
# entra em `colisoes_de_identidade`: nao e duplicidade, e o alerta do dia
# fala de duplicidade (ADR-0005).
_MENSAGENS_DE_BLOQUEIO = ("locked", "busy")

# O criterio unico de nulidade do `pci_id`: nulo e so NULL ou ''. Qualquer
# outro valor, mesmo so de espacos, e chave. Ele tem uma forma em Python
# (`_pci_id_ou_none`) e uma em SQL (`_PCI_ID_SQL`), e o indice de unicidade
# (`COALESCE(pci_id, '')`) e a imagem dele. As tres tem de concordar em todo
# valor: quando uma camada le um valor como ausente e a outra como presente, o
# que uma autoriza a outra barra, e uma chave canonica valida se perde (foi o
# que aconteceu com a fusao, antes de ela sair). Nao acrescente `strip()` so
# num lado.
_PCI_ID_SQL = "NULLIF(pci_id, '')"


# Desempate de toda busca de identidade: quando mais de uma linha da area casa,
# vence a de menor id. A linha mais antiga e a de historia mais longa, e por
# isso a que provavelmente carrega a estrela do Lucas. E, sobretudo, o
# resultado fica explicito: sem ORDER BY, a "primeira linha" e a primeira do
# indice que o planejador escolheu, e trocar de indice (como a migracao do v7
# fez) muda em silencio o edital que recebe a escrita. O banco de producao nao
# tem empate hoje (medido em 26/11/2026); a regra e garantia, nao
# compatibilidade. Nao tire.
_DESEMPATE = " ORDER BY id"


# A decisao de identidade e a escrita que dela decorre acontecem numa
# transacao so, e ela pede o cadeado de escrita ANTES da busca (SPEC-003,
# R-98). `BEGIN` simples (deferred) nao serve: so pedia o cadeado na primeira
# escrita, e a busca lia um estado que outra conexao podia trocar dali ate o
# UPDATE, que gravava pelo id ja escolhido sem rever a chave que o outro
# acabou de por na linha. IMMEDIATE pega o cadeado na abertura: o outro
# escritor espera (ate `timeout`) e a busca desta conexao ve o que ela gravou.
_BEGIN_PROTEGIDO = "BEGIN IMMEDIATE"


def _pci_id_ou_none(valor: str | None) -> str | None:
    """`pci_id` nulo (None ou '') vira None; qualquer outro valor e chave.

    Linha legada com `pci_id` vazio e linha SEM chave canonica, rechaveavel.
    """
    if valor is None or str(valor) == "":
        return None
    return valor


def _e_bloqueio(erro: Exception) -> bool:
    """O erro e de bloqueio: outro escritor segurava o banco alem da espera."""
    mensagem = str(erro).lower()
    return any(assinatura in mensagem for assinatura in _MENSAGENS_DE_BLOQUEIO)


# A tabela de decisao do nome (ADR-0005, R-100), como dicionario de casos.
#
# Eixo 2: a chave de uma linha em conflito contra a chave efetiva do item (a
# do item, ou, sem ela, a da linha casada), pelo criterio unico de nulidade.
_NULAS, _IGUAIS, _SO_CONFLITO, _SO_ITEM, _DIFERENTES = (
    "nulas", "iguais", "so_conflito", "so_item", "diferentes",
)


def _relacao_de_chaves(chave_efetiva: str | None, chave_conflito: str | None) -> str:
    if chave_conflito is None:
        return _NULAS if chave_efetiva is None else _SO_ITEM
    if chave_efetiva is None:
        return _SO_CONFLITO
    return _IGUAIS if chave_conflito == chave_efetiva else _DIFERENTES


# Eixo 3: o orgao do nome novo contra o do nome atual. O veto do numero vem
# PRIMEIRO, e nao depende da heuristica: quando os DOIS nomes trazem numero
# isolado de 1 a 3 digitos e os numeros discordam, o caso e duvidoso e nao
# funde, seja qual for o resto do nome. E guarda de nao apagar linha. Com a
# regra do numero no nome (ADR-0005), `mesma_entidade` tambem separa "Concurso
# TRF 2" de "Concurso TRF 6"; consultada primeiro, ela devolvia «outro orgao»
# antes de o veto ser alcancado, e o motivo do log mudava. O veto fica aqui, e
# nao em `mesma_entidade`, que tambem decide o casamento de identidade.
_MESMO_ORGAO, _NUMERO_NO_NOME, _OUTRO_ORGAO_NO_NOME = (
    "mesmo_orgao", "numero_distinto", "outro_orgao",
)

def _numeros_isolados(nome: str) -> frozenset[int]:
    """Os numeros isolados de 1 a 3 digitos do nome, pelo valor ("02" e 2).

    Pela mesma normalizacao da decisao de entidade (`normalizar_nome`), para a
    guarda e a heuristica nunca discordarem sobre quais sao as palavras: todo
    separador vira espaco, entao "TRF 2", "TRF_2", "TRF-2" e "01/2026" contam,
    e "TRF2", "2a" e o ano "2026" nao.
    """
    return frozenset(
        int(palavra) for palavra in normalizar_nome(nome).split()
        if palavra.isdigit() and len(palavra) <= 3
    )


def _relacao_de_orgao(nome_novo: str, nome_atual: str) -> str:
    numeros_novo = _numeros_isolados(nome_novo)
    numeros_atual = _numeros_isolados(nome_atual)
    if numeros_novo and numeros_atual and numeros_novo != numeros_atual:
        return _NUMERO_NO_NOME
    if not mesma_entidade(nome_novo, nome_atual):
        return _OUTRO_ORGAO_NO_NOME
    return _MESMO_ORGAO


_OUTRO_ORGAO = "outro orgao"
_OUTRO_EDITAL = "outro edital do mesmo orgao"
_EDITAIS_DISTINTOS = "as linhas em conflito sao editais distintos entre si"
_NUMERO_DISTINTO = "numero distinto no nome"

# Eixo 2 x eixo 3 -> veredito de UMA linha em conflito: None funde; um texto
# e o motivo de manter o nome atual. Sem caso padrao: um par que nao esteja
# aqui e um estado que a tabela nao previu, e levanta.
_VEREDITO_DO_CONFLITO = {
    (_NULAS, _MESMO_ORGAO): None,
    (_IGUAIS, _MESMO_ORGAO): None,
    (_SO_CONFLITO, _MESMO_ORGAO): None,
    (_SO_ITEM, _MESMO_ORGAO): None,
    (_DIFERENTES, _MESMO_ORGAO): _OUTRO_EDITAL,
    (_NULAS, _NUMERO_NO_NOME): _NUMERO_DISTINTO,
    (_IGUAIS, _NUMERO_NO_NOME): _NUMERO_DISTINTO,
    (_SO_CONFLITO, _NUMERO_NO_NOME): _NUMERO_DISTINTO,
    (_SO_ITEM, _NUMERO_NO_NOME): _NUMERO_DISTINTO,
    (_DIFERENTES, _NUMERO_NO_NOME): _NUMERO_DISTINTO,
    (_NULAS, _OUTRO_ORGAO_NO_NOME): _OUTRO_ORGAO,
    (_IGUAIS, _OUTRO_ORGAO_NO_NOME): _OUTRO_ORGAO,
    (_SO_CONFLITO, _OUTRO_ORGAO_NO_NOME): _OUTRO_ORGAO,
    (_SO_ITEM, _OUTRO_ORGAO_NO_NOME): _OUTRO_ORGAO,
    (_DIFERENTES, _OUTRO_ORGAO_NO_NOME): _OUTRO_ORGAO,
}


def _e_lista_de_nomes(valor: object) -> bool:
    """True para lista de strings, o unico formato de cargo que se grava."""
    return isinstance(valor, list) and all(isinstance(c, str) for c in valor)


def _cargos_da_coluna(valor: object) -> list[str] | None:
    """Lista de nomes de cargo a partir do texto da coluna `cargos`.

    Ausencia (`None`) passa direto: nao e texto, e o estado «a porta nao
    informou». O resto tem de ser uma lista JSON de nomes — `[]` quando a
    porta informou e nao havia nenhum. Levanta `ValueError` no que nao for;
    quem le decide o que fazer, porque o aviso precisa nomear a linha.
    """
    if valor is None:
        return None
    try:
        cargos = json.loads(valor)
    except (TypeError, ValueError):
        cargos = None
    if not _e_lista_de_nomes(cargos):
        raise ValueError(f"coluna de cargo com {str(valor)[:120]!r}")
    return cargos


@dataclass(frozen=True)
class _DecisaoDeNome:
    """O que a tabela manda para a linha casada."""

    nome: str
    fundir: tuple[dict, ...] = ()
    chave_herdada: str | None = None


REPO_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DB_PATH_PADRAO = os.path.join(REPO_DIR, "data", "concursos.db")


class DatabaseManager:
    """Gerencia a tabela `editais` para uma area especifica."""

    def __init__(self, area: str = "TI", db_path: str | None = None):
        """Abre (ou cria) o banco SQLite e garante o schema atualizado.

        Args:
            area: Slug da area monitorada (ex: `TI`, `EDUCACAO`).
            db_path: Caminho do arquivo SQLite. Padrao ancorado na raiz do repo
                via `__file__`. Antes era o relativo "data/concursos.db", que so
                funcionava porque o run_daily.sh faz `cd` antes — rodar o
                main.py de outra pasta criava um banco vazio e renotificava tudo.
        """
        db_path = db_path or DB_PATH_PADRAO
        os.makedirs(os.path.dirname(db_path), exist_ok=True)

        self.logger = logging.getLogger(self.__class__.__name__)
        self.area = area
        self.db_path = db_path
        self.conn = sqlite3.connect(self.db_path, check_same_thread=False, timeout=10.0)
        self.conn.row_factory = sqlite3.Row
        # Escritas que bateram na unicidade, com area, nome e pci_id, para o
        # alerta de fim de rodada do bot (SPEC-003, R-97). Lista, e nao
        # booleano: o alerta precisa nomear as linhas que ficaram sem gravar.
        # O bot zera no comeco de cada rodada.
        self.colisoes_de_identidade: list[dict] = []
        self._ensure_schema()

    def _ensure_schema(self):
        """Cria a tabela atual ou migra esquemas antigos, de forma idempotente.

        As migracoes de coluna sao aditivas (`ALTER TABLE ... ADD COLUMN`
        guardado por `PRAGMA table_info`). A unica excecao e o v7, em
        `_abrir_unicidade`, que recria a tabela uma vez para trocar a
        unicidade: excecao aberta pelo dono em `kanban/REGRAS.md`, com escopo
        de um caso so, e registrada na ADR-0005.
        """
        try:
            cursor = self.conn.cursor()

            cursor.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='editais'"
            )
            table_exists = cursor.fetchone() is not None

            if not table_exists:
                self._create_v3_table(cursor)
                self.conn.commit()
                return

            cursor.execute("PRAGMA table_info(editais)")
            columns_info = cursor.fetchall()
            column_names = {col[1] for col in columns_info}
            has_id = "id" in column_names
            has_area = "area" in column_names

            if not has_id:
                # v1 ou v2 → migra para v3 (copia dados, tag 'TI' se v1).
                self._migrate_to_v3(cursor, has_area=has_area)

            # Idempotente: garante colunas novas mesmo se `id` ja existia.
            cursor.execute("PRAGMA table_info(editais)")
            column_names = {col[1] for col in cursor.fetchall()}

            if "data_fim_inscricao" not in column_names:
                cursor.execute("ALTER TABLE editais ADD COLUMN data_fim_inscricao TEXT")
            if "status_hash" not in column_names:
                cursor.execute("ALTER TABLE editais ADD COLUMN status_hash TEXT")
            if "estado_usuario" not in column_names:
                cursor.execute(
                    "ALTER TABLE editais ADD COLUMN estado_usuario TEXT NOT NULL DEFAULT 'ativo'"
                )
            if "fase" not in column_names:
                cursor.execute("ALTER TABLE editais ADD COLUMN fase TEXT")
            if "fonte" not in column_names:
                cursor.execute("ALTER TABLE editais ADD COLUMN fonte TEXT")
                # Tudo que existe hoje veio do Gran: era a unica fonte ate v5.
                cursor.execute("UPDATE editais SET fonte = 'gran' WHERE fonte IS NULL")
            if "pci_id" not in column_names:
                cursor.execute("ALTER TABLE editais ADD COLUMN pci_id TEXT")
                cursor.execute(
                    "CREATE INDEX IF NOT EXISTS idx_editais_pci ON editais(area, pci_id)"
                )
            # v6: contexto do concurso e a decisao de elegibilidade. Migracao
            # aditiva e sem backfill — linha anterior ao v6 fica NULL e conta
            # como elegivel (nao se renotifica, nao se reavalia, nao se apaga).
            if "uf" not in column_names:
                cursor.execute("ALTER TABLE editais ADD COLUMN uf TEXT")
            if "regiao" not in column_names:
                cursor.execute("ALTER TABLE editais ADD COLUMN regiao TEXT")
            if "esfera" not in column_names:
                cursor.execute("ALTER TABLE editais ADD COLUMN esfera TEXT")
            if "cargos_total" not in column_names:
                cursor.execute("ALTER TABLE editais ADD COLUMN cargos_total INTEGER")
            if "salario_teto" not in column_names:
                cursor.execute("ALTER TABLE editais ADD COLUMN salario_teto REAL")
            if "elegibilidade" not in column_names:
                cursor.execute("ALTER TABLE editais ADD COLUMN elegibilidade TEXT")
            if "motivo_filtro" not in column_names:
                cursor.execute("ALTER TABLE editais ADD COLUMN motivo_filtro TEXT")
            # Nomes de cargo que a porta devolveu (SPEC-005, R-121). NULL e
            # ausencia ("a porta nao informou"); lista vazia e outro estado,
            # gravado como texto. Aditiva e sem backfill, como o v6.
            if "cargos" not in column_names:
                cursor.execute("ALTER TABLE editais ADD COLUMN cargos TEXT")

            self.conn.commit()
            self._abrir_unicidade(cursor)
        except sqlite3.Error as e:
            self.conn.rollback()
            self.logger.error(f"Erro ao criar/migrar tabela: {e}")

    def _abrir_unicidade(self, cursor: sqlite3.Cursor) -> None:
        """Troca o UNIQUE(area, nome) de tabela pelo indice com o pci_id (v7).

        O UNIQUE de tabela impedia dois editais do mesmo orgao na mesma area.
        Em SQLite ele so sai recriando a tabela: criar a nova, copiar, trocar
        os nomes, tudo numa transacao so. Copia coluna a coluna, com o `id`, e
        devolve ao `sqlite_sequence` o maior id ja emitido, para que um id de
        linha apagada (que pode estar num botao do Telegram) nao volte.

        Idempotente: sem o UNIQUE de tabela nao recria nada, e o indice so e
        criado se ainda nao existe.
        """
        unique_de_tabela = any(
            row["origin"] == "u"
            for row in cursor.execute("PRAGMA index_list(editais)").fetchall()
        )
        if unique_de_tabela:
            cursor.execute("BEGIN")
            seq = cursor.execute(
                "SELECT seq FROM sqlite_sequence WHERE name = 'editais'"
            ).fetchone()
            colunas = ", ".join(
                row["name"] for row in cursor.execute("PRAGMA table_info(editais)").fetchall()
            )
            self._criar_tabela_editais(cursor, "editais_v7")
            cursor.execute(
                f"INSERT INTO editais_v7 ({colunas}) SELECT {colunas} FROM editais"
            )
            cursor.execute("DROP TABLE editais")
            cursor.execute("ALTER TABLE editais_v7 RENAME TO editais")
            if seq is not None:
                cursor.execute(
                    "UPDATE sqlite_sequence SET seq = MAX(seq, ?) WHERE name = 'editais'",
                    (seq["seq"],),
                )
                if cursor.rowcount == 0:
                    cursor.execute(
                        "INSERT INTO sqlite_sequence (name, seq) VALUES ('editais', ?)",
                        (seq["seq"],),
                    )

        if not self.conn.in_transaction:
            existe = cursor.execute(
                "SELECT 1 FROM sqlite_master WHERE type = 'index' AND name = ?",
                (_INDICE_IDENTIDADE,),
            ).fetchone()
            if existe:
                return
            cursor.execute("BEGIN")
        self._criar_indices(cursor)
        self.conn.commit()

    @staticmethod
    def _criar_indices(cursor: sqlite3.Cursor) -> None:
        # COALESCE: em SQLite NULL nao colide com NULL numa chave unica. Sem ele
        # duas linhas do Gran com o mesmo nome passariam, e nascia uma
        # duplicata nova. O indice e o que barra essa duplicata; o
        # _decidir_nome so da a uma linha um nome que outra ja ocupa quando
        # funde a outra nela (tabela da ADR-0005), e o UPDATE que grava esse
        # nome vem depois do DELETE. `COALESCE(pci_id, '')` e o criterio de nulidade de
        # `_PCI_ID_SQL` visto pelo indice: so NULL e '' sao ausencia de chave
        # (sem TRIM: "296538 " e outra chave, como e na busca).
        cursor.execute(
            f"CREATE UNIQUE INDEX IF NOT EXISTS {_INDICE_IDENTIDADE} "
            "ON editais(area, nome, COALESCE(pci_id, ''))"
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_editais_pci ON editais(area, pci_id)"
        )

    @staticmethod
    def _create_v3_table(cursor: sqlite3.Cursor) -> None:
        DatabaseManager._criar_tabela_editais(cursor, "editais")
        DatabaseManager._criar_indices(cursor)

    @staticmethod
    def _criar_tabela_editais(cursor: sqlite3.Cursor, nome_tabela: str) -> None:
        """Tabela no formato atual. A unicidade fica no indice, nao aqui."""
        cursor.execute(
            f"""
            CREATE TABLE {nome_tabela} (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                area TEXT NOT NULL,
                nome TEXT NOT NULL,
                status TEXT NOT NULL,
                link TEXT,
                data_fim_inscricao TEXT,
                status_hash TEXT,
                fase TEXT,
                estado_usuario TEXT NOT NULL DEFAULT 'ativo',
                fonte TEXT,
                pci_id TEXT,
                uf TEXT,
                regiao TEXT,
                esfera TEXT,
                cargos_total INTEGER,
                salario_teto REAL,
                elegibilidade TEXT,
                motivo_filtro TEXT,
                cargos TEXT,
                ultima_atualizacao TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )

    @staticmethod
    def _migrate_to_v3(cursor: sqlite3.Cursor, has_area: bool) -> None:
        """Copia dados v1/v2 para v3 preservando status/link/ultima_atualizacao."""
        cursor.execute(
            """
            CREATE TABLE editais_v3 (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                area TEXT NOT NULL,
                nome TEXT NOT NULL,
                status TEXT NOT NULL,
                link TEXT,
                data_fim_inscricao TEXT,
                status_hash TEXT,
                fase TEXT,
                estado_usuario TEXT NOT NULL DEFAULT 'ativo',
                fonte TEXT,
                pci_id TEXT,
                uf TEXT,
                regiao TEXT,
                esfera TEXT,
                cargos_total INTEGER,
                salario_teto REAL,
                elegibilidade TEXT,
                motivo_filtro TEXT,
                cargos TEXT,
                ultima_atualizacao TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(area, nome)
            )
            """
        )
        area_expr = "area" if has_area else "'TI'"
        cursor.execute(
            f"""
            INSERT INTO editais_v3 (area, nome, status, link, ultima_atualizacao)
            SELECT {area_expr}, nome, status, link, COALESCE(ultima_atualizacao, CURRENT_TIMESTAMP)
            FROM editais
            """
        )
        cursor.execute("DROP TABLE editais")
        cursor.execute("ALTER TABLE editais_v3 RENAME TO editais")

    @staticmethod
    def _link_e_especifico(link: str, url_indice: str) -> bool:
        """Decide se `link` aponta pra um edital individual (nao a pagina-indice)."""
        if not link:
            return False
        if not url_indice:
            return True
        return link.rstrip("/") != url_indice.rstrip("/")

    def buscar_registro(
        self, nome: str, link: str = "", url_indice: str = "", pci_id: str = ""
    ) -> dict | None:
        """Retorna o registro completo deste edital como dict, ou None.

        Aplica a ordem de identidade documentada no topo do modulo: pci_id,
        link especifico, (area, nome) e por fim casamento de entidade entre
        fontes.

        A chave canonica que discorda vence o nome: item com `pci_id` que nao
        achou a sua linha so casa, pelos fallbacks, com linha SEM `pci_id` (a
        rechave da ADR-0001). Linha com outro `pci_id` e outro edital, ainda
        que do mesmo orgao e com o mesmo nome. Item sem `pci_id` segue a ordem
        de sempre.

        Empate dentro de um passo (duas linhas casam): vence a de menor `id`
        (ver `_DESEMPATE`).

        A chave `cargos` do dict e a lista de nomes de cargo que a porta
        devolveu (`list[str]`) ou `None` (ausencia: a porta nao informou, ou
        a linha e anterior ao v8). O texto da coluna nao sai por aqui. Texto
        que nao e lista de nomes e lido como ausencia, com aviso no log.
        """
        cursor = self.conn.cursor()
        pci_id = _pci_id_ou_none(pci_id)

        if pci_id:
            row = cursor.execute(
                "SELECT * FROM editais WHERE area = ? AND pci_id = ?" + _DESEMPATE,
                (self.area, pci_id),
            ).fetchone()
            if row:
                return self._ler_linha(row)

        so_sem_pci_id = f" AND {_PCI_ID_SQL} IS NULL" if pci_id else ""

        if self._link_e_especifico(link, url_indice):
            row = cursor.execute(
                "SELECT * FROM editais WHERE area = ? AND link = ?" + so_sem_pci_id + _DESEMPATE,
                (self.area, link),
            ).fetchone()
            if row:
                return self._ler_linha(row)

        # COLLATE NOCASE: o LLM varia capitalizacao entre execucoes
        # ("SEDUC AL" vs "Seduc AL") — nao pode virar concurso "novo".
        row = cursor.execute(
            "SELECT * FROM editais WHERE area = ? AND nome = ? COLLATE NOCASE"
            + so_sem_pci_id + _DESEMPATE,
            (self.area, nome),
        ).fetchone()
        if row:
            return self._ler_linha(row)

        return self._buscar_por_entidade(cursor, nome, pci_id=pci_id or "")

    def _ler_linha(self, row: sqlite3.Row) -> dict:
        """Linha inteira como dict, com a coluna de cargo ja decodificada.

        Quem le pela interface recebe a lista de nomes (ou `None`), nunca o
        texto da coluna. Texto que nao e lista de nomes e dado ilegivel: le
        como ausencia, que e o estado conservador (a linha segue valendo e o
        card sai como sai hoje), e o aviso nomeia a linha.
        """
        linha = dict(row)
        try:
            linha["cargos"] = _cargos_da_coluna(linha["cargos"])
        except ValueError as e:
            self.logger.warning(
                f"Cargo ilegivel na area {self.area}, linha id={linha['id']} "
                f"({linha['nome']!r}): {e}. Lido como ausencia de cargo."
            )
            linha["cargos"] = None
        return linha

    def _buscar_por_entidade(
        self, cursor: sqlite3.Cursor, nome: str, pci_id: str = ""
    ) -> dict | None:
        """Ultimo recurso: casa o mesmo orgao escrito de formas diferentes.

        E o passo que evita que um concurso ja conhecido pelo Gran entre de novo
        como "novo" quando o PCI o traz com outra grafia. Varre so a area atual;
        sao dezenas de linhas por area, entao o custo e irrelevante. Com
        `pci_id`, pula linha que ja tem outro: mesmo orgao nao e mesmo edital.
        """
        if not nome:
            return None
        for row in cursor.execute(
            "SELECT * FROM editais WHERE area = ?" + _DESEMPATE, (self.area,)
        ).fetchall():
            if pci_id and _pci_id_ou_none(row["pci_id"]):
                continue
            if mesma_entidade(nome, row["nome"]):
                self.logger.info(
                    f"Casou por entidade: {nome!r} = {row['nome']!r} (id={row['id']})."
                )
                return self._ler_linha(row)
        return None

    def buscar_status_antigo(
        self, nome: str, link: str = "", url_indice: str = ""
    ) -> str | None:
        """Wrapper de conveniencia — retorna apenas o campo `status`."""
        registro = self.buscar_registro(nome, link=link, url_indice=url_indice)
        return registro["status"] if registro else None

    def contar_por_fonte(self, fonte: str) -> int:
        """Quantas linhas desta area vieram de `fonte`.

        Usado para detectar a primeira carga do PCI sem guardar flag em arquivo:
        zero linhas com fonte='pci' significa que o PCI nunca rodou nesta area.
        """
        cursor = self.conn.cursor()
        row = cursor.execute(
            "SELECT COUNT(*) AS n FROM editais WHERE area = ? AND fonte = ?",
            (self.area, fonte),
        ).fetchone()
        return row["n"] if row else 0

    def listar_filtrados(self, desde: str) -> list[dict]:
        """Lista os concursos que o filtro silenciou nesta area, do `desde` em diante.

        E o que o resumo semanal le: so linhas com `elegibilidade = 'filtrado'`
        e `ultima_atualizacao >= desde`, ordenadas por `salario_teto`
        decrescente com NULL no fim. Linha pre-v6 (`elegibilidade` NULL) conta
        como elegivel e nunca aparece aqui.

        Returns:
            list[dict]: um dict por linha, com ao menos `nome`, `uf`,
            `salario_teto`, `motivo_filtro` e `link`.
        """
        # `ultima_atualizacao >= desde` compara TEXTO de proposito: as duas
        # pontas sao AAAA-MM-DD HH:MM:SS (CURRENT_TIMESTAMP do SQLite), formato
        # em que ordem lexicografica e ordem cronologica. Nao "melhore" para
        # conversao de data.
        # `salario_teto IS NULL` primeiro no ORDER BY deixa o NULL no fim.
        cursor = self.conn.cursor()
        rows = cursor.execute(
            """
            SELECT nome, uf, salario_teto, motivo_filtro, link
              FROM editais
             WHERE area = ?
               AND elegibilidade = 'filtrado'
               AND ultima_atualizacao >= ?
             ORDER BY salario_teto IS NULL, salario_teto DESC
            """,
            (self.area, desde),
        ).fetchall()
        return [dict(row) for row in rows]

    def _texto_de_cargos(self, cargos: list[str] | None, nome: str) -> str | None:
        """Texto da coluna para a lista de cargo que a porta devolveu.

        `None` e a porta que nao informa cargo: devolve `None`, que no
        COALESCE preserva o que ja esta gravado, como todo campo opcional.
        Lista de nomes vira texto JSON, `[]` incluido: e um estado, diferente
        de ausencia. O que nao e lista de nomes e dado ilegivel: entra como
        se a porta nao tivesse informado — o concurso nao deixa de ser
        gravado por causa do cargo — e o aviso nomeia o concurso.
        """
        if cargos is None:
            return None
        if not _e_lista_de_nomes(cargos):
            self.logger.warning(
                f"Cargo ilegivel na area {self.area}, concurso {nome!r}: "
                f"{type(cargos).__name__} {str(cargos)[:120]!r}. Gravado sem cargo."
            )
            return None
        return json.dumps(cargos, ensure_ascii=False)

    def atualizar_concurso(
        self,
        nome: str,
        status: str,
        link: str = "",
        url_indice: str = "",
        status_hash: str | None = None,
        data_fim_inscricao: str | None = None,
        fase: str | None = None,
        fonte: str | None = None,
        pci_id: str | None = None,
        uf: str | None = None,
        regiao: str | None = None,
        esfera: str | None = None,
        cargos_total: int | None = None,
        salario_teto: float | None = None,
        elegibilidade: str | None = None,
        motivo_filtro: str | None = None,
        cargos: list[str] | None = None,
    ) -> int:
        """Insere novo concurso ou atualiza existente, preservando `id`.

        A identidade sai de :meth:`buscar_registro`, entao busca e escrita usam
        exatamente a mesma regra. Preservar o `id` e obrigatorio: ele viaja no
        callback_data dos botoes do Telegram de mensagens ja enviadas.

        Busca e escrita correm na mesma transacao, que pede o cadeado de
        escrita antes da busca (R-98): outra conexao que escreva no mesmo
        arquivo espera o commit, e a busca dela ja ve esta escrita. A
        transacao e sempre deste metodo: se a conexao ja esta em transacao
        que ele nao abriu, ele recusa em vez de supor que ela protege,
        porque a API do `sqlite3` nao diz se ela ja tem o cadeado de
        escrita. A busca que o chamador fez antes desta chamada nao vale
        aqui dentro: a resolucao e refeita a cada chamada.

        O nome da linha casada segue a tabela de decisao da ADR-0005
        (:meth:`_decidir_nome`). Quando ela manda fundir, as linhas que
        disputam o nome novo somem na mesma transacao e a linha casada, que
        sempre sobrevive, fica com a estrela, a fase e o que lhe faltava delas.

        Os campos do v6 (`uf` a `salario_teto`, `elegibilidade`, `motivo_filtro`)
        sao opcionais: quem nao conhece o valor passa `None` e nao apaga o que
        ja esta gravado. `elegibilidade` e `motivo_filtro` seguem a mesma regra
        com uma diferenca de leitura: sao decisao, nao descricao — valor novo e
        decisao nova, que vence a velha; `None` e rodada que nao avaliou, que
        preserva a decisao gravada.

        `cargos` e a lista de nomes de cargo que a porta devolveu, e tem tres
        estados em vez de dois: `None` e a porta que nao informa (preserva o
        que ja esta gravado e, numa linha nova, grava ausencia); `[]` e a
        porta que informou e nao havia nenhum cargo (grava a lista vazia,
        que nao e ausencia); lista com nomes e gravada como veio, na ordem, e
        uma lista nova substitui a antiga. Valor que nao e lista de nomes e
        dado ilegivel: entra como `None`, com aviso no log, e o concurso e
        gravado do mesmo jeito — o cargo nao custa a linha.

        Returns:
            int: `id` da linha (nova ou existente), ou 0 em erro. Colisao de
                identidade tambem entra em :attr:`colisoes_de_identidade`, para
                o alerta de fim de rodada; erro generico de escrita, nao, porque
                e outra causa. Colisao, aqui, e a escrita que o proprio erro
                acusa como violacao de unicidade (`UNIQUE constraint failed`):
                outro `sqlite3.IntegrityError` (NOT NULL, CHECK, gatilho) sai
                no log com o mesmo nome e fica fora da lista e do alerta.
                Bloqueio do banco (outro escritor segurando o cadeado alem da
                espera) sai no log como `BANCO BLOQUEADO` e fica fora da lista
                e do alerta: nao e duplicidade. Conexao ja em transacao que
                este metodo nao abriu sai no log como `TRANSACAO JA ABERTA`,
                devolve 0 sem gravar nada e sem desfazer a transacao do
                chamador, e fica fora da lista e do alerta, pelo mesmo motivo.
                Em todo erro da escrita a transacao que este metodo abriu e
                devolvida ao banco, inclusive quando o erro nao e do SQLite.
        """
        # Vazio entra como NULL: gravar "" poria na linha um pci_id que a busca
        # le como ausente, e o COALESCE do UPDATE apagaria o pci_id gravado.
        pci_id = _pci_id_ou_none(pci_id)
        # Transacao que este metodo nao abriu: recusa antes de tocar na
        # conexao, e sem desfazer o que e do chamador. A API do `sqlite3` nao
        # distingue a transacao deferred que ja pegou o cadeado de escrita da
        # que nao pegou (`in_transaction` e True nas duas), e a transacao e da
        # conexao: nao se abre outra dentro. Supor que a de fora protege deixa
        # a decisao de identidade correr sem o cadeado (R-98). Sem como saber,
        # recusar e a unica resposta honesta. Nada de rollback aqui: o
        # trabalho pendente da transacao e de quem a abriu.
        if self.conn.in_transaction:
            self.logger.error(
                f"TRANSACAO JA ABERTA na area {self.area}: nome={nome!r} "
                f"pci_id={pci_id!r} link={link!r}. A conexao esta em transacao "
                f"que este metodo nao abriu, e ele nao sabe se ela pediu o "
                f"cadeado de escrita. O concurso NAO foi gravado nesta rodada."
            )
            return 0
        cargos_texto = self._texto_de_cargos(cargos, nome)
        cursor = self.conn.cursor()
        try:
            # O cadeado antes da busca: decisao e escrita na mesma transacao
            # (R-98). A transacao e sempre deste metodo; a que vinha de fora
            # foi recusada acima.
            cursor.execute(_BEGIN_PROTEGIDO)
            existente = self.buscar_registro(
                nome, link=link, url_indice=url_indice, pci_id=pci_id or ""
            )

            if existente:
                id_ = existente["id"]
                decisao = self._decidir_nome(cursor, existente, nome, pci_id)
                estado_preservado = None
                if decisao.fundir:
                    estado_preservado = self._fundir_na_casada(
                        cursor, existente, decisao.fundir
                    )
                # Nome final e chave final no MESMO UPDATE: com a chave antes
                # do nome (ou o contrario), o estado intermediario pode bater
                # no indice de unicidade.
                nome_final = decisao.nome
                chave_final = pci_id or decisao.chave_herdada
                # COALESCE em todo campo opcional: uma fonte que nao conhece o
                # prazo (PCI de concurso so previsto) nao pode apagar o prazo
                # que a outra ja tinha descoberto.
                cursor.execute(
                    """
                    UPDATE editais
                       SET nome = ?,
                           status = ?,
                           link = COALESCE(NULLIF(?, ''), link),
                           status_hash = COALESCE(?, status_hash),
                           data_fim_inscricao = COALESCE(?, data_fim_inscricao),
                           fase = COALESCE(?, fase),
                           fonte = COALESCE(?, fonte),
                           pci_id = COALESCE(?, pci_id),
                           uf = COALESCE(?, uf),
                           regiao = COALESCE(?, regiao),
                           esfera = COALESCE(?, esfera),
                           cargos_total = COALESCE(?, cargos_total),
                           salario_teto = COALESCE(?, salario_teto),
                           -- Lista que a porta devolveu (NULL = nao informou):
                           -- a porta que nao informa preserva a gravada.
                           cargos = COALESCE(?, cargos),
                           -- Decisao (nao descricao): valor novo vence o velho,
                           -- rodada sem avaliacao (None) preserva o gravado.
                           elegibilidade = COALESCE(?, elegibilidade),
                           motivo_filtro = COALESCE(?, motivo_filtro),
                           ultima_atualizacao = CURRENT_TIMESTAMP
                     WHERE id = ?
                    """,
                    (nome_final, status, link, status_hash, data_fim_inscricao,
                     fase, fonte, chave_final, uf, regiao, esfera, cargos_total,
                     salario_teto, cargos_texto, elegibilidade, motivo_filtro, id_),
                )
                self.conn.commit()
                # So depois do commit: uma escrita revertida nao pode deixar no
                # log o anuncio de uma fusao que nao aconteceu.
                for linha in decisao.fundir:
                    self.logger.info(
                        f"Fundido id={linha['id']} ({linha['nome']!r}) em id={id_}; "
                        f"estado preservado: {estado_preservado}."
                    )
                return id_

            cursor.execute(
                """
                INSERT INTO editais
                    (area, nome, status, link, status_hash, data_fim_inscricao,
                     fase, fonte, pci_id,
                     uf, regiao, esfera, cargos_total, salario_teto,
                     elegibilidade, motivo_filtro, cargos, ultima_atualizacao)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                        CURRENT_TIMESTAMP)
                """,
                (self.area, nome, status, link, status_hash, data_fim_inscricao,
                 fase, fonte, pci_id, uf, regiao, esfera, cargos_total,
                 salario_teto, elegibilidade, motivo_filtro, cargos_texto),
            )
            self.conn.commit()
            return cursor.lastrowid
        except sqlite3.IntegrityError as e:
            # A regra de identidade escolheu uma linha (ou nenhuma) e a escrita
            # ainda assim foi recusada. Quando bate na unicidade, e colisao que
            # o codigo nao soube resolver. Erro com nome proprio, para nao se
            # confundir com falha de disco; e a classe cobre tambem o que nao e
            # unicidade (NOT NULL, CHECK, gatilho), que sai com o mesmo nome.
            self.conn.rollback()
            self.logger.error(
                f"COLISAO DE IDENTIDADE nao resolvida na area {self.area}: "
                f"nome={nome!r} pci_id={pci_id!r} link={link!r}. "
                f"O concurso NAO foi gravado nesta rodada. ({e})"
            )
            # O log fica no servidor; esta linha e a que chega ao alerta do dia.
            # O log acima cobre todo IntegrityError; o alerta so a recusa por
            # unicidade, porque ele diz "duplicidade de identidade".
            if str(e).startswith(_MENSAGEM_DE_UNICIDADE):
                self.colisoes_de_identidade.append(
                    {"area": self.area, "nome": nome, "pci_id": pci_id}
                )
            return 0
        except sqlite3.Error as e:
            self.conn.rollback()
            if _e_bloqueio(e):
                # O preco da transacao protegida (R-98): quem chega enquanto
                # outro escritor grava espera e, se o outro nao solta, falha.
                # Nome proprio, para nao se confundir com falha de disco nem
                # com colisao; e o concurso volta na proxima rodada.
                self.logger.error(
                    f"BANCO BLOQUEADO na area {self.area}: nome={nome!r} "
                    f"pci_id={pci_id!r} link={link!r}. Outro escritor segurava o "
                    f"banco. O concurso NAO foi gravado nesta rodada. ({e})"
                )
            else:
                self.logger.error(f"Erro ao salvar dados no banco ({nome!r}): {e}")
            return 0
        except BaseException:
            # O cadeado de escrita e da conexao. Excecao que nao e do banco (um
            # defeito na decisao, por exemplo) nao pode sair daqui com ele na
            # mao: ficaria tomado ate a proxima escrita desta conexao, e todo
            # outro escritor esperaria e falharia.
            self.conn.rollback()
            raise

    def zerar_colisoes_de_identidade(self) -> None:
        """Esvazia as colisoes acumuladas. O bot chama no comeco de cada rodada.

        O sinal e da rodada, nao do manager: sem o zeramento, uma colisao de
        hoje voltaria ao alerta de amanha, dizendo que um concurso ficou sem
        gravar numa rodada em que ele nem apareceu.
        """
        self.colisoes_de_identidade.clear()

    def _decidir_nome(
        self,
        cursor: sqlite3.Cursor,
        casada: dict,
        nome_novo: str,
        pci_id_item: str | None,
    ) -> _DecisaoDeNome:
        """Executa a tabela de decisao do nome da ADR-0005 (R-100).

        Nao escreve nada: devolve o nome final da linha casada, as linhas que
        se fundem nela e a chave que ela herda. Uma linha em conflito funde
        quando `_VEREDITO_DO_CONFLITO` diz que funde; o nome novo so vence
        quando TODAS fundem e, junto com a chave efetiva do item, elas tem no
        maximo uma chave. Senao nada funde, o nome atual fica e o conflito vai
        para o log como `COLISAO DE NOME`. Nao ha fusao parcial.
        """
        nome_atual = casada["nome"]
        if not nome_novo or nome_novo == nome_atual:
            return _DecisaoDeNome(nome_atual)

        conflitos = [
            dict(row) for row in cursor.execute(
                "SELECT * FROM editais"
                " WHERE area = ? AND nome = ? COLLATE NOCASE AND id != ?" + _DESEMPATE,
                (self.area, nome_novo, casada["id"]),
            ).fetchall()
        ]
        if not conflitos:
            return _DecisaoDeNome(nome_novo)

        chave_efetiva = _pci_id_ou_none(pci_id_item) or _pci_id_ou_none(casada["pci_id"])
        orgao = _relacao_de_orgao(nome_novo, nome_atual)
        motivos = [
            _VEREDITO_DO_CONFLITO[
                (_relacao_de_chaves(chave_efetiva, _pci_id_ou_none(c["pci_id"])), orgao)
            ]
            for c in conflitos
        ]
        motivo = next((m for m in motivos if m is not None), None)
        chaves = {_pci_id_ou_none(c["pci_id"]) for c in conflitos} | {chave_efetiva}
        chaves.discard(None)
        if motivo is None and len(chaves) > 1:
            motivo = _EDITAIS_DISTINTOS

        if motivo is None:
            herdada = None if chave_efetiva else next(iter(chaves), None)
            return _DecisaoDeNome(nome_novo, fundir=tuple(conflitos), chave_herdada=herdada)

        ocupantes = ", ".join(f"id={c['id']} ({c['nome']!r})" for c in conflitos)
        self.logger.warning(
            f"COLISAO DE NOME na area {self.area}: {nome_novo!r} ja e o nome de "
            f"{ocupantes}; mantendo {nome_atual!r} em id={casada['id']}. "
            f"Motivo: {motivo}. Nenhuma linha foi fundida."
        )
        return _DecisaoDeNome(nome_atual)

    def _fundir_na_casada(
        self, cursor: sqlite3.Cursor, casada: dict, fundidas: tuple[dict, ...]
    ) -> str:
        """Apaga as linhas fundidas e leva para a casada o que elas preservam.

        Roda na transacao da escrita, antes do UPDATE que grava nome e chave
        finais. O `pci_id` nao e escrito aqui: ele vai junto com o nome. Nao
        loga: quem anuncia a fusao e a escrita, depois do commit. Devolve o
        `estado_usuario` preservado, para esse anuncio.
        Preserva (ADR-0005): o `estado_usuario` de maior prioridade entre todas
        as linhas, a fase mais avancada, e prazo, link e fonte da casada ou,
        quando ela nao tem, da primeira fundida que tem, em ordem de id.
        """
        linhas = (casada,) + fundidas
        estado = max(
            (linha["estado_usuario"] or "ativo" for linha in linhas),
            key=lambda e: _PRIORIDADE_ESTADO.get(e, 0),
        )
        fase = casada["fase"]
        for linha in fundidas:
            fase = fase_mais_avancada(fase, linha["fase"])

        def completar(campo: str):
            for linha in linhas:
                if linha[campo] not in (None, ""):
                    return linha[campo]
            return casada[campo]

        cursor.executemany(
            "DELETE FROM editais WHERE id = ?", [(linha["id"],) for linha in fundidas]
        )
        cursor.execute(
            """
            UPDATE editais
               SET estado_usuario = ?,
                   fase = ?,
                   data_fim_inscricao = ?,
                   link = ?,
                   fonte = ?
             WHERE id = ?
            """,
            (estado, fase, completar("data_fim_inscricao"), completar("link"),
             completar("fonte"), casada["id"]),
        )
        return estado

    def atualizar_estado_usuario(self, id_: int, estado: str) -> bool:
        """Marca o concurso com um dos tres estados validos.

        Returns:
            bool: True se a linha foi atualizada, False se estado invalido, id
                inexistente ou erro de escrita. Bloqueio do banco (outro
                escritor segurando o cadeado alem da espera) sai no log como
                `BANCO BLOQUEADO`; nao ha decisao de identidade aqui, entao a
                escrita nao pede o cadeado antes: pega-o no proprio UPDATE.
        """
        if estado not in _ESTADOS_VALIDOS:
            self.logger.error(f"Estado invalido: {estado!r} (validos: {_ESTADOS_VALIDOS})")
            return False
        cursor = self.conn.cursor()
        try:
            cursor.execute(
                "UPDATE editais SET estado_usuario = ? WHERE id = ?",
                (estado, id_),
            )
            self.conn.commit()
            return cursor.rowcount > 0
        except sqlite3.Error as e:
            self.conn.rollback()
            if _e_bloqueio(e):
                self.logger.error(
                    f"BANCO BLOQUEADO ao marcar id={id_} como {estado!r}: outro "
                    f"escritor segurava o banco. O estado NAO foi gravado. ({e})"
                )
            else:
                self.logger.error(f"Erro ao atualizar estado_usuario: {e}")
            return False

    def fechar_conexao(self):
        """Fecha a conexão com o banco de forma segura."""
        if self.conn:
            self.conn.close()
