#!/usr/bin/env bash
# Executa uma varredura diaria do monitor (equivalente Linux do run_daily.bat).
#
# Chamado DE HORA EM HORA pelo cron, nao mais so as 03h (ver install_schedule.sh):
# - Marker de sucesso diario: se a varredura de HOJE ja concluiu com sucesso,
#   sai imediatamente — os ticks restantes do dia sao no-op de 3 linhas.
# - Marcador de espera da cota: se logs/.retry_nao_antes guarda um instante
#   ainda no futuro, sai sem rodar — o provedor disse a que horas a cota da
#   LLM volta, e repetir antes disso e certeza de falhar igual. Marcador
#   ausente, vazio, ilegivel ou no passado nao impede a varredura.
# - flock impede duas varreduras simultaneas (MultipleInstances=IgnoreNew).
# - stdout/stderr vao para logs/run_YYYYMMDD.log (um arquivo por dia).
#
# Por que de hora em hora: entre 01/07 e 08/08/2026, NOVE dias nao tiveram
# varredura nenhuma. Cruzando com `journalctl --list-boots`, a correlacao com o
# notebook desligado as 03h BRT foi de 100%. Cron nao tem catch-up: horario
# perdido e dia perdido. Mesmo padrao `--if-needed` do ~/aios-sync/sync.sh,
# descrito em references/runbook-conserto-sync.md no vault.
#
# Dead-man's-switch: se a ultima varredura bem-sucedida for antiga demais, avisa
# no Telegram ANTES de comecar. O alarme dispara quando a maquina VOLTA, que e a
# unica hora em que ela pode avisar. Sem isso, o bot ficou morto de 16/07 a
# 08/08 (venv quebrada, exit=127 todo dia) sem ninguem perceber, porque um dia
# sem novidade e um dia quebrado produzem o mesmo silencio.
#
# O aviso so marca o dia quando sai de verdade: curl -f (HTTP 4xx/5xx falha)
# e o campo "ok" do objeto de resposta, lido por parser JSON de um python do
# SISTEMA que primeiro prove que roda (o atalho python3 da Microsoft Store
# existe no PATH e sai sem executar nada; e a venv nao serve, porque o
# dead-man existe justamente para avisar quando a varredura, que roda na
# venv, quebra). Nao confirmado = nao entregue (SPEC-003, R-103): sem
# interpretador, com corpo ilegivel ou com "ok" diferente de true, o
# marcador nao sai e o proximo tick tenta de novo. O log de falha leva
# motivo curto (codigo de saida do curl e, quando houver, o status HTTP),
# nunca corpo de resposta, URL nem stderr cru, que podem carregar segredo.
# Token/chat ausentes seguem sem avisar e sem queimar o dia. Para medir o
# envio contra servidor local, MONITOR_TELEGRAM_API_BASE sobrepoe a URL
# base (padrao: a API de producao).

set -u

# REPO_DIR pode vir do ambiente (os testes montam uma arvore falsa e apontam
# para ela, como MONITOR_ENV_FILE abaixo). Sem a variavel, vale o diretorio
# pai do script, como sempre.
REPO_DIR="${REPO_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
LOG_DIR="$REPO_DIR/logs"
HOJE="$(date +%Y%m%d)"
LOG_FILE="$LOG_DIR/run_$HOJE.log"
MARKER="$LOG_DIR/.last_success_date"
LOCK="$LOG_DIR/.run_daily.lock"
# Dia do ultimo aviso do dead-man. Sem ele o aviso saia em TODO tick: de 14/10 a
# 22/10/2026 foram 24 "ficou N dias sem rodar" por dia, junto com o alerta do
# proprio bot sobre a mesma falha.
DEAD_MAN_MARK="$LOG_DIR/.last_dead_man_alert"
# Instante ISO (uma linha) a partir do qual a cota da LLM volta. Quem escreve e
# o tratamento de erro de cota; este script so honra o marcador.
RETRY_MARK="$LOG_DIR/.retry_nao_antes"

# Cron tem PATH minimo; o backend claude-cli precisa do `claude` em ~/.local/bin.
export PATH="$HOME/.local/bin:/usr/local/bin:/usr/bin:/bin:$PATH"

# Segredos ficam FORA do repo: a pasta esta montada rw no container do Hermes, que
# e alcancavel por Telegram. Ver references/hermes-charter.md no vault.
export MONITOR_ENV_FILE="${MONITOR_ENV_FILE:-$HOME/concursos-secrets/monitor.env}"

# Dias tolerados sem varredura antes de alertar. Sobrescrevivel por ambiente.
: "${MONITOR_MAX_DIAS_SEM_RODAR:=2}"

