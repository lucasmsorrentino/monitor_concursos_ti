ENTREGUE
Esteira: implementador · glm (zai-coding-plan/glm-5.4) · nível M- · esforço padrão · 2026-12-01 13:07 → 2026-12-01 13:26 (19 min)
Resumo: Volta 2, curta, so o que o arquiteto pediu. Entra `test_dead_man_avisa_uma_vez_por_dia_depois_de_entregue` em `tests/test_run_daily.py`, no molde do arquivo: varredura quebrada, API dublada confirmando, dois ticks no mesmo dia, um unico POST. O freio de uma vez por dia do dead-man agora morre de mutacao nomeada: M9, a linha 189 do script trocando `&&` por `||`, da 2 POSTs (`assert 2 == 1`). Os nove itens da volta 1 nao mudam; `scripts/run_daily.sh` segue com 0 linhas de diff contra `main`. Matriz re-medida na ponta com os 10 itens x 9 mutacoes: toda linha e toda coluna com X; M9 so morre no teste novo (medido: `1 failed, 9 passed`), que e a prova de que o freio nao tinha teste. Suite 705 -> 706, verde.
Arquivos: `tests/test_run_daily.py` (toca; nesta volta: 1 teste novo em 352-368 + a docstring do modulo, 4 linhas re-quebradas e uma clausula sobre o freio) · `README.md` (toca, desde a decisao do arquiteto; nao tocado nesta volta: a linha da tabela ja cobre o dead-man e nao cita contagem)
Commits: `176ca01` test: o dead-man do run_daily.sh marca o dia so com entrega confirmada (volta 1) · `6eaf389` docs: a docstring de tests/test_run_daily.py e a tabela do README cobrem o dead-man (volta 1) · `8ec1e47` test: o dead-man do run_daily.sh avisa uma vez por dia depois de entregue (volta 2) · `d226a80` docs: a docstring de tests/test_run_daily.py cobre o freio de um aviso por dia (volta 2). Nao ha `feat:`/`fix:` em nenhuma volta: o script nao pode mudar (aceite do ticket).
Testes: `"C:/Users/Lucas/Documents/automation/monitor_concursos/.venv/Scripts/python.exe" -m pytest -q -rs` -> volta 1: base 696 passed / 0 failed / 0 pulado (`3cd45d7`, 49.02 s) -> ponta 705 (`6eaf389`, 98.14 s) · volta 2: base 705 passed / 0 failed / 0 pulado (`6eaf389`, medido por mim antes de qualquer mudanca desta volta, 115.38 s) -> ponta 706 passed / 0 failed / 0 pulado (`d226a80`, 121.70 s). `--collect-only -q`: suite 705 -> 706; `tests/test_run_daily.py` 18 -> 19. A diferenca de 1 e exatamente o teste novo; nenhum teste existente foi tocado (o diff `6eaf389..d226a80` do arquivo so remove as 4 linhas da docstring re-quebrada). Lint: (nao configurado), nao rodou. Condicao: Windows; Git Bash 5.2.15 achado por `shutil.which("bash")` (os 19 rodam, nenhum pula); `core.autocrlf=true` (arvore em CRLF, indice em LF; a mutacao troca a linha e guarda o CRLF); sem `PYTEST_ADDOPTS`, sem marcador, nenhuma `MONITOR_*` no ambiente; nenhum teste sai da maquina (API dublada em 127.0.0.1, porta efemera; a unica requisicao e a do proprio script).
Testes que nascem verdes: todos os 10 itens, por desenho do ticket: o conserto integrou no merge `214f3e0`, antes do ticket existir, e o ticket manda provar por mutacao em vez de inventar defeito temporario no script. O teste novo nasceu verde na primeira rodada (`1 passed, 18 deselected in 3.02s`) e vermelho sob M9, antes de ser commitado. A prova, teste a teste, esta na secao «Mutacao por teste».
Desvios e riscos:
  1. **Commits so `test:` e `docs:`**, nas duas voltas. O `test:` ja passa (declarado acima); o `docs:` separa a docstring do modulo do codigo de teste.
  2. **`README.md` fora do `toca` original** (volta 1, 2 linhas, declarado em Arquivos); o arquiteto aceitou e acrescentou ao campo.
  3. **O teste do corpo no log usa HTTP 200 com `ok:false`, nao 4xx** (volta 1; o arquiteto manteve). Medi antes de escrever: com `-f`, o curl 8.1.2 nao baixa corpo num 404 (nem cria o arquivo de `-o`; saida do stdout so `404`). Nesse caminho o corpo nunca chega ao disco, e um teste com 404 nao morreria com mutacao de uma linha: seria guarda sem dente. No 200 o corpo vai para o arquivo temporario do script e e o unico ponto onde pode vazar. A mutacao M5 o mata.
  4. **`test_dead_man_tira_o_chat_do_json_de_alvos` parametrizado em 2** (volta 1; um alvo; tres alvos numa linha, a forma de producao). Nao e enfeite: a mutacao «tirar o `head -n1`» (um id por alvo, M8) so morre no caso de tres alvos; so com um alvo, a regressao passaria.
  5. **`_rodar` ganhou `env_extra`** (volta 1; mesmo nome do irmao `tests/test_diagnostico_producao.py`) e passa a limpar do ambiente tambem `MONITOR_TELEGRAM_API_BASE` e `MONITOR_MAX_DIAS_SEM_RODAR`, no mesmo espirito da linha que ja limpava `MONITOR_TARGETS_JSON`: sem isso a maquina de dev poderia apontar o teste para a API real ou mudar o teto de dias. Os 9 testes do gate nao mudam de comportamento.
  6. **O teste novo tambem morre sob M1** (parser que exige texto), na linha 365: sem confirmacao nao ha marcador, e o segundo tick reenvia. Sobrevive a M4 porque o marcador e gravado duas vezes com a mesma data, e a M2, M3 e M5-M8, que nao encostam no caminho dele. A unica mutacao que so ele mata e M9.
  7. **O teste novo depende de `_varredura_quebrada`**, como o `tenta_de_novo`: com o `main.py` dublado saindo 0, o primeiro tick gravaria `.last_success_date` com hoje e o segundo sairia antes do aviso, e o teste passaria com ou sem o freio (guarda sem dente). E o cenario real do dead-man (varredura sem sucesso), nao um artificio a parte.
  8. **Para o revisor olhar:** (a) `_marcado_hoje` compara com `date.today()` do processo e o script com `date +%Y%m%d`: nevoa de virada de meia-noite que os testes do gate ja tem. No teste novo ela aparece entre os dois ticks: primeiro a 23:59:59 e segundo a 00:00:01 deixaria o marcador em «ontem» e o teste vermelho sem defeito no script (janela de segundos). (b) **Dependencia da maquina:** o script recusa a venv e usa `python3`/`python` do PATH. Numa maquina sem nenhum `python` do sistema com `json`, os 5 itens que esperam marcacao (`marca_o_dia`, `aceita_ok_com_espaco`, `tira_o_chat` nos 2 casos e agora `avisa_uma_vez`) falham com `assert False where False = _marcado_hoje(...)`, e o log diz «nenhum interpretador json roda». E o script se comportando como desenhado, mas a suite fica vermelha por motivo que nao e o script; e a nevoa declarada que o arquiteto decidiu manter sem `skipif`. (c) No POST capturado, o campo `text` chega com `\ufffd` no lugar do relogio e dos acentos: e a codificacao do curl do Git Bash no Windows, nao e assertado («Nao pega: o conteudo do texto do aviso») e nao afeta `chat_id` nem o caminho. (d) A rodada M4 do harness levou 52 s contra 18-23 s das outras; e tempo de parede do harness, nao investiguei alem de conferir que a saida e a esperada (`4 failed, 6 passed`, os mesmos quatro da volta 1).
