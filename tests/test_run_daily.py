"""Testes do scripts/run_daily.sh: o gate de espera do catch-up horario e o dead-man's-switch.

Costura: a execucao do proprio script por subprocess, com REPO_DIR apontando
para uma arvore falsa em tmp_path (no molde de tests/test_diagnostico_producao.py,
que ja testa script de shell neste repo). Pega a decisao de rodar ou nao, a
decisao de gravar ou nao o marcador do aviso e o freio que ele impoe (um aviso
por dia depois de entregue), o codigo de saida e o que o tick escreve no log.
Nao pega o main.py, que e dublado por um executavel falso dentro da arvore;
nem o flock de verdade, que o Git Bash do Windows nao tem (o duble so faz o
comando existir); nem o texto do aviso.

No dead-man, a API do Telegram e dublada por um servidor HTTP local em
127.0.0.1, alcancado pela variavel MONITOR_TELEGRAM_API_BASE que o script ja
le: nenhum teste sai da maquina. Token e chat sao ficticios, montados pelo
teste, e o arquivo de segredos nasce dentro da arvore falsa.

O oracle sao instantes e numeros literais escritos a mao pelo teste, relativos
a um agora fixado na hora da montada da arvore — nunca algo recalculado do
jeito que o script calcula.
"""

import os
import shutil
import subprocess
import threading
from datetime import date, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "run_daily.sh"

BASH = shutil.which("bash")

pytestmark = pytest.mark.skipif(
    BASH is None,
    reason="bash nao disponivel nesta maquina (suite precisa ficar verde no Windows sem Git Bash)",
)

MARCA_ESPERA = "logs/.retry_nao_antes"
MARCA_SUCESSO = "logs/.last_success_date"


def _caminho_bash(caminho: Path) -> str:
    """Converte um caminho do Windows para a forma que o bash do Git aceita."""
    return str(caminho).replace("\\", "/")


def _instante(deslocamento: timedelta) -> str:
    """Instante ISO literal, sem fuso explicito (vale fuso local, ADR-0004)."""
    return (datetime.now() + deslocamento).isoformat(timespec="seconds")


def _instante_com_fuso(deslocamento: timedelta) -> str:
    """Instante ISO literal com o offset do fuso local declarado no fim."""
    return (datetime.now().astimezone() + deslocamento).isoformat(timespec="seconds")


def _arvore_falsa(tmp_path: Path) -> Path:
    """Monta logs/, o main.py dublado e um flock de mentira; devolve a raiz.

    O flock e ferramenta de sistema (fronteira), ausente no Git Bash do
    Windows; sem ele o script sai antes de main em todo tick que roda.
    """
    (tmp_path / "logs").mkdir()
    falso_python = tmp_path / ".venv" / "bin" / "python"
    falso_python.parent.mkdir(parents=True)
    falso_python.write_text(
        "#!/usr/bin/env bash\n"
        "printf 'chamado: %s\\n' \"$*\" >> \"$REPO_DIR/logs/main_rodou.log\"\n"
        "exit 0\n",
        encoding="utf-8",
    )
    falso_flock = tmp_path / "bin" / "flock"
    falso_flock.parent.mkdir(parents=True)
    falso_flock.write_text("#!/usr/bin/env bash\nexit 0\n", encoding="utf-8")
    falso_python.chmod(0o755)
    falso_flock.chmod(0o755)
    return tmp_path


def _rodar(raiz: Path, env_extra: dict[str, str] | None = None) -> tuple[int, str]:
    """Roda o script apontando para a arvore falsa e devolve (codigo, saida).

    `env_extra` acrescenta ou sobrescreve variaveis no ambiente do subprocesso.
    """
    env = os.environ.copy()
    env["REPO_DIR"] = _caminho_bash(raiz)
    # O flock de mentira fica no fim do PATH: o script recoloca os diretorios
    # de sistema na frente, e o flock real do Linux continuaria ganhando lá.
    env["PATH"] = _caminho_bash(raiz / "bin") + os.pathsep + env.get("PATH", "")
    # A maquina de dev nao pode injetar segredo nem alvo de producao no teste,
    # nem a configuracao do dead-man (a base da API e o teto de dias): cada
    # teste que precisa delas declara o valor proprio em `env_extra`.
    env["MONITOR_ENV_FILE"] = _caminho_bash(raiz / "monitor.env.inexistente")
    for variavel in ("MONITOR_TARGETS_JSON", "MONITOR_TELEGRAM_API_BASE", "MONITOR_MAX_DIAS_SEM_RODAR"):
        env.pop(variavel, None)
    env.update(env_extra or {})
    proc = subprocess.run(
        [BASH, _caminho_bash(SCRIPT)],
        capture_output=True,
        cwd=raiz,
        env=env,
        timeout=120,
    )
    saida = proc.stdout.decode("utf-8", errors="replace") + proc.stderr.decode(
        "utf-8", errors="replace"
    )
    return proc.returncode, saida