mkdir -p "$LOG_DIR"

# Ja rodou com sucesso hoje? Entao este tick do cron e so catch-up — sai quieto.
if [[ -f "$MARKER" && "$(cat "$MARKER")" == "$HOJE" ]]; then
    exit 0
fi

# O provedor disse a que horas a cota da LLM reseta? Repetir antes daquela hora
# e certeza de falhar igual, e cada tick repetido repassa a matriz de decisao
# em todas as linhas do banco. Sai antes do lock, como o marcador do dia, com
# no maximo uma linha no log. Fail-open: marcador ausente, vazio, ilegivel,
# com data invalida ou com instante no passado nao impede a varredura, porque
# na duvida rodar custa uma varredura e ficar parado custa um dia de
# monitoramento. Instante ISO sem fuso explicito vale o fuso local da maquina
# (ADR-0004); com offset, o date -d converte antes de comparar.
if [[ -r "$RETRY_MARK" ]]; then
    NAO_ANTES="$(cat "$RETRY_MARK" 2>/dev/null)"
    RESET_EPOCH="$(date -d "$NAO_ANTES" +%s 2>/dev/null)"
    if [[ "$RESET_EPOCH" =~ ^[0-9]+$ ]] && (( RESET_EPOCH > $(date +%s) )); then
        echo "[espera] cota da LLM reseta as $NAO_ANTES; tick sai sem rodar." >> "$LOG_FILE"
        exit 0
    fi
fi

# --- dead-man's-switch -------------------------------------------------------
# Le TELEGRAM_TOKEN/chat do arquivo de segredos (fora do repo) so pra alertar.

# Confirma a entrega lendo o campo "ok" do objeto de resposta com o parser
# JSON da biblioteca padrao de um python do SISTEMA (nunca da venv: o
# dead-man existe para avisar quando a varredura quebra, e a varredura roda
# na venv). A existencia do interpretador nao basta: no Windows o atalho
# python3 da Microsoft Store aparece no PATH, imprime "Python nao foi
# encontrado" e sai SEM executar nada, entao cada candidato PROVA que roda,
# com um import minimo de json. Saidas: 0 = objeto de topo com "ok" booleano
# true; 1 = corpo parsado, sem "ok" true; 2 = corpo ilegivel como JSON;
# 3 = nenhum interpretador pode rodar. Nao confirmado = nao entregue
# (SPEC-003, R-103): qualquer saida diferente de 0 deixa o dia aberto.
entrega_confirmada() {
    local corpo="$1" py
    for py in python3 python; do
        command -v "$py" >/dev/null 2>&1 || continue
        "$py" -c 'import json,sys' >/dev/null 2>&1 || continue
        "$py" - "$corpo" >/dev/null 2>&1 <<'PY'
import json, sys
try:
    with open(sys.argv[1], "r", encoding="utf-8", errors="replace") as f:
        resposta = json.load(f)
except Exception:
    sys.exit(2)
if isinstance(resposta, dict) and resposta.get("ok") is True:
    sys.exit(0)
sys.exit(1)
PY
        return $?
    done
    return 3
}

