"""Testes para src/database/manager.py — persistencia SQLite com PK (area, nome)."""
import contextlib
import itertools
import logging
import sqlite3
import threading

import pytest

from src.database.manager import DatabaseManager


@pytest.fixture
def db_path(tmp_path):
    return str(tmp_path / "test_concursos.db")


@pytest.fixture
def db(db_path):
    manager = DatabaseManager(area="TI", db_path=db_path)
    yield manager
    manager.fechar_conexao()


# Oracle do schema v6: conjunto escrito a mao a partir da SPEC-001 (secao 3.5)
# e conferido por PRAGMA table_info, que e fonte independente do codigo de
# migracao.
COLUNAS_V6 = {
    "id", "area", "nome", "status", "link",
    "data_fim_inscricao", "status_hash", "fase", "estado_usuario",
    "fonte", "pci_id",                                        # v5
    "uf", "regiao", "esfera", "cargos_total", "salario_teto",  # v6
    "elegibilidade", "motivo_filtro",                          # v6
    "ultima_atualizacao",
}

COLUNAS_NOVAS_V6 = {
    "uf", "regiao", "esfera", "cargos_total", "salario_teto",
    "elegibilidade", "motivo_filtro",
}

# Oracle do schema atual: o v6 mais a coluna de cargo (SPEC-005, R-121).
COLUNAS_ATUAIS = COLUNAS_V6 | {"cargos"}

# As 19 colunas que o banco de producao tem hoje, antes da coluna de cargo.
COLUNAS_DO_SCHEMA_ANTERIOR = {
    "id", "area", "nome", "status", "link",
    "data_fim_inscricao", "status_hash", "fase", "estado_usuario",
    "fonte", "pci_id",
    "uf", "regiao", "esfera", "cargos_total", "salario_teto",
    "elegibilidade", "motivo_filtro",
    "ultima_atualizacao",
}

# Nomes de cargo medidos do servidor do PCI em 02/12/2026. A ordem e de
# proposito a oposta da alfabetica: lista que voltasse ordenada nao e a que
# entrou.
CARGOS_MEDIDOS = ["PROFESSOR - SOCIOLOGIA", "DOCENTE - ARTES VISUAIS", "ARTESAO"]


def _colunas_de(db_path) -> list[tuple]:
    """As linhas de `PRAGMA table_info(editais)`, lidas direto no arquivo."""
    conn = sqlite3.connect(db_path)
    try:
        return conn.execute("PRAGMA table_info(editais)").fetchall()
    finally:
        conn.close()


