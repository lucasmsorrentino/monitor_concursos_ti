"""Utilitarios de normalizacao de texto.

Contem `status_fingerprint`, usado para deduplicar o campo `status` entre
execucoes do bot. A LLM tende a reformular o mesmo conteudo com pequenas
variacoes (case, acentos, espacos, pontuacao), e a comparacao textual
pura dispara falsos positivos de "mudanca". O fingerprint normaliza e
retorna um SHA1 curto estavel.

Contem tambem `normalizar_nome` / `tokens_nome`, a identidade de ORGAO usada
para casar o mesmo concurso vindo de fontes diferentes (Gran e PCI escrevem
"Prefeitura de Ponta Grossa - PR" e "Concurso Prefeitura Ponta Grossa" para a
mesma coisa). O numero que nomeia o orgao discrimina pelo valor, e o ano nao
entra: a regra e a tabela "O numero no nome" da ADR-0005. Esta era a unica
implementacao viva em `scripts/export_known.py`; foi trazida pra ca para que o
dedup entre fontes e o handoff pro Hermes usem exatamente a mesma regra. Modulo
sem dependencia externa de proposito, porque o export_known roda em stdlib puro.
"""
import hashlib
import re
import unicodedata


_PUNCT_BORDA = re.compile(r"^[^\w]+|[^\w]+$", re.UNICODE)
_WHITESPACE = re.compile(r"\s+")
_NAO_ALFANUM = re.compile(r"[^a-z0-9\s]")

# Palavras sem valor de identificacao de orgao (viram ruido no match por token).
# "para" NAO entra aqui: sem acento, a preposicao e o estado do Para ficam
# identicos, e descartar as duas apagava a unica palavra que distinguia o
# "Instituto Federal ... do Para" do "Instituto Federal ... do Sudeste de Minas
# Gerais". A preposicao sobrando custa quase nada; o falso casamento custa caro.
STOPWORDS_ORGAO = frozenset({
    "concurso", "concursos", "de", "da", "do", "dos", "das", "e", "a", "o",
    "analista", "tecnico", "em", "no", "na", "publico", "processo",
    "seletivo", "edital",
})

# Tipos genericos de orgao: aparecem em centenas de nomes e nao discriminam
# nada sozinhos. Ficam nos tokens (o Hermes usa a lista cheia), mas sao
# descontados na hora de decidir se dois nomes sao o mesmo orgao.
# "regiao" entra com a regra do numero: "TRT 8a Regiao" e o TRT 8 escrito por
# extenso, e sem descontar a palavra o ordinal e o numero cru nao casam.
TIPOS_ORGAO = frozenset({
    "prefeitura", "municipio", "camara", "municipal", "estadual", "federal",
    "secretaria", "conselho", "regional", "instituto", "universidade",
    "fundacao", "autarquia", "consorcio", "intermunicipal", "departamento",
    "agencia", "tribunal", "assembleia", "legislativa", "companhia",
    "empresa", "servico", "governo", "estado", "regiao",
})

# O numero no nome (ADR-0005, "O numero no nome"). Depois de `normalizar_nome`
# so tres formas de palavra com digito sao numero:
#   - numero de orgao: de 1 a 3 digitos ("2", "02", "10"), ou ordinal de 1 a 3
#     digitos com a ou o ("2a", "13o"; "2ª" e "2º" perdem o acento e viram
#     "2a" e "2o"). Entra pelo valor: 02, 2 e 2a sao o mesmo numero.
#   - ano: exatamente 4 digitos ("2026"). Nomeia o edital, nao o orgao, e fica
#     fora.
# Qualquer outra palavra com digito ("trf3", "com1odn") e token inteiro, como
# sempre foi. O limite de tres digitos e o do veto do numero no manager, para
# os dois nunca discordarem sobre o que e numero isolado.
_NUMERO_DE_ORGAO = re.compile(r"\d{1,3}")
_ORDINAL = re.compile(r"\d{1,3}[ao]")
_ANO = re.compile(r"\d{4}")

