"""Filtro de cargo: a regra decide pelo nome do cargo que a porta devolveu.

SPEC-005, secao 3.2 (R-126 a R-133). O esperado de cada caso foi escrito a
mao: a tabela de cinco pares do aceite, com os nomes literais, e os demais
nomes de cargo reais medidos do servidor do PCI em 02/12/2026. Nada aqui e
recalculado pelo codigo sob teste, e nenhum esperado sai de uma implementacao
de substring: e justamente o que o R-128 proibe.
"""

import pytest

from src.core.filtro_cargo import (
    FiltroCargo,
    VereditoCargo,
    decidir_cargos,
    filtro_de_config,
)

# Os cinco pares do aceite: o nome do cargo, e se a palavra `arte` e a
# palavra `artes` casam com ele, por palavra inteira.
CINCO_PARES = [
    ("PROFESSOR DE EDUCACAO BASICA - ARTE", True, False),
    ("PEB II - ARTES", False, True),
    ("ARTESAO", False, False),
    ("ARTETERAPEUTA", False, False),
    ("TECNICO EM ARTES PLASTICAS", False, True),
]

# Nomes de cargo reais da mesma medicao, com o que a palavra `artes` decide.
COM_ARTES = ["DOCENTE - ARTES VISUAIS", "PROFISSIONAL DA EDUCACAO - ARTES",
             "MONITOR - ARTES PLASTICAS PINTURA EM TELA"]
SEM_ARTES = ["PEB - ARTE", "INSTRUTOR DE ARTESANATO"]


def _veredito(itens, cargos) -> VereditoCargo:
    """O veredito de uma area cuja chave `cargos_aceitos` vale `itens`."""
    return decidir_cargos(filtro_de_config(itens), cargos)


def test_area_sem_a_chave_nao_recusa_nenhum_cargo():
    """Area sem `cargos_aceitos` recusa cargo nenhum e nomeia cargo nenhum.

    O padrao seguro (R-126): sem a chave, todo cargo passa e `aceitos` fica
    vazio, que e o que deixa o card identico ao de hoje (R-125). Os nomes
    sao os que qualquer filtro de artes recusaria.
    """
    vagas = ["ARTESAO", "ARTETERAPEUTA", "INSTRUTOR DE ARTESANATO"]

    assert _veredito(None, vagas) == VereditoCargo(True, "sem_filtro")
    assert _veredito(None, vagas).aceitos == ()


def test_lista_vazia_explicita_e_diferente_de_chave_ausente():
    """`cargos_aceitos: []` e filtro ligado que aceita cargo nenhum.

    Chave ausente nao recusa nada; lista vazia explicita recusa todo cargo
    nomeado, com o rastro do que recusou (R-126 e R-130). E o molde da
    SPEC-001: a lista vazia e escolha valida e e respeitada.
    """
    vagas = ["PEB II - ARTES", "PROFESSOR DE EDUCACAO BASICA - ARTE"]

    assert _veredito(None, vagas) == VereditoCargo(True, "sem_filtro")
    assert _veredito([], vagas) == VereditoCargo(False, "nenhum_cargo_aceito", (), tuple(vagas))


@pytest.mark.parametrize("nome, arte_casa, artes_casa", CINCO_PARES,
                         ids=[par[0] for par in CINCO_PARES])
def test_palavra_inteira_nao_casa_substring(nome, arte_casa, artes_casa):
    """So casa a palavra inteira do nome: `arte` dentro de `ARTESAO` e acaso."""
    assert _veredito(["arte"], [nome]).entra is arte_casa
    assert _veredito(["artes"], [nome]).entra is artes_casa


def test_arte_e_artes_sao_palavras_diferentes():
    """Nao ha radical nem plural automatico (R-133): quem quer as duas, escreve as duas."""
    peb_artes = ["PEB II - ARTES"]
    professor_arte = ["PROFESSOR DE EDUCACAO BASICA - ARTE"]

    assert _veredito(["arte"], peb_artes).entra is False
    assert _veredito(["artes"], professor_arte).entra is False
    assert _veredito(["arte", "artes"], peb_artes).entra is True
    assert _veredito(["arte", "artes"], professor_arte).entra is True
    # Derivar o radical de `arte` faria casar `ARTESAO` e `ARTETERAPEUTA`,
    # que e o erro que o R-128 fecha.
    assert _veredito(["arte"], ["ARTESAO"]).entra is False
    assert _veredito(["arte"], ["ARTETERAPEUTA"]).entra is False


def test_palavra_artes_nos_nomes_reais_da_medicao():
    """A palavra `artes` nos nomes reais de 02/12/2026, decidida a mao."""
    assert all(_veredito(["artes"], [nome]).entra is True for nome in COM_ARTES)
    assert all(_veredito(["artes"], [nome]).entra is False for nome in SEM_ARTES)