def _main_rodou(raiz: Path) -> bool:
    return (raiz / "logs" / "main_rodou.log").exists()


def test_marcador_de_espera_no_futuro_sai_sem_rodar(tmp_path):
    raiz = _arvore_falsa(tmp_path)
    (raiz / MARCA_ESPERA).write_text(_instante(timedelta(hours=1)) + "\n", encoding="utf-8")
    codigo, _ = _rodar(raiz)
    assert codigo == 0
    assert not _main_rodou(raiz)
    # Antes do flock: o tick de espera nem chega a criar o arquivo de lock,
    # igual ao caminho do marcador do dia.
    assert not (raiz / "logs" / ".run_daily.lock").exists()


def test_marcador_de_espera_no_passado_roda(tmp_path):
    raiz = _arvore_falsa(tmp_path)
    (raiz / MARCA_ESPERA).write_text(_instante(timedelta(hours=-1)) + "\n", encoding="utf-8")
    codigo, _ = _rodar(raiz)
    assert codigo == 0
    assert _main_rodou(raiz)
    assert "main.py" in (raiz / "logs" / "main_rodou.log").read_text(encoding="utf-8")


@pytest.mark.parametrize(
    "conteudo",
    ["", "isto nao e um instante", "2026-13-45T99:99:99"],
    ids=["vazio", "lixo", "data_invalida"],
)
def test_marcador_de_espera_ilegivel_roda(tmp_path, conteudo):
    """Fail-open: marcador vazio, ilegivel ou com data invalida nao impede."""
    raiz = _arvore_falsa(tmp_path)
    (raiz / MARCA_ESPERA).write_text(conteudo, encoding="utf-8")
    codigo, _ = _rodar(raiz)
    assert codigo == 0
    assert _main_rodou(raiz)


def test_marcador_de_espera_ausente_roda(tmp_path):
    raiz = _arvore_falsa(tmp_path)
    codigo, _ = _rodar(raiz)
    assert codigo == 0
    assert _main_rodou(raiz)


def test_marcador_de_espera_nao_marca_sucesso_do_dia(tmp_path):
    """O tick de espera nao conta como varredura: o marcador do dia fica como estava."""
    raiz = _arvore_falsa(tmp_path)
    ha_dois_dias = (date.today() - timedelta(days=2)).strftime("%Y%m%d")
    (raiz / MARCA_SUCESSO).write_text(ha_dois_dias, encoding="utf-8")
    (raiz / MARCA_ESPERA).write_text(_instante(timedelta(hours=1)) + "\n", encoding="utf-8")
    codigo, _ = _rodar(raiz)
    assert codigo == 0
    assert not _main_rodou(raiz)
    assert (raiz / MARCA_SUCESSO).read_text(encoding="utf-8") == ha_dois_dias


def test_tick_de_espera_adiciona_no_maximo_uma_linha_por_rodada(tmp_path):
    """A saida quieta nao enche o log: um tick de espera soma no maximo uma linha."""
    raiz = _arvore_falsa(tmp_path)
    (raiz / MARCA_ESPERA).write_text(_instante(timedelta(hours=1)) + "\n", encoding="utf-8")
    _rodar(raiz)
    log_hoje = raiz / "logs" / f"run_{date.today():%Y%m%d}.log"
    linhas = log_hoje.read_text(encoding="utf-8").splitlines()
    assert len(linhas) <= 1