Pendencias:
  1. **README, contagem «539 testes»** no titulo da suite e no bloco de comandos: defasada (706 na ponta). Decidida pelo arquiteto, nao e minha.
  2. **Maquina sem `python` de sistema** (risco 8b): ficou como nevoa declarada por decisao do arquiteto.
  3. **Falha de transporte** (porta sem ouvinte): o ramo `rc != 0` esta coberto pelo 404 (curl exit 22); segue assim por decisao do arquiteto.
  4. ~~Um aviso por dia depois de entregue~~: paga nesta volta (`8ec1e47`, mutacao M9).
  5. **ID negativo de chat de grupo**: nevoa aceita no `kanban/RESSALVAS.md`, sem teste aqui (fora de escopo por decisao do arquiteto).

## Volta 2: cada exigencia do arquiteto e onde esta

- «acrescente `test_dead_man_avisa_uma_vez_por_dia_depois_de_entregue`, no mesmo molde, com a varredura quebrada e a API confirmando, dois ticks no mesmo dia, e assercao de um unico POST» -> commit `8ec1e47`, `tests/test_run_daily.py:352-368`. Mesmo molde: `_arvore_em_atraso`, `_varredura_quebrada`, `_ApiTelegram(200, b'{"ok":true}')` em 127.0.0.1 pela `MONITOR_TELEGRAM_API_BASE`, token e chat ficticios ja declarados no modulo. Apos o primeiro tick: 1 POST e `_marcado_hoje`; apos o segundo: ainda 1 POST.
- «a linha 189 trocando `&&` por `||` entra na matriz como M9, com a saida colada» -> secao abaixo, **M9** e a matriz (10 linhas x 9 colunas), tudo medido na ponta `d226a80`.
- «Nada mais muda: nem o script, nem os nove itens que ja existem, nem a decisao do HTTP 200» -> `git diff --stat main HEAD` lista so `README.md` e `tests/test_run_daily.py` (o script: 0 linhas); o diff do arquivo entre `6eaf389` e `d226a80` so acrescenta o teste novo e re-quebra 4 linhas da docstring; o teste do corpo no log esta intocado.
- «as outras pendencias eu decido e nao sao suas» -> nao tocadas (Pendencias 1 a 3).

