ENTREGUE
Resumo: Oito testes do dead-man's-switch entram em `tests/test_run_daily.py`, no molde que o arquivo ja tem (subprocess, `REPO_DIR` em arvore falsa, mesmo `pytestmark`), com a API do Telegram dublada por um servidor HTTP local em 127.0.0.1 pela `MONITOR_TELEGRAM_API_BASE` e token/chat ficticios montados pelo teste: 9 itens (8 funcoes, uma parametrizada em 2). `scripts/run_daily.sh` nao muda (0 linhas de diff contra `main`). Como o conserto ja esta integrado, os testes nascem verdes e a prova do laco e por mutacao, como o ticket manda: 8 mutacoes de uma linha no script, cada teste morre com ao menos uma, nenhuma mutacao sobrevive. Suite 696 -> 705, verde.
Arquivos: `tests/test_run_daily.py` (toca) · `README.md` (FORA do toca: 1 linha na tabela de testes + o «19» do titulo vira «20». A tabela listava 19 dos 20 arquivos `tests/test_*.py` e o unico ausente era este; mesmo ajuste que o T-022 fez e declarou. A contagem «539 testes» do titulo nao foi tocada, ver Pendencias)
Commits: `176ca01` test: o dead-man do run_daily.sh marca o dia so com entrega confirmada · `6eaf389` docs: a docstring de tests/test_run_daily.py e a tabela do README cobrem o dead-man. Nao ha `feat:`/`fix:` porque o script nao pode mudar (aceite do ticket).
Testes: `"C:/Users/Lucas/Documents/automation/monitor_concursos/.venv/Scripts/python.exe" -m pytest -q -rs` -> base 696 passed / 0 failed / 0 pulado (`3cd45d7`, medido por mim antes de qualquer mudanca, 49.02 s) · ponta 705 passed / 0 failed / 0 pulado (`6eaf389`, 98.14 s). `--collect-only -q`: suite 696 -> 705; `tests/test_run_daily.py` 9 -> 18. A diferenca de 9 e exatamente a nova: 8 funcoes, com `test_dead_man_tira_o_chat_do_json_de_alvos` em 2 casos. Nenhum teste existente foi tocado (os 9 do gate seguem verdes). Lint: (nao configurado), nao rodou. Condicao: Windows; Git Bash 5.2.15 achado por `shutil.which("bash")` (os 18 rodam, nenhum pula); curl 8.1.2 do mingw64; o `python3` desta maquina e o atalho da Microsoft Store (sai 49) e o script cai no `python` 3.14.7 do sistema; `core.autocrlf=true` (arvore em CRLF, indice em LF); sem `PYTEST_ADDOPTS`, sem marcador, nenhuma `MONITOR_*` no ambiente; nenhum teste sai da maquina (API dublada em 127.0.0.1, porta efemera; a unica requisicao e a do proprio script).
Testes que nascem verdes: todos os 9, por desenho do ticket: o conserto integrou no merge `214f3e0`, antes deste ticket existir, e o ticket manda provar por mutacao em vez de inventar defeito temporario no script. A prova, teste a teste, esta na secao «Mutacao por teste».
Desvios e riscos:
  1. **Commits so `test:` e `docs:`.** O `test:` ja passa (declarado acima); o `docs:` separa a docstring do modulo e a linha do README do codigo de teste.
  2. **README fora do `toca`** (2 linhas, declarado em Arquivos).
  3. **O teste do corpo no log usa HTTP 200 com `ok:false`, nao 4xx.** Medi antes de escrever: com `-f`, o curl 8.1.2 nao baixa corpo num 404 (nem cria o arquivo de `-o`; saida do stdout so `404`). Nesse caminho o corpo nunca chega ao disco, e um teste com 404 nao morreria com mutacao de uma linha: seria guarda sem dente, que o ticket reprova. No 200 o corpo vai para o arquivo temporario do script e e o unico ponto onde pode vazar. A mutacao M5 o mata.
  4. **`test_dead_man_tira_o_chat_do_json_de_alvos` parametrizado em 2** (um alvo; tres alvos numa linha, a forma de producao). Nao e enfeite: a mutacao «tirar o `head -n1`» (um id por alvo, M8) so morre no caso de tres alvos; so com um alvo, a regressao passaria.
  5. **`_rodar` ganhou `env_extra`** (mesmo nome do irmao `tests/test_diagnostico_producao.py`) e passa a limpar do ambiente tambem `MONITOR_TELEGRAM_API_BASE` e `MONITOR_MAX_DIAS_SEM_RODAR`, no mesmo espirito da linha que ja limpava `MONITOR_TARGETS_JSON`: sem isso a maquina de dev poderia apontar o teste para a API real ou mudar o teto de dias. Os 9 testes antigos nao mudam de comportamento.
  6. **Para o revisor olhar:** (a) `_marcado_hoje` compara com `date.today()` do processo e o script com `date +%Y%m%d`: a mesma nevoa de virada de meia-noite que os testes do gate ja tem (janela de segundos). (b) O teste «tenta de novo» depende de `_varredura_quebrada` (o `main.py` dublado sai 1): com o duble saindo 0, o proprio tick gravaria `.last_success_date` com hoje e o segundo tick sairia antes do aviso. E o cenario real do dead-man (varredura sem sucesso), nao um artificio a parte. (c) **Dependencia da maquina:** o script recusa a venv e usa `python3`/`python` do PATH. Numa maquina sem nenhum `python` do sistema com `json`, os 4 itens que esperam marcacao (`marca_o_dia`, `aceita_ok_com_espaco`, `tira_o_chat` nos 2 casos) falham com `assert False where False = _marcado_hoje(...)`, e o log diz «nenhum interpretador json roda». E o script se comportando como desenhado, mas a suite fica vermelha por motivo que nao e o script. E o ramo «sem interpretador json» que o ticket deixou fora de escopo; nao acrescentei `skipif` porque seria codigo nunca exercitado aqui. (d) No POST capturado, o campo `text` chega com `\ufffd` no lugar do relogio e dos acentos: e a codificacao do curl do Git Bash no Windows, nao e assertado («Nao pega: o conteudo do texto do aviso») e nao afeta `chat_id` nem o caminho.