def test_marcador_com_fuso_explicito_no_futuro_tambem_segura_o_tick(tmp_path):
    """Instante com offset declarado (ex.: -03:00) e honrado, nao ignorado."""
    raiz = _arvore_falsa(tmp_path)
    (raiz / MARCA_ESPERA).write_text(_instante_com_fuso(timedelta(hours=1)) + "\n", encoding="utf-8")
    codigo, _ = _rodar(raiz)
    assert codigo == 0
    assert not _main_rodou(raiz)


# --- dead-man's-switch --------------------------------------------------------

MARCA_DEAD_MAN = "logs/.last_dead_man_alert"
# Ultima varredura ok plantada pelo teste: literal no passado, mais que os dois
# dias tolerados por padrao (MONITOR_MAX_DIAS_SEM_RODAR) em qualquer execucao a
# partir de 2026-11-04; este arquivo nasce depois disso.
ULTIMO_SUCESSO = "20261101"
# Ficticios, montados aqui: nenhum existe e nenhum sai da maquina.
TOKEN_FICTICIO = "123456789:AAH-token-ficticio-do-teste-7f3a9c"
CHAT_FICTICIO = "100000001"
LINHA_DO_TOKEN = f"TELEGRAM_TOKEN={TOKEN_FICTICIO}"
# A forma simples de destinatario, sem JSON de alvos.
LINHA_DO_CHAT_FALLBACK = f"TELEGRAM_CHAT_ID={CHAT_FICTICIO}"


class _Manipulador(BaseHTTPRequestHandler):
    def do_POST(self) -> None:
        api = self.server
        tamanho = int(self.headers.get("Content-Length") or 0)
        campos = parse_qs(self.rfile.read(tamanho).decode("utf-8"))
        api.posts.append((self.path, campos))
        self.send_response(api.status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(api.corpo)))
        self.end_headers()
        self.wfile.write(api.corpo)

    def log_message(self, *_: object) -> None:
        pass  # o pedido recebido nao vira ruido na saida da suite


class _ApiTelegram(ThreadingHTTPServer):
    """A API do Telegram dublada: servidor HTTP local em 127.0.0.1.

    Responde o status e o corpo que o teste pediu e grava cada POST recebido
    em `posts`, como (caminho, campos do formulario). E fronteira de sistema
    (API de terceiro); o script roda de verdade, com o curl de verdade.
    """

    def __init__(self, status: int, corpo: bytes):
        self.status = status
        self.corpo = corpo
        self.posts: list[tuple[str, dict[str, list[str]]]] = []
        super().__init__(("127.0.0.1", 0), _Manipulador)

    @property
    def base(self) -> str:
        """URL base, que o script junta com /bot<token>/sendMessage."""
        return f"http://127.0.0.1:{self.server_address[1]}"

    def __enter__(self) -> "_ApiTelegram":
        threading.Thread(target=self.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *_: object) -> None:
        self.shutdown()
        self.server_close()


def _arvore_em_atraso(tmp_path: Path, *linhas_de_segredos: str) -> Path:
    """Arvore falsa em que o dead-man dispara: ultima varredura ok em ULTIMO_SUCESSO.

    O arquivo de segredos e escrito dentro da arvore, so com as linhas
    ficticias que o teste passar.
    """
    raiz = _arvore_falsa(tmp_path)
    (raiz / MARCA_SUCESSO).write_text(ULTIMO_SUCESSO, encoding="utf-8", newline="\n")
    (raiz / "monitor.env").write_text(
        "\n".join(linhas_de_segredos) + "\n", encoding="utf-8", newline="\n"
    )
    return raiz


def _rodar_dead_man(raiz: Path, api: _ApiTelegram) -> tuple[int, str]:
    """Roda o script com o dead-man lendo os segredos da arvore e enviando para a API dublada."""
    return _rodar(
        raiz,
        env_extra={
            "MONITOR_ENV_FILE": _caminho_bash(raiz / "monitor.env"),
            "MONITOR_TELEGRAM_API_BASE": api.base,
            # Um proxy configurado na maquina de dev nao entra no caminho do 127.0.0.1.
            "NO_PROXY": "127.0.0.1,localhost",
        },
    )


def _marcado_hoje(raiz: Path) -> bool:
    """O dead-man gravou o marcador do dia: o aviso contou como entregue."""
    marcador = raiz / MARCA_DEAD_MAN
    return marcador.exists() and marcador.read_text(encoding="utf-8").strip() == f"{date.today():%Y%m%d}"


