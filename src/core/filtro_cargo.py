"""Filtro de cargo: a decisao sobre os nomes de cargo que a porta devolveu.

Funcao pura sobre primitivos, irma de ``elegibilidade``: nao conhece o bot, o
banco, a LLM nem a rede, e le so a lista de nomes que ja chegou no item da
porta (SPEC-005, secao 3.2). Quem chama monta o ``FiltroCargo`` da area com
``filtro_de_config`` e passa a chave ``cargos`` do item a ``decidir_cargos``.

Dois crivos, duas perguntas. Este pergunta «esta vaga e da minha area?»; a
elegibilidade pergunta «este concurso vale o meu tempo?». Sao independentes
(R-132): a area pode ter um, o outro, os dois ou nenhum, e um nao le o outro.

Regras, a primeira que casa vence:

  1. area sem filtro (``filtro is None``)  -> passa, ``sem_filtro``
  2. lista sem nome (vazia ou ausente)     -> passa, ``porta_sem_cargo``
  3. algum nome casa                       -> passa, ``cargo_aceito``
  4. lista com nome e nenhum nome casa     -> RECUSADO, ``nenhum_cargo_aceito``

Casamento, por palavra inteira (R-128 e R-133):

  - o nome do cargo passa por ``normalizar_nome`` (minuscula, sem acento, sem
    pontuacao) e se quebra em palavras por espaco. Nao se usa ``tokens_nome``:
    ele e identidade de ORGAO e descarta ``analista`` e ``tecnico``, que em
    nome de cargo sao o conteudo;
  - cada item da configuracao faz o mesmo. O cargo casa com o item quando
    TODAS as palavras do item aparecem no nome, em qualquer posicao, e passa
    quando ALGUM item casa. Item de uma palavra e o caso da spec («quem quer
    `arte` e `artes` escreve as duas»); item de varias palavras e como a area
    escreve «apenas professor de artes» sem listar cargo por cargo;
  - nao ha radical nem plural automatico: `arte` e `artes` sao duas palavras.

O padrao seguro (R-126): area sem a chave nao tem filtro (``None``), recusa
cargo nenhum e deixa `aceitos` vazio, que e o que mantem o card identico ao
de hoje. Lista vazia explicita (``[]``) e outra coisa: e filtro ligado que
aceita cargo nenhum, e recusa todo cargo nomeado. Esse estado so nasce de
lista explicitamente vazia: lista que tinha item e de que nenhum saiu molde
nao e filtro (``filtro_de_config``). Nao confundir com a lista de cargos DO
CONCURSO: essa, vazia ou ausente, passa pelo filtro (regra 2), porque so
silencia o concurso cuja lista tem nome e nenhum nome casa.

Deterministico (R-129): nenhuma funcao daqui chama rede, LLM ou relogio.
"""

from __future__ import annotations

from dataclasses import dataclass

from src.utils.text import normalizar_nome

# O conjunto fechado de motivos do filtro de cargo.
SEM_FILTRO = "sem_filtro"
PORTA_SEM_CARGO = "porta_sem_cargo"
CARGO_ACEITO = "cargo_aceito"
NENHUM_CARGO_ACEITO = "nenhum_cargo_aceito"


@dataclass(frozen=True)
class FiltroCargo:
    """O filtro de cargo de uma area: os itens de ``cargos_aceitos``, normalizados.

    ``itens`` sao os itens da configuracao depois de ``normalizar_nome``, na
    ordem escrita; item que normaliza para vazio nao e molde e sai. A lista
    vazia (``()``) e filtro ligado que aceita cargo nenhum, e NAO area sem
    filtro: area sem filtro e ``None``, e e por isso que o filtro nunca se
    testa por verdadeiro ou falso, so por ``is None``.
    """

    itens: tuple[str, ...]

    def __post_init__(self) -> None:
        normalizados = tuple(
            item for item in (normalizar_nome(i) for i in self.itens) if item
        )
        object.__setattr__(self, "itens", normalizados)


@dataclass(frozen=True)
class VereditoCargo:
    """O que o filtro decidiu sobre a lista de cargos de um concurso.

    ``aceitos`` sao os nomes que passaram, na ordem da porta, e e o que o
    card nomeia; fica vazio quando a area nao tem filtro. ``recusados`` sao
    os que a porta devolveu e o filtro recusou, e e o rastro do R-130.
    """

    entra: bool
    motivo: str
    aceitos: tuple[str, ...] = ()
    recusados: tuple[str, ...] = ()


def filtro_de_config(valor) -> FiltroCargo | None:
    """Monta o filtro de cargo a partir do valor da chave ``cargos_aceitos``.

    ``None`` (chave ausente, ou config invalida que o loader ja devolveu ao
    padrao, com aviso) e area sem filtro. Lista vira filtro com os itens de
    texto. Qualquer outro valor tambem e area sem filtro: o ``config/loader.py``
    ja o recusou, e uma string tratada como lista viraria tupla de letras.

    Lista que tinha item e de que nenhum saiu molde (item que nao e texto,
    ou cujo ``normalizar_nome`` e vazio) tambem e area sem filtro. ``itens``
    vazio e o unico estado que recusa todo cargo, e so a lista explicitamente
    vazia (``[]``) chega nele. Montado direto, sem passar pelo loader, o
    filtro da a mesma guarda que o loader daria, mas nao avisa: o modulo e
    puro, e quem loga e o loader. Item que e molde nao se perde nem invalida
    os outros; invalidar a chave inteira por um item ruim e regra do loader.
    """
    if not isinstance(valor, (list, tuple)):
        return None
    filtro = FiltroCargo(tuple(item for item in valor if isinstance(item, str)))
    if valor and not filtro.itens:
        return None
    return filtro


def _nomes(cargos) -> list[str]:
    """Os nomes de cargo da lista do item, na ordem da porta.

    Lista que nao e lista, e nome que nao e texto ou e vazio, nao sao nome
    de cargo: a porta nao informou esse cargo.
    """
    if not isinstance(cargos, (list, tuple)):
        return []
    return [nome for nome in cargos if isinstance(nome, str) and nome.strip()]


def _cargo_passa(filtro: FiltroCargo, nome: str) -> bool:
    """O nome do cargo tem todas as palavras de algum item do filtro."""
    palavras = set(normalizar_nome(nome).split())
    return any(
        all(palavra in palavras for palavra in item.split())
        for item in filtro.itens
    )


def decidir_cargos(filtro: FiltroCargo | None, cargos) -> VereditoCargo:
    """Decide os cargos de um concurso pelo filtro de cargo da area.

    ``cargos`` e a lista de nomes que a porta devolveu (a chave ``cargos`` do
    item), nunca o termo que foi buscado (R-127): concurso que entrou por um
    termo largo e candidato, nao aceito.

    Returns:
        VereditoCargo: ``entra`` e ``False`` so quando a lista tem nome e
        nenhum nome casa; ``motivo`` e um dos quatro do modulo; ``aceitos`` e
        ``recusados`` repartem a lista da porta.
    """
    if filtro is None:
        return VereditoCargo(True, SEM_FILTRO)
    nomes = _nomes(cargos)
    if not nomes:
        return VereditoCargo(True, PORTA_SEM_CARGO)
    aceitos: list[str] = []
    recusados: list[str] = []
    for nome in nomes:
        (aceitos if _cargo_passa(filtro, nome) else recusados).append(nome)
    if not aceitos:
        return VereditoCargo(False, NENHUM_CARGO_ACEITO, (), tuple(recusados))
    return VereditoCargo(True, CARGO_ACEITO, tuple(aceitos), tuple(recusados))