## Mutacao por teste (a prova do laco, medida na ponta `d226a80`)

Cada mutacao troca **uma linha** de `scripts/run_daily.sh` (`git diff --numstat` sempre `1 1`), roda os 10 itens com
`pytest tests/test_run_daily.py -q --tb=short -rf -k dead_man --no-header -p no:cacheprovider` e restaura o arquivo
byte a byte (`git status --porcelain` vazio depois de cada uma, e os bytes conferidos contra o original, pelo harness). Numeros de linha sao os do script em `main`;
os `tests\test_run_daily.py:NNN` da saida sao os do arquivo commitado em `d226a80` (a docstring da volta 2 cresceu uma linha, entao os testes da volta 1 aparecem com NNN uma unidade acima do relatorio anterior). As linhas do heredoc Python (118) estao sem
indentacao no arquivo: e o Python que as recebe assim.

**M1 -> mata `test_dead_man_marca_o_dia_quando_a_api_confirma`** (tambem `aceita_ok_com_espaco`, `avisa_uma_vez` e `tira_o_chat` nos 2 casos).
Parser que exige texto em vez do booleano `true`. Linha 118:
```diff
-if isinstance(resposta, dict) and resposta.get("ok") is True:
+if isinstance(resposta, dict) and resposta.get("ok") == "true":
```
`5 failed, 5 passed`:
```
tests\test_run_daily.py:302: in test_dead_man_marca_o_dia_quando_a_api_confirma
E   AssertionError: assert False
E    +  where False = _marcado_hoje(WindowsPath('.../test_dead_man_marca_o_dia_quan0'))
tests\test_run_daily.py:365: in test_dead_man_avisa_uma_vez_por_dia_depois_de_entregue
    assert _marcado_hoje(raiz)
E   AssertionError: assert False
```

