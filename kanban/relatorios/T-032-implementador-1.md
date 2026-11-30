ENTREGUE
Esteira: implementador · glm-flash (zai-coding-plan/glm-5.3-flash) · nível P+ · esforço high · 2026-11-30 11:11 → 2026-11-30 11:27 (17 min)
Resumo: Consertados os três defeitos somados do dead-man do `scripts/run_daily.sh`: o chamador gravava o marcador sem olhar o resultado, o `|| true` engolia toda falha e o `curl` sem `-f` devolvia `0` até em HTTP 4xx. Agora o envio usa `curl -f` + exigência de `"ok":true` no corpo (R-103), o marcador só sai depois de entregar, falha loga o motivo e deixa o dia aberto para o próximo tick, e token/chat ausentes seguem em silêncio sem queimar o dia. Laço vermelho medido antes de qualquer teoria, verde medido depois, suíte inteira igual à base.
Arquivos: `scripts/run_daily.sh` (dentro do «toca»). O harness de medição (árvore falsa, env falso, servidores locais) viveu só em `%TEMP%/opencode/t032-laco`, fora do repo, e foi apagado no fim.
Commits:
- `fc2f1d6` fix: dead-man so marca o dia quando o aviso sai de verdade
- `eb2c8a9` docs: dead-man documenta a entrega como condicao do marcador
Testes: `"C:/Users/Lucas/Documents/automation/monitor_concursos/.venv/Scripts/python.exe" -m pytest -q` → base **690 passed / 0 failed / 0 skipped** (67,3s) · ponta **690 passed / 0 failed / 0 skipped** (59,8s). Condição: venv do repo, Windows/Git Bash (MSYS), nenhuma variável especial. Lint: não configurado (conforme o prompt).
Testes que nascem verdes: nenhum. Não há suíte de shell no projeto e o ticket proíbe criar uma («não é para criar uma: sem dependência nova»); por isso **não houve commit `test:`** — o oráculo é o laço medido do tipo `bug`, com os números abaixo, conforme o «Plano de testes» do ticket. Nenhum teste existente foi afrouxado ou apagado (nenhum teste toca o script).

## O laço (medido, vermelho antes de qualquer teoria)

Harness mínimo: `REPO_DIR` apontando para árvore falsa com `logs/.last_success_date=20261125` (DIAS=5 > 2), sem `.last_dead_man_alert`, sem `.retry_nao_antes`; `MONITOR_ENV_FILE` com token sintaticamente válido mas **falso** (`111111111:AAFAKE-…`) e chat `222222222`; a função `alerta_atraso` medida por extração mecânica com `sed` do corpo real, sem editar o script. Cortes feitos um a um (retry mark, marcador prévio, stub de `.venv/bin/python`) — cada corte manteve o vermelho, então só sobrou o necessário para entrar no ramo do dead-man.

**Vermelho (antes do conserto):**

| Caso | Estímulo | curl exit | fn exit | Marcador | 2ª rodada do dia |
|---|---|---|---|---|---|
| R1 · script completo | falha de transporte real (TLS desta máquina falha: `curl: (35) schannel`) | — | **0** | **gravado = 20261130 (hoje)** | **não tentou** (1 linha no log, dia queimado) |
| R2 · curl do script, sem `-f` | HTTP 404 local com `{"ok":false}` | **0** | — | — | — |
| R3 · curl do script, sem `-f` | HTTP 200 com `{"ok":false}` | **0** | — | — | — |

R2/R3 provam o mecanismo do item do `-f` sem tocar no script: a invocação exata do `curl` atual lê 4xx e `ok:false` como sucesso. O 404 **real** da API do Telegram (caso A do ticket) não foi possível nesta máquina: não há saída TLS para `api.telegram.org` (`curl: (35)`), então R1 degradou para falha de transporte — que também reproduz o sintoma do relato (marcador com a data de hoje + fn exit 0 + dia queimado).

**Hipóteses (falseáveis, com previsão e veredito):**
- H1 — o chamador grava o marcador na linha seguinte sem olhar o resultado. Previsão: mover a gravação para dentro da função, só após entrega, faz o marcador não existir em caso de falha. **Confirmada** (R1 → G1).
- H2 — o `|| true` engole qualquer falha de transporte/timeout. Previsão: sem `|| true` cego, falha de transporte sai não-zero com motivo no log. **Confirmada** (R1 → G1).
- H3 — sem `-f`, HTTP 4xx sai com código 0. Previsão: com `-f`, o mesmo servidor 404 passa a falhar. **Confirmada** (R2 → G2).
- H4 — exit 0 + corpo `{"ok":false}` seria lido como sucesso sem checagem do corpo. Previsão: exigir `"ok":true` faz 200-ok-false não gravar. **Confirmada** (R3 → G3).

**Verde (depois do conserto, laço original re-executado):**