Pendencias:
  1. **README, contagem «539 testes»** no titulo da suite e no bloco de comandos: defasada (705 na ponta). Decidir se vira contagem com data ou sai do texto; e contagem que envelhece a cada ticket, mesma classe do T-033.
  2. **Maquina sem `python` de sistema** (risco 6c): se a suite tiver de ficar verde numa assim, falta um `skipif` proprio para os 4 itens que dependem de confirmar o `ok`, com motivo declarado. Decisao do arquiteto.
  3. **Falha de transporte** (porta sem ouvinte): o aceite previu a forma, mas nenhum dos 8 casos do plano a exige; o ramo `rc != 0` esta coberto pelo 404 (curl exit 22). Se quiser o `curl exit=7, http_status=000` literal no log, e um nono caso.
  4. **Um aviso por dia depois de entregue** (o tick seguinte nao reenvia quando o primeiro confirmou): nao esta entre os 8 casos e nao tem teste proprio. Medi o caso que o fecharia: dois ticks com a API confirmando e a varredura quebrada dao 1 POST no script e 2 com a linha 189 trocando `&& [[` por `|| [[` (a mutacao que o mata). Precisa da varredura quebrada, senao o segundo tick sai no marcador do dia antes de chegar ao aviso.
  5. **ID negativo de chat de grupo**: nevoa aceita no `kanban/RESSALVAS.md`, sem teste aqui (fora de escopo por decisao do arquiteto).

## Mutacao por teste (a prova do laco, medida na ponta `6eaf389`)

Cada mutacao troca **uma linha** de `scripts/run_daily.sh` (`git diff --numstat` sempre `1 1`), roda os 9 itens com
`pytest tests/test_run_daily.py -q --tb=short -rf -k dead_man --no-header -p no:cacheprovider` e restaura o arquivo
byte a byte (`git status --porcelain` vazio depois de cada uma, conferido). Numeros de linha sao os do script em `main`;
os `tests\test_run_daily.py:NNN` da saida sao os do arquivo commitado. As linhas do heredoc Python (118) estao sem
indentacao no arquivo: e o Python que as recebe assim.

**M1 -> mata `test_dead_man_marca_o_dia_quando_a_api_confirma`** (tambem `aceita_ok_com_espaco` e `tira_o_chat` nos 2 casos).
Parser que exige texto em vez do booleano `true`. Linha 118:
```diff
-if isinstance(resposta, dict) and resposta.get("ok") is True:
+if isinstance(resposta, dict) and resposta.get("ok") == "true":
```
`4 failed, 5 passed`:
```
tests\test_run_daily.py:301: in test_dead_man_marca_o_dia_quando_a_api_confirma
E   AssertionError: assert False
E    +  where False = _marcado_hoje(WindowsPath('.../test_dead_man_marca_o_dia_quan0'))
```

