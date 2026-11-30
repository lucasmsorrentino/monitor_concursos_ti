ENTREGUE
Esteira: implementador · glm-flash (zai-coding-plan/glm-5.3-flash) · nível P+ · esforço high · 2026-11-30 11:31 → 2026-11-30 11:41 (11 min)
Resumo: Volta 2 — reproduzi o defeito do extrator de chat_ids (o aviso do dead-man nunca sai: o estagio 1 termina na aspa e o estagio 2 exige digito no fim da linha, o chat fica vazio e o return 0 engole o envio), consertei com a forma robusta que o arquiteto pediu que fosse preferida (conteudo do colchete + head -n1) e provei, com medicao antes/depois, o caminho bom com chat vindo do JSON, o fallback do TELEGRAM_CHAT_ID, o silencio sem queimar o dia e as tres regressoes da volta 1.
Arquivos: scripts/run_daily.sh (dentro do toca) · .tmp-t032/ (FORA do toca: harness descartavel de medicao dentro do diretorio de trabalho, nunca commitado, apagado na limpeza)
Commits: 81e55bc fix: chat do dead-man sai do JSON de alvos de verdade · 9e9c4f9 docs: extrator do chat_ids documenta o que tolera e por que o primeiro id (fc2f1d6 e eb2c8a9, da volta 1, ficam como estao)
Testes: "C:/Users/Lucas/Documents/automation/monitor_concursos/.venv/Scripts/python.exe" -m pytest -q → base 690 passed / 0 failed · ponta 690 passed / 0 failed · lint (nao configurado) nao rodou
Testes que nascem verdes: nenhum (o ticket manda nao criar suite de shell; o oraculo e o laco vermelho medido, Anexo B)
Desvios e riscos: (1) Sem commit `test:` — nao ha suite de shell (o ticket proibe cria-la) e o `toca` so permite run_daily.sh; o vermelho foi provado por laco medido antes do conserto (mesmo molde da volta 1, aceito pelo arquiteto). (2) A emenda minima sugerida pelo arquiteto (soltar a aspa final) foi MEDIDA e e insuficiente: num JSON de uma linha com varios alvos, `grep -m1 -o` emite uma linha por ocorrencia de "chat_ids" (-m1 limita linhas, nao ocorrencias), e o remendo minimo deixou 2 ids no meu env de 2 alvos — chat multilinha que a API rejeitaria (Anexo B, M5). Preferi a robusta, como a decisao mandou. (3) flock nao existe no Git Bash: o harness mede o bloco dead-man (roda antes do lock) e o script sai 0 depois dele; flock e a varredura nao sao exercidos por ele e NAO foram alterados (diff total: 1 linha de codigo + 4 de comentario, dentro do bloco). (4) `bash -n scripts/run_daily.sh` OK; `git grep -n "\[DEBUG-"` vazio; nenhum segredo: token falso (999999:FAKE-...), chats ficticios, MONITOR_ENV_FILE e MONITOR_TELEGRAM_API_BASE explicitos em TODA medicao — o monitor.env real nunca foi lido nem tocado.
Pendências: nenhuma para outro ticket. Sem push (regra do projeto); deploy em producao e do dono/integrador.

---

## Anexo A · Hipoteses (bug: 3 a 5, em ordem de chance, com desfecho)

1. **CONFIRMADA — o padrao do extrator nunca casa.** Estagio 1 (`"chat_ids"\s*:\s*\[\s*"[0-9]+"`) termina na aspa final do id; estagio 2 (`[0-9]+$`) exige digito no fim da linha. Previsao: isolar os estagios contra env com chat_ids devolve vazio. Cumprida (M1: stage2 rc=1, saida vazia).
2. **CONFIRMADA — o remendo minimo ainda falharia em producao.** Com JSON de uma linha e varios alvos, o estagio 1 emite uma linha por ocorrencia; sem `head -n1`, o `chat` sai multilinha e o `chat_id` seria rejeitado pela API. Previsao: minima emite 2 ids, robusta emite 1. Cumprida (M5).
3. **DESCARTADA — leitura do env/token quebrada.** O token e extraido e a funcao passa do gate: com fallback `TELEGRAM_CHAT_ID=` o envio e tentado. Cumprida (M4: 1 hit).
4. **DESCARTADA — problema do lado do servidor/API.** O servidor local ok:true nunca recebeu request no vermelho: o request nem sai da funcao. Cumprida (M2: 0 hits).
5. **DESCARTADA — o gate `return 0` esta errado.** O gate e correto para chat genuinamente ausente (M4b/M4d: silencio, sem marcador); o defeito e a montante, no extrator.

## Anexo B · Medicoes

