"""Filtro de cargo: a decisao sobre os nomes de cargo que a porta devolveu.

Esqueleto do modulo: so o contrato. Cada funcao levanta ``NotImplementedError``
ate o commit ``feat:`` da sua fatia.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class FiltroCargo:
    """O filtro de cargo de uma area: os itens da chave ``cargos_aceitos``."""

    itens: tuple[str, ...]


@dataclass(frozen=True)
class VereditoCargo:
    """O que o filtro decidiu sobre a lista de cargos de um concurso."""

    entra: bool
    motivo: str
    aceitos: tuple[str, ...] = ()
    recusados: tuple[str, ...] = ()


def filtro_de_config(valor) -> FiltroCargo | None:
    """Monta o filtro de cargo a partir do valor da chave ``cargos_aceitos``."""
    raise NotImplementedError


def decidir_cargos(filtro: FiltroCargo | None, cargos) -> VereditoCargo:
    """Decide, pelo nome de cada cargo, se o concurso tem algum cargo aceito."""
    raise NotImplementedError