def _log_de_hoje(raiz: Path) -> str:
    """O que o tick de hoje escreveu em logs/run_YYYYMMDD.log."""
    return (raiz / "logs" / f"run_{date.today():%Y%m%d}.log").read_text(encoding="utf-8")


def _varredura_quebrada(raiz: Path) -> None:
    """Troca o main.py dublado por um que falha: e o cenario real do dead-man.

    Sem isso o proprio tick gravaria a varredura de hoje como ok, e o tick
    seguinte do mesmo dia sairia antes de chegar ao aviso.
    """
    (raiz / ".venv" / "bin" / "python").write_text(
        "#!/usr/bin/env bash\nexit 1\n", encoding="utf-8", newline="\n"
    )


def test_dead_man_marca_o_dia_quando_a_api_confirma(tmp_path):
    raiz = _arvore_em_atraso(tmp_path, LINHA_DO_TOKEN, LINHA_DO_CHAT_FALLBACK)
    with _ApiTelegram(200, b'{"ok":true}') as api:
        _rodar_dead_man(raiz, api)
        assert _marcado_hoje(raiz)
        assert len(api.posts) == 1
        caminho, campos = api.posts[0]
        assert caminho == f"/bot{TOKEN_FICTICIO}/sendMessage"
        assert campos["chat_id"] == [CHAT_FICTICIO]


def test_dead_man_nao_marca_o_dia_quando_a_api_recusa(tmp_path):
    raiz = _arvore_em_atraso(tmp_path, LINHA_DO_TOKEN, LINHA_DO_CHAT_FALLBACK)
    with _ApiTelegram(404, b'{"ok":false}') as api:
        _rodar_dead_man(raiz, api)
        assert len(api.posts) == 1
        # Sem marcador, o dia segue aberto: o proximo tick tenta de novo.
        assert not (raiz / MARCA_DEAD_MAN).exists()
        log = _log_de_hoje(raiz)
        assert "[dead-man] aviso NAO saiu" in log
        assert "http_status=404" in log


def test_dead_man_nao_marca_o_dia_quando_o_ok_e_falso_com_ok_aninhado_verdadeiro(tmp_path):
    """O caso que a busca por texto errava: ha um "ok":true no corpo, mas dentro de result."""
    raiz = _arvore_em_atraso(tmp_path, LINHA_DO_TOKEN, LINHA_DO_CHAT_FALLBACK)
    with _ApiTelegram(200, b'{"ok":false,"result":{"ok":true}}') as api:
        _rodar_dead_man(raiz, api)
        assert len(api.posts) == 1
        assert not (raiz / MARCA_DEAD_MAN).exists()
        assert "[dead-man] aviso NAO saiu" in _log_de_hoje(raiz)


def test_dead_man_aceita_ok_com_espaco_depois_do_dois_pontos(tmp_path):
    """O outro lado do mesmo erro: um ok verdadeiro, com espaco, e entrega."""
    raiz = _arvore_em_atraso(tmp_path, LINHA_DO_TOKEN, LINHA_DO_CHAT_FALLBACK)
    with _ApiTelegram(200, b'{"ok": true}') as api:
        _rodar_dead_man(raiz, api)
        assert _marcado_hoje(raiz)


def test_dead_man_tenta_de_novo_no_mesmo_dia_depois_de_falhar(tmp_path):
    """Envio recusado nao queima o dia: o tick seguinte tenta de novo (R-103)."""
    raiz = _arvore_em_atraso(tmp_path, LINHA_DO_TOKEN, LINHA_DO_CHAT_FALLBACK)
    _varredura_quebrada(raiz)
    with _ApiTelegram(404, b'{"ok":false}') as api:
        _rodar_dead_man(raiz, api)
        assert len(api.posts) == 1
        assert not (raiz / MARCA_DEAD_MAN).exists()
        _rodar_dead_man(raiz, api)
        assert len(api.posts) == 2
        assert not (raiz / MARCA_DEAD_MAN).exists()