**M2 -> mata `test_dead_man_nao_marca_o_dia_quando_a_api_recusa`** (o defeito original do T-032: curl sem `-f`). Linha 154:
```diff
-    status="$(curl -fsS -m 20 \
+    status="$(curl -sS -m 20 \
```
`1 failed, 9 passed`. Sem o `-f` o 404 vira rc 0 e o marcador continua ausente (o corpo diz `ok:false`); o que muda e o log, e so a assercao do status pega. Este e o unico teste que mata M2 (M4 tambem o mata, pelo marcador):
```
tests\test_run_daily.py:318: in test_dead_man_nao_marca_o_dia_quando_a_api_recusa
E   AssertionError: assert 'http_status=404' in '[dead-man] ultima varredura ok em 20261101 (30 dias atras); alertando.\n[dead-man] aviso NAO saiu: a API respondeu se...'
```

**M3 -> mata `test_dead_man_nao_marca_o_dia_quando_o_ok_e_falso_com_ok_aninhado_verdadeiro` e `test_dead_man_aceita_ok_com_espaco_depois_do_dois_pontos`** (o outro defeito original: busca por texto no corpo, que erra nos dois sentidos). Linha 118:
```diff
-if isinstance(resposta, dict) and resposta.get("ok") is True:
+if isinstance(resposta, dict) and '"ok":true' in open(sys.argv[1], "r", encoding="utf-8", errors="replace").read():
```
`2 failed, 8 passed`:
```
tests\test_run_daily.py:327: in test_dead_man_nao_marca_o_dia_quando_o_ok_e_falso_com_ok_aninhado_verdadeiro
E   AssertionError: assert not True
E    +  where True = exists()      (logs/.last_dead_man_alert)
tests\test_run_daily.py:336: in test_dead_man_aceita_ok_com_espaco_depois_do_dois_pontos
E   AssertionError: assert False
E    +  where False = _marcado_hoje(WindowsPath('.../test_dead_man_aceita_ok_com_es0'))
```

**M4 -> mata `test_dead_man_tenta_de_novo_no_mesmo_dia_depois_de_falhar`** (o texto literal do R-103: o chamador grava o marcador logo depois do envio, sem olhar o resultado; tambem mata `recusa`, `ok_aninhado` e `sem_destinatario`). Linha 194:
```diff
-            alerta_atraso "$DIAS" "$ULTIMO"
+            alerta_atraso "$DIAS" "$ULTIMO"; echo "$HOJE" > "$DEAD_MAN_MARK"
```
`4 failed, 6 passed`. No teste do laco morre ja depois do primeiro tick: o dia queimou com o envio recusado.
```
tests\test_run_daily.py:346: in test_dead_man_tenta_de_novo_no_mesmo_dia_depois_de_falhar
E   AssertionError: assert not True
E    +  where True = exists()      (logs/.last_dead_man_alert)
```

**M5 -> mata `test_dead_man_nao_grava_corpo_de_resposta_no_log`** (o corpo da resposta despejado no log). Linha 165:
```diff
-        entrega_confirmada "$corpo_arq" || entrega=$?
+        entrega_confirmada "$corpo_arq" || entrega=$?; cat "$corpo_arq" >> "$LOG_FILE"
```
`1 failed, 9 passed`. Unico teste que mata M5:
```
tests\test_run_daily.py:388: in test_dead_man_nao_grava_corpo_de_resposta_no_log
E   assert 'segredo-fic...corpo-7f3a9c' not in '[dead-man] ...8:51 =====\n'
E     'segredo-ficticio-no-corpo-7f3a9c' is contained here:
E       ription":"segredo-ficticio-no-corpo-7f3a9c","token":"segredo-ficticio-no-corpo-7f3a9c"}[dead-man] aviso NAO saiu: a API respondeu sem "ok" booleano verdadeiro; ...
```

