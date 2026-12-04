APROVADO COM RESSALVAS
Esteira: revisor · codex-terra (gpt-6.1-terra) · nível M+ · esforço high · 2026-12-03 21:21 → 2026-12-03 21:25 (4 min)
Resumo: A entrega implementa o filtro por cargo e a correção da configuração que normaliza para vazio. A revisão confirmou o aceite, a suíte e os mutantes obrigatórios; a ressalva é de processo já registrado nos commits.
Arquivos: `.env.example`, `config/loader.py`, `src/core/filtro_cargo.py`, `src/core/bot.py`, `tests/test_filtro_cargo.py`, `tests/test_config_loader.py`, `tests/test_concurso_bot.py`. Todos no `toca`; nenhum fora. O relatório em `.esteira/` é exigido pelas instruções do revisor e não integra a entrega versionada.
Commits, em ordem:
- d8ad09f chore: esqueleto do modulo de filtro de cargo (o contrato e o veredito)
- c31e853 test: o filtro de cargo decide por palavra inteira do nome, com padrao seguro e lista vazia respeitada
- 6fc715d feat: o filtro de cargo decide por palavra inteira do nome que a porta devolveu
- 0774c72 test: a chave cargos_aceitos por area, ausente sem filtro, vazia respeitada e invalida no padrao com aviso
- 3c39961 feat: o loader entrega cargos_aceitos por area, ausente sem filtro e invalida no padrao com aviso
- 44021b5 test: concurso sem cargo aceito nao gera card e fica registrado com o motivo, nos quatro cruzamentos com o teto
- d0b9787 test: a cadeia da chave confere as duas gravacoes pelos argumentos nomeados, que e onde a decisao viaja
- 266b891 feat: o bot aplica o filtro de cargo depois da elegibilidade e grava a recusa com o motivo
- c314d1c test: o card nomeia os cargos que passaram o filtro e sai identico ao de hoje sem filtro ou sem cargo
- a085881 feat: o card nomeia os cargos que passaram o filtro, e sai identico ao de hoje sem filtro ou sem cargo
- b852af5 refactor: item de cargo em branco ja cai na checagem de letra ou digito, sem condicao repetida
- 2dc77e7 docs: a chave cargos_aceitos no env.example e o contrato do filtro de cargo nos docstrings
- 0d5c2f7 test: item que normaliza vazio invalida a chave no loader e lista sem molde nao e filtro, sem suprimir o card; card de atualizacao sem filtro conferido por igualdade
- 32ce22e test: o aviso da chave invalida diz o item recusado de cada caso, nao um item fixado so para o caso chines
- 3ad0fc8 fix: o loader valida item de cargos_aceitos pelo normalizar_nome, e lista que tinha item e ficou sem molde nao e filtro
- 283b8b4 docs: item de cargos_aceitos valido e o que normalizar_nome nao esvazia, e lista sem molde nao e filtro
Testes: `C:/Users/Lucas/Documents/automation/monitor_concursos/.venv/Scripts/python.exe -m pytest -q -rs` → base `63300d8`: 821 passed, 0 failed, 0 skipped; ponta `283b8b4`: 893 passed, 0 failed, 0 skipped. `--collect-only -q` na ponta: 893 tests collected. Ambiente herdado, sem variáveis ou marcadores definidos pelo revisor. A diferença é 72 casos, 62 da primeira rodada e 10 da segunda; não há remoção de linhas nos arquivos de teste no diff. O implementador declarou 883 → 893 para a segunda rodada; não medi novamente `2dc77e7`, que não é a base de integração. Lint não configurado.
Testes que nascem verdes: os três casos de `test_card_de_atualizacao_sem_filtro_sai_identico_ao_de_hoje` em `0d5c2f7`, guardas declaradas para comportamento preexistente. Não auditei individualmente todas as guardas da primeira rodada.
Desvios e riscos: ressalva de processo: commits `test:` consecutivos e `refactor:` antes do `docs:`; na segunda rodada, o implementador declarou a suíte completa após o commit do fix. Não se exige reescrita de histórico. O padrão de dublês e o import de `config` para `src.utils.text` foram aceitos expressamente pelo dono/arquiteto.
Pendências: rótulo legível do motivo no resumo semanal; distinção entre lista ausente e vazia no scraper; documentação externa ao `toca`; decisões do dono sobre conteúdo das áreas e eventual bypass para `seguindo`. São questões já delimitadas pelo arquiteto, não exigências desta entrega.

