"""Testes para src/utils/text.py — normalizacao, fingerprint e identidade de orgao."""
import pytest

from src.database.manager import DatabaseManager
from src.utils.text import (
    extrair_uf,
    mesma_entidade,
    siglas_de,
    status_fingerprint,
    tokens_nome,
)


class TestStatusFingerprint:
    def test_identico_gera_mesmo_hash(self):
        assert status_fingerprint("Edital aberto") == status_fingerprint("Edital aberto")

    def test_case_nao_importa(self):
        assert status_fingerprint("Edital Aberto") == status_fingerprint("edital aberto")

    def test_acentos_normalizados(self):
        assert status_fingerprint("inscrições") == status_fingerprint("inscricoes")

    def test_whitespace_colapsado(self):
        assert (
            status_fingerprint("edital   publicado")
            == status_fingerprint("edital publicado")
        )
        assert (
            status_fingerprint("edital\npublicado")
            == status_fingerprint("edital publicado")
        )

    def test_pontuacao_de_borda_removida(self):
        assert (
            status_fingerprint("edital publicado.")
            == status_fingerprint("edital publicado")
        )

    def test_texto_completamente_diferente_gera_hashes_diferentes(self):
        assert (
            status_fingerprint("edital publicado")
            != status_fingerprint("resultado divulgado")
        )

    def test_vazio_retorna_string_vazia(self):
        assert status_fingerprint("") == ""
        assert status_fingerprint(None) == ""

    def test_hash_tem_16_caracteres(self):
        h = status_fingerprint("qualquer coisa")
        assert len(h) == 16
        assert all(c in "0123456789abcdef" for c in h)


class TestMesmaEntidade:
    """Casamento de orgao entre fontes: Gran e PCI grafam diferente.

    Os casos negativos sao reais, colhidos de varreduras de 08/2026.
    """

    @pytest.mark.parametrize("a,b", [
        ("Prefeitura de Ponta Grossa - PR", "Concurso Prefeitura de Ponta Grossa"),
        ("SEFIN RO", "Concurso SEFIN RO"),
        ("Secretaria de Estado da Educação de Alagoas",
         "Secretaria de Estado da Educacao de Alagoas AL"),
        ("Câmara de Passos - MG", "Camara Municipal de Passos"),
        ("UENP - Universidade Estadual do Norte do Paraná - PR",
         "Universidade Estadual do Norte do Parana UENP"),
        # Sobra e a sigla do orgao, citada por uma fonte e nao pela outra.
        ("Concurso UEAP - Universidade do Estado do Amapá",
         "Universidade do Estado do Amapá"),
    ])
    def test_mesmo_orgao_grafado_diferente(self, a, b):
        assert mesma_entidade(a, b) is True

    @pytest.mark.parametrize("a,b", [
        # Regressao real: fundiu dois Institutos Federais numa varredura de 08/08.
        # Causa dupla: "Pará" virava a stopword "para" ao perder o acento, e o
        # subconjunto aceitava sobra de palavra comum.
        ("Instituto Federal de Educação, Ciência e Tecnologia do Pará",
         "Instituto Federal de Educação, Ciência e Tecnologia do Sudeste de Minas Gerais"),
        ("Instituto Federal de Educação, Ciência e Tecnologia Farroupilha",
         "Instituto Federal de Educação, Ciência e Tecnologia do Pará"),
        # Cidades homonimas em estados diferentes.
        ("Prefeitura de Ponta Grossa - PR", "Prefeitura de Ponta Porã - MS"),
        ("Câmara de Três Corações - MG", "Câmara de Três Lagoas - MS"),
        # Mesmo tipo de orgao, cidade diferente: "prefeitura" nao discrimina.
        ("Prefeitura de Franca - SP", "Prefeitura de Brotas - SP"),
        ("Prefeitura de Lagoa Santa - MG", "Prefeitura de Lagoa da Prata - MG"),
        # Mesma sigla, estados diferentes.
        ("CRA - Conselho Regional de Administracao do Parana - PR",
         "CRA - Conselho Regional de Administracao do RS - RS"),
        # Prefixo identico, sobra informativa.
        ("Universidade Federal de Pernambuco",
         "Universidade Federal de Pernambuco Vale do Sao Francisco"),
    ])
    def test_orgaos_distintos_nao_casam(self, a, b):
        assert mesma_entidade(a, b) is False

    def test_nome_vazio_nunca_casa(self):
        assert mesma_entidade("", "Prefeitura de Franca - SP") is False
        assert mesma_entidade("Prefeitura de Franca - SP", "") is False

    def test_nome_so_de_tipo_generico_exige_igualdade(self):
        assert mesma_entidade("Prefeitura", "Prefeitura de Franca") is False
        assert mesma_entidade("Prefeitura", "Prefeitura") is True