**M6 -> mata `test_dead_man_sem_destinatario_fica_em_silencio_sem_queimar_o_dia`** (a guarda que devolve 0 sem destinatario deixa de existir: o curl segue com `chat_id=` vazio e a API dublada confirma, queimando o dia de um aviso que nao chegou em ninguem). Linha 141:
```diff
-    [[ -z "$token" || -z "$chat" ]] && return 0
+    :
```
`1 failed, 9 passed`. Unico teste que mata M6:
```
tests\test_run_daily.py:399: in test_dead_man_sem_destinatario_fica_em_silencio_sem_queimar_o_dia
E   AssertionError: assert [('/bot123456789:AAH-token-ficticio-do-teste-7f3a9c/sendMessage', {'text': [...]})] == []
```

**M7 -> mata `test_dead_man_tira_o_chat_do_json_de_alvos[um_alvo]` e `[tres_alvos_uma_linha]`** (o defeito da producao de 23/09 a 22/10/2026: o extrator antigo, que nunca devolvia valor; texto do ticket T-032). Linha 139:
```diff
-    chat="$(grep -m1 -oE '"chat_ids"\s*:\s*\[[^]]*' "$env_file" | grep -oE '[0-9]+' | head -n1)"
+    chat="$(grep -m1 -oE '"chat_ids"\s*:\s*\[\s*"[0-9]+"' "$env_file" | grep -oE '[0-9]+$')"
```
`2 failed, 8 passed`. Nenhum POST chega (chat vazio, a guarda devolve 0) e o marcador nao sai, nos dois casos:
```
tests\test_run_daily.py:422: in test_dead_man_tira_o_chat_do_json_de_alvos[um_alvo]
E   AssertionError: assert False
E    +  where False = _marcado_hoje(WindowsPath('.../test_dead_man_tira_o_chat_do_j0'))
(mesma saida em [tres_alvos_uma_linha], :422)
```

**M8 -> mata so `test_dead_man_tira_o_chat_do_json_de_alvos[tres_alvos_uma_linha]`** (a regressao «um id por alvo»: sem o `head -n1`). Linha 139:
```diff
-    chat="$(grep -m1 -oE '"chat_ids"\s*:\s*\[[^]]*' "$env_file" | grep -oE '[0-9]+' | head -n1)"
+    chat="$(grep -m1 -oE '"chat_ids"\s*:\s*\[[^]]*' "$env_file" | grep -oE '[0-9]+')"
```
`1 failed, 9 passed`. `[um_alvo]` passa (um id so, com ou sem `head`): e o caso de tres alvos que fecha esta regressao. Medi tambem que o curl nao descarta as quebras de linha do `-d`: o chat chega inteiro ao servidor.
```
tests\test_run_daily.py:426: in test_dead_man_tira_o_chat_do_json_de_alvos[tres_alvos_uma_linha]
E   AssertionError: assert ['100000001\n...2\n100000003'] == ['100000001']
E     At index 0 diff: '100000001\n100000002\n100000003' != '100000001'
```