def _criar_banco_do_schema_anterior(db_path):
    """Monta a mao o banco como o schema de hoje o deixa: sem coluna de cargo.

    Tres linhas, duas da area TI e uma da EDUCACAO, com a hora de atualizacao
    fixada: e com ela que o teste confere que abrir o banco nao mexe nelas.
    """
    conn = sqlite3.connect(db_path)
    conn.execute(
        """
        CREATE TABLE editais (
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
            ultima_atualizacao TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    conn.execute(
        "CREATE UNIQUE INDEX idx_editais_identidade"
        " ON editais(area, nome, COALESCE(pci_id, ''))"
    )
    conn.executemany(
        "INSERT INTO editais (area, nome, status, link, fonte, pci_id, fase,"
        " data_fim_inscricao, uf, cargos_total, elegibilidade, ultima_atualizacao)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [
            ("TI", "SEFIN RO", "edital publicado", "https://x/sefin-ro", "pci",
             "296538", "edital_publicado", "2026-12-31", "RO", 49, "elegivel",
             "2026-11-20 03:00:00"),
            ("TI", "TRF1", "previsto", "https://x/trf1", "gran", None,
             "previsto", None, None, None, None, "2026-11-21 03:00:00"),
            ("EDUCACAO", "SEFIN RO", "previsto", "https://x/sefin-ro-ed", "pci",
             "296538", "previsto", None, "RO", 49, "elegivel",
             "2026-11-22 03:00:00"),
        ],
    )
    conn.commit()
    conn.close()


def _criar_banco_v5(db_path):
    """Monta a mao um banco no formato que o v5 deixava, com duas linhas."""
    conn = sqlite3.connect(db_path)
    conn.execute(
        """
        CREATE TABLE editais (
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
            ultima_atualizacao TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(area, nome)
        )
        """
    )
    conn.execute(
        "INSERT INTO editais (area, nome, status, link, fonte, pci_id)"
        " VALUES ('TI', 'SEFIN RO', 'edital publicado', 'https://x/sefin-ro',"
        " 'pci', 'pci-123')"
    )
    conn.execute(
        "INSERT INTO editais (area, nome, status, link, fonte, fase, data_fim_inscricao)"
        " VALUES ('TI', 'TRF1', 'previsto', 'https://x/trf1', 'gran', 'previsto', '2026-12-31')"
    )
    conn.commit()
    conn.close()


class TestSchemaCreation:
    def test_creates_table_on_fresh_db(self, db_path):
        DatabaseManager(area="TI", db_path=db_path).fechar_conexao()

        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='editais'")
        assert cursor.fetchone() is not None

        cursor.execute("PRAGMA table_info(editais)")
        columns = {row[1] for row in cursor.fetchall()}
        assert columns == COLUNAS_ATUAIS
        conn.close()

    def test_primary_key_is_autoincrement_id(self, db_path):
        DatabaseManager(area="TI", db_path=db_path).fechar_conexao()

        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        cursor.execute("PRAGMA table_info(editais)")
        pk_cols = [row[1] for row in cursor.fetchall() if row[5] > 0]
        conn.close()

        assert pk_cols == ["id"]

    def test_area_nome_is_unique(self, db_path, caplog):
        """(area, nome) e unico entre linhas SEM pci_id; o pci_id separa editais.

        Ate a SPEC-003 a unicidade era o UNIQUE(area, nome) de tabela, que
        impedia dois editais do mesmo orgao. Agora e o indice unico
        (area, nome, COALESCE(pci_id, '')): o nome repetido sem pci_id continua
        barrado, e dois pci_id distintos com o mesmo nome coexistem.

        A rejeicao e observada pela escrita publica. A busca de identidade ja
        evita a colisao que ela enxerga, entao o cenario a planta com um
        gatilho: o "outro escritor" grava a linha repetida entre a busca e o
        INSERT. O que se afirma e o que o indice faz com ela: NULL com NULL,
        NULL com '' (os dois sao ausencia de chave) e a mesma chave colidem;
        chaves distintas coexistem.
        """
        DatabaseManager(area="TI", db_path=db_path).fechar_conexao()
        conn = sqlite3.connect(db_path)
        # Cada gatilho dispara so para o seu nome e planta a linha repetida com
        # a chave do caso. Ele nao dispara para a propria linha plantada (o
        # status dela e outro), e o SQLite nao tem gatilho recursivo por padrao.
        for nome, chave_plantada in (
            ("TRF1", "NULL"), ("TRF2", "''"), ("IFSP", "NEW.pci_id"),
        ):
            conn.execute(
                f"""
                CREATE TRIGGER outro_escritor_{nome} BEFORE INSERT ON editais
                WHEN NEW.nome = '{nome}' AND NEW.status = 'repetido'
                BEGIN
                    INSERT INTO editais (area, nome, status, pci_id)
                    VALUES (NEW.area, NEW.nome, 'outro escritor', {chave_plantada});
                END
                """
            )
        conn.commit()
        conn.close()

        db = DatabaseManager(area="TI", db_path=db_path)
        try:
            id_a = db.atualizar_concurso("IFSP", "a", pci_id="296044")
            id_b = db.atualizar_concurso("IFSP", "b", pci_id="296538")
            assert id_a > 0 and id_b > 0 and id_a != id_b

            with caplog.at_level("ERROR", logger="DatabaseManager"):
                rejeitados = {
                    "NULL com NULL": db.atualizar_concurso("TRF1", "repetido"),
                    "NULL com ''": db.atualizar_concurso("TRF2", "repetido", pci_id=""),
                    "mesma chave": db.atualizar_concurso("IFSP", "repetido", pci_id="297000"),
                }

            assert rejeitados == {"NULL com NULL": 0, "NULL com ''": 0, "mesma chave": 0}
            erros = [r.getMessage().lower() for r in caplog.records if r.levelname == "ERROR"]
            assert len([m for m in erros if "colisao de identidade" in m]) == 3
            assert db.buscar_registro("TRF1") is None
            assert db.buscar_registro("TRF2") is None
            assert db.buscar_registro("", pci_id="297000") is None
            a = db.buscar_registro("", pci_id="296044")
            b = db.buscar_registro("", pci_id="296538")
            assert (a["id"], a["status"]) == (id_a, "a")
            assert (b["id"], b["status"]) == (id_b, "b")
        finally:
            db.fechar_conexao()


class TestCrud:
    def test_insert_new_concurso(self, db):
        db.atualizar_concurso("TRF1", "edital publicado", "https://x/1")

        assert db.buscar_status_antigo("TRF1") == "edital publicado"

    def test_update_replaces_existing(self, db):
        db.atualizar_concurso("TRF1", "v1", "https://x/1")
        db.atualizar_concurso("TRF1", "v2", "https://x/2")

        assert db.buscar_status_antigo("TRF1") == "v2"

    def test_missing_concurso_returns_none(self, db):
        assert db.buscar_status_antigo("INEXISTENTE") is None

    def test_area_isolation(self, db_path):
        """Mesmo nome em areas diferentes nao colide."""
        db_ti = DatabaseManager(area="TI", db_path=db_path)
        db_edu = DatabaseManager(area="EDU", db_path=db_path)

        db_ti.atualizar_concurso("MEC", "status TI", "")
        db_edu.atualizar_concurso("MEC", "status Educacao", "")

        assert db_ti.buscar_status_antigo("MEC") == "status TI"
        assert db_edu.buscar_status_antigo("MEC") == "status Educacao"

        db_ti.fechar_conexao()
        db_edu.fechar_conexao()


class TestMigration:
    def test_migrates_legacy_single_area_schema(self, db_path):
        conn = sqlite3.connect(db_path)
        conn.execute('''
            CREATE TABLE editais (
                nome TEXT PRIMARY KEY,
                status TEXT NOT NULL,
                link TEXT,
                ultima_atualizacao TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        conn.execute(
            "INSERT INTO editais (nome, status, link) VALUES ('ANTIGO', 'v_antigo', 'https://old')"
        )
        conn.commit()
        conn.close()

        db = DatabaseManager(area="TI", db_path=db_path)

        assert db.buscar_status_antigo("ANTIGO") == "v_antigo"

        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        cursor.execute("PRAGMA table_info(editais)")
        cols_info = cursor.fetchall()
        pk_cols = [row[1] for row in cols_info if row[5] > 0]
        col_names = {row[1] for row in cols_info}
        cursor.execute("SELECT area, estado_usuario FROM editais WHERE nome = 'ANTIGO'")
        area_val, estado_val = cursor.fetchone()
        conn.close()

        assert pk_cols == ["id"]
        assert "estado_usuario" in col_names
        assert area_val == "TI"
        assert estado_val == "ativo"

        db.fechar_conexao()

    def test_migrates_v2_to_v3_adding_id_column(self, db_path):
        """v2 (PK composta area+nome) migra para v3 (id autoincrement)."""
        conn = sqlite3.connect(db_path)
        conn.execute('''
            CREATE TABLE editais (
                area TEXT NOT NULL,
                nome TEXT NOT NULL,
                status TEXT NOT NULL,
                link TEXT,
                ultima_atualizacao TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (area, nome)
            )
        ''')
        conn.execute(
            "INSERT INTO editais (area, nome, status) VALUES ('TI', 'TRF1', 'aberto')"
        )
        conn.commit()
        conn.close()

        db = DatabaseManager(area="TI", db_path=db_path)

        registro = db.buscar_registro("TRF1")
        assert registro is not None
        assert registro["status"] == "aberto"
        assert registro["id"] >= 1
        assert registro["estado_usuario"] == "ativo"
        db.fechar_conexao()

    def test_migration_is_idempotent(self, db_path):
        DatabaseManager(area="TI", db_path=db_path).fechar_conexao()
        DatabaseManager(area="TI", db_path=db_path).fechar_conexao()

        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name LIKE 'editais%'")
        count = cursor.fetchone()[0]
        conn.close()
        assert count == 1


class TestSchemaV6:
    """Schema v6: sete colunas novas, nas duas pontas (banco novo e migrado)."""

    def test_banco_novo_tem_as_colunas_do_v6(self, db_path):
        DatabaseManager(area="TI", db_path=db_path).fechar_conexao()

        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        cursor.execute("PRAGMA table_info(editais)")
        colunas = {row[1] for row in cursor.fetchall()}
        conn.close()

        assert COLUNAS_NOVAS_V6 <= colunas

    def test_migracao_do_v5_acrescenta_as_colunas(self, db_path):
        _criar_banco_v5(db_path)
        db = DatabaseManager(area="TI", db_path=db_path)

        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        cursor.execute("PRAGMA table_info(editais)")
        colunas = {row[1] for row in cursor.fetchall()}
        conn.close()
        assert COLUNAS_NOVAS_V6 <= colunas

        # Nada se perde: as duas linhas do v5 continuam la, com os valores
        # de fonte e pci_id intactos e as colunas novas NULL.
        reg_sefin = db.buscar_registro("SEFIN RO")
        reg_trf1 = db.buscar_registro("TRF1")
        assert reg_sefin is not None
        assert reg_trf1 is not None
        assert reg_sefin["status"] == "edital publicado"
        assert reg_sefin["fonte"] == "pci"
        assert reg_sefin["pci_id"] == "pci-123"
        assert reg_trf1["fonte"] == "gran"
        assert reg_trf1["fase"] == "previsto"
        assert reg_trf1["data_fim_inscricao"] == "2026-12-31"
        for coluna in COLUNAS_NOVAS_V6:
            assert reg_sefin[coluna] is None
            assert reg_trf1[coluna] is None

        db.fechar_conexao()

    def test_migracao_e_idempotente(self, db_path):
        _criar_banco_v5(db_path)

        colunas_por_abertura = []
        for _ in range(3):
            DatabaseManager(area="TI", db_path=db_path).fechar_conexao()
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()
            cursor.execute("PRAGMA table_info(editais)")
            colunas_por_abertura.append({row[1] for row in cursor.fetchall()})
            conn.close()

        # Da segunda para a terceira abertura nenhuma coluna muda...
        assert colunas_por_abertura[1] == colunas_por_abertura[2]
        # ...e o conjunto final e exatamente o do schema atual, completo.
        assert colunas_por_abertura[2] == COLUNAS_ATUAIS


class TestColunaDeCargos:
    """A coluna que guarda os nomes de cargo que a porta devolveu (SPEC-005, R-121).

    Aditiva e idempotente, no molde das treze colunas anteriores: entra pelo
    `ALTER TABLE` guardado por `PRAGMA table_info`, nunca por recriar tabela.
    """

    def test_coluna_de_cargo_nasce_em_banco_novo(self, db_path):
        DatabaseManager(area="TI", db_path=db_path).fechar_conexao()

        # Linha de PRAGMA table_info: (cid, nome, tipo, notnull, padrao, pk).
        cargo = next((c for c in _colunas_de(db_path) if c[1] == "cargos"), None)
        assert cargo is not None
        # Aceita NULL: a ausencia de cargo e NULL, e sem isso o estado some.
        assert cargo[3] == 0

    @pytest.mark.parametrize("formato_antigo", [None, "v5_com_unicidade_de_tabela"])
    def test_migracao_de_cargo_e_idempotente(self, db_path, caplog, formato_antigo):
        """`_ensure_schema` duas vezes seguidas: a coluna existe uma vez, sem erro.

        O erro de migracao nao levanta: `_ensure_schema` o engole e deixa no
        log. Sem a guarda do `PRAGMA table_info`, a segunda passada tenta
        acrescentar a coluna de novo e o SQLite recusa — e so o log conta.
        O formato do v5 cobre o caminho que recria a tabela (unicidade do v7):
        a tabela nova tem de ter a coluna, ou a copia falha.
        """
        if formato_antigo:
            _criar_banco_v5(db_path)

        with caplog.at_level("ERROR", logger="DatabaseManager"):
            db = DatabaseManager(area="TI", db_path=db_path)
            db._ensure_schema()
        erros = [r.getMessage() for r in caplog.records if r.levelname == "ERROR"]
        assert erros == []

        nomes = [c[1] for c in _colunas_de(db_path)]
        assert nomes.count("cargos") == 1
        assert set(nomes) == COLUNAS_ATUAIS
        db.fechar_conexao()

    def test_banco_do_schema_anterior_migra_sem_perder_linha(self, db_path):
        _criar_banco_do_schema_anterior(db_path)
        db = DatabaseManager(area="TI", db_path=db_path)

        # Nenhuma coluna a menos, e uma so a mais.
        nomes = {c[1] for c in _colunas_de(db_path)}
        assert COLUNAS_DO_SCHEMA_ANTERIOR <= nomes
        assert nomes == COLUNAS_ATUAIS

        # O mesmo numero de linhas, contado direto no arquivo.
        conn = sqlite3.connect(db_path)
        try:
            assert conn.execute("SELECT COUNT(*) FROM editais").fetchone()[0] == 3
        finally:
            conn.close()

        # A linha antiga fica com ausencia de cargo. Sem backfill: nada mais
        # nela muda, nem a hora da ultima atualizacao.
        sefin = db.buscar_registro("SEFIN RO", pci_id="296538")
        trf1 = db.buscar_registro("TRF1")
        assert sefin is not None
        assert trf1 is not None
        assert sefin["cargos"] is None
        assert trf1["cargos"] is None
        assert sefin["ultima_atualizacao"] == "2026-11-20 03:00:00"
        assert trf1["ultima_atualizacao"] == "2026-11-21 03:00:00"
        assert (sefin["uf"], sefin["cargos_total"], sefin["elegibilidade"]) == (
            "RO", 49, "elegivel",
        )
        assert (trf1["fonte"], trf1["fase"], trf1["data_fim_inscricao"]) == (
            "gran", "previsto", None,
        )
        db.fechar_conexao()

    # --- Escrita e leitura: os tres estados ---

    @pytest.mark.parametrize(
        "cargo_gravado", [["PROFESSOR - SOCIOLOGIA"], []],
        ids=["lista_com_nomes", "lista_vazia"],
    )
    def test_atualizar_concurso_sem_o_argumento_novo_grava_como_hoje(
        self, db, cargo_gravado
    ):
        """A chamada de hoje, sem o argumento novo, produz a linha de hoje.

        Insercao nasce sem cargo, e sem cargo e ausencia (NULL), nao lista
        vazia. Atualizacao sobre linha que ja tem cargo nao o apaga: e o
        padrao seguro do `cargos_total`, `None` preserva o que esta gravado.
        """
        db.atualizar_concurso("SEFAZ SC", "edital publicado", "https://x/sefaz-sc",
                              cargos_total=42)
        reg = db.buscar_registro("SEFAZ SC")
        assert reg["cargos"] is None
        assert reg["cargos_total"] == 42

        db.atualizar_concurso("SEFAZ SC", "inscricoes abertas", "https://x/sefaz-sc",
                              cargos=cargo_gravado)
        db.atualizar_concurso("SEFAZ SC", "inscricoes encerradas", "https://x/sefaz-sc")
        reg = db.buscar_registro("SEFAZ SC")
        assert reg["status"] == "inscricoes encerradas"
        assert reg["cargos"] == cargo_gravado

    def test_cargos_voltam_na_ordem_que_entraram(self, db):
        db.atualizar_concurso("SEFAZ SC", "edital publicado", "https://x/sefaz-sc",
                              cargos=CARGOS_MEDIDOS)

        assert db.buscar_registro("SEFAZ SC")["cargos"] == CARGOS_MEDIDOS

    def test_lista_nova_da_porta_substitui_a_anterior(self, db):
        """A lista gravada e a que a porta devolveu, nao a primeira que chegou.

        Como o `cargos_total`: valor novo vence o velho; so `None` preserva.
        """
        db.atualizar_concurso("SEFAZ SC", "v1", "https://x/sefaz-sc",
                              cargos=["PROFESSOR - SOCIOLOGIA", "ARTESAO"])
        db.atualizar_concurso("SEFAZ SC", "v2", "https://x/sefaz-sc",
                              cargos=["DOCENTE - ARTES VISUAIS"])

        assert db.buscar_registro("SEFAZ SC")["cargos"] == ["DOCENTE - ARTES VISUAIS"]

    def test_lista_vazia_nao_e_a_mesma_coisa_que_ausencia(self, db_path):
        """«A porta informou e nao havia nenhum» nao e «a porta nao informou».

        O filtro da area vive dessa diferenca: a primeira e «nada casou», a
        segunda e «nao se aplica» (SPEC-005, R-122 e R-124).
        """
        db = DatabaseManager(area="TI", db_path=db_path)
        db.atualizar_concurso("SEFAZ SC", "edital publicado", "https://x/sefaz-sc",
                              cargos=[])
        db.atualizar_concurso("SEFIN RO", "edital publicado", "https://x/sefin-ro")
        db.fechar_conexao()

        # Reabre o banco: a diferenca tem de estar gravada, nao em memoria.
        db = DatabaseManager(area="TI", db_path=db_path)
        try:
            vazia = db.buscar_registro("SEFAZ SC")["cargos"]
            ausencia = db.buscar_registro("SEFIN RO")["cargos"]
        finally:
            db.fechar_conexao()

        assert vazia == []
        assert vazia is not None
        assert ausencia is None

    def test_cargo_que_nao_e_lista_de_nomes_nao_derruba_a_linha_e_avisa(
        self, db, caplog
    ):
        """Dado ilegivel nao custa o concurso: a linha entra, sem cargo.

        Sem cargo e o estado conservador — o card sai como sai hoje — e o
        aviso nomeia a linha, para o erro nao virar silencio.
        """
        with caplog.at_level("WARNING", logger="DatabaseManager"):
            id_ = db.atualizar_concurso(
                "SEFAZ SC", "edital publicado", "https://x/sefaz-sc",
                cargos="PROFESSOR - SOCIOLOGIA",
            )

        reg = db.buscar_registro("SEFAZ SC")
        assert reg is not None
        assert reg["id"] == id_
        assert reg["cargos"] is None
        assert any(
            "SEFAZ SC" in r.getMessage()
            for r in caplog.records if r.levelno >= logging.WARNING
        )

    def test_cargo_ilegivel_na_coluna_le_como_ausencia_e_avisa(self, db, caplog):
        db.atualizar_concurso("SEFAZ SC", "edital publicado", "https://x/sefaz-sc")
        # Texto que esta interface nunca grava: so arquivo corrompido explica.
        db.conn.execute("UPDATE editais SET cargos = 'nao e lista' WHERE nome = 'SEFAZ SC'")
        db.conn.commit()

        with caplog.at_level("WARNING", logger="DatabaseManager"):
            reg = db.buscar_registro("SEFAZ SC")

        assert reg is not None
        assert reg["nome"] == "SEFAZ SC"
        assert reg["cargos"] is None
        assert any(
            "SEFAZ SC" in r.getMessage()
            for r in caplog.records if r.levelno >= logging.WARNING
        )


class TestEstadoUsuario:
    def test_default_estado_is_ativo(self, db):
        id_ = db.atualizar_concurso("TRF1", "aberto", "https://x/1")
        reg = db.buscar_registro("TRF1")
        assert reg["estado_usuario"] == "ativo"
        assert reg["id"] == id_

    def test_atualizar_estado_usuario_aceita_estados_validos(self, db):
        id_ = db.atualizar_concurso("TRF1", "aberto", "https://x/1")
        for estado in ("seguindo", "ignorado", "ativo"):
            assert db.atualizar_estado_usuario(id_, estado) is True
            assert db.buscar_registro("TRF1")["estado_usuario"] == estado

    def test_atualizar_estado_usuario_rejeita_invalido(self, db):
        id_ = db.atualizar_concurso("TRF1", "aberto", "https://x/1")
        assert db.atualizar_estado_usuario(id_, "qualquer") is False
        assert db.buscar_registro("TRF1")["estado_usuario"] == "ativo"

    def test_atualizar_estado_usuario_id_inexistente(self, db):
        assert db.atualizar_estado_usuario(9999, "ignorado") is False


class TestGravacaoCamposV6:
    """Gravacao dos sete campos: descricao se preserva, decisao se renova."""

    def test_atualizar_concurso_grava_campos_novos(self, db):
        db.atualizar_concurso(
            "SEFAZ SC", "edital publicado", "https://x/sefaz-sc",
            uf="SC", regiao="Sul", esfera="estadual",
            cargos_total=42, salario_teto=18540.71,
            elegibilidade="filtrado", motivo_filtro="abaixo_do_corte",
        )

        reg = db.buscar_registro("SEFAZ SC")
        assert reg["uf"] == "SC"
        assert reg["regiao"] == "Sul"
        assert reg["esfera"] == "estadual"
        assert reg["cargos_total"] == 42
        assert reg["salario_teto"] == 18540.71
        assert reg["elegibilidade"] == "filtrado"
        assert reg["motivo_filtro"] == "abaixo_do_corte"

    def test_coalesce_preserva_uf_quando_vem_none(self, db):
        db.atualizar_concurso("SEFAZ SC", "v1", "https://x/sefaz-sc", uf="SC")
        # Fonte que nao conhece a UF (None) nao apaga o que a outra descobriu.
        db.atualizar_concurso("SEFAZ SC", "v2", "https://x/sefaz-sc", uf=None)
        assert db.buscar_registro("SEFAZ SC")["uf"] == "SC"

    def test_coalesce_preserva_salario_teto_quando_vem_none(self, db):
        db.atualizar_concurso(
            "SEFAZ SC", "v1", "https://x/sefaz-sc", salario_teto=18540.71
        )
        db.atualizar_concurso(
            "SEFAZ SC", "v2", "https://x/sefaz-sc", salario_teto=None
        )
        assert db.buscar_registro("SEFAZ SC")["salario_teto"] == 18540.71

    def test_elegibilidade_e_sobrescrita_quando_vem_valor(self, db):
        db.atualizar_concurso(
            "SEFAZ SC", "v1", "https://x/sefaz-sc", elegibilidade="filtrado"
        )
        # Decisao nova vence decisao velha: o edital saiu, o teto mudou.
        db.atualizar_concurso(
            "SEFAZ SC", "v2", "https://x/sefaz-sc", elegibilidade="elegivel"
        )
        assert db.buscar_registro("SEFAZ SC")["elegibilidade"] == "elegivel"

    def test_elegibilidade_e_preservada_quando_vem_none(self, db):
        db.atualizar_concurso(
            "SEFAZ SC", "v1", "https://x/sefaz-sc", elegibilidade="filtrado"
        )
        # Rodada em que o filtro esta desligado nao apaga a decisao gravada.
        db.atualizar_concurso("SEFAZ SC", "v2", "https://x/sefaz-sc")
        assert db.buscar_registro("SEFAZ SC")["elegibilidade"] == "filtrado"

    def test_linha_pre_v6_nao_e_tocada(self, db_path):
        _criar_banco_v5(db_path)
        db = DatabaseManager(area="TI", db_path=db_path)

        # Gravacao que nao passa o campo: elegibilidade nulo segue nulo.
        db.atualizar_concurso("SEFIN RO", "fase nova")
        assert db.buscar_registro("SEFIN RO")["elegibilidade"] is None
        db.fechar_conexao()


class TestBuscarRegistroEdataFim:
    def test_retorna_todos_os_campos(self, db):
        db.atualizar_concurso(
            "TRF1", "aberto", "https://x/1",
            status_hash="abc123", data_fim_inscricao="2026-12-31",
        )
        reg = db.buscar_registro("TRF1")
        assert reg["nome"] == "TRF1"
        assert reg["status_hash"] == "abc123"
        assert reg["data_fim_inscricao"] == "2026-12-31"
        assert reg["estado_usuario"] == "ativo"
        assert reg["id"] >= 1

    def test_retorna_none_quando_inexistente(self, db):
        assert db.buscar_registro("INEXISTENTE") is None

    def test_id_preservado_entre_updates(self, db):
        """id nao muda entre atualizacoes — critico para callback_data do Telegram."""
        id1 = db.atualizar_concurso("TRF1", "v1", "https://x/1")
        id2 = db.atualizar_concurso("TRF1", "v2", "https://x/1")
        assert id1 == id2

    def test_busca_por_nome_ignora_capitalizacao(self, db):
        """LLM varia capitalizacao entre ciclos ('SEDUC AL' vs 'Seduc AL') —
        nao pode virar registro novo nem notificacao NOVO duplicada."""
        db.atualizar_concurso("Concurso SEDUC AL", "v1", "https://x/seduc-al/")
        reg = db.buscar_registro("Concurso Seduc AL", link="https://x/outro-link/")
        assert reg is not None
        assert reg["status"] == "v1"

    def test_upsert_por_nome_ignora_capitalizacao(self, db):
        """Upsert com nome em capitalizacao diferente atualiza a linha existente."""
        id1 = db.atualizar_concurso("Concurso SEDUC AL", "v1", "https://x/a/")
        id2 = db.atualizar_concurso("Concurso Seduc AL", "v2", "https://x/b/")
        assert id1 == id2


class TestLinkCanonicalIdentity:
    """Dedupe por link quando o LLM extrai variacoes do mesmo edital."""

    URL_INDICE = "https://blog.grancursosonline.com.br/concursos-ti/"
    LINK_EDITAL = "https://blog.grancursosonline.com.br/concurso-crm-es/"

    def test_link_especifico_serve_de_chave(self, db):
        db.atualizar_concurso(
            "CRM ES", "v1", self.LINK_EDITAL, url_indice=self.URL_INDICE
        )
        # LLM extrai o mesmo edital com nome diferente no proximo ciclo.
        status = db.buscar_status_antigo(
            "Concurso CRM ES - Conselho Regional de Medicina do ES",
            link=self.LINK_EDITAL,
            url_indice=self.URL_INDICE,
        )
        assert status == "v1"

    def test_upsert_por_link_sobrescreve_nome(self, db):
        db.atualizar_concurso(
            "CRM ES", "v1", self.LINK_EDITAL, url_indice=self.URL_INDICE
        )
        db.atualizar_concurso(
            "Concurso CRM ES - variacao longa",
            "v2",
            self.LINK_EDITAL,
            url_indice=self.URL_INDICE,
        )

        conn = sqlite3.connect(db.db_path)
        rows = conn.execute(
            "SELECT nome, status FROM editais WHERE link = ?", (self.LINK_EDITAL,)
        ).fetchall()
        conn.close()

        assert len(rows) == 1
        assert rows[0] == ("Concurso CRM ES - variacao longa", "v2")

    def test_link_igual_ao_indice_casa_o_mesmo_orgao_por_entidade(self, db):
        """Sem link especifico, "Concurso CRM ES" e "CRM ES" sao o MESMO orgao.

        Ate 08/2026 isso virava uma linha nova, e o banco acumulava duplicatas
        do mesmo orgao com metade da historia em cada uma. A varredura de 08/08
        logou quatro casos reais (SEFIN RO, Seduc AL, IFFar, UEAP). O casamento
        por entidade em `buscar_registro` fecha esse buraco.
        """
        db.atualizar_concurso("CRM ES", "v1", self.URL_INDICE, url_indice=self.URL_INDICE)

        assert (
            db.buscar_status_antigo(
                "Concurso CRM ES", link=self.URL_INDICE, url_indice=self.URL_INDICE
            )
            == "v1"
        )

    def test_orgaos_parecidos_mas_distintos_nao_se_fundem(self, db):
        """Guarda-corpo do casamento por entidade: cidade diferente = orgao diferente."""
        db.atualizar_concurso("Prefeitura de Ponta Grossa - PR", "v1", "")

        assert db.buscar_status_antigo("Prefeitura de Ponta Porã - MS") is None
        assert db.buscar_status_antigo("Prefeitura de Ponta Grossa") == "v1"

    def test_sem_link_mantem_comportamento_legado(self, db):
        db.atualizar_concurso("TRF1", "v1", "")
        assert db.buscar_status_antigo("TRF1") == "v1"

    def test_update_por_link_nao_colide_com_nome_de_outra_linha(self, db):
        """Quando LLM da um nome que ja existe em outra linha, mantem o nome antigo.

        Cenario: row_A(link=/a, nome='Concurso X'), row_B(link=/b, nome='Concurso Y').
        LLM extrai nome='Concurso Y' com link='/a'. Sem protecao, o UPDATE por
        link colidiria com UNIQUE(area, nome) de row_B.
        """
        id_a = db.atualizar_concurso(
            "Concurso X", "v1", self.LINK_EDITAL, url_indice=self.URL_INDICE
        )
        outro_link = "https://blog.grancursosonline.com.br/concurso-b/"
        db.atualizar_concurso(
            "Concurso Y", "v1", outro_link, url_indice=self.URL_INDICE
        )

        # Colisao: nome='Concurso Y' chegando com link de row_A.
        id_retornado = db.atualizar_concurso(
            "Concurso Y", "v2-novo", self.LINK_EDITAL, url_indice=self.URL_INDICE
        )

        assert id_retornado == id_a  # mesmo id preservado
        reg_a = db.buscar_registro("Concurso X", link=self.LINK_EDITAL, url_indice=self.URL_INDICE)
        assert reg_a["nome"] == "Concurso X"  # nome antigo preservado
        assert reg_a["status"] == "v2-novo"  # status atualizado
        reg_b = db.buscar_registro("Concurso Y", link=outro_link, url_indice=self.URL_INDICE)
        assert reg_b is not None  # row_B intacta


class TestListarFiltrados:
    """listar_filtrados: o que o resumo semanal le da area."""

    DESDE_ANTIGO = "2000-01-01 00:00:00"

    def test_listar_filtrados_so_traz_filtrado(self, db):
        db.atualizar_concurso(
            "SEFAZ SC", "v1", "https://x/sc", uf="SC", salario_teto=9000.0,
            elegibilidade="filtrado", motivo_filtro="abaixo_do_corte",
        )
        db.atualizar_concurso(
            "SEFAZ PR", "v1", "https://x/pr", uf="PR", elegibilidade="elegivel",
        )
        # Linha sem decisao gravada (pre-v6): conta como elegivel, nao lista.
        db.atualizar_concurso("SEFAZ RS", "v1", "https://x/rs", uf="RS")

        lista = db.listar_filtrados(self.DESDE_ANTIGO)

        assert [r["nome"] for r in lista] == ["SEFAZ SC"]
        unico = lista[0]
        assert unico["uf"] == "SC"
        assert unico["salario_teto"] == 9000.0
        assert unico["motivo_filtro"] == "abaixo_do_corte"
        assert unico["link"] == "https://x/sc"

    def test_listar_filtrados_respeita_desde(self, db):
        db.atualizar_concurso(
            "SEFAZ SC", "v1", "https://x/sc", elegibilidade="filtrado"
        )
        db.atualizar_concurso(
            "SEFAZ PR", "v1", "https://x/pr", elegibilidade="filtrado"
        )
        # ultima_atualizacao nao vem pela interface publica; o arranjo das
        # datas entra por SQL direto, so para montar o cenario.
        conn = sqlite3.connect(db.db_path)
        conn.execute(
            "UPDATE editais SET ultima_atualizacao = ? WHERE nome = 'SEFAZ SC'",
            ("2026-11-10 08:00:00",),
        )
        conn.execute(
            "UPDATE editais SET ultima_atualizacao = ? WHERE nome = 'SEFAZ PR'",
            ("2026-11-20 08:00:00",),
        )
        conn.commit()
        conn.close()

        lista = db.listar_filtrados("2026-11-15 00:00:00")

        assert [r["nome"] for r in lista] == ["SEFAZ PR"]

    def test_listar_filtrados_nao_vaza_area(self, db_path):
        db_ti = DatabaseManager(area="TI", db_path=db_path)
        db_edu = DatabaseManager(area="EDUCACAO", db_path=db_path)
        db_ti.atualizar_concurso(
            "SEFAZ SC", "v1", "https://x/sc", elegibilidade="filtrado"
        )
        db_edu.atualizar_concurso(
            "Prefeitura de X", "v1", "https://x/pref", elegibilidade="filtrado"
        )

        nomes_ti = [r["nome"] for r in db_ti.listar_filtrados(self.DESDE_ANTIGO)]
        nomes_edu = [r["nome"] for r in db_edu.listar_filtrados(self.DESDE_ANTIGO)]

        assert nomes_ti == ["SEFAZ SC"]
        assert nomes_edu == ["Prefeitura de X"]

        db_ti.fechar_conexao()
        db_edu.fechar_conexao()

    def test_listar_filtrados_ordena_por_teto_desc_com_null_no_fim(self, db):
        db.atualizar_concurso(
            "Teto Medio", "v1", "https://x/m", uf="SC",
            salario_teto=3000.0, elegibilidade="filtrado",
        )
        db.atualizar_concurso(
            "Teto Alto", "v1", "https://x/a", uf="SC",
            salario_teto=12000.0, elegibilidade="filtrado",
        )
        db.atualizar_concurso(
            "Sem Teto", "v1", "https://x/s", uf="SC", elegibilidade="filtrado",
        )

        lista = db.listar_filtrados(self.DESDE_ANTIGO)

        assert [(r["nome"], r["salario_teto"]) for r in lista] == [
            ("Teto Alto", 12000.0),
            ("Teto Medio", 3000.0),
            ("Sem Teto", None),
        ]

    def test_listar_filtrados_futuro_vazio(self, db):
        db.atualizar_concurso(
            "SEFAZ SC", "v1", "https://x/sc", elegibilidade="filtrado"
        )
        assert db.listar_filtrados("2099-01-01 00:00:00") == []


class TestConnectionLifecycle:
    def test_fechar_conexao_is_safe_to_call(self, db_path):
        db = DatabaseManager(area="TI", db_path=db_path)
        db.fechar_conexao()

    def test_creates_data_dir_if_missing(self, tmp_path):
        nested = tmp_path / "nested" / "data" / "x.db"
        DatabaseManager(area="TI", db_path=str(nested)).fechar_conexao()
        assert nested.exists()


# ---------------------------------------------------------------------------
# Identidade do concurso: o pci_id que discorda vence o nome (SPEC-003, 3.1)
# ---------------------------------------------------------------------------
#
# Oraculo: os dois editais reais do IFSP que dividiam uma linha so em
# 25/11/2026. O 296044 (professor substituto) esta em
# docs/CONTABILIDADE-POS-DEPLOY.md; o 296538 (tecnico-administrativo, prazo
# 2027-01-04) esta na fixture tests/fixtures/pci_mcp/tools_call_tecnico_em_
# informatica.json. O prazo do 296044 foi escrito a mao: o que importa e que
# os dois prazos sao distintos.

IFSP_NOME = "IFSP - Instituto Federal de Educação, Ciência e Tecnologia de São Paulo - SP"
IFSP_NOME_SEM_UF = "IFSP - Instituto Federal de Educação, Ciência e Tecnologia de São Paulo"

IFSP_SUBSTITUTO_PCI = "296044"
IFSP_SUBSTITUTO_LINK = (
    "https://www.pciconcursos.com.br/noticias/"
    "ifsp-sp-abre-processo-seletivo-para-professor-substituto-com-salarios-de-ate-8340"
)
IFSP_SUBSTITUTO_PRAZO = "2026-12-05"

IFSP_TECNICO_PCI = "296538"
IFSP_TECNICO_LINK = (
    "https://www.pciconcursos.com.br/noticias/"
    "ifsp-abre-concurso-publico-para-cargos-tecnico-administrativos"
)
IFSP_TECNICO_PRAZO = "2027-01-04"

URL_INDICE_PCI = "https://mcp.pciconcursos.com.br/mcp"


def _gravar_substituto(db, nome=IFSP_NOME, link=IFSP_SUBSTITUTO_LINK):
    return db.atualizar_concurso(
        nome, "Professor substituto", link, url_indice=URL_INDICE_PCI,
        data_fim_inscricao=IFSP_SUBSTITUTO_PRAZO, fase="inscricoes_abertas",
        fonte="pci_mcp", pci_id=IFSP_SUBSTITUTO_PCI,
    )


def _gravar_tecnico(db, nome=IFSP_NOME, link=IFSP_TECNICO_LINK):
    return db.atualizar_concurso(
        nome, "Tecnico-administrativo", link, url_indice=URL_INDICE_PCI,
        data_fim_inscricao=IFSP_TECNICO_PRAZO, fase="inscricoes_abertas",
        fonte="pci_mcp", pci_id=IFSP_TECNICO_PCI,
    )


class TestIdentidadePeloPciId:
    """R-80 a R-83: item com pci_id nao casa com linha de outro pci_id."""

    def test_pci_id_diferente_nao_casa_por_nome(self, db):
        _gravar_substituto(db, link="")

        assert db.buscar_registro(IFSP_NOME, pci_id=IFSP_TECNICO_PCI) is None

    def test_pci_id_diferente_nao_casa_por_link(self, db):
        _gravar_substituto(db, link=IFSP_SUBSTITUTO_LINK)

        assert db.buscar_registro(
            IFSP_NOME, link=IFSP_SUBSTITUTO_LINK, url_indice=URL_INDICE_PCI,
            pci_id=IFSP_TECNICO_PCI,
        ) is None

    def test_pci_id_diferente_nao_casa_por_entidade(self, db):
        # Sem o " - SP" o nome nao casa por (area, nome), so por entidade.
        _gravar_substituto(db, link="")

        assert db.buscar_registro(IFSP_NOME_SEM_UF, pci_id=IFSP_TECNICO_PCI) is None

    def test_pci_id_casa_com_linha_sem_pci_id_e_rechaveia(self, db):
        """R-81, ADR-0001: linha legada sem pci_id e rechaveada, nao duplicada."""
        id_legado = db.atualizar_concurso(
            IFSP_NOME, "legado das portas de HTML", IFSP_TECNICO_LINK,
            url_indice=URL_INDICE_PCI, fonte="pci",
        )

        id_mcp = _gravar_tecnico(db, link="")

        assert id_mcp == id_legado
        registro = db.buscar_registro("nome qualquer", pci_id=IFSP_TECNICO_PCI)
        assert registro["id"] == id_legado
        assert registro["pci_id"] == IFSP_TECNICO_PCI

    def test_item_sem_pci_id_mantem_a_ordem_de_hoje(self, db):
        """R-82: Gran e portas de HTML casam por link, nome e entidade como antes.

        O nome gravado e ASCII de proposito: o COLLATE NOCASE do SQLite so
        dobra ASCII, e um nome acentuado em maiusculas nao casaria pelo passo
        do nome, so pelo da entidade.

        Cada passo tem um competidor que so ele separa. "IFSP" (outro edital,
        id menor) e o mesmo orgao: se a busca por nome nao achasse "ifsp - sp"
        pelo passo do nome, a entidade devolveria o competidor, que e o mais
        antigo. E "Concurso IFSP", que nao e o nome de ninguem, so casa pela
        entidade, e ela devolve o mais antigo do orgao.
        """
        id_competidor = _gravar_tecnico(db, nome="IFSP")
        id_ = _gravar_substituto(db, nome="IFSP - SP")
        assert id_competidor < id_

        por_link = db.buscar_registro(
            "Concurso IFSP", link=IFSP_SUBSTITUTO_LINK, url_indice=URL_INDICE_PCI
        )
        por_nome = db.buscar_registro("ifsp - sp")
        por_entidade = db.buscar_registro("Concurso IFSP")

        assert por_link["id"] == por_nome["id"] == id_
        assert por_entidade["id"] == id_competidor

    def test_dois_editais_do_mesmo_orgao_viram_duas_linhas(self, db):
        """R-83: o segundo edital entra; nao vira INSERT que bate na unicidade."""
        id_substituto = _gravar_substituto(db)
        id_tecnico = _gravar_tecnico(db)

        assert id_substituto > 0
        assert id_tecnico > 0
        assert id_tecnico != id_substituto
        substituto = db.buscar_registro(IFSP_NOME, pci_id=IFSP_SUBSTITUTO_PCI)
        tecnico = db.buscar_registro(IFSP_NOME, pci_id=IFSP_TECNICO_PCI)
        assert (substituto["id"], substituto["data_fim_inscricao"], substituto["fase"]) == (
            id_substituto, IFSP_SUBSTITUTO_PRAZO, "inscricoes_abertas"
        )
        assert (tecnico["id"], tecnico["data_fim_inscricao"], tecnico["fase"]) == (
            id_tecnico, IFSP_TECNICO_PRAZO, "inscricoes_abertas"
        )

    def test_segunda_linha_nao_sobrescreve_o_prazo_da_primeira(self, db):
        """O caso exato do IFSP em 25/11: varreduras seguidas, prazo estavel.

        Antes, cada varredura gravava o prazo de um edital na linha do outro, e
        a matriz de decisao via "prazo mudou" duas vezes por varredura.
        """
        for _ in range(3):
            antes_substituto = db.buscar_registro(IFSP_NOME, pci_id=IFSP_SUBSTITUTO_PCI)
            _gravar_substituto(db)
            antes_tecnico = db.buscar_registro(IFSP_NOME, pci_id=IFSP_TECNICO_PCI)
            _gravar_tecnico(db)

            if antes_substituto is not None:
                assert antes_substituto["data_fim_inscricao"] == IFSP_SUBSTITUTO_PRAZO
            if antes_tecnico is not None:
                assert antes_tecnico["data_fim_inscricao"] == IFSP_TECNICO_PRAZO

        assert db.buscar_registro(IFSP_NOME, pci_id=IFSP_SUBSTITUTO_PCI)[
            "data_fim_inscricao"] == IFSP_SUBSTITUTO_PRAZO
        assert db.buscar_registro(IFSP_NOME, pci_id=IFSP_TECNICO_PCI)[
            "data_fim_inscricao"] == IFSP_TECNICO_PRAZO

    def test_renomear_para_o_nome_do_outro_edital_nao_funde_as_linhas(self, db):
        """Mesmo orgao, dois concursos: o terceiro caso da colisao de nome.

        O tecnico entra com o nome sem UF e depois volta com o nome exato do
        substituto. Os nomes sao a mesma entidade, mas os pci_id discordam:
        fundir apagaria a linha (e a estrela) do substituto. E o nome esta
        ocupado por outro edital, entao o tecnico fica com o nome que ja tinha
        (linha L07 da tabela da ADR-0005).
        """
        id_substituto = _gravar_substituto(db)
        db.atualizar_estado_usuario(id_substituto, "seguindo")
        id_tecnico = _gravar_tecnico(db, nome=IFSP_NOME_SEM_UF)

        assert _gravar_tecnico(db, nome=IFSP_NOME) == id_tecnico

        substituto = db.buscar_registro(IFSP_NOME, pci_id=IFSP_SUBSTITUTO_PCI)
        assert substituto["id"] == id_substituto
        assert substituto["estado_usuario"] == "seguindo"
        assert substituto["data_fim_inscricao"] == IFSP_SUBSTITUTO_PRAZO
        tecnico = db.buscar_registro(IFSP_NOME, pci_id=IFSP_TECNICO_PCI)
        assert (tecnico["id"], tecnico["nome"]) == (id_tecnico, IFSP_NOME_SEM_UF)

    def test_pci_id_rechaveia_pelo_link_com_nome_de_outra_entidade(self, db):
        """R-81 pelo link: o nome legado nao casaria nem por nome nem por entidade."""
        id_legado = db.atualizar_concurso(
            "Concurso técnico-administrativo 2026", "legado", IFSP_TECNICO_LINK,
            url_indice=URL_INDICE_PCI, fonte="pci",
        )

        id_mcp = _gravar_tecnico(db)

        assert id_mcp == id_legado
        registro = db.buscar_registro("", pci_id=IFSP_TECNICO_PCI)
        assert (registro["id"], registro["pci_id"]) == (id_legado, IFSP_TECNICO_PCI)

    def test_pci_id_rechaveia_por_entidade_sem_link_especifico(self, db):
        """R-81 por entidade: outro nome do mesmo orgao, nenhum link especifico."""
        id_legado = db.atualizar_concurso(
            IFSP_NOME_SEM_UF, "legado", "", fonte="gran",
        )

        id_mcp = _gravar_tecnico(db, link="")

        assert id_mcp == id_legado
        registro = db.buscar_registro("", pci_id=IFSP_TECNICO_PCI)
        assert (registro["id"], registro["pci_id"]) == (id_legado, IFSP_TECNICO_PCI)

    def test_pci_id_vazio_grava_como_nulo(self, db):
        """Vazio e nulo sao a mesma coisa para a chave canonica (SPEC-003, 3.1)."""
        db.atualizar_concurso("TRF1", "previsto", "", fonte="gran", pci_id="")

        assert db.buscar_registro("TRF1")["pci_id"] is None

    def test_pci_id_vazio_nao_apaga_o_pci_id_gravado(self, db):
        """Chamada com pci_id vazio e chamada sem pci_id: preserva o gravado."""
        id_tecnico = _gravar_tecnico(db)

        id_ = db.atualizar_concurso(
            IFSP_NOME, "sem chave", IFSP_TECNICO_LINK, url_indice=URL_INDICE_PCI, pci_id="",
        )

        assert id_ == id_tecnico
        registro = db.buscar_registro("", pci_id=IFSP_TECNICO_PCI)
        assert registro is not None, "o pci_id gravado se perdeu"
        assert (registro["id"], registro["status"]) == (id_tecnico, "sem chave")

    def test_linha_legada_com_pci_id_vazio_e_rechaveada(self, db):
        """R-81: linha legada com pci_id vazio e linha sem pci_id."""
        conn = sqlite3.connect(db.db_path)
        conn.execute(
            "INSERT INTO editais (area, nome, status, fonte, pci_id) "
            "VALUES ('TI', ?, 'legado', 'pci', '')",
            (IFSP_NOME,),
        )
        conn.commit()
        conn.close()

        assert _gravar_tecnico(db, link="") == 1
        assert db.buscar_registro("", pci_id=IFSP_TECNICO_PCI)["id"] == 1

    @pytest.mark.parametrize("fallback", ["link", "nome", "entidade"])
    def test_pci_id_legado_nao_vazio_recusa_outro_pci_id_nos_tres_fallbacks(self, db, fallback):
        """Nulo e so NULL ou '': qualquer outro valor gravado e chave de outro edital.

        A linha legada tem pci_id " " (gravado antes de a escrita normalizar).
        Nao e vazio, entao e chave, e um item com outro pci_id nao casa com ela
        por nenhum fallback. Um criterio de nulidade na busca e outro na fusao
        e o que permitia descartar uma chave canonica valida.

        Cada caso alcanca o SEU fallback e nao escorrega para o seguinte. No de
        nome, o nome e ASCII de proposito: o COLLATE NOCASE do SQLite so dobra
        ASCII, e um nome acentuado em maiusculas nao casaria por nome, so por
        entidade.
        """
        nome_gravado, busca = {
            "link": (IFSP_NOME, dict(
                nome="Outro nome", link=IFSP_SUBSTITUTO_LINK, url_indice=URL_INDICE_PCI)),
            "nome": ("IFSP", dict(nome="ifsp")),
            "entidade": (IFSP_NOME, dict(nome=IFSP_NOME_SEM_UF)),
        }[fallback]
        conn = sqlite3.connect(db.db_path)
        conn.execute(
            "INSERT INTO editais (area, nome, status, link, fonte, pci_id) "
            "VALUES ('TI', ?, 'legado', ?, 'pci', ' ')",
            (nome_gravado, IFSP_SUBSTITUTO_LINK),
        )
        conn.commit()
        conn.close()

        assert db.buscar_registro(**busca, pci_id=IFSP_TECNICO_PCI) is None
        legada = db.buscar_registro("", pci_id=" ")
        assert (legada["id"], legada["nome"], legada["status"]) == (1, nome_gravado, "legado")

    def test_chave_com_espaco_no_fim_e_outro_edital_na_unicidade(self, db):
        """So NULL e '' contam como ausencia de chave, tambem para o indice.

        "296538 " (espaco no fim) nao e nula nem e "296538": e outra chave, e
        os dois editais de mesmo nome coexistem. Um indice que tirasse o espaco
        os faria colidir, e a segunda escrita se perderia.
        """
        id_limpa = db.atualizar_concurso(IFSP_NOME, "chave limpa", pci_id="296538")
        id_espaco = db.atualizar_concurso(IFSP_NOME, "chave com espaco", pci_id="296538 ")

        assert id_limpa > 0 and id_espaco > 0 and id_limpa != id_espaco
        limpa = db.buscar_registro("", pci_id="296538")
        espaco = db.buscar_registro("", pci_id="296538 ")
        assert (limpa["id"], limpa["status"]) == (id_limpa, "chave limpa")
        assert (espaco["id"], espaco["status"]) == (id_espaco, "chave com espaco")

    def test_atualizacao_sem_pci_id_preserva_as_duas_linhas_e_as_duas_chaves(self, db):
        """A linha legada de pci_id " " nao absorve a linha de outro pci_id.

        "IFSP" (pci_id " ", casada pelo link) assume o nome "IFSP - SP", que e
        o da linha do 296044. Sao o mesmo orgao, mas as chaves discordam: sao
        dois editais, e os dois sobrevivem com id e pci_id intactos.
        """
        link_gran = "https://blog.grancursosonline.com.br/concurso-ifsp/"
        url_gran = "https://blog.grancursosonline.com.br/concursos-ti/"
        conn = sqlite3.connect(db.db_path)
        conn.executemany(
            "INSERT INTO editais (area, nome, status, link, fonte, pci_id) "
            "VALUES ('TI', ?, ?, ?, ?, ?)",
            [("IFSP", "legado", link_gran, "gran", " "),
             ("IFSP - SP", "substituto", None, "pci_mcp", IFSP_SUBSTITUTO_PCI)],
        )
        conn.commit()
        conn.close()

        assert db.atualizar_concurso("IFSP - SP", "novo", link_gran, url_indice=url_gran) == 1

        substituto = db.buscar_registro("", pci_id=IFSP_SUBSTITUTO_PCI)
        assert substituto is not None, "o pci_id gravado se perdeu"
        assert (substituto["id"], substituto["status"]) == (2, "substituto")
        legada = db.buscar_registro("", link=link_gran, url_indice=url_gran)
        assert (legada["id"], legada["pci_id"], legada["status"]) == (1, " ", "novo")

    def test_colisao_irresolvivel_vira_erro_no_log_nao_silencio(self, db, caplog):
        """R-86: a escrita que bate na unicidade sai no log como erro nomeado.

        A regra de identidade resolve toda colisao que ela consegue ver. A
        janela do outro escritor entre a busca e a escrita fechou com a
        transacao protegida (R-98); o que sobra e a linha que aparece mesmo
        assim, e a guarda tem de continuar nomeando o erro. O gatilho abaixo
        faz esse papel, gravando o mesmo edital imediatamente antes do
        INSERT.
        """
        conn = sqlite3.connect(db.db_path)
        conn.execute(
            """
            CREATE TRIGGER outro_escritor BEFORE INSERT ON editais
            WHEN NEW.pci_id = '296538'
            BEGIN
                INSERT INTO editais (area, nome, status, pci_id, fonte)
                VALUES (NEW.area, NEW.nome, 'gravado por outro processo', NEW.pci_id, 'pci_mcp');
            END
            """
        )
        conn.commit()
        conn.close()

        with caplog.at_level("ERROR", logger="DatabaseManager"):
            id_ = _gravar_tecnico(db)

        assert id_ == 0
        erros = [r.getMessage() for r in caplog.records if r.levelname == "ERROR"]
        assert any(
            "colisao de identidade" in m.lower() and IFSP_TECNICO_PCI in m for m in erros
        )

    def test_colisao_na_escrita_deixa_as_duas_linhas_como_estavam(self, db, caplog):
        """R-86: a escrita perdida sai nomeada e nao deixa o banco pela metade.

        Duas grafias do Gran do mesmo orgao. A atualizacao pelo link disputa o
        nome "IFSP" e a escrita final falha (o gatilho faz o papel da colisao
        que o codigo nao previu). O erro sai nomeado e o banco continua com as
        duas linhas como estavam. E o log nao anuncia a fusao que o rollback
        desfez: `Fundido` so sai depois do commit.
        """
        link_gran = "https://blog.grancursosonline.com.br/concurso-ifsp/"
        url_gran = "https://blog.grancursosonline.com.br/concursos-ti/"
        conn = sqlite3.connect(db.db_path)
        conn.executemany(
            "INSERT INTO editais (area, nome, status, link, fonte) VALUES ('TI', ?, ?, ?, 'gran')",
            [("IFSP - SP", "casada", link_gran), ("IFSP", "grafia", None)],
        )
        conn.execute(
            """
            CREATE TRIGGER escrita_final_falha BEFORE UPDATE ON editais
            WHEN NEW.status = 'novo'
            BEGIN
                SELECT RAISE(ABORT, 'UNIQUE constraint failed: editais.nome (simulado)');
            END
            """
        )
        conn.commit()
        conn.close()

        with caplog.at_level("INFO", logger="DatabaseManager"):
            id_ = db.atualizar_concurso("IFSP", "novo", link_gran, url_indice=url_gran)

        assert id_ == 0
        erros = [r.getMessage() for r in caplog.records if r.levelname == "ERROR"]
        assert any("colisao de identidade" in m.lower() for m in erros)
        anuncios = [r.getMessage() for r in caplog.records if "Fundido" in r.getMessage()]
        assert anuncios == [], f"fusao revertida anunciada no log: {anuncios}"
        assert db.contar_por_fonte("gran") == 2
        casada = db.buscar_registro("", link=link_gran, url_indice=url_gran)
        assert (casada["id"], casada["nome"], casada["status"]) == (1, "IFSP - SP", "casada")
        grafia = db.buscar_registro("IFSP")
        assert (grafia["id"], grafia["nome"], grafia["status"]) == (2, "IFSP", "grafia")

    def test_so_a_recusa_por_unicidade_entra_na_lista_do_alerta(self, db, caplog):
        """R-97: a lista do alerta so recebe a escrita recusada por unicidade.

        Duas escritas falham com `sqlite3.IntegrityError`, as duas do SQLite
        de verdade. A primeira bate na unicidade (o gatilho do outro
        escritor); a segunda e um NOT NULL, que nao e unicidade nenhuma. O
        log nomeado sai nas duas, como em todo erro de integridade; a lista
        do alerta so na primeira, porque so ela e colisao de identidade.
        """
        db.conn.execute(
            """
            CREATE TRIGGER outro_escritor BEFORE INSERT ON editais
            WHEN NEW.pci_id = '296001'
            BEGIN
                INSERT INTO editais (area, nome, status, pci_id, fonte)
                VALUES (NEW.area, NEW.nome, 'gravado por outro processo', NEW.pci_id, 'pci_mcp');
            END
            """
        )
        db.conn.commit()

        with caplog.at_level("ERROR", logger="DatabaseManager"):
            id_colisao = db.atualizar_concurso(
                "Prefeitura de Gaspar - SC", "concurso aberto",
                "https://www.pciconcursos.com.br/noticias/concurso-296001",
                fonte="pci_mcp", pci_id="296001",
            )
            id_sem_status = db.atualizar_concurso(
                "Tribunal de Justiça de Santa Catarina", None, ""
            )

        assert (id_colisao, id_sem_status) == (0, 0)

        erros = [r.getMessage() for r in caplog.records if r.levelname == "ERROR"]
        log_da_colisao = [
            m for m in erros
            if "COLISAO DE IDENTIDADE nao resolvida na area TI: "
            "nome='Prefeitura de Gaspar - SC' pci_id='296001'" in m
        ]
        log_do_not_null = [
            m for m in erros
            if "COLISAO DE IDENTIDADE nao resolvida na area TI: "
            "nome='Tribunal de Justiça de Santa Catarina' pci_id=None" in m
        ]
        assert len(log_da_colisao) == 1
        assert "UNIQUE constraint failed" in log_da_colisao[0]
        assert len(log_do_not_null) == 1
        assert "NOT NULL constraint failed" in log_do_not_null[0]

        assert db.colisoes_de_identidade == [
            {"area": "TI", "nome": "Prefeitura de Gaspar - SC", "pci_id": "296001"}
        ]


# ---------------------------------------------------------------------------
# O nome da linha casada: os casos em que o nome atual fica
# ---------------------------------------------------------------------------
#
# Oraculo: a tabela de decisao da ADR-0005 (R-100), que substituiu o R-99.
# Os testes desta classe nasceram com o R-99 e afirmam o lado conservador da
# tabela: quando a linha em conflito e outro orgao ou outro edital (chaves que
# discordam), a linha casada mantem o nome atual, o conflito vai para o log e
# nenhuma linha some. Os estados em que a tabela funde estao na
# TestTabelaDeNome, linha a linha.

URL_INDICE_GRAN = "https://blog.grancursosonline.com.br/concursos-ti/"
LINK_GRAN_A = "https://blog.grancursosonline.com.br/concurso-ifsp-a/"
LINK_GRAN_C = "https://blog.grancursosonline.com.br/concurso-ifsp-c/"
LINK_GRAN_D = "https://blog.grancursosonline.com.br/concurso-ifsp-d/"
TJPR_NOME = "TJPR - Tribunal de Justiça do Paraná"
TJPR_LINK = "https://www.pciconcursos.com.br/noticias/tjpr-abre-concurso-publico"


def _plantar(db_path, linhas):
    """Monta o estado do banco que a API nao produz sozinha.

    Duas grafias do mesmo orgao sem chave, por exemplo, sao linhas legadas de
    antes do casamento por entidade: o `atualizar_concurso` de hoje casaria a
    segunda com a primeira. Cada linha e (id, nome, status, link, fonte, pci_id).
    """
    conn = sqlite3.connect(db_path)
    conn.executemany(
        "INSERT INTO editais (id, area, nome, status, link, fonte, pci_id) "
        "VALUES (?, 'TI', ?, ?, ?, ?, ?)",
        linhas,
    )
    conn.commit()
    conn.close()


def _id_pela_chave(db, link, pci_id):
    """O id da linha achada pela chave mais forte que ela tem, ou None."""
    if pci_id:
        registro = db.buscar_registro("", pci_id=pci_id)
    else:
        registro = db.buscar_registro("", link=link, url_indice=URL_INDICE_GRAN)
    return registro["id"] if registro else None


def _avisos_de_colisao(caplog, *nomes):
    return [
        r.getMessage() for r in caplog.records
        if r.levelno >= logging.WARNING and all(n in r.getMessage() for n in nomes)
    ]


class TestNomeConservador:
    """O nome novo vence quando ninguem o ocupa, e nao vence de outro edital ou orgao."""

    def test_nome_novo_vence_quando_ninguem_ocupa(self, db):
        """O unico caminho em que o nome muda: o nome novo esta livre na area."""
        id_ifsp = db.atualizar_concurso(
            "IFSP - SP", "antes", LINK_GRAN_A, url_indice=URL_INDICE_GRAN, fonte="gran"
        )
        id_tjpr = db.atualizar_concurso(
            TJPR_NOME, "tribunal", TJPR_LINK, url_indice=URL_INDICE_GRAN, fonte="gran"
        )

        id_ = db.atualizar_concurso(
            IFSP_NOME, "depois", LINK_GRAN_A, url_indice=URL_INDICE_GRAN
        )

        assert id_ == id_ifsp
        ifsp = db.buscar_registro("", link=LINK_GRAN_A, url_indice=URL_INDICE_GRAN)
        assert (ifsp["id"], ifsp["nome"], ifsp["status"]) == (id_ifsp, IFSP_NOME, "depois")
        tjpr = db.buscar_registro(TJPR_NOME)
        assert (tjpr["id"], tjpr["status"]) == (id_tjpr, "tribunal")

    @pytest.mark.parametrize(
        "nome_do_conflito",
        ["IFSP", TJPR_NOME],
        ids=["mesmo_orgao", "outro_orgao"],
    )
    def test_nome_em_conflito_mantem_o_nome_atual_e_loga(self, db, caplog, nome_do_conflito):
        """Outro edital do mesmo orgao ou outro orgao: o nome atual fica.

        A linha 1 e casada pelo link e chega com o nome da linha 2. As chaves
        das duas discordam, entao a linha 2 e outro edital (tabela da ADR-0005,
        L07 e L12): ela continua no banco, com o nome e o status dela.
        """
        _plantar(db.db_path, [
            (1, "IFSP - SP", "casada", LINK_GRAN_A, "pci_mcp", IFSP_TECNICO_PCI),
            (2, nome_do_conflito, "conflito", LINK_GRAN_C, "pci_mcp", IFSP_SUBSTITUTO_PCI),
        ])

        with caplog.at_level("WARNING", logger="DatabaseManager"):
            id_ = db.atualizar_concurso(
                nome_do_conflito, "novo", LINK_GRAN_A, url_indice=URL_INDICE_GRAN
            )

        assert id_ == 1
        casada = db.buscar_registro("", link=LINK_GRAN_A, url_indice=URL_INDICE_GRAN)
        assert (casada["id"], casada["nome"], casada["status"]) == (1, "IFSP - SP", "novo")
        conflito = db.buscar_registro("", link=LINK_GRAN_C, url_indice=URL_INDICE_GRAN)
        assert (conflito["id"], conflito["nome"], conflito["status"]) == (
            2, nome_do_conflito, "conflito"
        )
        assert _avisos_de_colisao(caplog, nome_do_conflito, "IFSP - SP")

    def test_nome_em_conflito_so_de_caixa_tambem_mantem_o_nome_atual(self, db):
        """COLLATE NOCASE: "ifsp" ocupa o nome "IFSP".

        As chaves discordam (outro edital, linha L07 da tabela): so a caixa
        separa os dois nomes, e isso nao basta para o nome novo vencer.
        """
        _plantar(db.db_path, [
            (1, "IFSP - SP", "casada", LINK_GRAN_A, "pci_mcp", IFSP_TECNICO_PCI),
            (2, "ifsp", "conflito", LINK_GRAN_C, "pci_mcp", IFSP_SUBSTITUTO_PCI),
        ])

        assert db.atualizar_concurso("IFSP", "novo", LINK_GRAN_A, url_indice=URL_INDICE_GRAN) == 1

        casada = db.buscar_registro("", link=LINK_GRAN_A, url_indice=URL_INDICE_GRAN)
        assert (casada["nome"], casada["status"]) == ("IFSP - SP", "novo")
        assert db.buscar_registro("IFSP")["id"] == 2

    # Cada cenario: linhas plantadas e a atualizacao (nome, link, pci_id).
    # Os quatro cenarios de grafias do mesmo orgao sem chave discordante que
    # o R-99 tambem mantinha separados (duas e tres grafias sem chave, casada
    # com chave e grafia sem, casada sem chave e grafia com) sao, pela tabela
    # da ADR-0005, as linhas L03, L13, L06 e L05: fundem, e estao provados na
    # TestTabelaDeNome com o resultado que a tabela manda.
    CENARIOS_SEM_FUSAO = {
        "rechave_com_nome_de_outro_edital": (
            [(1, "IFSP - SP", "a", LINK_GRAN_A, "gran", None),
             (2, "IFSP", "b", LINK_GRAN_C, "pci_mcp", IFSP_SUBSTITUTO_PCI)],
            ("IFSP", LINK_GRAN_A, IFSP_TECNICO_PCI),
        ),
        "nome_de_outro_orgao": (
            [(1, "IFSP - SP", "a", LINK_GRAN_A, "pci_mcp", IFSP_TECNICO_PCI),
             (2, TJPR_NOME, "b", TJPR_LINK, "pci_mcp", IFSP_SUBSTITUTO_PCI)],
            (TJPR_NOME, LINK_GRAN_A, None),
        ),
    }

    @pytest.mark.parametrize("cenario", list(CENARIOS_SEM_FUSAO))
    def test_nenhum_caminho_funde_ou_apaga_linha(self, db, cenario):
        linhas, (nome, link, pci_id) = self.CENARIOS_SEM_FUSAO[cenario]
        _plantar(db.db_path, linhas)
        fontes = {linha[4] for linha in linhas}
        contagem_antes = {f: db.contar_por_fonte(f) for f in fontes}

        id_ = db.atualizar_concurso(
            nome, "novo", link, url_indice=URL_INDICE_GRAN, pci_id=pci_id
        )

        assert id_ == 1
        assert {f: db.contar_por_fonte(f) for f in fontes} == contagem_antes
        # A linha 1 pode ter ganho a chave do item (rechave): procura por ela.
        chave_da_linha_1 = pci_id or linhas[0][5]
        assert _id_pela_chave(db, linhas[0][3], chave_da_linha_1) == 1
        for id_esperado, _, status, link_da_linha, _, pci_da_linha in linhas[1:]:
            registro = db.buscar_registro(
                "", link=link_da_linha, url_indice=URL_INDICE_GRAN, pci_id=pci_da_linha or ""
            )
            assert (registro["id"], registro["status"]) == (id_esperado, status)

    def test_nome_nao_vira_de_outro_orgao_o_caso_do_parecer_5(self, db):
        """A regressao do quarto defeito, pelo cenario exato do parecer.

        O IFSP (296538, link /a) e o TJPR (296044, link /b) tem chaves
        distintas. Uma atualizacao sem chave chega com o nome do TJPR e o link
        do IFSP: casa com o IFSP pelo link, mas o nome do TJPR esta ocupado.
        O IFSP continua IFSP, e a busca sem chave por TJPR acha o TJPR.
        """
        id_ifsp = db.atualizar_concurso(
            "IFSP - SP", "A antes", IFSP_TECNICO_LINK, url_indice=URL_INDICE_PCI,
            fonte="pci_mcp", pci_id=IFSP_TECNICO_PCI,
        )
        id_tjpr = db.atualizar_concurso(
            "TJPR", "B antes", TJPR_LINK, url_indice=URL_INDICE_PCI,
            fonte="pci_mcp", pci_id=IFSP_SUBSTITUTO_PCI,
        )
        assert (id_ifsp, id_tjpr) == (1, 2)

        id_ = db.atualizar_concurso(
            "TJPR", "A depois", IFSP_TECNICO_LINK, url_indice=URL_INDICE_PCI
        )

        assert id_ == 1
        ifsp = db.buscar_registro("", pci_id=IFSP_TECNICO_PCI)
        assert (ifsp["id"], ifsp["nome"], ifsp["status"]) == (1, "IFSP - SP", "A depois")
        tjpr = db.buscar_registro("TJPR")
        assert (tjpr["id"], tjpr["nome"], tjpr["status"]) == (2, "TJPR", "B antes")


# ---------------------------------------------------------------------------
# R-100: a tabela de decisao do nome e da fusao, linha a linha
# ---------------------------------------------------------------------------
#
# Oraculo: a tabela da ADR-0005, secao "Nome da linha casada: a tabela de
# decisao (R-100)", escrita a mao antes do codigo. Cada entrada de
# LINHAS_DA_TABELA e uma linha dela: o estado plantado, o item, e o que a
# tabela manda (nome final da linha casada, quais linhas sobrevivem, chave
# final, log). Nenhum valor esperado foi lido do comportamento do codigo.
#
# Em todo cenario a linha casada e a 1: o item chega com o link dela, e
# quando traz pci_id ou ninguem mais o tem, ou a 1 e a de menor id que o tem.
# Da L00 a L28 ela se chama "IFSP - SP"; mesmo orgao: o nome novo e "IFSP";
# outro orgao: "TJPR". Na L29 e na L30, numero distinto: ela e o TRF 6 e o
# nome novo e o do TRF 2.

K1, K2, K3 = "296538", "296044", "296999"
ATUAL = "IFSP - SP"

# Os tres nomes reais do grupo medido em producao em 01/12/2026 (area TI,
# todos sem pci_id), com os ids que tinham la. Tres tribunais diferentes que
# `mesma_entidade` diz serem o mesmo orgao.
TRF_3, TRF_2, TRF_6 = "Concurso TRF 3 (MS/SP)", "Concurso TRF 2", "Concurso TRF 6"
IDS_TRF = {TRF_3: 1259, TRF_2: 1318, TRF_6: 1405}

# Os motivos do `COLISAO DE NOME`, como a ADR-0005 os escreve.
OUTRO_ORGAO = "outro orgao"
OUTRO_EDITAL = "outro edital do mesmo orgao"
EDITAIS_DISTINTOS = "as linhas em conflito sao editais distintos entre si"
NUMERO_DISTINTO = "numero distinto no nome"


def _link_da_linha(id_):
    return f"https://blog.grancursosonline.com.br/concurso-linha-{id_}/"


def _plantar_linhas(db, linhas):
    """Planta linhas pela conexao do manager. Cada linha e um dict com ao
    menos `id`, `nome` e `pci_id`; o resto tem padrao."""
    for linha in linhas:
        completa = {
            "area": "TI",
            "status": f"linha {linha['id']}",
            "link": _link_da_linha(linha["id"]),
            "fonte": "pci_mcp" if linha.get("pci_id") else "gran",
            "estado_usuario": "ativo",
            **linha,
        }
        colunas = ", ".join(completa)
        marcas = ", ".join("?" for _ in completa)
        db.conn.execute(
            f"INSERT INTO editais ({colunas}) VALUES ({marcas})", tuple(completa.values())
        )
    db.conn.commit()


def _linhas(*tuplas):
    """(id, nome, pci_id) -> dicts de _plantar_linhas."""
    return [{"id": i, "nome": n, "pci_id": k} for i, n, k in tuplas]


def _ler_linha(db, id_):
    """A linha plantada com este id, pelo link unico dela, ou None se sumiu."""
    return db.buscar_registro("", link=_link_da_linha(id_), url_indice=URL_INDICE_GRAN)


def _atualizar_pela_linha_1(db, nome, pci_id):
    return db.atualizar_concurso(
        nome, "novo", _link_da_linha(1), url_indice=URL_INDICE_GRAN, pci_id=pci_id
    )


def _dobra_ascii(texto):
    """A comparacao do COLLATE NOCASE do SQLite: so A-Z viram a-z."""
    return "".join(c.lower() if "A" <= c <= "Z" else c for c in texto)


# Linha -> (linhas plantadas, (nome novo, pci_id do item), esperado).
# Esperado: (nome final da linha 1, ids que sobrevivem, chave final, log),
# com log em None (nenhum), "fusao" (um `Fundido` INFO por linha que some) ou
# o motivo do unico `COLISAO DE NOME` WARNING.
LINHAS_DA_TABELA = {
    "L00": (_linhas((1, ATUAL, None), (2, "ifsp - sp", None)),
            (ATUAL, None), (ATUAL, {1, 2}, None, None)),
    "L01": (_linhas((1, ATUAL, None), (2, "TJPR", None)),
            ("IFSP", None), ("IFSP", {1, 2}, None, None)),
    "L02": (_linhas((1, ATUAL, None), (2, "UNESP", None)),
            ("TJPR", None), ("TJPR", {1, 2}, None, None)),
    "L03": (_linhas((1, ATUAL, None), (2, "IFSP", None)),
            ("IFSP", None), ("IFSP", {1}, None, "fusao")),
    "L04": (_linhas((1, ATUAL, K1), (2, "IFSP", K1)),
            ("IFSP", K1), ("IFSP", {1}, K1, "fusao")),
    "L05": (_linhas((1, ATUAL, None), (2, "IFSP", K1)),
            ("IFSP", None), ("IFSP", {1}, K1, "fusao")),
    "L06": (_linhas((1, ATUAL, K1), (2, "IFSP", None)),
            ("IFSP", None), ("IFSP", {1}, K1, "fusao")),
    "L07": (_linhas((1, ATUAL, K1), (2, "IFSP", K2)),
            ("IFSP", None), (ATUAL, {1, 2}, K1, OUTRO_EDITAL)),
    "L08": (_linhas((1, ATUAL, None), (2, "TJPR", None)),
            ("TJPR", None), (ATUAL, {1, 2}, None, OUTRO_ORGAO)),
    "L09": (_linhas((1, ATUAL, K1), (2, "TJPR", K1)),
            ("TJPR", K1), (ATUAL, {1, 2}, K1, OUTRO_ORGAO)),
    "L10": (_linhas((1, ATUAL, None), (2, "TJPR", K2)),
            ("TJPR", None), (ATUAL, {1, 2}, None, OUTRO_ORGAO)),
    "L11": (_linhas((1, ATUAL, None), (2, "TJPR", None)),
            ("TJPR", K1), (ATUAL, {1, 2}, K1, OUTRO_ORGAO)),
    "L12": (_linhas((1, ATUAL, K1), (2, "TJPR", K2)),
            ("TJPR", None), (ATUAL, {1, 2}, K1, OUTRO_ORGAO)),
    "L13": (_linhas((1, ATUAL, None), (2, "ifsp", None), (3, "IFSP", None)),
            ("IFSP", None), ("IFSP", {1}, None, "fusao")),
    "L14": (_linhas((1, ATUAL, K1), (2, "ifsp", K1), (3, "IFSP", K1)),
            ("IFSP", K1), ("IFSP", {1}, K1, "fusao")),
    "L15": (_linhas((1, ATUAL, None), (2, "ifsp", K1), (3, "IFSP", K1)),
            ("IFSP", None), ("IFSP", {1}, K1, "fusao")),
    "L16": (_linhas((1, ATUAL, None), (2, "ifsp", K1), (3, "IFSP", K2)),
            ("IFSP", None), (ATUAL, {1, 2, 3}, None, EDITAIS_DISTINTOS)),
    "L17": (_linhas((1, ATUAL, None), (2, "ifsp", None), (3, "IFSP", None)),
            ("IFSP", K1), ("IFSP", {1}, K1, "fusao")),
    "L18": (_linhas((1, ATUAL, K1), (2, "ifsp", K2), (3, "IFSP", K3)),
            ("IFSP", None), (ATUAL, {1, 2, 3}, K1, OUTRO_EDITAL)),
    "L19": (_linhas((1, ATUAL, None), (2, "ifsp", None), (3, "IFSP", K1)),
            ("IFSP", None), ("IFSP", {1}, K1, "fusao")),
    "L20": (_linhas((1, ATUAL, None), (2, "ifsp", None), (3, "IFSP", K1), (4, "Ifsp", K2)),
            ("IFSP", None), (ATUAL, {1, 2, 3, 4}, None, EDITAIS_DISTINTOS)),
    "L21": (_linhas((1, ATUAL, K1), (2, "ifsp", None), (3, "IFSP", K1)),
            ("IFSP", None), ("IFSP", {1}, K1, "fusao")),
    "L22": (_linhas((1, ATUAL, K1), (2, "ifsp", None), (3, "IFSP", K1), (4, "Ifsp", K2)),
            ("IFSP", None), (ATUAL, {1, 2, 3, 4}, K1, OUTRO_EDITAL)),
    "L23": (_linhas((1, ATUAL, None), (2, "tjpr", None), (3, "TJPR", None)),
            ("TJPR", None), (ATUAL, {1, 2, 3}, None, OUTRO_ORGAO)),
    "L24": (_linhas((1, ATUAL, K1), (2, "tjpr", K1), (3, "TJPR", K1)),
            ("TJPR", K1), (ATUAL, {1, 2, 3}, K1, OUTRO_ORGAO)),
    "L25": (_linhas((1, ATUAL, None), (2, "tjpr", K2), (3, "TJPR", K2)),
            ("TJPR", None), (ATUAL, {1, 2, 3}, None, OUTRO_ORGAO)),
    "L26": (_linhas((1, ATUAL, None), (2, "tjpr", None), (3, "TJPR", None)),
            ("TJPR", K1), (ATUAL, {1, 2, 3}, K1, OUTRO_ORGAO)),
    "L27": (_linhas((1, ATUAL, K1), (2, "tjpr", K2), (3, "TJPR", K3)),
            ("TJPR", None), (ATUAL, {1, 2, 3}, K1, OUTRO_ORGAO)),
    "L28": (_linhas((1, ATUAL, K1), (2, "tjpr", None), (3, "TJPR", K1), (4, "Tjpr", K2)),
            ("TJPR", None), (ATUAL, {1, 2, 3, 4}, K1, OUTRO_ORGAO)),
    "L29": (_linhas((1, TRF_6, None), (2, TRF_2, None), (3, TRF_3, None)),
            (TRF_2, None), (TRF_6, {1, 2, 3}, None, NUMERO_DISTINTO)),
    "L30": (_linhas((1, TRF_6, None), (2, "UNESP", None)),
            (TRF_2, None), (TRF_2, {1, 2}, None, None)),
}


def _cenarios_gerados():
    """Todo estado de ate tres linhas em conflito, para o teste de propriedade.

    Sem oraculo por cenario: o teste so afirma o invariante. A linha casada e
    sempre a 1, pelos mesmos motivos da tabela; o item traz a chave dela, uma
    chave que ninguem tem, ou nenhuma. Cada linha em conflito tem uma chave
    entre nenhuma, K1 e K2, e um estado do usuario que passa por seguindo,
    ignorado e ativo.
    """
    chave_ausente = "296777"
    estados = ("seguindo", "ignorado", "ativo")
    for chave_casada, chave_item in [(None, None), (None, chave_ausente), (K1, None), (K1, K1)]:
        for nome_novo, grafias in [("IFSP", ("IFSP", "ifsp", "Ifsp")),
                                   ("TJPR", ("TJPR", "tjpr", "Tjpr"))]:
            for quantas in range(4):
                for chaves in itertools.product([None, K1, K2], repeat=quantas):
                    linhas = [{"id": 1, "nome": ATUAL, "pci_id": chave_casada}]
                    linhas += [
                        {"id": i + 2, "nome": grafias[i], "pci_id": chaves[i],
                         "estado_usuario": estados[i % 3]}
                        for i in range(quantas)
                    ]
                    yield linhas, (nome_novo, chave_item)


class TestTabelaDeNome:
    """R-100: cada linha da tabela de decisao da ADR-0005, e o invariante dela."""

    @pytest.mark.parametrize("linha", list(LINHAS_DA_TABELA))
    def test_linha_da_tabela_de_nome(self, db, caplog, linha):
        linhas, (nome_novo, chave_item), esperado = LINHAS_DA_TABELA[linha]
        nome_final, sobrevivem, chave_final, log = esperado
        _plantar_linhas(db, linhas)

        with caplog.at_level("INFO", logger="DatabaseManager"):
            id_ = _atualizar_pela_linha_1(db, nome_novo, chave_item)

        assert id_ == 1
        casada = _ler_linha(db, 1)
        assert (casada["nome"], casada["pci_id"], casada["status"]) == (
            nome_final, chave_final, "novo"
        )
        for plantada in linhas[1:]:
            depois = _ler_linha(db, plantada["id"])
            if plantada["id"] in sobrevivem:
                assert depois is not None, f"id={plantada['id']} sumiu"
                assert (depois["id"], depois["nome"], depois["pci_id"], depois["status"]) == (
                    plantada["id"], plantada["nome"], plantada["pci_id"],
                    f"linha {plantada['id']}",
                )
            else:
                assert depois is None, f"id={plantada['id']} deveria ter sido fundida"

        fusoes = [(r.levelname, r.getMessage()) for r in caplog.records
                  if r.getMessage().startswith("Fundido id=")]
        colisoes = [(r.levelname, r.getMessage()) for r in caplog.records
                    if "COLISAO DE NOME" in r.getMessage()]
        nome_atual = linhas[0]["nome"]
        conflitos = [c for c in linhas[1:] if _dobra_ascii(c["nome"]) == _dobra_ascii(nome_novo)]
        if log == "fusao":
            assert sorted(fusoes) == sorted(
                ("INFO", f"Fundido id={c['id']} ({c['nome']!r}) em id=1; "
                         "estado preservado: ativo.")
                for c in linhas[1:] if c["id"] not in sobrevivem
            )
            assert colisoes == []
        elif log is not None:
            assert fusoes == []
            assert len(colisoes) == 1
            nivel, mensagem = colisoes[0]
            assert nivel == "WARNING"
            assert f"Motivo: {log}." in mensagem
            assert repr(nome_novo) in mensagem
            assert f"mantendo {nome_atual!r} em id=1." in mensagem
            for c in conflitos:
                assert f"id={c['id']} ({c['nome']!r})" in mensagem
        else:
            assert fusoes == [] and colisoes == []

    def test_invariante_nunca_devolve_nome_novo_com_conflito_nao_fundido(self, db):
        """A propriedade, sobre a tabela inteira e sobre todo estado gerado.

        Em todo cenario: (1) se a linha casada termina com o nome novo, nenhuma
        outra linha da area tem esse nome, sem diferenca de caixa; (2) so some
        linha quando o nome novo vence, e so linha que estava em conflito; (3)
        uma estrela nunca some: a linha que a tinha sobrevive com ela, ou a
        linha casada a herdou.
        """
        cenarios = [(linhas, item) for linhas, item, _ in LINHAS_DA_TABELA.values()]
        cenarios += list(_cenarios_gerados())
        assert len(cenarios) > 300

        for linhas, (nome_novo, chave_item) in cenarios:
            db.conn.execute("DELETE FROM editais")
            db.conn.commit()
            _plantar_linhas(db, linhas)
            contexto = f"cenario {linhas!r} com item {(nome_novo, chave_item)!r}"

            assert _atualizar_pela_linha_1(db, nome_novo, chave_item) == 1, contexto
            casada = _ler_linha(db, 1)
            nome_atual = linhas[0]["nome"]
            assert casada["nome"] in (nome_atual, nome_novo), contexto
            renomeou = casada["nome"] != nome_atual

            sumiram = []
            for plantada in linhas[1:]:
                depois = _ler_linha(db, plantada["id"])
                if depois is None:
                    sumiram.append(plantada)
                    continue
                if renomeou:
                    assert _dobra_ascii(depois["nome"]) != _dobra_ascii(casada["nome"]), (
                        f"{contexto}: o nome novo ficou com id={depois['id']} ao lado"
                    )
                if plantada.get("estado_usuario") == "seguindo":
                    assert depois["estado_usuario"] == "seguindo", contexto

            if sumiram:
                assert renomeou, f"{contexto}: linha sumiu sem troca de nome"
                assert all(
                    _dobra_ascii(s["nome"]) == _dobra_ascii(nome_novo) for s in sumiram
                ), f"{contexto}: sumiu linha que nao estava em conflito"
            if any(s.get("estado_usuario") == "seguindo" for s in sumiram):
                assert casada["estado_usuario"] == "seguindo", f"{contexto}: a estrela sumiu"

    def test_chave_que_difere_so_por_espaco_e_outro_edital_na_fusao(self, db, caplog):
        """L07 pelo criterio unico de nulidade: o espaco no fim compoe a chave.

        "296538 " nao e nula nem e "296538". Atualizar a linha de "296538" para
        o nome da outra e disputar o nome com outro edital do mesmo orgao:
        nada funde, os dois editais seguem legiveis pela propria chave.
        """
        _plantar_linhas(db, _linhas((1, ATUAL, "296538"), (2, "IFSP", "296538 ")))

        with caplog.at_level("INFO", logger="DatabaseManager"):
            assert _atualizar_pela_linha_1(db, "IFSP", "296538") == 1

        limpa = db.buscar_registro("", pci_id="296538")
        espaco = db.buscar_registro("", pci_id="296538 ")
        assert (limpa["id"], limpa["nome"], limpa["pci_id"]) == (1, ATUAL, "296538")
        assert (espaco["id"], espaco["nome"], espaco["pci_id"]) == (2, "IFSP", "296538 ")
        assert not any("Fundido" in r.getMessage() for r in caplog.records)

    @pytest.mark.parametrize("casada, nome_do_item", [
        (a, b) for a in IDS_TRF for b in IDS_TRF if a != b
    ])
    def test_numero_que_distingue_orgao_veta_a_fusao_dos_tres_trf(
        self, db, caplog, casada, nome_do_item
    ):
        """L29 com os tres nomes reais de producao: nenhuma linha some.

        O item chega com o nome de um TRF e o link da linha de outro. O nome
        e de outro tribunal, embora `mesma_entidade` diga que e o mesmo
        orgao: a linha casada mantem o nome dela, e as tres continuam la.
        """
        _plantar_linhas(db, _linhas(*((i, nome, None) for nome, i in IDS_TRF.items())))
        id_casada = IDS_TRF[casada]

        with caplog.at_level("INFO", logger="DatabaseManager"):
            id_ = db.atualizar_concurso(
                nome_do_item, "novo", _link_da_linha(id_casada),
                url_indice=URL_INDICE_GRAN,
            )

        assert id_ == id_casada
        for nome, i in IDS_TRF.items():
            linha = _ler_linha(db, i)
            assert linha is not None, f"{nome} (id={i}) sumiu"
            assert (linha["id"], linha["nome"], linha["pci_id"]) == (i, nome, None)
        assert not any("Fundido" in r.getMessage() for r in caplog.records)
        avisos = _avisos_de_colisao(caplog, "COLISAO DE NOME", f"Motivo: {NUMERO_DISTINTO}.")
        assert len(avisos) == 1

    @pytest.mark.parametrize("separador", [" ", "_", "-", ".", "/"])
    def test_numero_em_qualquer_separador_veta_a_fusao(self, db, caplog, separador):
        """L29 com o numero separado da sigla por qualquer caractere.

        A ADR-0005 define o numero isolado pela mesma normalizacao da decisao
        de entidade: "TRF_6" e "TRF-6" trazem o numero 6 como "TRF 6". Com o
        TRF 6 casado pelo link e o item com o nome do TRF 2, nada funde: os
        dois ids seguem com nome e chave originais, e o veto sai no log.
        """
        trf_6, trf_2 = f"Concurso TRF{separador}6", f"Concurso TRF{separador}2"
        _plantar_linhas(db, _linhas((1, trf_6, None), (2, trf_2, None)))

        with caplog.at_level("INFO", logger="DatabaseManager"):
            assert _atualizar_pela_linha_1(db, trf_2, None) == 1

        casada, outra = _ler_linha(db, 1), _ler_linha(db, 2)
        assert outra is not None, f"{trf_2!r} sumiu"
        assert (casada["id"], casada["nome"], casada["pci_id"]) == (1, trf_6, None)
        assert (outra["id"], outra["nome"], outra["pci_id"]) == (2, trf_2, None)
        assert not any("Fundido" in r.getMessage() for r in caplog.records)
        avisos = [
            (r.levelname, r.getMessage()) for r in caplog.records
            if "COLISAO DE NOME" in r.getMessage()
        ]
        assert len(avisos) == 1
        nivel, mensagem = avisos[0]
        assert nivel == "WARNING"
        assert f"Motivo: {NUMERO_DISTINTO}." in mensagem
        assert f"mantendo {trf_6!r} em id=1." in mensagem

    def test_numero_distinto_veta_a_fusao_com_chave_so_no_item(self, db, caplog):
        """L29 com a chave so no item: o numero distinto veta mesmo assim.

        O TRF 6 e o TRF 2 estao no banco sem chave; o item chega com o nome do
        TRF 2, a chave "296538" e o link do TRF 6. A linha casada ganha a chave
        do item e mantem o nome dela; a do TRF 2 continua la, sem chave.
        """
        _plantar_linhas(db, _linhas((1, TRF_6, None), (2, TRF_2, None)))

        with caplog.at_level("INFO", logger="DatabaseManager"):
            assert _atualizar_pela_linha_1(db, TRF_2, K1) == 1

        casada, outra = _ler_linha(db, 1), _ler_linha(db, 2)
        assert outra is not None, "o TRF 2 sumiu"
        assert (casada["id"], casada["nome"], casada["pci_id"]) == (1, TRF_6, K1)
        assert (outra["id"], outra["nome"], outra["pci_id"]) == (2, TRF_2, None)
        assert not any("Fundido" in r.getMessage() for r in caplog.records)
        avisos = _avisos_de_colisao(caplog, "COLISAO DE NOME", f"Motivo: {NUMERO_DISTINTO}.")
        assert len(avisos) == 1

    @pytest.mark.parametrize("chave_casada, chave_conflito, chave_item, chave_final", [
        pytest.param(None, None, None, None, id="nulas"),
        pytest.param(K1, K1, K1, K1, id="iguais"),
        pytest.param(None, K1, None, None, id="so_conflito"),
        pytest.param(None, None, K1, K1, id="so_item"),
        pytest.param(K1, K2, None, K1, id="diferentes"),
    ])
    def test_numero_distinto_veta_a_fusao_com_qualquer_chave(
        self, db, caplog, chave_casada, chave_conflito, chave_item, chave_final
    ):
        """L29 vale para todo valor do eixo 2, nao so para as chaves nulas.

        O TRF 6 e casado pelo link e o item traz o nome do TRF 2. Seja qual
        for a relacao entre a chave do TRF 2 e a chave efetiva do item, nada
        funde: o TRF 6 mantem o nome e fica com a chave efetiva, o TRF 2
        continua la com a chave dele, e o veto sai com o motivo numerico.
        """
        _plantar_linhas(db, _linhas((1, TRF_6, chave_casada), (2, TRF_2, chave_conflito)))

        with caplog.at_level("INFO", logger="DatabaseManager"):
            assert _atualizar_pela_linha_1(db, TRF_2, chave_item) == 1

        casada, outra = _ler_linha(db, 1), _ler_linha(db, 2)
        assert outra is not None, "o TRF 2 sumiu"
        assert (casada["id"], casada["nome"], casada["pci_id"]) == (1, TRF_6, chave_final)
        assert (outra["id"], outra["nome"], outra["pci_id"]) == (2, TRF_2, chave_conflito)
        assert not any("Fundido" in r.getMessage() for r in caplog.records)
        avisos = [
            (r.levelname, r.getMessage()) for r in caplog.records
            if "COLISAO DE NOME" in r.getMessage()
        ]
        assert len(avisos) == 1
        nivel, mensagem = avisos[0]
        assert nivel == "WARNING"
        assert f"Motivo: {NUMERO_DISTINTO}." in mensagem

    @pytest.mark.parametrize("nome_atual, nome_novo", [
        ("Concurso TRF", "Concurso TRF 2"),
        ("Concurso TRF 2", "Concurso TRF"),
        ("Concurso TRF 2026", "Concurso TRF 2 2026"),
    ])
    def test_numero_em_um_nome_so_continua_fundindo(self, db, caplog, nome_atual, nome_novo):
        """L03 quando so um dos dois nomes traz numero: e o mesmo orgao.

        A regra estreita da ADR-0005 so veta com numero nos DOIS nomes. Com
        numero de um lado so, a grafia do nome novo funde na linha casada,
        que fica com o nome novo, e o log anuncia a fusao. O ano de quatro
        digitos nao e numero isolado: "Concurso TRF 2026" nao traz numero, e
        "Concurso TRF 2 2026" traz so o 2.
        """
        _plantar_linhas(db, _linhas((1, nome_atual, None), (2, nome_novo, None)))

        with caplog.at_level("INFO", logger="DatabaseManager"):
            assert _atualizar_pela_linha_1(db, nome_novo, None) == 1

        casada = _ler_linha(db, 1)
        assert (casada["id"], casada["nome"], casada["pci_id"]) == (1, nome_novo, None)
        assert _ler_linha(db, 2) is None
        fusoes = [(r.levelname, r.getMessage()) for r in caplog.records
                  if r.getMessage().startswith("Fundido id=")]
        assert fusoes == [
            ("INFO", f"Fundido id=2 ({nome_novo!r}) em id=1; estado preservado: ativo.")
        ]
        assert not any("COLISAO DE NOME" in r.getMessage() for r in caplog.records)

    @pytest.mark.parametrize("nome_atual, nome_novo", [
        ("TRF 2", "Concurso TRF 2"),
        ("Concurso TRF_2", "Concurso TRF 2"),
        ("Concurso TRF 02", "Concurso TRF 02 2"),
    ])
    def test_numero_igual_pelo_valor_continua_fundindo(self, db, caplog, nome_atual, nome_novo):
        """L03 com o mesmo numero nos dois nomes: e o mesmo orgao.

        "TRF 2" e "Concurso TRF 2" trazem o numero 2, e "TRF_2" tambem, pela
        normalizacao. "02" e "2" sao o mesmo numero pelo valor, entao
        "Concurso TRF 02" e "Concurso TRF 02 2" trazem os dois so o 2. Os
        conjuntos de numeros nao diferem, entao a grafia funde na linha
        casada, que fica com o nome novo.
        """
        _plantar_linhas(db, _linhas((1, nome_atual, None), (2, nome_novo, None)))

        with caplog.at_level("INFO", logger="DatabaseManager"):
            assert _atualizar_pela_linha_1(db, nome_novo, None) == 1

        casada = _ler_linha(db, 1)
        assert (casada["id"], casada["nome"], casada["pci_id"]) == (1, nome_novo, None)
        assert _ler_linha(db, 2) is None
        fusoes = [(r.levelname, r.getMessage()) for r in caplog.records
                  if r.getMessage().startswith("Fundido id=")]
        assert fusoes == [
            ("INFO", f"Fundido id=2 ({nome_novo!r}) em id=1; estado preservado: ativo.")
        ]
        assert not any("COLISAO DE NOME" in r.getMessage() for r in caplog.records)

    def test_numero_de_tres_digitos_veta_a_fusao(self, db, caplog):
        """L29 no limite de cima do numero isolado: tres digitos contam.

        "Concurso TRF 123" traz o numero 123, e "Concurso TRF 2 123" traz o 2
        e o 123. Os conjuntos diferem, entao nada funde: os dois ids seguem
        com nome e chave originais, e o veto sai no log.
        """
        atual, novo = "Concurso TRF 123", "Concurso TRF 2 123"
        _plantar_linhas(db, _linhas((1, atual, None), (2, novo, None)))

        with caplog.at_level("INFO", logger="DatabaseManager"):
            assert _atualizar_pela_linha_1(db, novo, None) == 1

        casada, outra = _ler_linha(db, 1), _ler_linha(db, 2)
        assert outra is not None, f"{novo!r} sumiu"
        assert (casada["id"], casada["nome"], casada["pci_id"]) == (1, atual, None)
        assert (outra["id"], outra["nome"], outra["pci_id"]) == (2, novo, None)
        assert not any("Fundido" in r.getMessage() for r in caplog.records)
        avisos = [
            (r.levelname, r.getMessage()) for r in caplog.records
            if "COLISAO DE NOME" in r.getMessage()
        ]
        assert len(avisos) == 1
        nivel, mensagem = avisos[0]
        assert nivel == "WARNING"
        assert f"Motivo: {NUMERO_DISTINTO}." in mensagem
        assert f"mantendo {atual!r} em id=1." in mensagem

    def test_commit_que_falha_nao_anuncia_a_fusao(self, db, caplog):
        """A fronteira do anuncio e o commit, nao o UPDATE final.

        L03: a grafia "IFSP" funde na linha casada. O UPDATE final passa, e
        quem recusa e o proprio commit: um gatilho grava uma referencia que a
        chave estrangeira diferida so confere no commit. O erro sai nomeado, o
        rollback devolve as duas linhas como estavam, e nenhum `Fundido` sai.
        """
        _plantar_linhas(db, _linhas((1, ATUAL, None), (2, "IFSP", None)))
        db.conn.execute("PRAGMA foreign_keys = ON")
        db.conn.executescript(
            """
            CREATE TABLE ancora (id INTEGER PRIMARY KEY);
            CREATE TABLE referencia (
                ancora_id INTEGER REFERENCES ancora(id) DEFERRABLE INITIALLY DEFERRED
            );
            CREATE TRIGGER commit_recusado AFTER UPDATE ON editais
            WHEN NEW.status = 'novo'
            BEGIN
                INSERT INTO referencia (ancora_id) VALUES (999);
            END;
            """
        )

        with caplog.at_level("INFO", logger="DatabaseManager"):
            assert _atualizar_pela_linha_1(db, "IFSP", None) == 0

        erros = [r.getMessage() for r in caplog.records if r.levelname == "ERROR"]
        assert len(erros) == 1 and "COLISAO DE IDENTIDADE" in erros[0], erros
        assert "FOREIGN KEY constraint failed" in erros[0]
        anuncios = [r.getMessage() for r in caplog.records if "Fundido" in r.getMessage()]
        assert anuncios == [], f"fusao revertida anunciada no log: {anuncios}"
        casada, grafia = _ler_linha(db, 1), _ler_linha(db, 2)
        assert (casada["id"], casada["nome"], casada["status"]) == (1, ATUAL, "linha 1")
        assert grafia is not None, "a grafia fundida nao voltou no rollback"
        assert (grafia["id"], grafia["nome"], grafia["status"]) == (2, "IFSP", "linha 2")

    def test_funde_todos_os_conflitos_nao_um_so(self, db, caplog):
        """O primeiro defeito: varias grafias disputando o nome, e a fusao levava uma.

        Tres grafias do mesmo orgao, sem chave, ocupam o nome novo. A tabela
        (L13) funde as tres na linha casada, e depois disso o nome novo, sem
        link e sem chave, so acha a linha casada.
        """
        _plantar_linhas(db, [
            {"id": 1, "nome": ATUAL, "pci_id": None},
            {"id": 2, "nome": "ifsp", "pci_id": None, "estado_usuario": "seguindo"},
            {"id": 3, "nome": "IFSP", "pci_id": None},
            {"id": 4, "nome": "Ifsp", "pci_id": None, "estado_usuario": "ignorado"},
        ])

        with caplog.at_level("INFO", logger="DatabaseManager"):
            assert _atualizar_pela_linha_1(db, "IFSP", None) == 1

        assert [_ler_linha(db, i) for i in (2, 3, 4)] == [None, None, None]
        assert db.contar_por_fonte("gran") == 1
        por_nome = db.buscar_registro("IFSP")
        assert (por_nome["id"], por_nome["nome"], por_nome["estado_usuario"]) == (
            1, "IFSP", "seguindo"
        )
        fusoes = [r.getMessage() for r in caplog.records if r.getMessage().startswith("Fundido")]
        assert len(fusoes) == 3

    def test_nome_e_chave_finais_no_mesmo_update(self, db, caplog):
        """O terceiro defeito: herdar a chave com o nome antigo colidia no meio.

        As tres linhas do parecer, todas validas no indice: a 1 sem chave, a 2
        com o nome atual da 1 e a chave 296538, a 3 com o nome novo e a mesma
        chave, e a estrela. O item sem chave casa a 1 pelo link e chega com o
        nome da 3: e a linha L05 da tabela. A 1 herda a chave e o nome juntos;
        com a chave antes do nome, ("IFSP - SP", "296538") bateria na linha 2.
        """
        _plantar_linhas(db, [
            {"id": 1, "nome": ATUAL, "pci_id": None},
            {"id": 2, "nome": ATUAL, "pci_id": K1, "status": "a outra"},
            {"id": 3, "nome": "IFSP", "pci_id": K1, "estado_usuario": "seguindo"},
        ])

        with caplog.at_level("ERROR", logger="DatabaseManager"):
            id_ = _atualizar_pela_linha_1(db, "IFSP", None)

        assert id_ == 1
        assert not [r for r in caplog.records if "COLISAO DE IDENTIDADE" in r.getMessage()]
        casada = _ler_linha(db, 1)
        assert (casada["nome"], casada["pci_id"], casada["status"], casada["estado_usuario"]) == (
            "IFSP", K1, "novo", "seguindo"
        )
        outra = _ler_linha(db, 2)
        assert (outra["id"], outra["nome"], outra["pci_id"], outra["status"]) == (
            2, ATUAL, K1, "a outra"
        )
        assert _ler_linha(db, 3) is None

    @pytest.mark.parametrize(
        "estado_casada, estados_fundidas, esperado",
        [
            ("ativo", ["seguindo"], "seguindo"),
            ("seguindo", ["ignorado"], "seguindo"),
            ("seguindo", ["ativo"], "seguindo"),
            ("ativo", ["ignorado"], "ignorado"),
            ("ignorado", ["ativo"], "ignorado"),
            ("ativo", ["ignorado", "seguindo"], "seguindo"),
            ("ativo", ["ativo"], "ativo"),
        ],
    )
    def test_fusao_preserva_o_estado_do_usuario_pela_prioridade(
        self, db, estado_casada, estados_fundidas, esperado
    ):
        """seguindo > ignorado > ativo, venha de qual linha vier (ADR-0005)."""
        grafias = ["IFSP", "ifsp"]
        _plantar_linhas(db, [{"id": 1, "nome": ATUAL, "pci_id": None,
                              "estado_usuario": estado_casada}] + [
            {"id": i + 2, "nome": grafias[i], "pci_id": None, "estado_usuario": estado}
            for i, estado in enumerate(estados_fundidas)
        ])

        assert _atualizar_pela_linha_1(db, "IFSP", None) == 1

        assert _ler_linha(db, 1)["estado_usuario"] == esperado
        assert all(_ler_linha(db, i + 2) is None for i in range(len(estados_fundidas)))

    @pytest.mark.parametrize("caso", ["casada_sem_os_campos", "casada_com_os_campos"])
    def test_fusao_guarda_a_fase_mais_avancada_e_completa_o_que_a_casada_nao_tem(self, db, caso):
        """Fase: a mais avancada. Prazo, link e fonte: os da casada; os da
        primeira fundida que os tem, em ordem de id, quando a casada nao tem.

        O item chega pela chave, sem link, prazo, fase nem fonte, para que o
        resultado seja so o da fusao.
        """
        link_2, link_3 = _link_da_linha(2), _link_da_linha(3)
        fundidas = [
            {"id": 2, "nome": "ifsp", "pci_id": None, "link": link_2, "fonte": "gran",
             "fase": "previsto", "data_fim_inscricao": "2027-01-04"},
            {"id": 3, "nome": "IFSP", "pci_id": None, "link": link_3, "fonte": "pci",
             "fase": "inscricoes_encerradas", "data_fim_inscricao": "2027-02-01"},
        ]
        if caso == "casada_sem_os_campos":
            casada = {"id": 1, "nome": ATUAL, "pci_id": K1, "link": None, "fonte": None,
                      "fase": "inscricoes_abertas", "data_fim_inscricao": None}
            esperado = ("inscricoes_encerradas", "2027-01-04", link_2, "gran")
        else:
            casada = {"id": 1, "nome": ATUAL, "pci_id": K1, "link": _link_da_linha(1),
                      "fonte": "pci_mcp", "fase": "concluido",
                      "data_fim_inscricao": "2026-12-05"}
            esperado = ("concluido", "2026-12-05", _link_da_linha(1), "pci_mcp")
        _plantar_linhas(db, [casada] + fundidas)

        assert db.atualizar_concurso("IFSP", "novo", "", pci_id=K1) == 1

        final = db.buscar_registro("", pci_id=K1)
        assert final["id"] == 1
        assert (final["nome"], final["status"]) == ("IFSP", "novo")
        assert (final["fase"], final["data_fim_inscricao"], final["link"], final["fonte"]) == (
            esperado
        )
        assert db.buscar_registro("", link=link_3, url_indice=URL_INDICE_GRAN) is None

    def test_nulidade_do_pci_id_sobrevive_as_duas_mutacoes_do_parecer_5(self, db):
        """So NULL e '' sao chave nula, no indice e na busca por nome.

        Parte 1, o indice: "296538" e "296538 " sao chaves diferentes, e dois
        editais de mesmo nome com elas coexistem. Um indice com TRIM os faria
        colidir, e a segunda escrita devolveria 0.

        Parte 2, a busca por nome: a linha legada "UNIFESP" tem pci_id " ", que
        e chave. Um item "unifesp" (ASCII: o COLLATE NOCASE o alcanca) com
        outra chave e outro edital. Um TRIM no filtro da busca por nome leria
        " " como nulo, casaria a legada e trocaria a chave dela.
        """
        id_limpa = db.atualizar_concurso(ATUAL, "chave limpa", pci_id="296538")
        id_espaco = db.atualizar_concurso(ATUAL, "chave com espaco", pci_id="296538 ")

        assert id_limpa > 0 and id_espaco > 0 and id_limpa != id_espaco
        limpa = db.buscar_registro("", pci_id="296538")
        espaco = db.buscar_registro("", pci_id="296538 ")
        assert (limpa["id"], limpa["status"]) == (id_limpa, "chave limpa")
        assert (espaco["id"], espaco["status"]) == (id_espaco, "chave com espaco")

        _plantar_linhas(db, [{"id": 10, "nome": "UNIFESP", "pci_id": " ", "status": "legado"}])
        id_novo = db.atualizar_concurso("unifesp", "outro edital", pci_id=K2)

        assert id_novo > 0 and id_novo != 10
        legada = db.buscar_registro("", pci_id=" ")
        assert (legada["id"], legada["nome"], legada["status"]) == (10, "UNIFESP", "legado")
        novo = db.buscar_registro("", pci_id=K2)
        assert (novo["id"], novo["status"]) == (id_novo, "outro edital")


# Linhas do banco anterior a abertura da unicidade, escritas a mao com todos os
# campos preenchidos, inclusive uma estrela do Lucas.
LINHA_IFSP_ANTIGA = {
    "id": 1, "area": "TI", "nome": IFSP_NOME,
    "status": "Professor substituto", "link": IFSP_SUBSTITUTO_LINK,
    "data_fim_inscricao": IFSP_SUBSTITUTO_PRAZO, "status_hash": "a1b2c3d4e5f60718",
    "fase": "inscricoes_abertas", "estado_usuario": "seguindo",
    "fonte": "pci_mcp", "pci_id": IFSP_SUBSTITUTO_PCI,
    "uf": "SP", "regiao": "SUDESTE", "esfera": "federal",
    "cargos_total": 12, "salario_teto": 8340.0,
    "elegibilidade": "elegivel", "motivo_filtro": None,
    "ultima_atualizacao": "2026-11-25 03:20:11",
}
LINHA_TRF1_ANTIGA = {
    "id": 2, "area": "TI", "nome": "TRF1",
    "status": "previsto", "link": "https://blog.grancursosonline.com.br/concurso-trf1/",
    "data_fim_inscricao": None, "status_hash": None,
    "fase": "previsto", "estado_usuario": "ignorado",
    "fonte": "gran", "pci_id": None,
    "uf": None, "regiao": None, "esfera": None,
    "cargos_total": None, "salario_teto": None,
    "elegibilidade": None, "motivo_filtro": "abaixo_do_corte",
    "ultima_atualizacao": "2026-08-08 03:00:00",
}

# As mesmas linhas, lidas depois de abrir o banco no schema atual: so ganham
# a coluna de cargo, com ausencia e sem backfill (SPEC-005, R-122). O literal
# de cima nao pode ganhar a chave: ele tambem planta a linha no banco antigo,
# onde a coluna nao existe.
LINHA_IFSP_MIGRADA = {**LINHA_IFSP_ANTIGA, "cargos": None}
LINHA_TRF1_MIGRADA = {**LINHA_TRF1_ANTIGA, "cargos": None}


def _criar_banco_com_unique_area_nome(db_path):
    """Banco no formato v6, com o UNIQUE(area, nome) de tabela.

    A linha 3 e criada e apagada (como faz uma fusao), entao o proximo id
    livre e 4: id ja usado em botao do Telegram nao pode voltar.
    """
    conn = sqlite3.connect(db_path)
    conn.execute(
        """
        CREATE TABLE editais (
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
            ultima_atualizacao TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(area, nome)
        )
        """
    )
    for linha in (LINHA_IFSP_ANTIGA, LINHA_TRF1_ANTIGA):
        colunas = ", ".join(linha)
        marcas = ", ".join("?" for _ in linha)
        conn.execute(f"INSERT INTO editais ({colunas}) VALUES ({marcas})", tuple(linha.values()))
    conn.execute(
        "INSERT INTO editais (id, area, nome, status, fonte) "
        "VALUES (3, 'TI', 'Prefeitura de Blumenau - SC', 'x', 'pci_mcp')"
    )
    conn.execute("DELETE FROM editais WHERE id = 3")
    conn.commit()
    conn.close()


class TestMigracaoDaUnicidade:
    """R-84, R-85 e idempotencia da troca de UNIQUE(area, nome) pelo indice."""

    def test_migracao_preserva_id_estado_usuario_e_contagem(self, db_path):
        _criar_banco_com_unique_area_nome(db_path)

        db = DatabaseManager(area="TI", db_path=db_path)
        try:
            assert db.buscar_registro("", pci_id=IFSP_SUBSTITUTO_PCI) == LINHA_IFSP_MIGRADA
            assert db.buscar_registro("TRF1") == LINHA_TRF1_MIGRADA
            assert db.contar_por_fonte("pci_mcp") == 1
            assert db.contar_por_fonte("gran") == 1
        finally:
            db.fechar_conexao()

    def test_migracao_abre_a_unicidade_para_o_segundo_edital(self, db_path):
        """Depois da migracao, o tecnico do IFSP entra como linha propria.

        E entra com id 4: o 3 foi de uma linha apagada e nao volta a circular.
        """
        _criar_banco_com_unique_area_nome(db_path)

        db = DatabaseManager(area="TI", db_path=db_path)
        try:
            id_tecnico = _gravar_tecnico(db)

            assert id_tecnico == 4
            assert db.buscar_registro("", pci_id=IFSP_SUBSTITUTO_PCI) == LINHA_IFSP_MIGRADA
        finally:
            db.fechar_conexao()

    def test_migracao_rodada_duas_vezes_nao_muda_nada(self, db_path):
        _criar_banco_com_unique_area_nome(db_path)
        DatabaseManager(area="TI", db_path=db_path).fechar_conexao()
        with open(db_path, "rb") as f:
            depois_da_primeira = f.read()

        DatabaseManager(area="TI", db_path=db_path).fechar_conexao()
        with open(db_path, "rb") as f:
            depois_da_segunda = f.read()

        assert depois_da_segunda == depois_da_primeira

    def test_nome_repetido_sem_pci_id_volta_para_a_mesma_linha(self, db):
        """Item sem pci_id repetido nao vira linha nova (o COALESCE do indice
        guarda o banco; quem guarda o fluxo e a busca por nome)."""
        id_ = db.atualizar_concurso("TRF1", "v1", "", fonte="gran")

        assert db.atualizar_concurso("trf1", "v2", "", fonte="gran") == id_
        assert db.contar_por_fonte("gran") == 1
        assert db.buscar_registro("TRF1")["status"] == "v2"


# Empate nas buscas: duas linhas da mesma area que a mesma busca alcanca.
#
# O banco de producao NAO tem empate hoje (medido em 26/11/2026, 1.725 linhas:
# zero grupos de nome por area, os dois grupos de link sao paginas-indice que a
# busca por link recusa, e nenhum pci_id repetido dentro de uma area). Estes
# testes nao descrevem producao: afirmam a regra de desempate, que e
# deterministica por escolha. A linha mais antiga (menor id) vence, em vez da
# primeira que o indice escolhido pelo planejador devolver.
#
# Os ids estao de proposito na ordem OPOSTA a das duas ordens que o planejador
# ja produziu: o id 1 tem o nome que vem depois em BINARY ("ifsp" > "IFSP", a
# ordem do UNIQUE(area, nome) do v6) e o pci_id que vem depois no
# idx_editais_pci ("296538" > "296044"). So o desempate explicito acerta o id 1.

LINK_IFSP_GRAN = "https://blog.grancursosonline.com.br/concurso-ifsp/"


def _criar_banco_v6_com_duas_grafias(db_path):
    """Banco v6 (UNIQUE(area, nome) de tabela) com dois editais do IFSP que
    empatam no link, no nome sem caixa e na entidade."""
    _criar_banco_com_unique_area_nome(db_path)
    conn = sqlite3.connect(db_path)
    conn.execute("DELETE FROM editais")
    conn.executemany(
        "INSERT INTO editais (id, area, nome, status, link, fonte, pci_id) "
        "VALUES (?, 'TI', ?, ?, ?, 'pci_mcp', ?)",
        [(1, "ifsp", "tecnico original", LINK_IFSP_GRAN, IFSP_TECNICO_PCI),
         (2, "IFSP", "substituto original", LINK_IFSP_GRAN, IFSP_SUBSTITUTO_PCI)],
    )
    conn.commit()
    conn.close()


class TestDesempateDasBuscas:
    """Busca que alcanca mais de uma linha escolhe a de menor id."""

    BUSCA_SEM_CHAVE = {
        "link": dict(nome="Concurso do instituto", link=LINK_IFSP_GRAN, url_indice=URL_INDICE_GRAN),
        "nome": dict(nome="Ifsp"),
        "entidade": dict(nome="IFSP - SP"),
    }

    @pytest.mark.parametrize("fallback", ["link", "nome", "entidade"])
    def test_busca_sem_chave_empatada_escolhe_a_linha_mais_antiga(self, db_path, fallback):
        _criar_banco_v6_com_duas_grafias(db_path)
        db = DatabaseManager(area="TI", db_path=db_path)
        try:
            registro = db.buscar_registro(**self.BUSCA_SEM_CHAVE[fallback])

            assert registro is not None
            assert registro["id"] == 1
        finally:
            db.fechar_conexao()

    @pytest.mark.parametrize("fallback", ["link", "nome", "entidade"])
    def test_atualizacao_sem_chave_empatada_grava_so_na_linha_mais_antiga(self, db_path, fallback):
        _criar_banco_v6_com_duas_grafias(db_path)
        db = DatabaseManager(area="TI", db_path=db_path)
        try:
            id_ = db.atualizar_concurso(status="novo", **self.BUSCA_SEM_CHAVE[fallback])

            assert id_ == 1
            tecnico = db.buscar_registro("", pci_id=IFSP_TECNICO_PCI)
            substituto = db.buscar_registro("", pci_id=IFSP_SUBSTITUTO_PCI)
            assert (tecnico["id"], tecnico["status"]) == (1, "novo")
            assert (substituto["id"], substituto["status"]) == (2, "substituto original")
        finally:
            db.fechar_conexao()

    def test_busca_pelo_pci_id_empatada_escolhe_a_linha_mais_antiga(self, db):
        """Desde o v7, duas linhas de nomes diferentes podem ter o mesmo pci_id."""
        conn = sqlite3.connect(db.db_path)
        conn.executemany(
            "INSERT INTO editais (id, area, nome, status, fonte, pci_id) "
            "VALUES (?, 'TI', ?, ?, 'pci_mcp', ?)",
            [(2, "IFSP", "mais nova", IFSP_TECNICO_PCI),
             (1, "Instituto Federal de Sao Paulo", "mais antiga", IFSP_TECNICO_PCI)],
        )
        conn.commit()
        conn.close()

        registro = db.buscar_registro("", pci_id=IFSP_TECNICO_PCI)

        assert (registro["id"], registro["status"]) == (1, "mais antiga")

    def test_busca_pelo_pci_id_empatada_nao_depende_do_indice(self, db):
        """O desempate vale mesmo com um indice que guarda a ordem contraria.

        O indice abaixo cobre a busca pelo pci_id e guarda as linhas em id
        decrescente: sem o desempate explicito, a primeira linha que ele
        devolve e a mais nova.
        """
        conn = sqlite3.connect(db.db_path)
        conn.executemany(
            "INSERT INTO editais (id, area, nome, status, fonte, pci_id) "
            "VALUES (?, 'TI', ?, ?, 'pci_mcp', ?)",
            [(1, "Instituto Federal de Sao Paulo", "mais antiga", IFSP_TECNICO_PCI),
             (2, "IFSP", "mais nova", IFSP_TECNICO_PCI)],
        )
        conn.execute("CREATE INDEX idx_ordem_contraria ON editais (area, pci_id, id DESC)")
        conn.commit()
        conn.close()

        registro = db.buscar_registro("", pci_id=IFSP_TECNICO_PCI)

        assert (registro["id"], registro["status"]) == (1, "mais antiga")


# ---------------------------------------------------------------------------
# Identidade e escrita na mesma transacao protegida (SPEC-003, R-98)
# ---------------------------------------------------------------------------
#
# Dois escritores no mesmo arquivo. A janela: a busca de A le a linha e, antes
# do UPDATE de A, outra conexao escreve nela. Sem protecao, o UPDATE de A grava
# pelo id que ja escolheu e pisa na chave que o outro acabou de gravar.
#
# A sincronizacao entre as duas conexoes e por estado, nao por relogio: nenhum
# sleep e nenhum timeout de corrida. O gatilho da entrada de B e a primeira
# escrita de A, vista pelo trace do SQLite, que dispara antes de o comando
# executar (depois da busca, antes de gravar). Dali A so continua quando B ja
# terminou ou ja pediu o cadeado do banco (BEGIN IMMEDIATE ou EXCLUSIVE, que o
# trace ve antes de bloquear). Sem protecao, B termina dentro da janela: e o
# cenario do revisor, na ordem exata. Com ela, B para no cadeado e so busca
# depois do commit de A. Os dois fins sao estados, e a ordem fecha nos dois.
#
# O caso da conexao que chega em transacao que o metodo nao abriu nao pede
# segunda conexao nem sincronizacao: a recusa depende so do estado da conexao,
# e o teste dela abre o BEGIN, chama e confere o resultado.

_ESPERA_MAXIMA = 30.0  # teto de seguranca; nenhum teste depende de ele estourar

_COMANDOS_DE_ESCRITA = {"UPDATE", "INSERT", "DELETE", "REPLACE"}
_COMANDOS_QUE_PEDEM_O_CADEADO = {("BEGIN", "IMMEDIATE"), ("BEGIN", "EXCLUSIVE")}


def _inicio_do_comando(sql):
    """O verbo e, no BEGIN, o modo: as duas primeiras palavras, em caixa alta."""
    return tuple(sql.lstrip().upper().split(None, 2)[:2])


@contextlib.contextmanager
def _dois_escritores(db_path):
    """Duas conexoes ao mesmo arquivo: o segundo escritor do R-98."""
    a = DatabaseManager(area="TI", db_path=db_path)
    b = DatabaseManager(area="TI", db_path=db_path)
    try:
        yield a, b
    finally:
        b.fechar_conexao()
        a.fechar_conexao()


def _escrever_com_b_na_janela_de_a(a, b, escrita_a, escrita_b):
    """Roda `escrita_a` com `escrita_b` entrando na janela entre a busca e a
    primeira escrita de A. Devolve (id de A, id de B), ou relanca o erro de B.
    """
    visto = {"disparou": False, "b_entrou": False, "id_b": None, "erro_b": None}
    b_entrou = threading.Event()  # B terminou, ou pediu o cadeado do banco

    def escrever_b():
        try:
            visto["id_b"] = escrita_b()
        except BaseException as e:  # o fio do teste relanca
            visto["erro_b"] = e
        finally:
            b_entrou.set()

    fio_b = threading.Thread(target=escrever_b, daemon=True, name="escritor-b")

    def ao_executar_b(sql):
        if _inicio_do_comando(sql) in _COMANDOS_QUE_PEDEM_O_CADEADO:
            b_entrou.set()

    def ao_executar_a(sql):
        inicio = _inicio_do_comando(sql)
        # Primeira escrita de A: a busca ja leu o banco e nada foi gravado.
        if not visto["disparou"] and inicio[:1] and inicio[0] in _COMANDOS_DE_ESCRITA:
            visto["disparou"] = True
            fio_b.start()
            visto["b_entrou"] = b_entrou.wait(_ESPERA_MAXIMA)

    a.conn.set_trace_callback(ao_executar_a)
    b.conn.set_trace_callback(ao_executar_b)
    try:
        id_a = escrita_a()
    finally:
        a.conn.set_trace_callback(None)
        if fio_b.is_alive():
            fio_b.join(_ESPERA_MAXIMA)
        b.conn.set_trace_callback(None)
    assert visto["disparou"], "A gravou sem disparar a entrada de B"
    assert not fio_b.is_alive(), "B nao terminou"
    assert visto["b_entrou"], "B nem terminou nem pediu o cadeado do banco"
    if visto["erro_b"] is not None:
        raise visto["erro_b"]
    return id_a, visto["id_b"]


class TestIdentidadeEEscritaNaMesmaTransacao:
    """R-98: a decisao de identidade e a escrita que dela decorre, numa
    transacao so, protegida contra outro escritor."""

    def test_duas_escritas_intercaladas_nao_trocam_a_chave(self, db_path):
        """O cenario do revisor: linha legada sem chave, dois editais do orgao.

        A busca de A acha a linha pelo nome: sem chave, casa e rechaveia. Antes
        do UPDATE de A, B entra com o outro edital do mesmo orgao, e a busca
        dele acha a mesma linha pelo mesmo motivo. Sem protecao, B grava a
        chave dele na linha, o UPDATE de A pisa em cima, os dois devolvem o
        mesmo id e um edital some da busca. Com a transacao protegida, B so
        busca depois do commit de A: a linha legada fica com o edital de A, que
        buscou primeiro, e o de B entra como linha nova, com o prazo dele.
        """
        with _dois_escritores(db_path) as (a, b):
            id_legado = a.atualizar_concurso(
                IFSP_NOME, "previsto", LINK_IFSP_GRAN, url_indice=URL_INDICE_GRAN, fonte="gran",
            )

            id_a, id_b = _escrever_com_b_na_janela_de_a(
                a, b,
                escrita_a=lambda: _gravar_substituto(a, link=""),
                escrita_b=lambda: _gravar_tecnico(b, link=""),
            )

            assert (id_legado, id_a, id_b) == (1, 1, 2)
            substituto = a.buscar_registro(IFSP_NOME, pci_id=IFSP_SUBSTITUTO_PCI)
            tecnico = a.buscar_registro(IFSP_NOME, pci_id=IFSP_TECNICO_PCI)
            assert (substituto["id"], substituto["data_fim_inscricao"]) == (
                1, IFSP_SUBSTITUTO_PRAZO,
            )
            assert (tecnico["id"], tecnico["data_fim_inscricao"]) == (2, IFSP_TECNICO_PRAZO)
            assert a.contar_por_fonte("pci_mcp") == 2

    def test_fusao_na_janela_nao_apaga_o_edital_que_o_outro_escritor_acabou_de_gravar(
        self, db_path,
    ):
        """A fusao ja decidiu apagar uma linha; na janela, o outro grava nela.

        A achou a linha 2 pela chave, e o nome novo dela e o da linha 1, legada,
        sem chave e do mesmo orgao: funde as duas e apaga a 1 (L06 da tabela de
        nome). B entra na janela com o outro edital do orgao: pela busca dele,
        casa com a linha 1, que ainda nao tem chave, e grava nela. Sem
        protecao, o DELETE de A apaga em seguida a linha em que B acabou de
        gravar, e B recebe um id que nao existe mais. Com a transacao
        protegida, B so busca depois do commit: a linha 1 ja foi fundida, a 2
        tem a chave de A, e o edital de B entra como linha nova.
        """
        with _dois_escritores(db_path) as (a, b):
            _plantar_linhas(a, _linhas(
                (1, IFSP_NOME, None), (2, IFSP_NOME_SEM_UF, IFSP_SUBSTITUTO_PCI),
            ))

            id_a, id_b = _escrever_com_b_na_janela_de_a(
                a, b,
                escrita_a=lambda: _gravar_substituto(a, nome=IFSP_NOME),
                escrita_b=lambda: _gravar_tecnico(b, link=""),
            )

            assert (id_a, id_b) == (2, 3)
            substituto = a.buscar_registro("", pci_id=IFSP_SUBSTITUTO_PCI)
            tecnico = a.buscar_registro("", pci_id=IFSP_TECNICO_PCI)
            assert (substituto["id"], substituto["nome"]) == (2, IFSP_NOME)
            assert (tecnico["id"], tecnico["data_fim_inscricao"]) == (3, IFSP_TECNICO_PRAZO)
            assert _ler_linha(a, 1) is None

    def test_erro_que_nao_e_do_banco_nao_deixa_o_banco_trancado(self, db_path):
        """Um defeito no meio da escrita nao pode sair daqui com o cadeado na mao.

        A transacao protegida pede o cadeado antes da busca. O que falhar
        depois disso e nao for erro do banco (aqui, um nome em bytes, que a
        heuristica de entidade nao digere) escapa ao `except sqlite3.Error`;
        sem rollback, o cadeado fica com esta conexao ate a proxima escrita
        dela, e todo outro escritor espera os 10 s e falha. Depois do erro, o
        outro escritor grava na hora.
        """
        with _dois_escritores(db_path) as (a, b):
            a.atualizar_concurso(IFSP_NOME, "previsto", fonte="gran")
            with pytest.raises(Exception) as erro:
                a.atualizar_concurso(b"IFSP - SP", "novo", pci_id=IFSP_TECNICO_PCI)
            assert not isinstance(erro.value, sqlite3.Error), "o erro deixou de ser fora do banco"

            assert _gravar_tecnico(b, link="") == 1
            assert b.buscar_registro("", pci_id=IFSP_TECNICO_PCI)["id"] == 1

    def test_rechave_revalida_a_linha_antes_de_gravar(self, db_path):
        """Guarda: a linha ganha pci_id entre a busca do chamador e a escrita.

        O bot busca, decide, e so entao salva; a busca dele acontece fora da
        transacao da escrita. Entre uma e outra, o outro escritor rechaveia a
        linha. `atualizar_concurso` nao confia em busca feita fora dela: refaz
        a resolucao dentro da transacao protegida, acha a linha com outra
        chave, que e outro edital (R-80), e o item entra como linha nova em
        vez de pisar na chave. Nasce verde: guarda a janela que sobra, a do
        chamador; nao prova conserto.
        """
        with _dois_escritores(db_path) as (a, b):
            id_legado = a.atualizar_concurso(IFSP_NOME, "previsto", fonte="gran")
            visto = a.buscar_registro(IFSP_NOME, pci_id=IFSP_SUBSTITUTO_PCI)
            assert (visto["id"], visto["pci_id"]) == (id_legado, None)

            assert _gravar_tecnico(b, link="") == id_legado
            assert _gravar_substituto(a, link="") == 2

            tecnico = a.buscar_registro("", pci_id=IFSP_TECNICO_PCI)
            substituto = a.buscar_registro("", pci_id=IFSP_SUBSTITUTO_PCI)
            assert (tecnico["id"], tecnico["data_fim_inscricao"]) == (1, IFSP_TECNICO_PRAZO)
            assert (substituto["id"], substituto["data_fim_inscricao"]) == (
                2, IFSP_SUBSTITUTO_PRAZO,
            )

    def test_caminho_de_um_escritor_nao_muda(self, db):
        """Guarda: os casos de identidade da ADR-0005, num escritor so, dao o
        mesmo resultado de antes.

        Nasce verde e nao prova conserto nenhum: prova que a transacao
        protegida nao trocou o resultado de nenhum passo da ordem de
        identidade. O esperado esta escrito a mao, passo a passo.
        """
        id_legado = db.atualizar_concurso(
            IFSP_NOME, "previsto", LINK_IFSP_GRAN, url_indice=URL_INDICE_GRAN, fonte="gran",
        )
        assert id_legado == 1

        # Pelo nome: linha sem chave casa com item que traz pci_id, e e
        # rechaveada (R-81).
        assert _gravar_substituto(db, link="") == 1
        substituto = db.buscar_registro("", pci_id=IFSP_SUBSTITUTO_PCI)
        assert (substituto["id"], substituto["data_fim_inscricao"]) == (
            1, IFSP_SUBSTITUTO_PRAZO,
        )

        # Mesmo nome, outra chave: e outro edital, e entra como linha nova
        # (R-80, R-83).
        assert _gravar_tecnico(db, link="") == 2
        tecnico = db.buscar_registro("", pci_id=IFSP_TECNICO_PCI)
        assert (tecnico["id"], tecnico["data_fim_inscricao"]) == (2, IFSP_TECNICO_PRAZO)

        # Item sem chave (Gran): a ordem de sempre. Pelo link chega na linha 1,
        # e a chave que ela ganhou fica (R-82).
        assert db.atualizar_concurso(
            IFSP_NOME, "previsto", LINK_IFSP_GRAN, url_indice=URL_INDICE_GRAN, fonte="gran",
        ) == 1
        substituto = db.buscar_registro("", pci_id=IFSP_SUBSTITUTO_PCI)
        assert (substituto["id"], substituto["pci_id"], substituto["status"]) == (
            1, IFSP_SUBSTITUTO_PCI, "previsto",
        )

    def test_transacao_aberta_pelo_chamador_e_recusada_sem_escrever_nada(self, db, caplog):
        """A conexao chega em transacao que o metodo nao abriu: ele recusa.

        `BEGIN` simples (deferred) e o caso que derrubou a protecao. A API do
        `sqlite3` nao o distingue de um `BEGIN IMMEDIATE` (`in_transaction` e
        True nos dois), e a transacao e da conexao: nao se abre outra dentro.
        E a deferred so pede o cadeado de escrita na primeira escrita, depois
        da busca. A decisao de identidade correria sem protecao, que e o
        cenario do revisor com um `BEGIN` a mais: a busca le uma linha, outra
        conexao pega o cadeado, e o UPDATE grava pelo id ja escolhido. Sem
        como saber se a transacao de fora protege, o metodo recusa: devolve
        0, nomeia o erro no log e nao grava nada. Os dois editais ficam como
        estavam, lidos pela interface publica.

        Recusar nao e desfazer: a transacao e do chamador, e ele quem a
        fecha. O que ele gravou nela antes da chamada segue dele depois do
        commit. Fora de transacao, a mesma escrita passa: a recusa e do estado
        da conexao, nao do edital. Sem sincronizacao nenhuma, porque a recusa
        nao depende de outra conexao.
        """
        db.atualizar_concurso(
            IFSP_NOME, "previsto", LINK_IFSP_GRAN, url_indice=URL_INDICE_GRAN, fonte="gran",
        )
        assert _gravar_substituto(db, link="") == 1
        assert _gravar_tecnico(db, link="") == 2

        # A transacao e do chamador, e ja tem trabalho dele dentro.
        db.conn.execute("BEGIN")
        db.conn.execute("UPDATE editais SET status_hash = 'do chamador' WHERE id = 2")
        escrita = dict(
            status="novo", link=LINK_IFSP_GRAN, url_indice=URL_INDICE_GRAN,
            data_fim_inscricao="2027-02-28", fonte="gran",
        )
        with caplog.at_level("ERROR", logger="DatabaseManager"):
            id_ = db.atualizar_concurso(IFSP_NOME, **escrita)
        db.conn.commit()

        assert id_ == 0
        erros = [r.getMessage() for r in caplog.records if r.levelname == "ERROR"]
        assert len(erros) == 1
        assert erros[0].startswith("TRANSACAO JA ABERTA na area TI: ")
        assert f"nome={IFSP_NOME!r} pci_id=None link={LINK_IFSP_GRAN!r}" in erros[0]
        assert db.colisoes_de_identidade == []

        substituto = db.buscar_registro("", pci_id=IFSP_SUBSTITUTO_PCI)
        assert (substituto["id"], substituto["status"], substituto["data_fim_inscricao"]) == (
            1, "Professor substituto", IFSP_SUBSTITUTO_PRAZO,
        )
        tecnico = db.buscar_registro("", pci_id=IFSP_TECNICO_PCI)
        assert (tecnico["id"], tecnico["data_fim_inscricao"], tecnico["status_hash"]) == (
            2, IFSP_TECNICO_PRAZO, "do chamador",
        )

        assert db.atualizar_concurso(IFSP_NOME, **escrita) == 1
        substituto = db.buscar_registro("", pci_id=IFSP_SUBSTITUTO_PCI)
        assert (substituto["status"], substituto["data_fim_inscricao"]) == ("novo", "2027-02-28")


@contextlib.contextmanager
def _banco_segurado_por_outro_escritor(db_path, gerenciador):
    """Outra conexao com transacao de escrita aberta ate o fim do bloco.

    A espera do gerenciador encurta para o teste nao contar os 10 s padrao: o
    bloqueio e certo (o cadeado esta tomado), so o tempo de desistir muda.
    """
    gerenciador.conn.execute("PRAGMA busy_timeout = 100")
    outro = sqlite3.connect(db_path, isolation_level=None)
    outro.execute("BEGIN IMMEDIATE")
    try:
        yield
    finally:
        outro.execute("ROLLBACK")
        outro.close()


class TestBancoBloqueado:
    """R-98: a falha de bloqueio do banco tem nome proprio no log; nunca e silencio."""

    def test_falha_de_bloqueio_entra_no_log(self, db, db_path, caplog):
        """Outro escritor segura o banco alem da espera: erro nomeado, nao silencio.

        E o preco da transacao protegida: quem chega enquanto outro escritor
        grava espera e, se o outro nao solta, falha. Silencio aqui esconderia
        concurso que nao entrou. O log nomeia a causa e a linha. A lista do
        alerta de colisao fica de fora, porque bloqueio nao e duplicidade
        (ADR-0005). Solto o banco, a mesma escrita passa: a falha nao deixou a
        transacao pendurada.
        """
        with _banco_segurado_por_outro_escritor(db_path, db):
            with caplog.at_level("ERROR", logger="DatabaseManager"):
                id_ = db.atualizar_concurso(IFSP_NOME, "previsto", pci_id=IFSP_TECNICO_PCI)

            assert id_ == 0
            erros = [r.getMessage() for r in caplog.records if r.levelname == "ERROR"]
            assert len(erros) == 1
            assert erros[0].startswith("BANCO BLOQUEADO na area TI: ")
            assert f"nome={IFSP_NOME!r} pci_id={IFSP_TECNICO_PCI!r}" in erros[0]
            assert "database is locked" in erros[0]
            assert db.colisoes_de_identidade == []

        assert db.atualizar_concurso(IFSP_NOME, "previsto", pci_id=IFSP_TECNICO_PCI) == 1

    def test_falha_de_bloqueio_ao_marcar_o_estado_entra_no_log(self, db, db_path, caplog):
        """O outro caminho de escrita do manager segue a mesma regra."""
        id_ = db.atualizar_concurso(IFSP_NOME, "previsto", fonte="gran")

        with _banco_segurado_por_outro_escritor(db_path, db):
            with caplog.at_level("ERROR", logger="DatabaseManager"):
                gravou = db.atualizar_estado_usuario(id_, "seguindo")

            assert gravou is False
            erros = [r.getMessage() for r in caplog.records if r.levelname == "ERROR"]
            assert len(erros) == 1
            assert erros[0].startswith(
                f"BANCO BLOQUEADO ao marcar id={id_} como 'seguindo'"
            )
            assert "database is locked" in erros[0]

        assert db.atualizar_estado_usuario(id_, "seguindo") is True