class TestNumeroNoNome:
    """O numero que nomeia o orgao e um token discriminante.

    A regra e a tabela "O numero no nome" da ADR-0005. Os pares sao os do
    relato do defeito e os das linhas reais de producao de 01/12/2026; o
    esperado vem da tabela, nao da funcao, que errava nos dois sentidos.
    """

    @pytest.mark.parametrize("a,b", [
        # As tres linhas de producao (ids 1259, 1318 e 1405, area TI, sem
        # chave): tres tribunais que a heuristica dizia ser o mesmo orgao.
        ("Concurso TRF 3 (MS/SP)", "Concurso TRF 2"),
        ("Concurso TRF 3 (MS/SP)", "Concurso TRF 6"),
        ("Concurso TRF 2", "Concurso TRF 6"),
    ])
    def test_trf_de_numeros_diferentes_nao_e_o_mesmo_orgao(self, a, b):
        assert mesma_entidade(a, b) is False

    def test_ordinal_e_numero_cru_do_mesmo_orgao_casam(self):
        assert mesma_entidade("Concurso TRF 2", "Concurso TRF 2a Regiao") is True

    @pytest.mark.parametrize("a,b", [
        ("Prefeitura de Patis - MG", "Prefeitura de Patis MG 2026"),
        # Linhas reais de producao (ids 777 e 1436, area EDUCACAO).
        ("Prefeitura de Uirapuru - GO", "Concurso Prefeitura de Uirapuru GO 2026"),
    ])
    def test_ano_no_nome_nao_separa_o_mesmo_orgao(self, a, b):
        assert mesma_entidade(a, b) is True

    def test_zero_a_esquerda_nao_cria_orgao_novo(self):
        assert mesma_entidade("Concurso TRF 02", "Concurso TRF 2") is True

    @pytest.mark.parametrize("a,b", [
        # Numero num nome so: uma fonte escreveu e a outra nao.
        ("Concurso TRF", "Concurso TRF 2"),
        ("Concurso TRF 2026", "Concurso TRF 2 2026"),
        ("Prefeitura de Franca", "Prefeitura de Franca Edital 01/2026"),
    ])
    def test_numero_num_nome_so_nao_separa_o_mesmo_orgao(self, a, b):
        assert mesma_entidade(a, b) is True

    def test_numero_de_dois_digitos_continua_discriminando(self):
        assert mesma_entidade("Concurso TRF 2", "Concurso TRF 10") is False

    def test_numero_a_mais_de_um_lado_e_orgao_diferente(self):
        assert mesma_entidade("Concurso TRF 123", "Concurso TRF 2 123") is False
        assert mesma_entidade("Concurso TRF 2 Edital 01/2026", "Concurso TRF 2 Edital 02/2026") is False

    @pytest.mark.parametrize("a,b", [
        # Ja acertam hoje e nao podem regredir: o ordinal e a sigla colada tem
        # dois caracteres ou mais e sobrevivem ao filtro.
        ("Concurso TRF 2a Regiao", "Concurso TRF 6a Regiao"),
        ("Concurso TRF 2", "Concurso TRF 6a Regiao"),
        ("Prefeitura de Franca Edital 01/2026", "Prefeitura de Franca Edital 02/2026"),
        # Linhas reais de producao (ids 1192 e 1259): o mesmo tribunal, mas a
        # sigla colada ao numero e token inteiro.
        ("TRF3 - Tribunal Regional Federal da 3ª Região", "Concurso TRF 3 (MS/SP)"),
    ])
    def test_numero_diferente_em_outra_grafia_continua_discriminando(self, a, b):
        assert mesma_entidade(a, b) is False

    def test_numero_igual_com_uf_num_nome_so_continua_casando(self):
        assert mesma_entidade("Concurso TRF 3 (MS/SP)", "Concurso TRF 3") is True