def test_dead_man_avisa_uma_vez_por_dia_depois_de_entregue(tmp_path):
    """Aviso entregue fecha o dia: o tick seguinte, no mesmo dia, nao reenvia.

    E o freio que faz o destinatario receber um aviso por dia, e nao um por
    hora, enquanto o monitor esta parado. Par de
    test_dead_man_tenta_de_novo_no_mesmo_dia_depois_de_falhar: aquele prova
    que o envio recusado deixa o dia aberto, este que o confirmado o fecha.
    """
    raiz = _arvore_em_atraso(tmp_path, LINHA_DO_TOKEN, LINHA_DO_CHAT_FALLBACK)
    _varredura_quebrada(raiz)
    with _ApiTelegram(200, b'{"ok":true}') as api:
        _rodar_dead_man(raiz, api)
        assert len(api.posts) == 1
        assert _marcado_hoje(raiz)
        # O marcador de hoje segura o segundo tick: a API nao recebe nada.
        _rodar_dead_man(raiz, api)
        assert len(api.posts) == 1


def test_dead_man_nao_grava_corpo_de_resposta_no_log(tmp_path):
    """O log do caminho de falha leva so o motivo curto, nunca o corpo da resposta.

    O caminho e o de HTTP 200 sem ok: e o unico em que o corpo chega ao disco
    (com -f, um 4xx nao baixa corpo) e portanto o unico em que pode vazar.
    """
    raiz = _arvore_em_atraso(tmp_path, LINHA_DO_TOKEN, LINHA_DO_CHAT_FALLBACK)
    with _ApiTelegram(
        200,
        b'{"ok":false,"description":"segredo-ficticio-no-corpo-7f3a9c",'
        b'"token":"segredo-ficticio-no-corpo-7f3a9c"}',
    ) as api:
        _rodar_dead_man(raiz, api)
        assert len(api.posts) == 1
        log = _log_de_hoje(raiz)
        # O caminho de falha rodou e deixou rastro; o grep nao e sobre arquivo vazio.
        assert "[dead-man] aviso NAO saiu" in log
        assert "segredo-ficticio-no-corpo-7f3a9c" not in log
        assert TOKEN_FICTICIO not in log
        assert CHAT_FICTICIO not in log


def test_dead_man_sem_destinatario_fica_em_silencio_sem_queimar_o_dia(tmp_path):
    """Sem chat em nenhum lugar nao ha o que entregar: nada sai e o dia nao e queimado."""
    raiz = _arvore_em_atraso(tmp_path, LINHA_DO_TOKEN)
    with _ApiTelegram(200, b'{"ok":true}') as api:
        _rodar_dead_man(raiz, api)
        assert "[dead-man]" in _log_de_hoje(raiz)  # o aviso foi acionado
        assert api.posts == []
        assert not (raiz / MARCA_DEAD_MAN).exists()


@pytest.mark.parametrize(
    "linha_de_alvos",
    [
        'MONITOR_TARGETS_JSON=[{"area": "TI", "url": "https://exemplo.blog/ti", "chat_ids": ["100000001"]}]',
        'MONITOR_TARGETS_JSON=[{"area": "TI", "url": "https://exemplo.blog/ti", "chat_ids": ["100000001"]}, '
        '{"area": "EDUCACAO", "url": "https://exemplo.blog/edu", "chat_ids": ["100000002"]}, '
        '{"area": "SOCIOLOGIA_ARTES", "url": "https://exemplo.blog/sa", "chat_ids": ["100000003"]}]',
    ],
    ids=["um_alvo", "tres_alvos_uma_linha"],
)
def test_dead_man_tira_o_chat_do_json_de_alvos(tmp_path, linha_de_alvos):
    """Sem TELEGRAM_CHAT_ID, o destinatario e o primeiro chat do JSON de alvos, e so ele.

    A forma de producao e uma linha com tres alvos: o extrator tem de parar no
    primeiro id, e nao emitir um por alvo (chat de tres linhas nao existe).
    """
    raiz = _arvore_em_atraso(tmp_path, LINHA_DO_TOKEN, linha_de_alvos)
    with _ApiTelegram(200, b'{"ok":true}') as api:
        _rodar_dead_man(raiz, api)
        assert _marcado_hoje(raiz)
        assert len(api.posts) == 1
        caminho, campos = api.posts[0]
        assert caminho == f"/bot{TOKEN_FICTICIO}/sendMessage"
        assert campos["chat_id"] == [CHAT_FICTICIO]