**M9 -> mata so `test_dead_man_avisa_uma_vez_por_dia_depois_de_entregue`** (o freio de uma vez por dia: o guarda do marcador deixa de ser condicao e vira alternativa). Linha 189:
```diff
-            && [[ "$(cat "$DEAD_MAN_MARK" 2>/dev/null)" != "$HOJE" ]]; then
+            || [[ "$(cat "$DEAD_MAN_MARK" 2>/dev/null)" != "$HOJE" ]]; then
```
`1 failed, 9 passed`. Com `||` a condicao vira `DIAS > MAX || marcador != HOJE`: o primeiro lado ja e verdadeiro na arvore em atraso, o marcador nem e consultado, e o segundo tick reenvia. Saida completa da rodada:
```
.....F....                                                               [100%]
================================== FAILURES ===================================
___________ test_dead_man_avisa_uma_vez_por_dia_depois_de_entregue ____________
tests\test_run_daily.py:368: in test_dead_man_avisa_uma_vez_por_dia_depois_de_entregue
    assert len(api.posts) == 1
E   AssertionError: assert 2 == 1
E    +  where 2 = len([('/bot123456789:AAH-token-ficticio-do-teste-7f3a9c/sendMessage', {'chat_id': ['100000001'], 'text': ['? O monitor de ... (\ufffdltimo sucesso: 20261101). Ele segue tentando de hora em hora; a causa aparece nos alertas da pr\ufffdpria varredura.']})])
E    +    where [('/bot123456789:AAH-token-ficticio-do-teste-7f3a9c/sendMessage', {'chat_id': ['100000001'], 'text': ['? O monitor de ... (\ufffdltimo sucesso: 20261101). Ele segue tentando de hora em hora; a causa aparece nos alertas da pr\ufffdpria varredura.']})] = <tests.test_run_daily._ApiTelegram object at 0x0000021F338DBC80>.posts
=========================== short test summary info ===========================
FAILED tests/test_run_daily.py::test_dead_man_avisa_uma_vez_por_dia_depois_de_entregue
1 failed, 9 passed, 9 deselected in 21.88s
```
Os nove itens da volta 1 passam sob M9: antes deste teste, o freio nao tinha nada que o pegasse.

### Matriz (X = morre; medida na ponta `d226a80`, 10 itens x 9 mutacoes)

| Teste | M1 | M2 | M3 | M4 | M5 | M6 | M7 | M8 | M9 |
|---|---|---|---|---|---|---|---|---|---|
| marca_o_dia_quando_a_api_confirma | X | | | | | | | | |
| nao_marca_o_dia_quando_a_api_recusa | | X | | X | | | | | |
| nao_marca_o_dia_quando_o_ok_e_falso_com_ok_aninhado_verdadeiro | | | X | X | | | | | |
| aceita_ok_com_espaco_depois_do_dois_pontos | X | | X | | | | | | |
| tenta_de_novo_no_mesmo_dia_depois_de_falhar | | | | X | | | | | |
| avisa_uma_vez_por_dia_depois_de_entregue | X | | | | | | | | X |
| nao_grava_corpo_de_resposta_no_log | | | | | X | | | | |
| sem_destinatario_fica_em_silencio_sem_queimar_o_dia | | | | X | | X | | | |
| tira_o_chat_do_json_de_alvos[um_alvo] | X | | | | | | X | | |
| tira_o_chat_do_json_de_alvos[tres_alvos_uma_linha] | X | | | | | | X | X | |

Toda linha tem ao menos um X (nenhum teste e guarda sem dente) e toda coluna tambem (nenhuma mutacao sobrevive). M2, M5, M6, M8 e M9 tem um unico teste que as pega: nenhum dos dez e redundante. As celulas da volta 1 (9 x 8) foram re-medidas e batem com o relatorio anterior. Saidas completas: as nove rodadas desta volta em `C:\Users\Lucas\AppData\Local\Temp\opencode\T-034\volta2\M1.txt` a `M9.txt`, com o harness `mutar.py` ao lado (temporario, fora do repo).

### O que nao foi feito de proposita

- `push`: regra do projeto, nao feito; a branch nao tem upstream.
- `scripts/run_daily.sh`: intocado; nenhuma mutacao ficou no arquivo (`git diff --stat main -- scripts/run_daily.sh` vazio).
- `kanban/` e `esteira.json`: nao tocados.
- As pendencias 1 a 3: por decisao do arquiteto, nao sao deste implementador.