class TestTokensNome:
    """O contrato dos tokens, caso a caso da tabela "O numero no nome"."""

    def test_numero_de_um_digito_entra(self):
        assert tokens_nome("Concurso TRF 2") == ["trf", "2"]

    def test_ordinal_entra_pelo_valor(self):
        assert tokens_nome("Concurso TRF 2ª Regiao") == ["trf", "2", "regiao"]

    def test_zero_a_esquerda_entra_pelo_valor(self):
        assert tokens_nome("Concurso TRF 02") == ["trf", "2"]

    def test_ano_nao_entra(self):
        assert tokens_nome("Concurso Prefeitura de Patis MG 2026") == ["prefeitura", "patis", "mg"]

    def test_sigla_colada_ao_numero_e_token_inteiro(self):
        assert tokens_nome("TRF3 - Tribunal Regional") == ["trf3", "tribunal", "regional"]


class TestCasamentoPelaBusca:
    """O numero chega ao quarto passo da busca de identidade, `buscar_registro`.

    As tres linhas reais de producao de 01/12/2026 (area TI, sem chave, fonte
    Gran), com os ids que tinham la. Um item sem chave e sem link especifico,
    cujo nome nao e o exato de nenhuma linha, so pode cair no quarto passo.
    """

    IDS_TRF = {
        1259: "Concurso TRF 3 (MS/SP)",
        1318: "Concurso TRF 2",
        1405: "Concurso TRF 6",
    }

    @pytest.fixture
    def db(self, tmp_path):
        manager = DatabaseManager(area="TI", db_path=tmp_path / "concursos.db")
        for id_, nome in self.IDS_TRF.items():
            manager.conn.execute(
                "INSERT INTO editais (id, area, nome, status, fonte) VALUES (?, 'TI', ?, ?, 'gran')",
                (id_, nome, f"linha {id_}"),
            )
        manager.conn.commit()
        yield manager
        manager.fechar_conexao()

    def test_item_de_trf_2_nao_casa_com_a_linha_de_trf_6(self, db):
        registro = db.buscar_registro("TRF 2")

        assert registro is not None, "o item do TRF 2 ficou sem linha"
        assert registro["id"] == 1318
        assert registro["nome"] == "Concurso TRF 2"

    @pytest.mark.parametrize("nome_do_item, id_esperado", [
        ("TRF 6", 1405),
        ("TRF 3", 1259),
    ])
    def test_item_de_cada_trf_casa_com_a_linha_dele(self, db, nome_do_item, id_esperado):
        registro = db.buscar_registro(nome_do_item)

        assert registro is not None, f"o item {nome_do_item!r} ficou sem linha"
        assert registro["id"] == id_esperado


class TestExtrairUf:
    @pytest.mark.parametrize("nome,esperado", [
        ("Câmara de Passos - MG", "MG"),
        ("Prefeitura de Brotas - sp", "SP"),
        ("SEFIN RO", None),          # sem o hifen nao e sufixo de UF
        ("Prefeitura de Franca", None),
        ("", None),
    ])
    def test_le_o_sufixo_de_uf(self, nome, esperado):
        assert extrair_uf(nome) == esperado


class TestSiglasDe:
    def test_pega_so_o_que_esta_em_caixa_alta(self):
        assert siglas_de("UEAP - Universidade do Estado do Amapá") == {"ueap"}

    def test_nome_proprio_em_title_case_nao_e_sigla(self):
        assert siglas_de("Instituto Federal do Sudeste de Minas Gerais") == set()

    def test_sem_sigla_devolve_vazio(self):
        assert siglas_de("Prefeitura de Franca") == set()
        assert siglas_de("") == set()