@pytest.mark.parametrize("cargos", [None, [], ["", "   "]])
def test_lista_sem_nome_passa_pelo_filtro_e_nao_e_recusa(cargos):
    """Lista sem nome nao silencia: passa, e o motivo diz que a porta nao informou.

    Concurso so e recusado quando a lista tem nome e nenhum nome casa. Lista
    vazia e ausencia passam pelo filtro mesmo com o filtro mais estrito, e o
    rastro distingue as duas coisas: `porta_sem_cargo` nao e recusa.
    """
    for itens in ([], ["artes"]):
        veredito = _veredito(itens, cargos)
        assert veredito == VereditoCargo(True, "porta_sem_cargo")
        assert veredito.motivo != "nenhum_cargo_aceito"


def test_concurso_com_cargo_aceito_guarda_os_que_passaram_e_os_recusados():
    """Os aceitos sao os que casaram, na ordem da porta; os outros, os recusados."""
    vagas = ["TECNICO EM ARTES PLASTICAS", "ARTESAO", "PEB II - ARTES"]

    assert _veredito(["artes"], vagas) == VereditoCargo(
        True,
        "cargo_aceito",
        ("TECNICO EM ARTES PLASTICAS", "PEB II - ARTES"),
        ("ARTESAO",),
    )


def test_caixa_acento_e_espaco_nao_mudam_o_veredito():
    """A normalizacao e `normalizar_nome` e a quebra em palavras e por espaco (R-128)."""
    assert _veredito(["artes"], ["Professor de Artes"]).entra is True
    assert _veredito(["Artes"], ["PEB II - ARTES"]).entra is True
    assert _veredito(["arte"], ["PROFESSOR DE EDUCAÇÃO BÁSICA - ARTE"]).entra is True
    assert _veredito(["artes"], ["PEB  II   ARTES"]).entra is True


def test_palavra_de_conteudo_do_cargo_nao_e_ruido():
    """`tecnico`, `analista` e `em` sao conteudo de cargo, nao stopwords.

    `tokens_nome` e identidade de ORGAO e descarta essas palavras; reaproveita-
    lo aqui faria o filtro de cargo perder exatamente o que nomeia a vaga.
    """
    assert _veredito(["tecnico"], ["TECNICO EM ARTES PLASTICAS"]).entra is True
    assert _veredito(["analista"], ["ANALISTA DE SISTEMAS"]).entra is True
    assert _veredito(["em"], ["TECNICO EM ARTES PLASTICAS"]).entra is True


def test_item_com_varias_palavras_exige_todas():
    """Item com varias palavras casa quando todas aparecem, por palavra inteira.

    E assim que a area escreve «apenas professor de artes» sem listar cargo
    por cargo: `professor arte` e `professor artes` exigem as duas palavras.
    """
    itens = ["professor arte", "professor artes"]

    assert _veredito(itens, ["PROFESSOR DE EDUCACAO BASICA - ARTE"]).entra is True
    assert _veredito(itens, ["PROFESSOR DE ARTES"]).entra is True
    assert _veredito(itens, ["PEB II - ARTES"]).entra is False
    assert _veredito(itens, ["TECNICO EM ARTES PLASTICAS"]).entra is False


def test_filtro_de_config_ignora_valor_que_nao_e_lista():
    """Valor que nao e lista vira area sem filtro: o loader ja o recusou antes.

    Uma string viraria tupla de letras, e `["a", "r", "t", "e"]` casa quase
    todo nome de cargo.
    """
    assert filtro_de_config(None) is None
    assert filtro_de_config("artes") is None
    assert filtro_de_config(5) is None
    assert filtro_de_config(["artes"]) == FiltroCargo(("artes",))


def test_lista_que_tinha_item_e_ficou_sem_molde_nao_e_filtro():
    """Lista com item que nenhum vira molde e area sem filtro, nao filtro que recusa tudo.

    `itens` vazio e o unico estado que recusa todo cargo, e so a lista
    explicitamente vazia (`[]`) chega nele por direito. Quem monta o filtro
    direto, sem passar pelo loader, recebe a mesma guarda: item cujo
    `normalizar_nome` e vazio (`中` e letra, mas so ASCII sobrevive; so
    traco; so pontuacao) ou que nao e texto nao e molde, e a lista que so
    tinha isso vira `None`. O modulo segue puro: quem avisa no log e o
    loader.
    """
    vagas = ["PEB II - ARTES"]

    assert filtro_de_config(["中"]) is None
    assert filtro_de_config(["-", "!!!"]) is None
    assert filtro_de_config([5, None]) is None
    assert _veredito(["中"], vagas) == VereditoCargo(True, "sem_filtro")
    # O item que e molde nao se perde: a lista continua filtro com ele.
    # Invalidar a chave inteira por um item ruim e regra do loader.
    assert filtro_de_config(["artes", "中"]).itens == ("artes",)
    # A lista explicitamente vazia continua sendo o filtro que aceita cargo nenhum.
    assert filtro_de_config([]) == FiltroCargo(())
    assert _veredito([], vagas).entra is False
