ENTREGUE
Esteira: implementador · glm-flash (zai-coding-plan/glm-5.3-flash) · nível P+ · esforço high · 2026-11-30 21:49 → 2026-11-30 22:05 (16 min)
Resumo: Atendi as duas exigências da reprovacao (volta 3): a confirmacao de entrega do dead-man agora le o campo "ok" do objeto de resposta por parser JSON (json da stdlib de um python do SISTEMA, com prova de execucao do interpretador, python3 antes de python), e o log de falha so leva motivo curto montado por nos (codigo de saida do curl e status HTTP), sem corpo de resposta, URL ou stderr cru. Nao confirmado = nao entregue: nenhuma dessas saidas grava o marcador. Tudo provado por laco medido antes e depois, na costura da funcao `alerta_atraso` e do script inteiro.
Arquivos: `scripts/run_daily.sh` (unico arquivo, dentro do toca; mudancas so no bloco do dead-man)
Commits: `165c098` fix: dead-man confirma o ok com parser json e loga so motivo seguro; `265216b` docs: dead-man documenta a confirmacao por parser e o log sanitizado
Testes: `"C:/Users/Lucas/Documents/automation/monitor_concursos/.venv/Scripts/python.exe" -m pytest -q` → base `9e9c4f9`: 690 passed, 0 failed, 0 skipped (numeracao do revisor, que mediu essa ponta; nao remedi por ser o mesmo commit) · ponta `265216b`: 690 passed, 0 failed, 0 skipped (49,08 s), rodado por mim agora. Lint nao configurado. `bash -n scripts/run_daily.sh` ok antes e depois. Sem variaveis/marcadores de teste; o bloco do dead-man nao exercita flock (sem flock no Git Bash; o bloco roda antes do lock, igual as voltas anteriores).
Testes que nascem verdes: nenhum teste commitado (o plano proibe criar suite de shell; o oraculo e medicao manual). Guardas medidas que ja passavam na base e continuam passando: M8 (fallback `TELEGRAM_CHAT_ID`), M9 (chat ausente nos dois, silencio sem marcador), M11 (token ausente), M12 (`{"ok":true}` compacto).

## Retorno do revisor — exigencia por exigencia

**1. O "deu certo" le o campo `ok` por parser JSON, nao por busca de texto** — feito em `scripts/run_daily.sh`: nova funcao `entrega_confirmada` (bloco do dead-man), chamada por `alerta_atraso` so quando o curl sai 0; grava o marcador so com saida 0 dela. Interpretador resolvido com prova de execucao (emenda do arquiteto de 21/49): tenta `python3`, depois `python`; cada candidato precisa passar por `command -v` E executar um import minimo de json com saida 0. Sem interpretador, corpo ilegivel ou `ok` diferente de true → marcador nao gravado (R-103).
   Busca do mesmo padrao no repo: `git grep -n '"ok":true' -- src scripts tests` → nenhuma ocorrencia (a unica confirmacao textual de ok do projeto era a que este commit matou). O padrao certo do projeto e parser: `src/notifiers/telegram_callbacks.py:168-169` (`body = resp.json()` / `if not body.get("ok")`).
   As duas mutacoes do revisor, medidas na base `9e9c4f9` e na ponta `265216b` (detalhes na tabela abaixo): `{"ok":false,"result":{"ok":true}}` → base rc 0 com marcador de hoje (o defeito); ponta rc 1, marcador ausente. `{"ok": true}` com espaco → base rc 1 sem marcador; ponta rc 0 com marcador.

**2. Log sem corpo de resposta, URL ou stderr cru; motivo curto montado por nos** — feito em `scripts/run_daily.sh`: o curl agora manda o corpo para arquivo temporario (`-o`, `mktemp`, apagado em toda saida), o stderr vai para `/dev/null` e o status HTTP vem de `-w '%{http_code}'` (capturado em stdout, sem tocar o corpo). As linhas de falha levam so: codigo de saida do curl e, quando houver, o status HTTP, ou o motivo do parser ("sem ok booleano verdadeiro", "corpo ilegivel", "nenhum interpretador json roda").
   Busca do mesmo padrao no repo: `git grep -nE '2>>' -- scripts` → nenhuma ocorrencia (o unico desvio de stderr de processo externo para log era o do curl, removido). A saida python passa pelo `FormatterSemSegredos` (`src/utils/logger.py:25`), que ja protege; o shell escrevia direto no arquivo sem redator nenhum, que e justamente o furo que este commit fecha na fonte.
   Prova do segredo: servidor local devolvendo `SEGREDOFICTICIO-t032-*` no corpo e no campo `description` → `grep -c 'SEGREDOFICTICIO' log`: base 1 (o corpo vazava via `${resp:0:120}`), ponta **0** nos tres casos com segredo (200 ok:false, 400, 404). O stderr cru (`curl: (7) Failed to connect to 127.0.0.1 port ...`, com host/porta) estava no log na base e sumiu na ponta.

## Laco, hipoteses e medicao

Laco: script `run_case.sh` fora do repo (temp, apagado depois): servidor local python que responde status/corpo fixos e anota cada POST recebido; arvore falsa com `REPO_DIR`, env falso (`TELEGRAM_TOKEN=111111111:AAFAKE_TOKEN_NAO_REAL`, `MONITOR_TARGETS_JSON={"chat_ids": ["999888777"]}`), `MONITOR_TELEGRAM_API_BASE` apontando para o servidor em TODOS os casos (nenhum envio saiu da maquina; o env real `~/concursos-secrets/monitor.env` nem existe nesta maquina de desenvolvimento). Codigo de saida da funcao medido por probe que extrai o cabecalho e as funcoes VERBATIM do script real e chama `alerta_atraso "$DIAS" "$ULTIMO"` como o caller chama; o script real inteiro tambem roda em cada caso, com arvore fresca. Seguranca do harness: guarda que recusa envfile fora da pasta do harness e porta nao-numerica (incidente da primeira sonda do revisor, nao repetido).