_UFS = (
    "AC", "AL", "AP", "AM", "BA", "CE", "DF", "ES", "GO", "MA", "MT", "MS",
    "MG", "PA", "PB", "PR", "PE", "PI", "RJ", "RN", "RS", "RO", "RR", "SC",
    "SP", "SE", "TO",
)
_UFS_MINUSCULAS = frozenset(uf.lower() for uf in _UFS)

# UF no fim do nome, no formato que o PCI usa: "... - PR".
_UF_SUFIXO = re.compile(
    r"[-–]\s*(" + "|".join(_UFS) + r")\s*$",
    re.IGNORECASE,
)


def strip_accents(s: str) -> str:
    """Remove diacriticos via NFKD. Cobre maiusculas, ü e ñ."""
    return "".join(
        c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c)
    )


def normalizar_nome(nome: str) -> str:
    """Reduz um nome de orgao a letras, digitos e espaco unico, sem acento."""
    if not nome:
        return ""
    s = _NAO_ALFANUM.sub(" ", strip_accents(nome).lower())
    return _WHITESPACE.sub(" ", s).strip()


def _numero_de_orgao(palavra: str) -> str | None:
    """O valor da palavra se ela for numero de orgao; None se nao for.

    "02", "2", "2a" e "2ª" (ja normalizada em "2a") devolvem "2".
    """
    if _NUMERO_DE_ORGAO.fullmatch(palavra):
        return str(int(palavra))
    if _ORDINAL.fullmatch(palavra):
        return str(int(palavra[:-1]))
    return None


def _numeros_do_nome(nome: str) -> set[str]:
    """Os valores dos numeros de orgao do nome, sem repeticao."""
    valores = set()
    for palavra in normalizar_nome(nome).split():
        valor = _numero_de_orgao(palavra)
        if valor is not None:
            valores.add(valor)
    return valores


def tokens_nome(nome: str) -> list[str]:
    """Tokens significativos do nome do orgao, sem stopwords nem letras isoladas.

    O numero que nomeia o orgao entra pelo valor ("02", "2" e "2a" sao "2") e
    o ano nao entra. Os tipos genericos ficam: quem os desconta, na hora de
    decidir se dois nomes sao o mesmo orgao, e `mesma_entidade`.
    """
    saida = []
    for palavra in normalizar_nome(nome).split():
        if palavra in STOPWORDS_ORGAO or _ANO.fullmatch(palavra):
            continue
        valor = _numero_de_orgao(palavra)
        # Uma letra isolada e ruido. Um digito isolado nao e: e o numero do
        # orgao ("TRF 2"), e era ele que o filtro de tamanho descartava.
        if valor is None and len(palavra) == 1:
            continue
        saida.append(valor or palavra)
    return saida


def extrair_uf(nome: str) -> str | None:
    """Extrai a UF do sufixo do nome, no padrao do PCI ("Camara de Passos - MG")."""
    m = _UF_SUFIXO.search((nome or "").strip())
    return m.group(1).upper() if m else None


def siglas_de(nome: str) -> set[str]:
    """Tokens que aparecem em CAIXA ALTA no nome original, normalizados.

    Serve pra separar sigla de orgao (UEAP, SEFIN, CRA, IFFar nao) de nome
    proprio em Title Case (Para, Sudeste, Minas). Uma fonte cita a sigla e a
    outra nao; isso e variacao de grafia, nao orgao diferente.
    """
    if not nome:
        return set()
    return {
        normalizar_nome(bruto)
        for bruto in re.findall(r"\b[A-ZÀ-Ý]{2,}\b", nome)
        if normalizar_nome(bruto)
    }