**M2 -> mata `test_dead_man_nao_marca_o_dia_quando_a_api_recusa`** (o defeito original do T-032: curl sem `-f`). Linha 154:
```diff
-    status="$(curl -fsS -m 20 \
+    status="$(curl -sS -m 20 \
```
`1 failed, 8 passed`. Sem o `-f` o 404 vira rc 0 e o marcador continua ausente (o corpo diz `ok:false`); o que muda e o log, e so a assercao do status pega. Este e o unico teste que mata M2 (M4 tambem o mata, pelo marcador):
```
tests\test_run_daily.py:314: in test_dead_man_nao_marca_o_dia_quando_a_api_recusa
E   AssertionError: assert 'http_status=404' in '[dead-man] ultima varredura ok em 20261101 (30 dias atras); alertando.\n[dead-man] aviso NAO saiu: a API respondeu se...'
```

**M3 -> mata `test_dead_man_nao_marca_o_dia_quando_o_ok_e_falso_com_ok_aninhado_verdadeiro` e `test_dead_man_aceita_ok_com_espaco_depois_do_dois_pontos`** (o outro defeito original: busca por texto no corpo, que erra nos dois sentidos). Linha 118:
```diff
-if isinstance(resposta, dict) and resposta.get("ok") is True:
+if isinstance(resposta, dict) and '"ok":true' in open(sys.argv[1], "r", encoding="utf-8", errors="replace").read():
```
`2 failed, 7 passed`:
```
tests\test_run_daily.py:326: in test_dead_man_nao_marca_o_dia_quando_o_ok_e_falso_com_ok_aninhado_verdadeiro
E   AssertionError: assert not True
E    +  where True = exists()      (logs/.last_dead_man_alert)
tests\test_run_daily.py:335: in test_dead_man_aceita_ok_com_espaco_depois_do_dois_pontos
E   AssertionError: assert False
E    +  where False = _marcado_hoje(WindowsPath('.../test_dead_man_aceita_ok_com_es0'))
```

**M4 -> mata `test_dead_man_tenta_de_novo_no_mesmo_dia_depois_de_falhar`** (o texto literal do R-103: o chamador grava o marcador logo depois do envio, sem olhar o resultado; tambem mata `recusa`, `ok_aninhado` e `sem_destinatario`). Linha 194:
```diff
-            alerta_atraso "$DIAS" "$ULTIMO"
+            alerta_atraso "$DIAS" "$ULTIMO"; echo "$HOJE" > "$DEAD_MAN_MARK"
```
`4 failed, 5 passed`. No teste do laco morre ja depois do primeiro tick: o dia queimou com o envio recusado.
```
tests\test_run_daily.py:345: in test_dead_man_tenta_de_novo_no_mesmo_dia_depois_de_falhar
E   AssertionError: assert not True
E    +  where True = exists()      (logs/.last_dead_man_alert)
```

**M5 -> mata `test_dead_man_nao_grava_corpo_de_resposta_no_log`** (o corpo da resposta despejado no log). Linha 165:
```diff
-        entrega_confirmada "$corpo_arq" || entrega=$?
+        entrega_confirmada "$corpo_arq" || entrega=$?; cat "$corpo_arq" >> "$LOG_FILE"
```
`1 failed, 8 passed`. Unico teste que mata M5:
```
tests\test_run_daily.py:368: in test_dead_man_nao_grava_corpo_de_resposta_no_log
E   assert 'segredo-fic...corpo-7f3a9c' not in '[dead-man] ...8:57 =====\n'
E     'segredo-ficticio-no-corpo-7f3a9c' is contained here:
E       ription":"segredo-ficticio-no-corpo-7f3a9c","token":"segredo-ficticio-no-corpo-7f3a9c"}[dead-man] aviso NAO saiu: a API respondeu sem "ok" booleano verdadeiro; ...
```