Condicao de medida: Git Bash 5.2.15 (Windows), branch do ticket, HOJE=20261130, `.last_success_date` plantado em 20261101 (DIAS=29 > 2), servidor local na porta 8977 devolvendo `{"ok":true}` por padrao, `fail=404` → HTTP 404 `{"ok":false}`, `fail=okfalse` → HTTP 200 `{"ok":false}`; cada POST do cliente vira uma linha em hits.log (prova de envio tentado ou nao). "Sonda" = funcao `alerta_atraso` extraida do proprio script (sed da assinatura ate o `^}`) e rodada com globais de mentira; reporta o rc DA FUNCAO. Env de mentira: `env-fake.env` (token falso + `MONITOR_TARGETS_JSON` com 2 alvos com chat_ids, SEM TELEGRAM_CHAT_ID), `env-fallback.env`, `env-nada.env`, `env-chatids-vazio.env`.

| # | caso | antes (eb2c8a9) | depois (81e55bc) |
|---|------|-----------------|------------------|
| M1 | extrator isolado contra env com chat_ids | estagio 1 sai na aspa; estagio 2 rc=1, vazio | pipeline novo devolve exatamente 1 id |
| M5 | forma minima vs robusta (mesmo env, 2 alvos) | — | minima: 2 ids (multilinha) · robusta: 1 id |
| M2 | laco original: script inteiro, chat_ids no JSON, sem TELEGRAM_CHAT_ID, servidor ok:true | rc_script=0 · **0 hits** · marcador nao existe · log so com "alertando" | rc_script=0 · 1 hit · marcador=20261130 (M3) |
| M2b/M3b | sonda da funcao, mesmo env | rc_funcao=0 (silencioso), 0 hits, sem log | rc_funcao=0, marcador gravado |
| M4/M4c | fallback TELEGRAM_CHAT_ID= sem chat_ids | — | rc_funcao=0 · 1 hit · marcador=20261130 (probe e script inteiro) |
| M4b | chat ausente nos dois lugares | rc_funcao=0 | idem: rc_funcao=0 · 0 hits · marcador nao existe · log vazio (silencio sem queimar o dia) |
| M4d | `chat_ids: []` no JSON e sem fallback | — | idem M4b |
| M6 | matriz de robustez do pipeline novo | — | sem espaco → ok · sem aspas → ok · varios ids → o primeiro · espacos extras → ok · `[]`/chave ausente → vazio (cai no fallback) · linha com CR → ok |
| M7a | regressao v1: HTTP 404 (token falso), script inteiro | — | rc_script=0 · marcador nao gravado · log: `envio falhou (curl exit=22)` |
| M7b | regressao v1: sem rede (`http://127.0.0.1:1/`) | — | rc_funcao=1 · marcador nao gravado · linha de falha no log |
| M7c | regressao v1: HTTP 200 com `ok:false` | — | rc_funcao=1 · marcador nao gravado · log: `respondeu sem "ok":true` |

## Anexo C · Exigencias da decisao do arquiteto, cada uma com onde foi feita

1. **Reproduzir primeiro, com env falso, que o extrator devolve vazio e o envio nem e tentado** — M1, M2 e M2b, todos ANTES do conserto (working tree em eb2c8a9). O sintoma e exatamente o do relato: 0 hits no servidor, marcador ausente, rc da funcao 0, e o log ate registra "alertando" — silencio indistinguivel de "esta tudo bem".
2. **Consertar o padrao, preferindo a forma robusta** — commit 81e55bc. Justificativa da robusta sobre a emenda minima: M5 (minima emite varios ids em JSON de uma linha com varios alvos) e M6 (a robusta tolera sem-espaco, sem-aspas, varios ids, espacos extras, CR; vazio cai no fallback).
3. **Provar o fallback e o silencio sem gravar marcador** — M4/M4c (fallback vale: envio tentado, marcador gravado) e M4b/M4d (chat ausente nos dois lugares: return 0, 0 hits, marcador nao gravado).
4. **Provar o caminho bom de ponta a ponta com chat vindo do JSON** — M3 (script inteiro: 1 hit, marcador=20261130, rc 0) e M3b (probe: rc_funcao=0, marcador gravado).

Buscas no repo inteiro (mesmo padrao em outros lugares): `git grep -n -E '\[0-9\]+\$"?' -- "*.sh" "*.py" "*.bat"` → nada; `git grep -n "chat_ids" -- "*.sh" "*.bat"` → so run_daily.sh (linha corrigida) e diagnostico_producao.sh, que le chat_ids por parse de JSON em python (caminho saudavel); `git grep -n "grep -oE" -- "*.sh"` → so a linha corrigida.