| Caso | Estímulo | fn exit | Marcador | Log |
|---|---|---|---|---|
| G1 | transporte recusado (`http://127.0.0.1:1`) | **1** | **ausente** | `curl: (7) Failed to connect…` + linha «aviso NAO saiu… curl exit=7… marcador nao gravado» |
| G1b | 2 rodadas do script no mesmo dia (após G1) | — | **ausente** | 2× «alertando» + 2× «NAO saiu» — **tentou de novo** ✓ |
| G2 | HTTP 404 (servidor local) | **1** | **ausente** | `curl: (22) The requested URL returned error: 404` + linha de falha |
| G3 | HTTP 200 com `{"ok":false}` | **1** | **ausente** | «a API respondeu sem "ok":true ({"ok":false,"error_code":400…})» |
| G4 | HTTP 200 com `{"ok":true}` | **0** | **gravado = hoje** | nenhuma linha de falha |
| G5 | env sem `TELEGRAM_TOKEN` | 0 (return 0 intacto) | **ausente** (não queima o dia) | silêncio; curl nem rodou |
| G6 | `MONITOR_ENV_FILE` inexistente | 0 (return 0 intacto) | **ausente** | silêncio |

Cobertura do aceite, item a item: reprodução primeiro e medida (R1/R2/R3) ✓ · marcador só com envio certo (G1–G4) ✓ · «deu certo» verificado de verdade, `-f` + `"ok":true` (G2–G4; código sozinho não basta — G3 prova o corpo) ✓ · falha loga motivo e não grava, próxima rodada tenta de novo (G1, G1b, G2, G3) ✓ · flock/marcador de sucesso/cálculo dos dias/fail-open intocados (o `git diff` mostra só o bloco do dead-man; a linha de «alertando» e o cálculo DIAS=5 ficaram idênticos nos casos medidos) ✓ · token/chat ausentes em silêncio pelo `return 0` existente, sem gravar (G5, G6) ✓ · nenhum segredo no repo/log/saída (token falso apenas em `%TEMP%`; `grep AAFAKE` nos logs = 0; as mensagens de erro do `curl` sem `-v` não incluem URL nem token) ✓.

## Desvios e riscos

- **Sem commit `test:`**: desvio do molde TDD, imposto pelo próprio ticket (sem suíte de shell e proibido criar). O valor do vermelho está nas medições acima; o revisor pode conferir cada número reproduzindo o harness descrito.
- **Caso A do ticket (404 real da API) não rodou como prescrito**: esta máquina não alcança `api.telegram.org` (TLS/schannel falha). O sintoma foi reproduzido por falha de transporte (R1) e o mecanismo do `-f` foi provado com servidor local (R2 → G2). Nada foi enviado a ninguém em nenhum caso.
- **`MONITOR_TELEGRAM_API_BASE` é variável nova** (padrão = URL de hoje, como o ticket prescreve). Sem ela, o caso de sucesso só seria provável contra a API real com o token do Lucas — proibido. O caso «sem rede» também funciona por ela; o caminho alternativo que achei (forçar falha sem tocar na URL, via `https_proxy=http://127.0.0.1:1`) também valida, mas a variável é necessária de todo jeito para o caso de sucesso.
- **Corpo com espaçamento** (`{"ok": true}`) seria lido como falha → conservador: reenvio no próximo tick (duplicata possível), nunca silêncio — na direção da regra «erro nunca vira silêncio».
- **Ambiente**: medições feitas no Git Bash do Windows. O bloco pós-`flock` não é executável aqui (não há `flock`; o script sai 0 na porta do lock, igual antes e depois), então o caminho da varredura em si foi provado por diff, não por execução. Produção é Linux com `flock` — o diff não toca nele.
- **Para o revisor conferir o fail-open do marcador ilegível** (item do aceite): não medi em separado — é o `cat` guardado por `2>/dev/null` do chamador, e o diff não o altera; o caso G6/G5 exercita os guardas vizinhos.

## Achado para o arquiteto (bug vizinho, fora do escopo deste)

O extrator de chat do JSON em `alerta_atraso` (linha 89, pré-existente, fora do meu diff) **nunca devolve valor**: o padrão `'"chat_ids"\s*:\s*\[\s*"[0-9]+"'` é guloso e o estágio 1 sai com a aspa final (`"chat_ids": ["222222222"`, provado com `od -c`), então o estágio 2 (`grep -oE '[0-9]+$'`) nunca casa — pipeline medido com exit 1. Em produção, o aviso do dead-man só sai se o `monitor.env` tiver a linha `TELEGRAM_CHAT_ID=` (fallback). É um ajuste de uma linha (soltar a aspa final do padrão), mas muda comportamento de envio fora do escopo do aceite deste ticket («token ou chat ausentes seguem em silêncio»), então não mexi. Sugiro ticket; evidência: `grep -m1 -oE '…' env | od -c` e `pipeline_exit=1` nos logs da sessão.

## Pendências

- Ticket sugerido: corrigir o extrator de `chat_ids` do JSON (achado acima).
- Nada mais; os itens do «Fora do escopo» (`install_schedule.*`, bot, segundo canal, infra de teste de shell) ficam como estão.
- Sem `push`, conforme regra do projeto (o trabalho ficou nos commits locais `fc2f1d6` e `eb2c8a9`, na branch do ticket).