**M6 -> mata `test_dead_man_sem_destinatario_fica_em_silencio_sem_queimar_o_dia`** (a guarda que devolve 0 sem destinatario deixa de existir: o curl segue com `chat_id=` vazio e a API dublada confirma, queimando o dia de um aviso que nao chegou em ninguem). Linha 141:
```diff
-    [[ -z "$token" || -z "$chat" ]] && return 0
+    :
```
`1 failed, 8 passed`. Unico teste que mata M6:
```
tests\test_run_daily.py:379: in test_dead_man_sem_destinatario_fica_em_silencio_sem_queimar_o_dia
E   AssertionError: assert [('/bot123456789:AAH-token-ficticio-do-teste-7f3a9c/sendMessage', {'text': [...]})] == []
```

**M7 -> mata `test_dead_man_tira_o_chat_do_json_de_alvos[um_alvo]` e `[tres_alvos_uma_linha]`** (o defeito da producao de 23/09 a 22/10/2026: o extrator antigo, que nunca devolvia valor; texto do ticket T-032). Linha 139:
```diff
-    chat="$(grep -m1 -oE '"chat_ids"\s*:\s*\[[^]]*' "$env_file" | grep -oE '[0-9]+' | head -n1)"
+    chat="$(grep -m1 -oE '"chat_ids"\s*:\s*\[\s*"[0-9]+"' "$env_file" | grep -oE '[0-9]+$')"
```
`2 failed, 7 passed`. Nenhum POST chega (chat vazio, a guarda devolve 0) e o marcador nao sai, nos dois casos:
```
tests\test_run_daily.py:402: in test_dead_man_tira_o_chat_do_json_de_alvos[um_alvo]
E   AssertionError: assert False
E    +  where False = _marcado_hoje(WindowsPath('.../test_dead_man_tira_o_chat_do_j0'))
(mesma saida em [tres_alvos_uma_linha], :402)
```

**M8 -> mata so `test_dead_man_tira_o_chat_do_json_de_alvos[tres_alvos_uma_linha]`** (a regressao «um id por alvo»: sem o `head -n1`). Linha 139:
```diff
-    chat="$(grep -m1 -oE '"chat_ids"\s*:\s*\[[^]]*' "$env_file" | grep -oE '[0-9]+' | head -n1)"
+    chat="$(grep -m1 -oE '"chat_ids"\s*:\s*\[[^]]*' "$env_file" | grep -oE '[0-9]+')"
```
`1 failed, 8 passed`. `[um_alvo]` passa (um id so, com ou sem `head`): e o caso de tres alvos que fecha esta regressao. Medi tambem que o curl nao descarta as quebras de linha do `-d`: o chat chega inteiro ao servidor.
```
tests\test_run_daily.py:406: in test_dead_man_tira_o_chat_do_json_de_alvos[tres_alvos_uma_linha]
E   AssertionError: assert ['100000001\n...2\n100000003'] == ['100000001']
E     At index 0 diff: '100000001\n100000002\n100000003' != '100000001'
```

### Matriz (X = morre)

| Teste | M1 | M2 | M3 | M4 | M5 | M6 | M7 | M8 |
|---|---|---|---|---|---|---|---|---|
| marca_o_dia_quando_a_api_confirma | X | | | | | | | |
| nao_marca_o_dia_quando_a_api_recusa | | X | | X | | | | |
| nao_marca_o_dia_quando_o_ok_e_falso_com_ok_aninhado_verdadeiro | | | X | X | | | | |
| aceita_ok_com_espaco_depois_do_dois_pontos | X | | X | | | | | |
| tenta_de_novo_no_mesmo_dia_depois_de_falhar | | | | X | | | | |
| nao_grava_corpo_de_resposta_no_log | | | | | X | | | |
| sem_destinatario_fica_em_silencio_sem_queimar_o_dia | | | | X | | X | | |
| tira_o_chat_do_json_de_alvos[um_alvo] | X | | | | | | X | |
| tira_o_chat_do_json_de_alvos[tres_alvos_uma_linha] | X | | | | | | X | X |

Toda linha tem ao menos um X (nenhum teste e guarda sem dente) e toda coluna tambem (nenhuma mutacao sobrevive). M2, M5, M6 e M8 tem um unico teste que as pega: nenhum dos nove e redundante. As saidas completas das oito rodadas ficaram em `C:\Users\Lucas\AppData\Local\Temp\opencode\T-034\ponta\M*.txt` (temporario, fora do repo).

### O que nao foi feito de proposita

- `push`: regra do projeto, nao feito; a branch nao tem upstream.
- `scripts/run_daily.sh`: intocado, nenhuma mutacao ficou no arquivo.
- `kanban/` e `esteira.json`: nao tocados.
