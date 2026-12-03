# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

> **Production state:** the notebook runs branch `fix/ia-sem-login-e-zai` (see `HANDOFF.md`, 22/10/2026). The MCP + eligibility wave is merged into local `main` and **pending deploy** — the runbook is `docs/DEPLOY-PCI-MCP.md`. Read `HANDOFF.md` first for the incident history (LLM credential, access, open items: leaked Telegram token).

## Project Overview

Monitor de Concursos is a hybrid AI-first & deterministic web scraping system that monitors public competition postings through **four doors**: **PCI Concursos via its official MCP server** (`PciMcpScraper`, the default PCI door), **Gran Cursos Online** (blog), and the two **PCI HTML reserve doors** — PCI by cargo (`/cargos/<slug>`) and PCI Concursos Nacional (`/concursos/nacional/`), kept in the repo but off by configuration ([ADR-0001](docs/adr/0001-mcp-como-unica-porta-do-pci.md)). It combines deterministic parsing for high-volume structured listings with LLM extraction (via LangChain, three selectable backends) for prose blocks and area classification — including a controlled-vocabulary contest `fase` — then applies a **per-area eligibility filter** ([ADR-0002](docs/adr/0002-elegibilidade-pelo-teto-do-concurso.md), specified in [SPEC-001](docs/specs/SPEC-001-pci-mcp-e-elegibilidade.md)) and sends relevant notifications via Telegram. Supports multi-area monitoring (`TI`, `EDUCACAO`, `SOCIOLOGIA_ARTES`, ...) with per-area Telegram chat routing.

The normative documents of this phase are `docs/specs/SPEC-001-pci-mcp-e-elegibilidade.md` (MCP door, eligibility rules, weekly summary) and the ADRs in `docs/adr/`. `PLANO_EVOLUCAO_AGENTICA.md` is an old, non-normative plan: where it disagrees with the SPEC, the SPEC wins (its PCI/salary sections are superseded). Glossary terms (`porta`, `rodada`, `teto do concurso`, `elegibilidade`, ...) live in `GLOSSARIO.md`.

## Running

```bash
# Setup (Linux/Mac; on Windows Git Bash use .venv/Scripts/activate)
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Configure .env from .env.example, then run a single scan
python main.py
python main.py --dry-run                  # simulate without DB writes or Telegram
```

`main.py` is **single-run**: one scan across all configured areas, then exit (0 on success, 1 on error). Daily scheduling is done by the OS:

- **Windows**: `scripts/install_schedule.ps1` registers a Task Scheduler task calling `scripts/run_daily.bat`.
- **Linux**: `scripts/install_schedule.sh [MINUTO]` installs an **hourly** crontab entry (minute 20 by default) plus an `@reboot` one, both calling `scripts/run_daily.sh`. The script keeps a daily success marker (every tick after the day's first success is a 3-line no-op), a `flock` against overlap, and a dead-man's-switch that pings Telegram when the last successful scan is older than `MONITOR_MAX_DIAS_SEM_RODAR` days.

  **Editing the script is not deploying it.** The hourly design landed 08/08/2026, but the installer was never re-run, so the live crontab stayed `00 03 * * *` for a month — no catch-up, no `@reboot`, and the "retry next hour" wording in every alert was fiction. 35 of the 90 days ending 09/09/2026 had no scan at all. After changing scheduling, run the installer and confirm with `crontab -l`.

Ollama is only required if `LLM_MODEL` is a plain name like `llama3.1`. See "LLM backends" below.

## Tests

```bash
pip install -r requirements-dev.txt
pytest                                    # full suite
pytest tests/test_concurso_bot.py -v      # one file
pytest -k "TestExecutarFlow"              # by name pattern
pytest --cov=src --cov=config             # with coverage
```

All external dependencies are mocked — tests do not require Ollama, an API key, `claude` CLI, or network. `tests/conftest.py` inserts the project root into `sys.path` so `from src.core.bot import ...` works.

## Architecture

**Pipeline flow**: `main.py` builds one `ConcursoBot` per target from `config/loader.py` → `MultiAreaRunner` → each `ConcursoBot` → **doors** (`PciMcpScraper` for PCI targets, `GranScraper`, plus the reserve `PciScraper`/`PciNacionalScraper`) → eligibility (MCP items only) → `IntelligenceUnit` (Gran + new nacional items) → `DatabaseManager` → `TelegramNotifier`

**Four doors, one decision path.** They differ only in how a candidate becomes a data dict:

| | PCI MCP (`PciMcpScraper`) — **default PCI door** | Gran | PCI by cargo (reserve) | PCI nacional (reserve) |
| --- | --- | --- | --- | --- |
| URL | `POST https://mcp.pciconcursos.com.br/mcp` (JSON-RPC 2.0) | one blog page per area | `/cargos/<slug>` | `/concursos/nacional/` |
| Shape | structured JSON (resp. may come as SSE) | prose in HTML | structured list | structured list |
| Needs the LLM? | **no**, fully deterministic | **yes**, one call per block | **no**, deterministic parse | **only for a NEW item**, to judge area fit |
| Volume | 1 call per area term (TI: 13 terms, ≤69 results each; server caps at 200) | ~45 blocks | 50–1000+ items | ~4–15 items |
| Covers | everything the role search reaches — municipal, councils, estatais, nacional | large state/federal | municipal, autarquias, conselhos | **estatal federal** (Dataprev, Transpetro, Correios) |
| Dedup key | MCP `id` (= `pci_id`, same news id as the HTML pages) | canonical `link` + `(area, nome)` | `pci_id` (`nXXXXXX`) + `link` | news `link` |

The MCP door is why the Gran blog is the only LLM-fed door left: the server returns region (`uf`, `regiao` incl. `NACIONAL`), `cargos_total`, the exam salary ceiling (`vagas_salario`) and registration dates **already computed**, so the national list no longer needs the LLM either ([ADR-0001](docs/adr/0001-mcp-como-unica-porta-do-pci.md)). The two HTML PCI doors stay in the repo as a fallback, toggled per target by `pci_slugs` / `pci_nacional` — off in TI, on in the other areas. Everything downstream of the data dict — eligibility, decision matrix, dedup, buttons — is shared.

**Why the third source exists (09/2026)**: the Dataprev concurso (1,823 vagas, 1,793 of them Analista de TI, inscriptions 06/07–06/08/2026) never reached the user. Post-mortem found it appeared in *neither* existing source — the Gran TI article was frozen (below) and six Hermes sweeps of the PCI cargo slugs inside the inscription window never listed it. `/concursos/nacional/` is where that class of concurso lives.

1. **PciMcpScraper** (`src/scrapers/pci_mcp_scraper.py`) is the **default PCI door**: one `buscar_por_cargo` call per term in `pci_mcp_cargos` (no `uf` — the serverless search covers every state plus the nationals), union by `id`, item mapped into the same dict shape the other PCI doors produce plus `regiao`, `cargos_total`, `vagas_salario` (raw text) and `termos_origem`. `fase` comes from the server-computed dates, never from the title verb. A term returning a `message` field is "no results" (logged, no retry); a failing term is logged and the round continues with the others — all terms failing is a source failure that `saude_fontes` (name `pci_mcp`) catches. The rule set for this door is SPEC-001 §4.1; the contract is §3.1.
2. **GranScraper** (`src/scrapers/gran_scraper.py`) slices page HTML into blocks — does NO data extraction. Default mode slices by `<h3>` tags; URLs containing `/cursos/carreira/` use a separate path that slices by `<h3>`/`<h4>` section headings plus `<li>` items and filters hardcoded section names (see `_CARREIRA_SECOES` / `_RUIDO_MARCADORES`).
3. **PciScraper** (`src/scrapers/pci_scraper.py`, reserve) reads `https://www.pciconcursos.com.br/cargos/<slug>` for each slug in `pci_slugs`, parsing the `ul.link-d` + `ul.link-i` pairs into finished data dicts. The `nXXXXXX` in the anchor's CSS class is the PCI news id — stable across runs, stored as `pci_id`, and the strongest dedup key available. The cargo page never carries the registration deadline, so `enriquecer()` fetches the news page once **per new item only** and extracts the deadline by regex, scoped to the sentence mentioning "inscrições" (a news page also mentions isenção and prova dates; taking the max over the whole text would return the exam date).
4. **PciNacionalScraper** (`src/scrapers/pci_nacional_scraper.py`, reserve) reads `https://www.pciconcursos.com.br/concursos/nacional/`, one `div.ca` per concurso. Two differences from the cargo pages shape the design: there is **no `nXXXXXX`**, so `pci_id` is None and identity is the news `link` (the same canonical URL the cargo pages use, so the two doors dedup against each other); and the **deadline is in the listing** ("Inscrição até"), so fase and prazo are deterministic without opening the news. `_fase` derives from that window and only falls back to the title verb — the opposite precedence from `PciScraper`, because "Transpetro publica editais retificados" would score `edital_publicado` while the deadline on the same row says inscriptions are open. Per-target flag `pci_nacional`, default off. Shared date/fase helpers live in `src/scrapers/pci_comum.py`.

5. **Eligibility** (`src/core/elegibilidade.py`, pure) decides, per area with `filtro_salarial: "ativo"`, whether an MCP item is notified at all: `decidir(Candidato, Politica) -> Decisao` with a closed set of nine outcomes (first match wins, SPEC-001 §4.2). `Candidato` is assembled by the bot from the item plus two classifiers — `salario.teto_de()` (`src/utils/salario.py`, largest BRL value in `vagas_salario`, with a R$ 500–80.000 sanity band) and `esfera.esfera_de()` (`src/utils/esfera.py`, federal/estadual/distrital/municipal/conselho_profissional). A filtered item is saved silently with `elegibilidade='filtrado'` + `motivo_filtro` and **never notifies**; if it later becomes eligible again (edital out, ceiling up, ⭐) it resurfaces as new, because the user never saw it. Only MCP items carry `regiao`, so only they are evaluated — Gran and reserve-door items keep today's behavior unchanged. With `resumo_filtrados: "semanal"`, `src/core/resumo_filtrados.py` builds the weekly filtered-list message (count per reason, ≤30 rows) with the week marker in `logs/.resumo_<area>_filtrados`.
6. **ConcursoBot** (`src/core/bot.py`) orchestrates per-area: pending Telegram callbacks → per door, candidate → data dict → eligibility (MCP only) → DB lookup → **fase-based decision matrix** (`_decidir_e_notificar`, no second LLM call) → notification. The keyword pre-filter (`_passa_filtro_palavras`) applies to Gran blocks and runs on **visible text**, not raw HTML — see "Key Design Decisions".
   - The nacional source (`_varrer_nacional`) costs nothing in steady state: an item already in the DB is refreshed from the listing with no request and no LLM; an item judged off-area is remembered for 30 days in `data/pci_nacional_descartados.json` (keyed by area+link, re-judged if the deadline changes) so the same "not TI" is not re-derived daily. Only a genuinely new item opens the news page and spends one LLM call. The LLM decides **only area fit** — `link`, `fase` and `data_fim_inscricao` keep the listing's deterministic values, because letting the LLM pick the link is what duplicates rows.
   - End-of-cycle: a 🔑 *LLM without login* alert when the Claude CLI lost its credential (`IntelligenceUnit.falha_autenticacao`), else a ⏳ *LLM quota exhausted* alert naming the return time (`IntelligenceUnit.cota_volta_em`, see "LLM backends"), else a 🚨 *degraded* alert when ≥20% of blocks were lost in extraction (`LIMITE_ERRO_EXTRACAO`), else a ⚠️ blind-scan alert when the scan produced no candidates at all, else heartbeat. Degraded is checked first: 10 blocks with 5 lost is loss, not blindness. Blind = zero raw blocks with no alternate source, OR zero candidates on a target WITHOUT `keywords_include`. Filtered targets on generic pages treat zero valid as a normal quiet day. After the aggregate message, whatever it said, a 🧩 *identity collision* alert (`_alertar_colisoes_de_identidade`, SPEC-003 R-97) goes out when any write of the round hit the unique index: the count and up to 5 rows by `area`, `nome` and `pci_id`. It does not set `bot.falhou`: a retry does not fix an identity conflict. It also goes out when the round dies with an exception after a collision, right after the crash alert (`_alertar_colisoes_da_rodada_interrompida`); that call never raises, because `MultiAreaRunner` runs the areas in sequence without isolating one from the next.
   - Every bot alert is rate-limited to **one per area per day** (`_alerta_uma_vez_por_dia`, marker in `logs/.alerta_<area>_<tipo>`): blind scan, degraded, crash, sick source — and the end-of-cycle heartbeat (type `heartbeat`) since 22/10/2026. The cron runs hourly and a failed run is retried, so any persistent cause would otherwise send 24 identical messages — which is exactly what the degraded alert did from 14/10 to 22/10/2026 before it was limited. The heartbeat is daily for the same reason: while any area fails, the hourly catch-up re-runs the healthy areas too, and they re-sent «✅ Varredura Concluída» 45–48×/day in the Educação/Soc-Artes chat (15–22/10/2026). The 🔑 login alert is limited **globally** (`por_area=False`, marker `logs/.alerta_global_<tipo>`): the credential belongs to the machine, and the Educação/Soc-Artes chats must not get copies of a terminal instruction. The ⏳ quota alert (type `llm_sem_cota`) is global too: one quota serves all areas. The dead-man's-switch in `run_daily.sh` has its own daily marker (`logs/.last_dead_man_alert`) for the same reason. The 🧩 identity-collision alert (type `colisao_de_identidade`) is **per area**, unlike the two global ones: the collision is data of one area, and whoever acts on it needs to know which. O alerta 🛑 do freio (tipo `freio_<id>`) é por área **e por concurso**: ele nomeia um `id`, e um concurso que travar não pode calar o aviso sobre outro.
    - **O marcador do dia só é gravado depois que o Telegram aceita a mensagem** (`_alerta_uma_vez_por_dia`, SPEC-003 §3.4 R-103, desde 27/11/2026). Antes disso o marcador era gravado logo depois da chamada de envio, sem olhar o resultado, então uma recusa — uma instabilidade do Telegram, um 429 que durou mais que as retentativas, um chat que responde 403 — apagava em silêncio o alerta daquele dia, para todos os alertas acima e para o heartbeat. Para o alerta 🛑 do freio isso faria do freio o tipo silencioso que ele existe para não ser. Envio recusado não deixa marcador, e a rodada seguinte do mesmo dia tenta de novo (a recusa já marca `bot.falhou`, então o catch-up horário acontece); alerta entregue é marcado e não se repete, exatamente como antes. Mesmo contrato de `_enviar_resumo_semanal`.
    - **O card de concurso só sai quando dá para agir sobre ele** (`_enviar_card_de_concurso`, SPEC-003 §3.4). Duas coisas retêm um card, e nenhuma delas conta como notificação. **(1) A escrita não gravou** (R-102): quando `atualizar_concurso` devolve `0` a linha não existe, e o card anunciaria um concurso que não está no banco, com botões apontando para um id que não existe. Até 27/11/2026 esse card saía com `id_interno=0` a cada rodada, enquanto a causa durasse — a mesma classe de laço de baixo. A causa não se perde com o card: o erro nomeado está no log do servidor (R-86) e, na colisão de identidade, no alerta do dia (R-97); uma falha de escrita genérica fica só no log, por decisão do dono. Em dry-run `0` é a convenção, não uma falha, então nada muda ali. **(2) O freio de renotificação** (R-95, R-96): um `id` pode receber no máximo `limite_cards_por_concurso_dia` cards por dia (padrão `LIMITE_CARDS_POR_CONCURSO_DIA = 3`; valor inválido cai no padrão, com erro no log — config quebrada nunca desliga o freio). A contagem é por **id da linha no banco** e por **dia**, nunca por área, então cobre a classe inteira de defeito e não só a causa de 25/11; todo card conta, inclusive dois da mesma linha numa rodada. No limite o card fica **retido** e sai UM alerta 🛑 *Freio de notificação* por concurso por dia, nomeando o concurso e quantos cards ele recebeu. Ele não apaga nada e não marca `bot.falhou`: retry não conserta laço de notificação, e marcar faria o catch-up horário repetir a rodada inteira. Incidente: em 25/11/2026 o IFSP e o IFMS receberam 24 cards cada e o IFPB 20, sem ninguém perceber por treze horas. O contador é `logs/.freio_<area>` (JSON: o dia e a contagem por id), e o dia dele é conferido a cada card, pela mesma comparação com `date.today()` de todo marcador de alerta: rodada que começa antes da meia-noite e termina depois (o catch-up horário existe às 23h5x) passa a contar no dia novo, que começa do zero, em vez de prender pelo dia inteiro um concurso que ainda não recebeu card nenhum hoje. Corte e gravação de cada card olham o mesmo instante: se o envio termina depois da meia-noite, o card fica no dia em que foi decidido. Só conta o card **aceito pelo Telegram**: envio recusado não notificou ninguém, já marca `falhou`, e o catch-up tenta de novo — sem isso uma queda do Telegram de algumas rodadas armaria o freio sozinha, e o aviso dele também não conseguiria sair. Card retido devolve `skip`, e a rodada que reteve algum card não manda o heartbeat de "nada relevante" (`_cards_retidos`).
   - **Per-source diagnosis** (`_alertar_fontes_doentes`, backed by `src/utils/saude_fontes.py`) runs *after* `_mensagem_final` and only when the aggregate stayed quiet — the aggregate alert wins, so one problem never sends two messages. It flags a source that returned **nothing** (🕳️) or that has returned **identical content for more than `dias_fonte_parada` days** (🧊, default 21). Neither sets `bot.falhou`: a frozen or dead source is not fixed by retrying, and marking failure would make the hourly catch-up burn LLM on the other sources all day. State lives in `data/saude_fontes.json`, keyed `<area>::<fonte>`; the digest is built from **visible text** (Gran) or ids/links (PCI) and is order-insensitive, so a reshuffled page does not read as an update.
   - `bot.falhou` is set by any failure. `MultiAreaRunner.executar()` returns False if any area failed, `main.py` exits 1, and `run_daily.sh` then does NOT write the success marker — so the next hourly tick retries.
7. **IntelligenceUnit** (`src/intelligence/langchain_unit.py`) runs the extraction chain over the backend selected by `_detect_backend(model_name)`: HTML block → `{ignorar, nome, status, link, data_fim_inscricao, data_referencia, fase}`. The system prompt receives `area_context` + include/exclude keywords so the LLM rejects off-area blocks. `fase` is one of 6 literals (see "Fase vocabulary"); `data_referencia` is the most relevant event date (ISO; month/year → first day; null when no date). Both are sanitized post-parse (`sanitizar_fase`, `_sanitizar_data`). Retries on failure (`LLM_RETRIES`, `LLM_RETRY_DELAY_S`), and surfaces JSON wrapped in markdown fences via `_parse_json_response`. On final failure it returns `{"ignorar": True, "erro": True}` — the `erro` flag is what lets the bot tell a *lost* edital from an irrelevant block. **The IntelligenceUnit never sees PCI data**: MCP and PCI HTML items arrive fully parsed and deterministic; the LLM is paid only on Gran prose and genuinely new nacional items.
8. **MultiAreaRunner** (`src/core/multi_area_runner.py`) runs the bots sequentially each cycle and aggregates failure.
9. **Scheduling is external.** `main.py` does NOT have an internal loop. On Linux, cron runs `scripts/run_daily.sh` **hourly**; the daily marker + `flock` make every tick after the first success a no-op. Hourly is deliberate — see "Key Design Decisions".

## Fase vocabulary (`src/utils/fases.py`)

Ordered controlled vocabulary, the backbone of change detection:

```
previsto → banca_definida → edital_publicado → inscricoes_abertas → inscricoes_encerradas → concluido
```

- `sanitizar_fase(valor)` — normalize/validate, None if unknown.
- `fase_avancou(antiga, nova)` — True only when both valid and nova is strictly later.
- `fase_mais_avancada(a, b)` — anti-flapping: regressions never downgrade the stored fase.
- `label(fase)` — human-readable label for Telegram messages.

Only a fase ADVANCE or a `data_fim_inscricao` change triggers an update notification. LLM rewording (same fase) and fase regressions are silent. A disappearing `data_fim` (new value None) is treated as extraction failure, not a change.

## LLM backends

`IntelligenceUnit._detect_backend(model_name)` picks one of three paths:

| `LLM_MODEL` format | Backend | Entry point |
| --- | --- | --- |
| `llama3.1`, `qwen2.5:7b` (no `/`, no `claude-cli` prefix) | Ollama local | `_create_ollama` |
| `zai/glm-5.3-flash`, `anthropic/claude-haiku-4-5-...`, `openai/gpt-4o`, any `provider/model` | LiteLLM (API) | `_create_litellm` |
| `claude-cli` or `claude-cli:haiku` \| `:sonnet` \| `:opus` | Claude Code CLI | `_create_claude_cli` → `src/intelligence/claude_cli_backend.py` |

The Claude CLI backend (`ClaudeCliLLM`) wraps `claude -p --model <alias> --output-format text --no-session-persistence`, piping the prompt on stdin (NOT argv — avoids Windows cmd length limits and escaping issues with Portuguese). It does not support JSON mode, relying on prompt instructions + `_parse_json_response` to handle fenced or inline JSON.

**z.ai (GLM) via LiteLLM** (`LLM_MODEL=zai/glm-5.3-flash`, key in `ZAI_API_KEY`). Two things are not obvious:
- LiteLLM's `zai/` adapter (1.95 on the notebook) does not declare `response_format` or `reasoning_effort`, and refuses the call if they come as normal params. `_create_litellm` sends both in `extra_body` for providers listed in `_PROVEDORES_VIA_EXTRA_BODY`.
- GLM-5.3-Flash cannot turn thinking off, and the API default is `reasoning_effort=max`. Set `LLM_REASONING_EFFORT=low`.

Optional `LLM_API_BASE` / `LLM_API_KEY` point `openai/<model>` at any OpenAI-compatible endpoint. Subscriptions sold for coding agents (OpenCode Go, GLM Coding Plan) treat other traffic as abuse in their terms, so they are documented as not recommended. `python main.py --testar-llm` makes one real call with the production wiring and exits 0/1. Use it after changing model or credential instead of waiting for a ~13 min scan.

**Credential failure.** `claude` prints auth errors ("Failed to authenticate: OAuth session expired and could not be refreshed") on **stdout** with exit 1 and an empty stderr. `ClaudeCliLLM` raises `ClaudeCliAuthError` for those. `_e_falha_de_credencial` also catches LiteLLM/OpenAI `AuthenticationError`/`PermissionDeniedError` a missing key (LiteLLM raises it as `InternalServerError: Missing credentials`) and z.ai's insufficient balance (code 1113). `IntelligenceUnit` then stops calling the LLM for the rest of the run (no retry — a credential is not fixed by retrying), and the bot sends the 🔑 alert, with the fix for the active backend (`instrucao_login`), instead of "Varredura incompleta". The run still sets `bot.falhou`, so the hourly catch-up recovers within an hour of a new login.

Incident that motivated this: **no successful scan from 23/09 to 22/10/2026.** The OAuth session on the notebook expired on 24/09 (again on 03/10 and from 14/10 on); in between, 25/09–02/10, the notebook had no DNS at all. The log only said `claude -p saiu com codigo 1:` followed by nothing, ~6,800 times a day. The durable fix is a long-lived token: run `claude setup-token` on the notebook and put it in `CLAUDE_CODE_OAUTH_TOKEN` inside `~/concursos-secrets/monitor.env` (`main.py` loads it into the environment the `claude` subprocess inherits). Interactive `/login` sessions expire and need a refresh that can fail.

**Quota exhausted.** A quota error that says when it comes back cannot be fixed by retrying either. `_instante_de_volta_da_cota` needs **both** proofs: a quota error (a `RateLimitError` class, or the text `RateLimitError` / `Limit Exhausted`) **and** a readable `reset at YYYY-MM-DD HH:MM[:SS]` — "reset at" alone also shows up in dropped connections. Then `IntelligenceUnit.cota_volta_em` is set, the remaining LLM calls of the run are skipped, and the bot sends the ⏳ alert (cause + return time) instead of "Varredura incompleta". It is not a credential failure: the fix is to wait, so it has its own attribute and alert marker. Without a readable instant the error keeps the normal retries (fail-open). `cota_volta_em` is a `datetime` carrying exactly what the message said — **naive when the provider declares no timezone** (z.ai does not); treat it as advisory. The run still sets `bot.falhou`, and the hourly catch-up is **not** suspended until the reset (SPEC-003 R-89 is not implemented yet). Incident: on 25/11/2026 the weekly quota ran out at 00:20 and every block burned three attempts in each of the day's 13 runs.

## Configuration

**Logs never carry the Telegram token.** `src/utils/logger.py` installs `FormatterSemSegredos`, which redacts `<id>:<token>` from every formatted line, tracebacks included. Before it, a network error put the Bot API URL — token included — into 9 log files (25/09–02/10/2026), in a folder the Hermes container mounts. Rotate the token if logs from before this fix were ever readable elsewhere.

Config is via a dotenv file. **It does NOT live in the repo folder** — the repo is mounted read-write into the Hermes agent container, which is reachable over Telegram (prompt-injection surface), so secrets stay outside anything the agent can read. Same pattern as `~/agenda-secrets` for the AgenteAgenda bot.

`main.py` loads `MONITOR_ENV_FILE` if set, falling back to `.env` for local development. `scripts/run_daily.sh` exports `MONITOR_ENV_FILE=$HOME/concursos-secrets/monitor.env`. Two modes:

- **Multi-area** (recommended): `MONITOR_TARGETS_JSON` — JSON array of area configs with `area`, `url`, `chat_ids`, `keywords_include`, `keywords_exclude`, `pci_slugs`, `pci_primeira_carga`. **Must be on a single line** — python-dotenv does not support multiline values, so pretty-printing the JSON will silently break loading and fall through to legacy mode.
- **Legacy single-area**: `URL_ALVO` + `TELEGRAM_CHAT_ID` + `KEYWORDS_INCLUDE` + `KEYWORDS_EXCLUDE` (+ `PCI_SLUGS`, `PCI_PRIMEIRA_CARGA`). Used as fallback when `MONITOR_TARGETS_JSON` is missing or fails to parse.

**PCI fields** (per target) — the full per-area key table with defaults is SPEC-001 §3.6; production values for the TI area live in the deploy runbook, `docs/DEPLOY-PCI-MCP.md`:

- `pci_mcp` — `true` turns on the MCP door for that target. **Default off.** Requires `pci_mcp_cargos`: a door on with no terms would be a dead source, so the loader logs an error and delivers `pci_mcp` off — fill `pci_mcp_cargos` to actually turn it on.
- `pci_mcp_cargos` — `buscar_por_cargo` terms for the MCP door (list or CSV, order preserved). TI runs 13 terms today (see `.env.example`).
- `filtro_salarial` — `desligado` (default) or `ativo`. Turns the area's eligibility filter on. An invalid value falls back to `desligado` — config failure must land on the most conservative mode, never the most aggressive one. Areas with the filter off behave exactly as before.
- `corte_fora_sul` — the ceiling floor demanded outside the South (TI: `10000`). `0` disables nothing by itself: it is only read when `filtro_salarial` is `ativo`.
- `resumo_filtrados` — `nunca` (default) or `semanal`: the weekly filtered-list message.
- `limite_cards_por_concurso_dia` — máximo de cards de concurso por id de linha do banco e por dia antes de o freio de renotificação reter o card e avisar (padrão `3`, `LIMITE_CARDS_POR_CONCURSO_DIA` em `src/core/bot.py`). Inteiro ≥ 1, como número ou como texto. Chave ausente cai no padrão sem log nenhum, nas duas camadas. Valor inválido (0, negativo, fração, booleano, lixo) escrito no `MONITOR_TARGETS_JSON` loga **aviso** no normalizador do `config/loader.py`, que entrega o padrão ao bot como valor válido, sem logar nada. O `_limite_de_cards_do_dia` do bot (`src/core/bot.py`) revalida como segunda linha de defesa e loga **erro** só para valor inválido que chegue sem passar pelo loader. O loader repassa esta chave e `dias_fonte_parada` até o alvo por área (dez chaves por área), com padrão `3` e `21` quando ausentes do `MONITOR_TARGETS_JSON`.
- `pci_slugs` — cargo slugs for the reserve cargo door. Empty/absent disables that door for the area. Live values as of 2026-08-08: TI 8 slugs (60 órgãos), EDUCACAO 5 (220), SOCIOLOGIA_ARTES 4 (56). **TI runs with this key removed/empty since the MCP wave** (ADR-0001).
- `pci_nacional` — `true` turns on the `/concursos/nacional/` reserve door. **Default off.** Turning it on costs one LLM call per new item on that page (~4–15 items today), once.
- `dias_fonte_parada` — days of identical content before a source is reported frozen (default 21, see `src/utils/saude_fontes.py`).
- `pci_primeira_carga` — what to do the FIRST time PCI runs in an area, when dozens or hundreds of editais arrive at once. `individual` (default, one card each), `resumo_uf` (one message per state), `silencioso` (seed the DB only). Detected from the DB (`contar_por_fonte('pci') == 0`), not from a flag file. From the second run on, always the normal one-card-per-novelty flow. Invalid values fall back to `individual` with a warning — a typo must never turn into silence.

Rule of thumb: **eligibility keys are TI-only.** The other areas keep `pci_slugs`/`pci_nacional` and never get any of the new keys — a per-area filter outside TI is a product decision, not a config accident. Why, and why the rule deliberately has no guard in code (the safe default *is* the rule), is specified in [SPEC-004](docs/specs/SPEC-004-areas-de-conhecimento.md) R-118 to R-120.

Model selection: `LLM_MODEL` takes precedence over `OLLAMA_MODEL` (main.py uses `os.getenv("LLM_MODEL") or os.getenv("OLLAMA_MODEL", "llama3.1")`). Routing rules in the "LLM backends" section above. Timeout/retry vars are `LLM_TIMEOUT_S` / `LLM_RETRIES` / `LLM_RETRY_DELAY_S`; the old `OLLAMA_*` names still work as aliases (the backend in production is `claude -p`, so the Ollama naming was misleading).

Config loading logic is in `config/loader.py`.

## Database

SQLite at `data/concursos.db` (path anchored to the repo root via `__file__`, not relative to cwd). Table `editais` (schema v8):

| Column | Type | Notes |
| --- | --- | --- |
| `id` | INTEGER PK AUTOINCREMENT | Stable across updates — used in Telegram `callback_data` |
| `area` | TEXT NOT NULL | Area slug (TI, EDUCACAO, ...) |
| `nome` | TEXT NOT NULL | Unique per `(area, nome, COALESCE(pci_id, ''))` since v7 (index `idx_editais_identidade`), so two editais of the same órgão coexist when their `pci_id` differ; rows without `pci_id` still cannot repeat a name. LLM name may vary, dedup also falls back to `link` |
| `status` | TEXT NOT NULL | Raw 2-sentence summary from the extraction chain (display only — NOT used for change detection) |
| `link` | TEXT | Canonical identity when specific (different from scraper's index URL) |
| `data_fim_inscricao` | TEXT NULL | ISO `YYYY-MM-DD` or NULL — gates activity + its change triggers notification |
| `status_hash` | TEXT NULL | sha1[:16] of `status_fingerprint(status)` — legacy dedup, superseded by `fase` |
| `fase` | TEXT NULL | Controlled vocabulary (see "Fase vocabulary") — the change-detection key. NULL = pre-v4 row awaiting silent backfill |
| `estado_usuario` | TEXT DEFAULT `'ativo'` | `ativo` \| `ignorado` \| `seguindo` — controlled by Telegram inline buttons |
| `fonte` | TEXT NULL | v5. `gran` \| `pci` \| `pci_nacional` \| `pci_mcp` (MCP items, v6 wave). Pre-v5 rows backfilled to `gran` (the only source that existed). First-load detection counts `pci` only |
| `pci_id` | TEXT NULL | v5. PCI news id, the strongest dedup key. Indexed on `(area, pci_id)`. Always NULL for `pci_nacional` — that page does not carry the id, so those rows dedup by `link`. MCP items carry it from the server `id` (the same news id), so dedup crosses the door switch without data migration. Empty string counts as NULL everywhere and is written as NULL; any other value, whitespace included, is a key — one nullity rule in Python, SQL and the unique index |
| `ultima_atualizacao` | TIMESTAMP | Auto-updated on every upsert |

**v6 columns** (the eligibility context, additive with no backfill — SPEC-001 §3.5): `uf`, `regiao`, `esfera`, `cargos_total`, `salario_teto`, `elegibilidade` (`filtrado` \| `elegivel`) and `motivo_filtro`. A pre-v6 row has `elegibilidade` NULL and **counts as eligible**: it was already notified, so it is neither re-notified nor erased. They are written empty (NULL) for items from doors that don't carry `regiao`. `listar_filtrados(desde)` returns the area's `filtrado` rows for the weekly summary.

**v8 column** (the cargo names the door returned — SPEC-005 §3.1, R-121): `cargos`, TEXT, additive and idempotent with no backfill. It stores text and keeps **three states apart**: NULL = the door did not inform cargo (and that is what every pre-v8 row keeps — it is neither re-notified, re-evaluated nor erased); `[]` = the door informed and there was no cargo; anything else = a JSON list of names in the order they came. `atualizar_concurso(cargos=...)` follows the v6 safe default: `None` preserves what is stored (and writes absence on a new row), a new list replaces the old one. Through `buscar_registro` the key comes back as `list[str]` or `None`, never as the stored text; text that is not a list of names reads as absence, with a warning. All three PCI doors carry `cargos` in their items and the bot passes it on every write; the Gran door carries no such key and writes absence — **not a failure**. Nothing filters on it and no card text uses it yet (R-125).

**Identity resolution** (`buscar_registro`, strongest first) — one order shared by lookup and upsert:

1. `pci_id` — stable across runs.
2. Specific `link` (different from the scraper's index URL).
3. `(area, nome)` COLLATE NOCASE — the LLM varies capitalization.
4. `mesma_entidade(nome_a, nome_b)` (`src/utils/text.py`) — the only step that crosses sources, since Gran and PCI spell the same órgão differently ("Prefeitura de Ponta Grossa - PR" vs "Concurso Prefeitura Ponta Grossa"). It compares only **discriminating** tokens, subtracting generic org types (`TIPOS_ORGAO`), and refuses a match when both names carry a UF and the UFs differ. Without that, "Prefeitura de Ponta Grossa" and "Prefeitura de Ponta Porã" would share `{prefeitura, ponta}` and merge. **The number that names the órgão is a discriminating token, compared by value** ([ADR-0005](docs/adr/0005-identidade-do-concurso.md), "O numero no nome"; SPEC-003 R-105): `02`, `2` and `2ª` are the number 2, so "Concurso TRF 2" is not "Concurso TRF 6" — until 12/2026 `tokens_nome` dropped every word shorter than two characters, both names reduced to `{trf}` and a keyless TRF 2 item was written into the TRF 6 row, silently — while "Concurso TRF 02", "Concurso TRF 2" and "Concurso TRF 2ª Região" are the same órgão. A year (`2026`) is noise, `região` is a generic type, a sigla glued to its number (`TRF3`) is one token, and a number that only one name carries is legitimate leftover, like a sigla ("Concurso TRF" and "Concurso TRF 2").

**A disagreeing `pci_id` beats the name** ([ADR-0005](docs/adr/0005-identidade-do-concurso.md)): an item with `pci_id` matches steps 2–4 only against a row with NULL `pci_id` (and rekeys it, ADR-0001); a row with a different `pci_id` is another edital of the same órgão, even with the same name. Items without `pci_id` (Gran, reserve HTML doors) keep the order above unchanged. When one step matches more than one row of the area, the **lowest `id` wins** (`ORDER BY id` in every lookup): never leave it to whichever index the SQLite planner picks — the v7 migration changed that index and silently sent a keyless write to the other edital.

**Name changes and merges follow a decision table** (SPEC-003 R-100, which replaced the conservative R-99): the rule is the enumerated table in [ADR-0005](docs/adr/0005-identidade-do-concurso.md), section "Nome da linha casada: a tabela de decisao" — read it there, it is not copied here. The table is the oracle: each line has its own test (`test_linha_da_tabela_de_nome[Lnn]`), and a state it does not cover is fixed in the table first, then in the code. In short: with no row holding the new name, the new name simply wins (nothing merges). Otherwise `_decidir_nome` merges the rows that already hold the new name (COLLATE NOCASE) into the matched row only when they are the same órgão and their `pci_id` does not disagree with the item's effective key; the new name wins only when every conflicting row merges and, together with the effective key, they carry at most one key, otherwise nothing merges, the matched row keeps its name and the conflict is logged as `COLISAO DE NOME` with its reason. "Same órgão" is two guards, and the merge needs both. The **number veto** comes first and does not depend on the heuristic: when both names carry an isolated 1–3 digit number and the numbers differ ("Concurso TRF 2" vs "Concurso TRF 6"), nothing merges, whatever the rest of the name says — a doubtful case never deletes a row. Then `mesma_entidade`. "Isolated number" is defined by the same normalization the entity decision uses: a digits-only word of `normalizar_nome(nome).split()`, so every separator counts (`TRF 2`, `TRF_2`, `TRF-2`, `TRF/2`) and the guard and the heuristic never disagree on what the words are; a regex over the raw name once read `TRF_2` as one word and merged two tribunals. The veto lives in the manager, not in `mesma_entidade`, which also drives identity matching; it stayed after `mesma_entidade` learned to tell the TRFs apart, and was moved ahead of it, so that it no longer depends on the heuristic it guards (ADR-0005, "O veto do numero no manager"). `Fundido` is logged only after the write commits — also when the `commit()` itself fails after the final `UPDATE` went through. The invariant (own property test): the function never returns the new name next to a conflict it did not merge. The matched row always survives; `_fundir_na_casada` keeps the highest-priority `estado_usuario` (`seguindo` > `ignorado` > `ativo`) from any merged row — an automatic merge must never discard a manual ⭐ — the most advanced `fase`, and deadline/link/source from the first merged row when the matched one lacks them; the final name and key go in the same `UPDATE`, after the `DELETE`. A write that still hits the unique index (a row written by another writer between lookup and write) is logged as `COLISAO DE IDENTIDADE`, never swallowed. It is also appended to `DatabaseManager.colisoes_de_identidade`; `ConcursoBot.executar` clears that list at the start of every round and reads it at the end for the per-area daily alert (SPEC-003 R-97). A resolved `COLISAO DE NOME` and a generic `sqlite3.Error` never enter the list: they are other causes. Nor does an `IntegrityError` that the error itself does not report as `UNIQUE constraint failed` (NOT NULL, CHECK, a trigger's `RAISE`): the `COLISAO DE IDENTIDADE` log line still fires for every `IntegrityError`; only the list is selective. The message is the evidence, not `sqlite_errorcode`, which only exists from Python 3.11 and the project supports 3.10.

Auto-migrates v1 (PK `nome`) → v2 (PK `(area, nome)`) → v3 (`id` autoincrement) → v4 (adds `fase`) → v5 (adds `fonte`, `pci_id` and `(area, pci_id)` index) → v6 (adds the seven eligibility columns, `ALTER TABLE ... ADD COLUMN` guarded by `PRAGMA table_info` — additive and idempotent, never `DROP`) → v7 (swaps the table-level `UNIQUE(area, nome)` for the `idx_editais_identidade` index; the **only** migration that rebuilds the table, an owner-approved exception: one transaction, every column and `id` copied, `sqlite_sequence` kept, no row deleted, merged or split — back up `data/concursos.db` before its first production run) → v8 (adds `cargos`, the cargo names the door returned, same additive `PRAGMA table_info` pattern — no backfill) on startup; legacy v1 rows are tagged with area `TI`. `atualizar_concurso` uses `COALESCE(?, fase)` so updates without a fase never erase a stored one. Connection opened with `check_same_thread=False`. Manager in `src/database/manager.py`.

`atualizar_concurso` does explicit UPDATE-if-exists (by `pci_id` / `link` if specific, else by `(area, nome)` / `mesma_entidade`) before INSERT — this preserves `id` between runs, which is required for the Telegram callback buttons to stay valid.

## Decision matrix (`ConcursoBot._decidir_e_notificar`)

The eligibility filter runs **before** this matrix and only for MCP items; a `filtrado` item never reaches the matrix and never notifies.

A contest is **inativo** when its deadline passed (`data_fim_inscricao` in the past) OR it is a **dead listing**: no known inscription window (`data_fim` None) AND the most relevant event date (`data_referencia`) is in the past (e.g. "provas previstas para maio de 2025" still on the page in 2026). A legit "previsto" with no date at all is NOT inativo.

| Case | Action |
| --- | --- |
| `estado_usuario = 'ignorado'` | total skip (not even a DB update) |
| New row + inativo | save silently |
| New row + active/previsto | notify 🆕 NOVO (includes fase + deadline) + save |
| Legacy row (`fase` NULL) | silent fase backfill, no notification |
| No fase advance AND no new `data_fim` | silent refresh (`fase_mais_avancada` preserved) |
| Real transition (fase advanced and/or `data_fim` changed) + `seguindo` | always notify |
| Real transition + inativo (not `seguindo`) | silent update |
| Real transition otherwise | notify 🔔 ATUALIZAÇÃO (shows fase_antiga → fase_nova and/or new deadline) |

As duas linhas que notificam entregam o card a `_enviar_card_de_concurso`, que o retém quando a escrita não gravou (R-102) ou quando o concurso já recebeu o limite de cards do dia (R-95/R-96); card retido devolve `skip`. Veja o item sob **ConcursoBot** acima.

Each `estado_usuario` value: **`ativo`** (default) notifies until the deadline; **`ignorado`** (❌ button) silences forever; **`seguindo`** (⭐ button) notifies real transitions forever.

The legacy `analisar_mudanca` LLM chain and `status_hash` comparison are NOT part of this flow anymore — both reacted to LLM rewording and caused false positives. `status_hash` is still populated for diagnostics.

## Telegram interactive buttons

New concurso messages and relevant-change messages go through `TelegramNotifier.notificar_concurso(id_interno, msg)`, which attaches an inline keyboard with two callback buttons:

- `callback_data=estado:<id>:seguindo` → ⭐ Seguir
- `callback_data=estado:<id>:ignorado` → ❌ Não tenho interesse

Callbacks are processed in batch at the start of each run via `TelegramCallbackProcessor.processar_pendentes()` (called from `ConcursoBot.executar()`). It polls `getUpdates?offset=N` with `allowed_updates=[callback_query]`, applies the state to the DB, sends `answerCallbackQuery` for visual feedback, and calls `editMessageReplyMarkup` to strip the buttons from the original message. Offset is persisted at `data/telegram_offset.json`.

The processor is single-run (no daemon) — clicks are applied at the next scheduled scan. Network errors are swallowed so scraping never blocks on Telegram. Offset always advances even on parse errors to prevent infinite loops.

## Key Design Decisions

- **Eligibility and `estado_usuario` are different owners.** `elegibilidade` is the **bot's** decision (notified or silently filtered, with a `motivo_filtro` on the row); `estado_usuario` is the **user's** (the ⭐/❌ Telegram buttons). They live in separate columns and never overwrite each other. The only bridge is one-directional: a ⭐ (`seguindo`) feeds the eligibility rule 0, so a starred concurso arrives even when the filter would silence it. Nothing the bot decides may ever change `estado_usuario`.
- **PCI data never goes through the LLM.** The MCP door and the PCI HTML doors are deterministic end to end: the server already returns region, ceiling, cargo count and dates, so sending PCI rows to the model would cost hours per round for zero information gain (measured — the old national door did exactly this). The LLM reads only Gran prose and genuinely new nacional items (reserve door).
- **AI-first extraction**: LLM reads raw HTML semantically, making the system resilient to website layout changes — the scraper intentionally does no field extraction.
- **Structured fase over free text**: change detection compares a closed, ordered vocabulary extracted at classification time — never the free-text status, which the LLM rewords every scan. Only advances count; regressions are absorbed (`fase_mais_avancada`). This replaced both the hash comparison and the analysis chain as the decision mechanism.
- **Dead-listing filter**: `data_referencia` distinguishes stale page entries (past event, no inscription window) from genuine upcoming "previsto" contests.
- **A source can rot while the scan looks fine**: the blind-scan alert is aggregate, so once a second source existed the first could return zero — or return the same thing forever — in silence. That is exactly what happened: `concursos-ti/` is a curated article whose `dateModified` is stuck at 12/06/2026, and it served the same 45 blocks from 06/07 to 09/09. Per-source health (`saude_fontes`) is the answer, and it deliberately does not mark the run as failed.
- **Never mask a blind scan**: zero raw blocks always alerts ⚠️. Zero valid extractions alerts only on targets without `keywords_include`; on filtered targets in generic pages that is a normal quiet day (heartbeat), because the include filter discarding everything is expected.
- **Three LLM backends**: Ollama (local, no slash), LiteLLM (API, with slash), Claude Code CLI (prefix `claude-cli`). Selection is purely by `LLM_MODEL` string format — no extra env var needed.
- **Keyword pre-filtering** happens before LLM calls to save compute — applied at bot level (`_passa_filtro_palavras`) AND reinforced inside the extraction prompt.
- **All code, logs, prompts, and Telegram messages are in Brazilian Portuguese** — keep this when editing.
- **BaseScraper** (`src/scrapers/base_scraper.py`) is abstract — extend it for other websites.
- **Graceful degradation**: missing Telegram config logs a warning and skips notifications; bad HTML blocks return `{"ignorar": True}` rather than raising; Telegram callback failures never block the scrape.
- **Dedup gap (mitigated)**: when a block contains both a blog link and a course-page link, the LLM may pick a different one across runs, creating a duplicate row. Mitigations: extraction prompt rule 3 forces a stable choice (shortest `blog.grancursosonline.com.br` path, never the `www` course page), and the `(area, nome)` DB fallback is `COLLATE NOCASE` (LLM capitalization varies, e.g. "SEDUC AL" vs "Seduc AL"). Residual risk: the LLM invents a substantially different `nome` AND link in the same run.
- **Frozen Gran targets**: the blog's area pages are curated articles, not feeds, and Gran does update them — but not always. Checked 09/09/2026: `concursos-ti/` `dateModified` 12/06 (89 days), `concursos-educacao/` 08/08, `concursos-abertos/` 08/09. Before blaming the scraper for missing a concurso, `curl` the target and grep `dateModified`. `concursos-abertos/` is NOT a usable TI substitute: its 135 blocks carry banca, dates, vagas and salário but **no cargo**, which is why the filtered SOCIOLOGIA_ARTES target on it has produced exactly one `gran` row in three months.
- **Dead carreira pages**: `/cursos/carreira/*` pages became JS-rendered in June 2026 (empty HTML to scrapers) — do not use them as targets. Blog listing pages (`concursos-ti/`, `concursos-educacao/`, `concursos-abertos/`) remain static and scrapeable; coverage for filtered niches (Sociologia/Artes/Licenciaturas) comes from a filtered target on `concursos-abertos/`.