## Spec
- R-126 e R-131: `config/loader.py:139`, `:142` e `:276` validam por `normalizar_nome`, distinguem ausência de lista vazia e avisam ao invalidar a chave; testes em `tests/test_config_loader.py:558`, `:610` e `:637`. Os casos isolado e misto são exercitados também pela cadeia até o card em `tests/test_concurso_bot.py:3633`. A guarda independente está em `src/core/filtro_cargo.py:92` e `tests/test_filtro_cargo.py:166`.
- R-127–129 e R-133: `src/core/filtro_cargo.py:127` e `:136` usam nomes recebidos, `normalizar_nome`, palavras inteiras e nenhuma rede ou LLM; a tabela literal e os plurais estão em `tests/test_filtro_cargo.py:20`, `:67` e `:75`; o teste das fronteiras está em `tests/test_concurso_bot.py:3861`.
- R-130 e R-132: `src/core/bot.py:1225` aplica o filtro depois da elegibilidade e registra a recusa; `tests/test_concurso_bot.py:3334` e `:3380` exercitam motivo e cruzamentos. O retorno como NOVO tem os dois ramos testados em `:3438` e `:3484`, conforme delimitação expressa pelo arquiteto.
- R-125: os dois cards usam os cargos aceitos e preservam o texto anterior quando sem filtro ou sem cargo (`src/core/bot.py:1312`, `:1372`); os testes por igualdade estão em `tests/test_concurso_bot.py:3699`, `:3749`, `:3824` e `:3839`. `.env.example:126` e `:155` descreve padrão e exemplo. A lista de cargos do concurso ausente ou vazia passa, conforme decisão registrada do arquiteto. A dependência T-037 é ancestral de HEAD.
- O predicado aceita acentos que `normalizar_nome` reduz a letras ASCII; caracteres que normalizam integralmente a vazio são recusados. A normalização parcial segue a função expressamente exigida pela SPEC-005:109. Não encontrei conflito que impeça o aceite.

## Prova
- Primeiro `test:` (`c31e853`): `python -m pytest -q tests/test_filtro_cargo.py` no worktree destacado → 17 failed por `NotImplementedError` do esqueleto, sem erro de coleta. Em `0d5c2f7`, seleção `-k "item_que_normaliza_vazio or lista_que_tinha_item or cargos_aceitos_sem_palavra or card_de_atualizacao_sem_filtro"` → 7 failed, 3 passed, 883 deselected: falhas por asserção e três guardas verdes.
- Mutações isoladas no HEAD destacado, com `git diff --stat` confirmando cada alteração antes do teste: substring → 4 failed, 1 passed nos cinco pares; padrão recusa → 1 failed; lista vazia como ausência → 1 failed; config inválida como lista vazia → 10 failed; retorno ao predicado Unicode antigo do loader → 3 failed; remoção da guarda do módulo → 1 failed; texto extra no card de atualização → 3 failed. Cada teste executado foi o teste público correspondente. Não repeti mutações de todos os demais itens de aceite: o ticket limita a cobertura obrigatória aos quatro mutantes e às verificações adicionais acima. Não identifiquei mutante sobrevivente entre os executados.
- Os testes examinados usam exemplos literais e as costuras previstas. Os dublês do bot são a exceção expressamente aceita pelo dono; a prova não pretende reabrir essa decisão.

## Padrões
- Diff conferido com `kanban/REGRAS.md`, glossário e ADRs pertinentes. Nenhuma dependência ou arquivo fora do escopo foi acrescentado. O import compartilhado da normalização foi aceito pelo arquiteto; não identifiquei ciclo no módulo importado.
- Ressalva de processo descrita acima; sem sugestão de ticket de código adicional por ela. Os worktrees de prova foram removidos e o estado do worktree do ticket permaneceu inalterado, exceto por este relatório ignorado em `.esteira/`.
