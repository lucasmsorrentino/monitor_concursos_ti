APROVADO COM RESSALVAS
Esteira: revisor · codex-terra (gpt-6.1-terra) · nível M+ · esforço high · 2026-12-01 13:26 → 2026-12-01 13:33 (7 min)
Resumo: A regressão versionada cobre confirmação, recusa, nova tentativa, sigilo, destinatário e o freio diário do dead-man. O script de produção permaneceu intacto. As nove mutações foram detectadas e a suíte passou na base e na ponta.
Arquivos: `tests/test_run_daily.py` e `README.md`, ambos no toca. `scripts/run_daily.sh` não tem diff. Nenhum arquivo fora do toca.
Commits: `176ca01 test: o dead-man do run_daily.sh marca o dia so com entrega confirmada`; `6eaf389 docs: a docstring de tests/test_run_daily.py e a tabela do README cobrem o dead-man`; `8ec1e47 test: o dead-man do run_daily.sh avisa uma vez por dia depois de entregue`; `d226a80 docs: a docstring de tests/test_run_daily.py cobre o freio de um aviso por dia`.
Testes: `"C:/Users/Lucas/Documents/automation/monitor_concursos/.venv/Scripts/python.exe" -m pytest -q -rs` → base `3cd45d7`: 696 passed, 0 failed, 0 skipped (112,04 s); ponta `d226a80`: 706 passed, 0 failed, 0 skipped (135,71 s). Implementador afirmou 696 → 706; medidas conferem. `--collect-only -q`: 696 → 706, diferença de 10 casos. Windows, Git Bash `C:\Program Files\Git\usr\bin\bash.exe`, sem `PYTEST_ADDOPTS`, sem variáveis `MONITOR_*` presentes no ambiente e sem marcadores adicionais. Lint não configurado.
Testes que nascem verdes: os dez casos, por serem regressões de conserto anterior. No primeiro commit `test:`, medi `pytest tests/test_run_daily.py -q -rs -k dead_man -p no:cacheprovider`: 9 passed, 9 deselected. O vermelho foi verificado por mutação, abaixo.
Desvios e riscos: ressalva de processo: os commits de teste já nascem verdes e não há `feat:`/`fix:`; a restrição expressa do ticket impede alterar o script e as mutações dão prova substitutiva. Risco conhecido de virada da meia-noite em `tests/test_run_daily.py:279` e nos dois ticks de `:352`: relógios reais podem atravessar o dia durante a execução. Em máquina sem Python de sistema capaz de importar JSON, casos de confirmação falham; o arquiteto decidiu manter essa dependência declarada. Ressalva de código sugerida ao arquiteto: “Tornar estáveis os testes de data do run_daily na virada do dia”, nível P, toca `tests/test_run_daily.py`; avaliar uma costura de relógio que preserve a execução real do script.
Pendências: contagem antiga do README (`README.md:343`) atribuída pelo arquiteto a T-033; falha de transporte separada e IDs negativos de chat de grupo foram deixados fora desta entrega por decisão registrada no ticket.

## Spec

- O R-103 exige marcar somente após entrega e tentar novamente após recusa (`docs/specs/SPEC-003-identidade-do-concurso-e-cota-da-llm.md:258`). Asserções em `tests/test_run_daily.py:298`, `:309`, `:321`, `:331` e `:339` cobrem confirmação, erros e nova tentativa; o script existente implementa a decisão em `scripts/run_daily.sh:154` e `:165`–`:168`.
- O freio de um aviso por dia é exercitado com varredura falha, API confirmando e dois ticks em `tests/test_run_daily.py:352`; a condição existente está em `scripts/run_daily.sh:189`. A mutação M9 abaixo confirma que a asserção detecta reenvio.
- Sigilo no log e ausência de destinatário: `tests/test_run_daily.py:371` e `:393`; extração do primeiro chat nas duas formas de JSON: `:413`. A API é substituída por servidor local (`:221` e `:263`), com dados fictícios e árvore temporária; o `pytestmark` anterior permanece em `:37`. Nenhum segredo real ou dependência nova no diff. O teste de corpo usa HTTP 200, conforme decisão expressa do arquiteto.
- Escopo: diff limitado ao toca; dependência T-032 é ancestral de HEAD (`git merge-base --is-ancestor` retornou 0). Nenhuma divergência identificada com a spec ou ADRs pertinentes.

## Prova

Medi as nove mutações em worktree destacado de `d226a80`, uma de cada vez, com `git diff --numstat` confirmando `1 1` em `scripts/run_daily.sh` antes de cada rodada. Comando: `python -m pytest tests/test_run_daily.py -q --tb=no -rf -k dead_man -p no:cacheprovider`, usando o Python da venv indicado acima. Em todas, 9 testes existentes do gate foram deselecionados. As falhas foram:

| Mutação | Mudança no script | Resultado medido; testes que falharam |
|---|---|---|
| M1 | `resposta.get("ok") is True` → `== "true"` | 5 failed, 5 passed: confirmação, espaço, freio diário e os dois casos de chat |
| M2 | remover `-f` do curl | 1 failed, 9 passed: recusa HTTP |
| M3 | substituir comparação de `ok` por busca textual `"ok":true` no corpo | 2 failed, 8 passed: ok aninhado e ok com espaço |
| M4 | gravar marcador incondicionalmente após `alerta_atraso` | 4 failed, 6 passed: recusa, ok aninhado, nova tentativa e sem destinatário |
| M5 | acrescentar `cat "$corpo_arq" >> "$LOG_FILE"` após a confirmação | 1 failed, 9 passed: corpo no log |
| M6 | substituir a guarda de token/chat vazio por `:` | 1 failed, 9 passed: sem destinatário |
| M7 | restaurar extrator antigo de chat com aspas finais e `grep '[0-9]+$'` | 2 failed, 8 passed: os dois casos de chat |
| M8 | remover `head -n1` da extração do chat | 1 failed, 9 passed: três alvos |
| M9 | trocar `&&` por `||` na guarda do marcador (`scripts/run_daily.sh:189`) | 1 failed, 9 passed: freio diário |

Todos os dez casos foram atingidos por pelo menos uma mutação; as saídas e contagens reproduzem a matriz alegada pelo implementador. Os testes exercitam o script por subprocesso, com dublês nas fronteiras, e as expectativas relevantes são independentes. Os worktrees destacados foram removidos após restaurar os bytes originais.

## Padrões

A leitura do diff, `kanban/REGRAS.md`, glossário e ADRs não revelou violação relevante de padrão. `git diff --check main...HEAD` não apontou erros. A ressalva de processo e a sugestão de estabilidade de relógio estão identificadas acima; não há exigência de correção para este aceite.
