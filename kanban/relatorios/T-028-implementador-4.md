ENTREGUE
Esteira: implementador · opus (claude-opus-5-5) · nível G- · esforço high · 2026-12-01 19:50 → 2026-12-01 19:54 (5 min)
Resumo: Volta 4, restrita aos tres casos do parecer 3. Acrescentei pela API publica (`atualizar_concurso` + `buscar_registro`, ids 1 e 2 em TI, sem `pci_id`, links distintos, atualizacao pelo link do id 1 com o nome do id 2) os dois casos de L03 que fundem (`Concurso TRF 02` x `Concurso TRF 02 2`; `Concurso TRF 2026` x `Concurso TRF 2 2026`) e o caso de L29 que veta (`Concurso TRF 123` x `Concurso TRF 2 123`). Cada uma das tres mutacoes do parecer foi medida de novo e agora morre em exatamente um teste nomeado. Nenhuma linha de codigo de producao mudou: o codigo ja estava certo, faltava a prova.
Arquivos: `tests/test_database_manager.py`, `docs/adr/0005-identidade-do-concurso.md` (os dois no `toca`). Nada fora do `toca` nesta volta.
Commits:
- `971c2bf` test: o numero comparado pelo valor, o ano fora da guarda e o limite de tres digitos nos casos do parecer
- `93d9290` docs: o limite de tres digitos da guarda numerica na coluna de testes da L29
Testes: `"C:/Users/Lucas/Documents/automation/monitor_concursos/.venv/Scripts/python.exe" -m pytest -q -p no:cacheprovider -rs` → base `f1e9d0d` `769 passed in 82.05s` (0 falhas, 0 pulados) · ponta `93d9290` `772 passed in 81.79s` (0 falhas, 0 pulados). Coleta na ponta (`--collect-only -q -p no:cacheprovider`): `772 tests collected in 1.54s`; 769 + 3 novos, sem remocao. Windows, sem filtro de marcador, sem `PYTEST_ADDOPTS`. Lint nao configurado.
Testes que nascem verdes: os tres, e e esperado. Sao guardas de limite sobre codigo que o proprio parecer 3 declarou correto na ponta ("Funde no id 1", "Veta a fusao"); nao ha comportamento a mudar, so prova a fechar. O vermelho deles foi visto pelas mutacoes abaixo, que e a forma de prova que o parecer exige. Por isso o par desta volta e `test:` → `docs:`, sem `feat:`/`fix:`.

## Exigencia do parecer 3 → o que foi feito

| Linha | Nome atual (id 1) | Nome novo (id 2) | Teste (pela API) | Esperado na ponta |
| --- | --- | --- | --- | --- |
| L03 | `Concurso TRF 02` | `Concurso TRF 02 2` | `test_numero_igual_pelo_valor_continua_fundindo[Concurso TRF 02-Concurso TRF 02 2]` (parametro novo) | id 1 com o nome novo, id 2 ausente, um INFO `Fundido id=2 (...) em id=1`, nenhum `COLISAO DE NOME` |
| L03 | `Concurso TRF 2026` | `Concurso TRF 2 2026` | `test_numero_em_um_nome_so_continua_fundindo[Concurso TRF 2026-Concurso TRF 2 2026]` (parametro novo) | idem |
| L29 | `Concurso TRF 123` | `Concurso TRF 2 123` | `test_numero_de_tres_digitos_veta_a_fusao` (teste novo) | os dois ids com nome e `pci_id` originais, nenhum `Fundido`, um WARNING `COLISAO DE NOME` com `Motivo: numero distinto no nome.` e `mantendo 'Concurso TRF 123' em id=1.` |

Os dois casos de L03 entraram como parametros dos testes que ja provam essas celulas (mesmas assercoes, docstring ampliada para dizer por que o caso pertence ali); a L29 ganhou teste proprio. A ADR-0005 ja definia numero isolado como 1 a 3 digitos comparados pelo valor (`docs/adr/0005-identidade-do-concurso.md:94`–`97`), entao a regra nao mudou: o commit `docs:` so acrescenta `test_numero_de_tres_digitos_veta_a_fusao` na coluna de testes da L29 (`:170`). A coluna da L03 ja lista os dois testes parametrizados.

## Mutacoes (medidas de novo, por caso)

Worktree descartavel destacado de `971c2bf` (no scratchpad, removido depois), uma mutacao por vez em `src/database/manager.py:188`–`189`, conferida por `git diff --unified=0`. Comando: `python -m pytest -q -p no:cacheprovider --tb=no -rf tests/test_database_manager.py`.

| Mutacao | Saida | Teste que morre |
| --- | --- | --- |
| `int(palavra)` → `palavra` (compara grafia, nao valor) | `1 failed, 150 passed` | `test_numero_igual_pelo_valor_continua_fundindo[Concurso TRF 02-Concurso TRF 02 2]` |
| tirar `and len(palavra) <= 3` (ano entra como numero) | `1 failed, 150 passed` | `test_numero_em_um_nome_so_continua_fundindo[Concurso TRF 2026-Concurso TRF 2 2026]` |
| `<= 3` → `<= 2` (guarda so ate dois digitos; o mutante destrutivo) | `1 failed, 150 passed` | `test_numero_de_tres_digitos_veta_a_fusao` |

Na ponta sem mutacao o modulo da `151 passed` (os 148 do parecer + 3).

Busca do mesmo padrao no repo (`grep -rn "isdigit()" src config`): uma ocorrencia so, `src/database/manager.py:189`, a propria guarda. Nao ha outra guarda numerica a cobrir.

Desvios e riscos: nenhum de codigo. Ressalva de processo para o revisor: os tres testes nasceram verdes (guardas), declarados acima, com o vermelho provado por mutacao. A ressalva do parecer 3 sobre o cenario avulso duplicado (`test_numero_distinto_veta_a_fusao_com_chave_so_no_item` x `[so_item]`) nao foi tocada: estava fora da exigencia e a volta 4 e restrita aos tres casos. As mutacoes de `TRIM` da nulidade nao foram remedidas nesta volta (o parecer 3 ja as mediu mortas na ponta anterior, e o codigo de producao nao mudou).
Pendencias: integracao de letra G aguarda a linha de autorizacao escrita do dono. T-023 (linhas ja colididas), T-027 (concorrencia), T-035 (heuristica de entidade) seguem como estavam. Consolidar o cenario avulso duplicado de `so_item` pode ir para a retro.