def mesma_entidade(nome_a: str, nome_b: str) -> bool:
    """Heuristica de identidade entre nomes de orgao vindos de fontes diferentes.

    O casamento olha so os tokens DISCRIMINANTES, isto e, descontando os tipos
    genericos de orgao. Sem isso "Prefeitura de Ponta Grossa" e "Prefeitura de
    Ponta Pora" compartilhariam {prefeitura, ponta} e passariam por iguais.
    Descontado o generico, sobra {grossa} contra {pora}, e nao casa.

    Se as duas UFs sao conhecidas e diferentes, e sempre orgao diferente —
    resolve o par "Camara de Tres Coracoes - MG" x "Camara de Tres Lagoas - MS".

    O numero que nomeia o orgao discrimina pelo valor (ADR-0005, "O numero no
    nome"). Com numero nos dois nomes, os conjuntos tem de ser iguais: "TRF 2"
    nao e "TRF 6", e "TRF 02" e "TRF 2a Regiao" sao "TRF 2". Com numero num
    nome e nenhum no outro, e sobra legitima, como a sigla: "Concurso TRF" e
    "Concurso TRF 2" sao o mesmo orgao. O ano nao entra nos tokens.
    """
    ta, tb = set(tokens_nome(nome_a)), set(tokens_nome(nome_b))
    if not ta or not tb:
        return False

    uf_a, uf_b = extrair_uf(nome_a), extrair_uf(nome_b)
    if uf_a and uf_b and uf_a != uf_b:
        return False

    na, nb = _numeros_do_nome(nome_a), _numeros_do_nome(nome_b)
    if na and nb and na != nb:
        return False

    da, db = ta - TIPOS_ORGAO, tb - TIPOS_ORGAO
    # Nome so de tipo generico ("Prefeitura") nao identifica nada: exige igualdade.
    if not da or not db:
        return ta == tb

    if da == db:
        return True

    # Subconjunto so vale quando o que SOBRA e ruido de grafia, nao informacao.
    # Sobra legitima e de tres tipos, e so esses tres:
    #   - sigla de UF:  "Secretaria ... de Alagoas" x "... de Alagoas AL"
    #   - sigla do orgao: "UEAP - Universidade do Estado do Amapa" x
    #                     "Universidade do Estado do Amapa"
    #   - numero de orgao que so um nome traz: "Concurso TRF" x "Concurso
    #                     TRF 2"
    # Sobra de palavra comum significa orgao diferente. Foi assim que o
    # "Instituto Federal ... do Para" casou com o "Instituto Federal ... do
    # Sudeste de Minas Gerais" numa varredura real: a sobra era {sudeste,
    # minas, gerais}, informacao pura.
    #
    # Sigla e detectada pelo CAIXA ALTA no nome original (UEAP, SEFIN, CRA),
    # que separa bem de nome proprio em Title Case (Para, Sudeste, Minas).
    # Chegando aqui, numero num nome so existe se o outro nao tem nenhum
    # (com numero nos dois, os conjuntos ja sao iguais), entao ele nao pode
    # esconder numero diferente.
    permitido = _UFS_MINUSCULAS | siglas_de(nome_a) | siglas_de(nome_b) | na | nb
    if da.issubset(db):
        return (db - da) <= permitido
    if db.issubset(da):
        return (da - db) <= permitido

    return False


def status_fingerprint(status: str) -> str:
    """Retorna um hash estavel para o `status` apos normalizacao.

    A normalizacao aplica, em ordem:
      1. lowercase
      2. NFKD + descarte de diacriticos (acentos)
      3. collapse de whitespace em espaco unico
      4. strip de pontuacao nas bordas
      5. SHA1 truncado a 16 caracteres

    Args:
        status: Texto do campo `status` retornado pela LLM.

    Returns:
        str: hash hexadecimal de 16 chars. String vazia retorna `""`.
    """
    if not status:
        return ""

    texto = status.lower()
    texto = unicodedata.normalize("NFKD", texto)
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    texto = _WHITESPACE.sub(" ", texto).strip()
    texto = _PUNCT_BORDA.sub("", texto)

    return hashlib.sha1(texto.encode("utf-8")).hexdigest()[:16]