alerta_atraso() {
    local dias="$1"
    local env_file="$MONITOR_ENV_FILE"
    [[ -r "$env_file" ]] || return 0

    local token chat
    token="$(grep -m1 '^TELEGRAM_TOKEN=' "$env_file" | cut -d= -f2- | tr -d '"'"'"' \r')"
    # Primeiro chat_id que aparecer no JSON de alvos serve: o aviso e operacional.
    # O padrao pega tudo entre o [ e o ] de "chat_ids" (aspas ou nao, espacos
    # depois do dois-pontos, um ou varios ids) e o head -n1 fica com o primeiro;
    # num JSON de uma linha com varios alvos, o grep -o emite uma linha por
    # "chat_ids", e um chat multilinha seria rejeitado pela API.
    chat="$(grep -m1 -oE '"chat_ids"\s*:\s*\[[^]]*' "$env_file" | grep -oE '[0-9]+' | head -n1)"
    [[ -z "$chat" ]] && chat="$(grep -m1 '^TELEGRAM_CHAT_ID=' "$env_file" | cut -d= -f2- | tr -d '"'"'"' \r')"
    [[ -z "$token" || -z "$chat" ]] && return 0

    # "sem varredura completa", e nao "sem rodar": o caso comum e o bot rodar
    # de hora em hora e falhar (ex.: login da LLM caido), nao a maquina desligada.
    # URL base sobrevel so para medir o envio contra servidor local; o padrao
    # e a API de producao, igual a de hoje.
    local base="${MONITOR_TELEGRAM_API_BASE:-https://api.telegram.org}"
    local corpo_arq status rc=0 entrega=0
    corpo_arq="$(mktemp "${TMPDIR:-/tmp}/dead_man_resp.XXXXXX")"
    # Nem o stderr do curl nem o corpo da resposta vao pro log: os dois podem
    # carregar segredo (host/porta no stderr, token/chat no corpo). O motivo
    # no log e montado aqui, curto: codigo de saida do curl e, quando houver,
    # o status HTTP.
    status="$(curl -fsS -m 20 \
        --data-urlencode "text=⏰ O monitor de concursos está há ${dias} dia(s) sem uma varredura completa (último sucesso: ${2}). Ele segue tentando de hora em hora; a causa aparece nos alertas da própria varredura." \
        -d "chat_id=${chat}" \
        -o "$corpo_arq" -w '%{http_code}' \
        "${base}/bot${token}/sendMessage" 2>/dev/null)" || rc=$?
    # SPEC-003, R-103: alerta que nao foi entregue nao conta como entregue.
    # O -f faz HTTP 4xx/5xx falhar (sem ele, 4xx sai com codigo 0) e o campo
    # "ok" do objeto de resposta, lido por parser JSON, e a palavra da API de
    # que a mensagem existe. So com os dois o dia e marcado; qualquer duvida
    # loga o motivo e deixa o dia aberto para o proximo tick tentar de novo.
    if [[ "$rc" -eq 0 ]]; then
        entrega_confirmada "$corpo_arq" || entrega=$?
        rm -f "$corpo_arq"
        if [[ "$entrega" -eq 0 ]]; then
            echo "$HOJE" > "$DEAD_MAN_MARK"
            return 0
        fi
        case "$entrega" in
            1) motivo='a API respondeu sem "ok" booleano verdadeiro' ;;
            2) motivo="a resposta nao pode ser confirmada (corpo ilegivel)" ;;
            *) motivo="a resposta nao pode ser confirmada (nenhum interpretador json roda)" ;;
        esac
        echo "[dead-man] aviso NAO saiu: $motivo; marcador nao gravado, o proximo tick tenta de novo." >> "$LOG_FILE"
        return 1
    fi
    rm -f "$corpo_arq"
    echo "[dead-man] aviso NAO saiu: envio falhou (curl exit=$rc, http_status=${status:-000}); marcador nao gravado, o proximo tick tenta de novo." >> "$LOG_FILE"
    return 1
}

if [[ -f "$MARKER" ]]; then
    ULTIMO="$(cat "$MARKER")"
    if [[ "$ULTIMO" =~ ^[0-9]{8}$ ]]; then
        DIAS=$(( ( $(date +%s) - $(date -d "$ULTIMO" +%s) ) / 86400 ))
        if (( DIAS > MONITOR_MAX_DIAS_SEM_RODAR )) \
            && [[ "$(cat "$DEAD_MAN_MARK" 2>/dev/null)" != "$HOJE" ]]; then
            echo "[dead-man] ultima varredura ok em $ULTIMO ($DIAS dias atras); alertando." >> "$LOG_FILE"
            # alerta_atraso grava o marcador so quando o aviso sai de verdade;
            # envio que falha deixa o dia aberto para o proximo tick tentar de
            # novo, e token/chat ausentes saem em silencio sem queimar o dia.
            alerta_atraso "$DIAS" "$ULTIMO"
        fi
    fi
fi

# Lock nao-bloqueante: se um run ainda esta em andamento, ignora este tick.
exec 9>"$LOCK"
if ! flock -n 9; then
    exit 0
fi

{
    echo "===== run_daily.sh $(date '+%Y-%m-%d %H:%M:%S') ====="
    cd "$REPO_DIR" || exit 1
    "$REPO_DIR/.venv/bin/python" main.py
    EXIT=$?
    echo "===== exit=$EXIT $(date '+%Y-%m-%d %H:%M:%S') ====="
    # Ponte pro Hermes: exporta o que o bot conhece pra ~/.hermes (a skill
    # concursos-ti-brasil le isso e so reporta o que esta FORA do bot).
    # `|| true` garante que isso nunca derrube o run do bot.
    "$REPO_DIR/.venv/bin/python" "$REPO_DIR/scripts/export_known.py" || true
    if [[ $EXIT -eq 0 ]]; then
        echo "$HOJE" > "$MARKER"
    fi
    exit $EXIT
} >> "$LOG_FILE" 2>&1