Hipoteses da volta 3, em ordem de chance (as previsoes eram falseaveis pelo laco):
1. O substring casa em `ok` aninhado e grava dia queimado; parser com `ok is True` mata. **Confirmada** (M1).
2. O substring exige `"ok":true` sem espaco e recusa resposta boa; parser aceita. **Confirmada** (M2).
3. O vazamento vem do `${resp:0:120}` na linha de falha e do `2>>"$LOG_FILE"` do curl; corpo em arquivo + stderr em /dev/null + motivo montado matam. **Confirmada** (M3/M4/M5/M10).
4. A confirmacao sem interpretador e cega; prova de execucao com fallback python3→python fecha. **Confirmada** (M6/M7).
5. O `-w '%{http_code}'` do curl nao sairia em falha com `-f` (o motivo ficaria sem status). **Refutada**: curl 8.1.2 emitou 400, 404 e 000 nos casos medidos.

Tabela base → ponta (probe; o script real bateu em todos os casos):

| Caso | Estimulo | Base `9e9c4f9` | Ponta `265216b` |
|---|---|---|---|
| M1 | 200 `{"ok":false,"result":{"ok":true}}` | rc 0, marcador HOJE | rc 1, marcador ausente, log "sem ok booleano verdadeiro" |
| M2 | 200 `{"ok": true}` | rc 1, marcador ausente | rc 0, marcador HOJE (POST tentado: 1) |
| M3 | 200 `ok:false` + segredo no corpo/description | rc 1, segredo no log = 1 | rc 1, segredo no log = 0 |
| M4 | 400 + segredo | rc 1, stderr cru = 1, segredo = 0 | rc 1, log "curl exit=22, http_status=400", stderr cru = 0, segredo = 0 |
| M5 | sem rede (porta sem ouvinte) | rc 1, stderr cru = 1 | rc 1, log "curl exit=7, http_status=000", stderr cru = 0, posts = 0 |
| M7 | 200 `{"ok":true}`, PATH sem python nenhum | rc 0, marcador HOJE | rc 1, marcador ausente, log "nenhum interpretador json roda" |
| M8 | fallback `TELEGRAM_CHAT_ID`, sem chat_ids | rc 0, marcador, 1 POST | rc 0, marcador, 1 POST |
| M9 | chat ausente nos dois lugares | rc 0, 0 POST, marcador ausente | igual |
| M10 | 404 + segredo (`{"ok":false,...}`) | rc 1, stderr cru = 1 | rc 1, log "curl exit=22, http_status=404", stderr cru = 0, segredo = 0 |
| M11 | token ausente | rc 0, 0 POST, marcador ausente | igual |
| M12 | 200 `{"ok":true}` compacto | rc 0, marcador | rc 0, marcador |

Interpretador usado em cada caso medido (emenda do arquiteto de 21:49): em TODOS os casos com parser ativo (M1, M2, M3, M10, M12, M6), `command -v python3` acha o atalho da Microsoft Store (`/c/Users/Lucas/AppData/Local/Microsoft/WindowsApps/python3`), que existe mas sai com codigo **49** sem executar (medido: "Python nao foi encontrado") → a prova de execucao o rejeita e o escolhido e **python** (`/c/Python314/python`, Python 3.14.7, json da stdlib ok, medido). Prova com sonda `[DEBUG-t032py]` (arquivo fora do repo, apagado): "achado no PATH: python3 / achado no PATH: python / provou rodar: python". Com PATH restrito (M7), nenhum candidato aprovado e a funcao sai 1. O ramo python3 real eu nao pude medir aqui (so existe no notebook de producao, Linux, onde o arquiteto mediu /usr/bin/python3 3.12.3); aqui o ramo medido foi o do fallback python.

## Desvios e riscos

- Sem commit `test:`: o plano do ticket proibe criar suite de shell e define a medicao manual como oraculo; o vermelho foi medido e esta na tabela, e a hipotese confirmada vai na mensagem do `fix:`. Mesma ressalva de processo das voltas anteriores.
- Falta costura: o script e executavel de cron, sem suite nenhuma para proteger o bloco — a regerssao continua dependente de medicao manual em cada volta que tocar aqui. E o estado que o ticket escolheu; registro como achado para o arquiteto.
- O status HTTP no log depende do curl emitir write-out em falha com `-f`; medido no 8.1.2 (400/404/000 capturados). Em um curl mais velho do notebook, se o write-out nao sair, a linha mostra `http_status=000` e o codigo de saida segue correto: o comportamento (nao gravar marcador) nao muda, so o motivo perde o numero.
- Se o `mktemp` falhar (disco cheio), o envio sai com `-o ""` e cai no caminho "envio falhou", sem marcador: falha fechada para o lado certo (nao queima o dia).
- O parser roda so quando o curl sai 0 (custo de ~50 ms de python por tick bom; zero nos ticks de falha).
- O diff nao mexe em flock, marcador de sucesso, calculo de dias nem no fail-open do marcador ilegivel (linhas fora do bloco intocadas; suite 690/0/0 na ponta).
- IDs negativos (chat de grupo) seguem como nevoa aceita pelo arquiteto, com a condicao escrita na ressalva; nada mudou ali.

## Pendências

- Ticket futuro condicional: se qualquer area passar a apontar para chat de grupo (id negativo), o extrator de `chat_ids` precisa aceitar sinal (decisao do arquiteto de 11:41).
- O caso "medir no notebook de producao" (ramo python3 real, 3.12.3) segue para quem tem a maquina; aqui foi medido o ramo de fallback.
