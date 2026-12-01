APROVADO COM RESSALVAS
Esteira: revisor · codex (gpt-6.2-sol) · nível G- · esforço high · 2026-12-01 19:54 → 2026-12-01 20:03 (10 min)
Resumo: A quarta rodada do T-028 fecha os três casos do parecer anterior na ponta `93d9290`, com dois casos de fusão em L03 e um veto em L29.
Cada uma das três mutações fez falhar o teste correspondente. A que reduz o limite a dois dígitos voltou a apagar o id 2 no banco de teste. A suíte da ponta passou com 772 testes.
Arquivos: `CLAUDE.md`, `docs/adr/0005-identidade-do-concurso.md`, `src/database/manager.py`, `tests/test_database_manager.py` e `tests/test_concurso_bot.py` (fora do `toca`, autorizado em `.esteira/revisor.md:454`). A volta 4 toca somente a ADR e os testes do banco.
Commits: 20 entre a base de integração `37b20fd` e a ponta `93d9290`, listados em ordem em **Prova**. Na volta 4, `971c2bf` (`test:`) e `93d9290` (`docs:`).
Testes: `python -m pytest -q -p no:cacheprovider -rs` → base de integração `706 passed` · base da volta 4 `769 passed` · ponta `772 passed`. Zero falhas e zero pulados em cada medida. Lint sem configuração.
Testes que nascem verdes: os três casos de `971c2bf`, guardas sobre comportamento já implementado. Os commits históricos também continham guardas verdes, identificadas em **Prova**.
Desvios e riscos: guardas verdes no histórico de TDD e um cenário duplicado de L29. A prova por mutação confirma o valor das guardas da volta 4. O desvio do `toca` e a transição dos quatro casos do R-99 têm autorização expressa.
Pendências: a integração de letra G aguarda a autorização datada do dono no corpo do ticket (`.esteira/revisor.md:450`, `esteira.json:265`). T-023 trata das linhas já colididas, T-027 da concorrência e T-035 da heurística de entidade. A consolidação do cenário duplicado é uma sugestão em **Padrões**.

## Spec

A ADR-0005 define números de 1 a 3 dígitos após a normalização de entidade e compara os conjuntos pelo valor (`docs/adr/0005-identidade-do-concurso.md:92`, `:97`). O código aplica a definição em `src/database/manager.py:179` e `:193`. O diff `f1e9d0d..93d9290` acrescenta os três casos e registra o teste novo na coluna de L29. Os testes plantam os ids 1 e 2 em TI, ambos sem `pci_id` e com links distintos, atualizam pelo link do id 1 e leem os resultados por `buscar_registro` (`tests/test_database_manager.py:1312`, `:1341`, `:1346`).

| Linha da ADR | Nome atual (id 1) | Nome novo (id 2) | Resultado exigido e provado | Onde |
| --- | --- | --- | --- | --- |
| L03 (`:144`) | `Concurso TRF 02` | `Concurso TRF 02 2` | Id 1 com o nome novo, id 2 ausente e um INFO `Fundido id=2 (...) em id=1`. `02` e `2` têm o mesmo valor. | `tests/test_database_manager.py:1718`, `:1735` |
| L03 (`:144`) | `Concurso TRF 2026` | `Concurso TRF 2 2026` | Id 1 com o nome novo, id 2 ausente e um INFO `Fundido id=2 (...) em id=1`. Só o nome novo tem número de órgão. | `tests/test_database_manager.py:1689`, `:1706` |
| L29 (`:170`) | `Concurso TRF 123` | `Concurso TRF 2 123` | Os dois ids, nomes e chaves originais, um WARNING de `COLISAO DE NOME` com `Motivo: numero distinto no nome.` e nenhum `Fundido`. | `tests/test_database_manager.py:1744`, `:1758` |

**Aceite preservado.** A SPEC-003 R-100 (`docs/specs/SPEC-003-identidade-do-concurso-e-cota-da-llm.md:177`) exige a tabela antes do código. `a829301`, primeiro commit da branch, altera somente a ADR. As 31 linhas L00–L30 têm testes nomeados (`docs/adr/0005-identidade-do-concurso.md:139`, `tests/test_database_manager.py:1456`). O teste do invariante usa as 31 linhas e 320 combinações geradas, verifica a ausência de conflitos ao trocar o nome e protege as estrelas e as linhas fora da fusão (`tests/test_database_manager.py:1427`, `:1506`, `docs/adr/0005-identidade-do-concurso.md:203`).

- **Fusão e escrita.** As provas de fusão de todos os conflitos, escrita conjunta de nome e chave, prioridade de `estado_usuario`, preservação de fase e preenchimento de campos estão em `tests/test_database_manager.py:1809`, `:1835`, `:1877` e `:1894`. O código faz a decisão, a fusão e o UPDATE em `src/database/manager.py:787`, `:843` e `:700`, conforme a ADR-0005 `:213` e `:225`. A falha do próprio `commit()` é exercitada com chave estrangeira diferida e exige erro nomeado, rollback e ausência de INFO de fusão (`tests/test_database_manager.py:1772`, `src/database/manager.py:727`, `:759`, ADR-0005 `:135`).
- **Identidade e nulidade.** O diff preserva a ordem e o desempate da busca. Os testes em `tests/test_database_manager.py:2128`, `:2140`, `:2154` e `:2170` conferem o menor id. O critério `NULL` ou vazio é compartilhado pela busca, escrita e fusão e corresponde ao índice (`src/database/manager.py:120`, `:142`, `:414`, `:817`, ADR-0005 `:80`). Os dois ajustes do parecer 6 do T-020 constam em `tests/test_database_manager.py:740` (nome ASCII com competidor por entidade) e `:1099` (definição única de `URL_INDICE_GRAN`). O caso do parecer 5 segue verde em `:1251`.
- **Veto numérico.** O veto mora em `src/database/manager.py:193`. Os três nomes reais de TRF e os cinco separadores, inclusive `_`, estão cobertos em `tests/test_database_manager.py:1573` e `:1601`, conforme ADR-0005 `:92` e `:191`. O histórico tem a definição na ADR antes do teste e do código para ambos os acréscimos (`37d191d` e `93f2ac4`). O `CLAUDE.md:183` aponta para a tabela.
- **Escopo e conflito de redação.** A proibição ampla de retirar testes em `.esteira/revisor.md:368` cede ao caráter transitório do R-99 (`docs/specs/SPEC-003-identidade-do-concurso-e-cota-da-llm.md:169`), conforme `.esteira/revisor.md:452`. A coleta comparada mostrou somente quatro remoções, todas de `test_nenhum_caminho_funde_ou_apaga_linha`: duas e três grafias sem chave (L03/L13), casada com chave e grafia sem chave (L06), e casada sem chave e grafia com chave (L05). A exceção de `tests/test_concurso_bot.py:1470` muda a docstring e dois dados de montagem, com asserções preservadas. O diff preserva a heurística de entidade, a lógica do bot, a migração e as dependências.

## Prova

`python` abaixo é `C:/Users/Lucas/Documents/automation/monitor_concursos/.venv/Scripts/python.exe`. Usei Windows, `PYTHONDONTWRITEBYTECODE=1`, sem `PYTEST_ADDOPTS`, sem seleção de marcadores e com cache do pytest desativado. `git merge-base main HEAD` retornou `37b20fd64661b7e217fa3b3d7831e745554b838b`. As branches de T-020, T-026 e T-033 são ancestrais de HEAD. Medi as duas bases em worktrees destacados.

| Ref | Revisor, `python -m pytest -q -p no:cacheprovider -rs` | Revisor, `python -m pytest --collect-only -q -p no:cacheprovider` | Implementador da volta 4 |
| --- | --- | --- | --- |
| `37b20fd`, base de integração | `706 passed in 100.78s (0:01:40)` | `706 tests collected in 2.42s` | Sem medida na volta 4 |
| `f1e9d0d`, base da volta 4 | `769 passed in 108.05s (0:01:48)` | `769 tests collected in 2.22s` | `769 passed in 82.05s` |
| `93d9290`, ponta | `772 passed in 102.15s (0:01:42)` | `772 tests collected in 1.78s` | `772 passed in 81.79s`, `772 tests collected in 1.54s` |

Zero falhas e zero pulados nas três suítes. A diferença de nós coletados dá `706 + 70 − 4 = 772` desde a base comum e `769 + 3 = 772` na volta 4. As contagens de base da volta e ponta conferem com o implementador.

**Mutações da volta 4.** Apliquei cada alteração separadamente a `src/database/manager.py:188`–`189` num worktree destacado de `93d9290` e conferi o diff com `git diff --unified=0`. Comando `python -m pytest -q -p no:cacheprovider --tb=short -rf tests/test_database_manager.py`. Na ponta original, `python -m pytest -q -p no:cacheprovider -rs tests/test_database_manager.py` devolveu `151 passed in 7.72s`, os mesmos 151 do implementador.

| Mutação | Saída do revisor | Implementador | Teste que falhou e efeito observado |
| --- | --- | --- | --- | --- |
| Trocar `int(palavra)` por `palavra` | `1 failed, 150 passed in 13.09s` | `1 failed, 150 passed` | `test_numero_igual_pelo_valor_continua_fundindo[Concurso TRF 02-Concurso TRF 02 2]`. Id 1 conservou o nome anterior, com veto numérico. |
| Retirar `and len(palavra) <= 3` | `1 failed, 150 passed in 12.25s` | `1 failed, 150 passed` | `test_numero_em_um_nome_so_continua_fundindo[Concurso TRF 2026-Concurso TRF 2 2026]`. Incluir o ano vetou a fusão. |
| Trocar `<= 3` por `<= 2` | `1 failed, 150 passed in 11.91s` | `1 failed, 150 passed` | `test_numero_de_tres_digitos_veta_a_fusao`. A consulta do id 2 voltou `None` e o log registrou `Fundido id=2 ('Concurso TRF 2 123') em id=1`. |

Os três casos falharam por asserções do comportamento. Os testes usam a costura pública no SQLite em arquivo, com valores esperados da ADR e verificação do log. As fixtures usam SQL para preparar dados legados e a falha em SQLite. A atualização e a leitura rodam pela API real.

**Vermelhos em nível G−.** Rodei cada `test:` em worktree destacado, com `python -m pytest -q -p no:cacheprovider -rs --tb=short -rf tests/test_database_manager.py -k <seleção>` (`--tb=no` na repetição de `87d0ae7` e `f73f4d6`). Em `971c2bf` passei os três identificadores completos de coleta da tabela acima como argumentos de teste, com `-q -p no:cacheprovider -rs`.

| Commit | Seleção | Saída | O que o teste expôs |
| --- | --- | --- | --- |
| `cca0084` | `item_sem_pci_id_mantem_a_ordem_de_hoje` | `1 passed, 84 deselected` | Guarda em ASCII. Na ponta, retirar `COLLATE NOCASE` da busca por nome a faz falhar. |
| `87d0ae7` | `TestTabelaDeNome or nulidade_do_pci_id_sobrevive` | `21 failed, 21 passed, 81 deselected` | R-99 mantinha o nome anterior em L03 e impedia as fusões e a preservação de campos onde previstas. |
| `f73f4d6` | `colisao_na_escrita_deixa_as_duas_linhas_como_estavam or item_sem_pci_id_mantem_a_ordem_de_hoje or chave_que_difere_so_por_espaco` | `1 failed, 2 passed, 121 deselected` | A falha no UPDATE deixava um INFO de fusão após o rollback. As duas outras provas nasceram verdes. |
| `41e10ad` | `TestTabelaDeNome` | `7 failed, 44 passed, 81 deselected` | L29 e os seis pares dos três TRF acusaram a fusão indevida. |
| `7c7eddf` | `qualquer_separador or chave_so_no_item or um_nome_so or igual_pelo_valor or commit_que_falha` | `1 failed, 10 passed, 132 deselected` | O caso `_` acusou o desaparecimento de `Concurso TRF_2`. Os demais separadores, limites simples, chave só no item e falha no commit nasceram verdes. |
| `f1e9d0d` | `numero_distinto_veta_a_fusao_com_qualquer_chave` | `5 passed, 143 deselected` | Guardas verdes nas cinco relações de chave. |
| `971c2bf` | Três nós novos da volta 4 | `3 passed in 0.27s` | Guardas verdes, com vermelho demonstrado pelas três mutações da volta. |

**Contraprovas do aceite preservado.** Apliquei cada alteração isoladamente em worktrees destacados de `93d9290`, com diff conferido, usando `python -m pytest -q -p no:cacheprovider --tb=no -rf tests/test_database_manager.py -k <seleção>`. Registrei abaixo o resultado da seleção e o caso relevante.

| Mutação | Seleção de `-k` | Saída | Caso que falhou |
| --- | --- | --- | --- |
| `TRIM` no índice | `nulidade_do_pci_id_sobrevive or chave_com_espaco_no_fim` | `2 failed, 149 deselected` | `test_nulidade_do_pci_id_sobrevive_as_duas_mutacoes_do_parecer_5` e `test_chave_com_espaco_no_fim_e_outro_edital_na_unicidade` |
| `TRIM` só no filtro por nome | `nulidade_do_pci_id_sobrevive or pci_id_legado_nao_vazio_recusa` | `2 failed, 2 passed, 147 deselected` | `test_nulidade_do_pci_id_sobrevive_as_duas_mutacoes_do_parecer_5` e `test_pci_id_legado_nao_vazio_recusa_outro_pci_id_nos_tres_fallbacks[nome]` |
| INFO depois do UPDATE e antes de `commit()` | `commit_que_falha` | `1 failed, 150 deselected` | `test_commit_que_falha_nao_anuncia_a_fusao` |
| Regex no nome cru | `qualquer_separador` | `1 failed, 4 passed, 146 deselected` | `test_numero_em_qualquer_separador_veta_a_fusao[_]` |
| Remover o veto numérico | `tres_trf` | `6 failed, 145 deselected` | Os seis casos de `test_numero_que_distingue_orgao_veta_a_fusao_dos_tres_trf` |
| Remover `COLLATE NOCASE` da busca por nome | `item_sem_pci_id_mantem_a_ordem_de_hoje` | `1 failed, 150 deselected` | `test_item_sem_pci_id_mantem_a_ordem_de_hoje` |
| Aplicar `strip()` às chaves das linhas em conflito | `chave_que_difere_so_por_espaco` | `1 failed, 150 deselected` | `test_chave_que_difere_so_por_espaco_e_outro_edital_na_fusao` |
| Permitir fusão nas células `nulas`, `iguais`, `so_conflito` ou `so_item` de L29, ou trocar o motivo em `diferentes` | `numero_distinto_veta_a_fusao_com_qualquer_chave` | `1 failed, 4 passed, 146 deselected` em cada uma das cinco execuções | `test_numero_distinto_veta_a_fusao_com_qualquer_chave`, no parâmetro correspondente a cada célula |
| Fundir só a primeira linha em conflito | `invariante or funde_todos` | `2 failed, 149 deselected` | `test_invariante_nunca_devolve_nome_novo_com_conflito_nao_fundido` e `test_funde_todos_os_conflitos_nao_um_so` |
| Vetar com número em um lado só | `numero_em_um_nome_so_continua_fundindo` | `3 failed, 148 deselected` | Os três casos de `test_numero_em_um_nome_so_continua_fundindo` |
| Vetar sempre que ambos os lados têm número | `numero_igual_pelo_valor_continua_fundindo` | `3 failed, 148 deselected` | Os três casos de `test_numero_igual_pelo_valor_continua_fundindo` |

**Commits** (`git log --reverse --format='%h %s' 37b20fd..93d9290`).

1. `a829301` docs: a regra de nome e de fusao como tabela de decisao enumerada na ADR-0005
2. `cca0084` test: a URL-indice do Gran com uma definicao so, e o passo por nome da ordem sem pci_id em ASCII
3. `87d0ae7` test: cada linha da tabela de nome e de fusao, o invariante e os defeitos da migracao
4. `4bc48b4` feat: o nome da linha casada segue a tabela de decisao, e a fusao volta onde a identidade ja dizia que e o mesmo concurso
5. `03a0e4a` docs: a regra de nome pela tabela da ADR-0005 no CLAUDE.md, na docstring do modulo e no comentario do indice
6. `37d191d` docs: o numero que distingue orgao vira eixo da tabela de nome, e a fusao so se anuncia depois do commit
7. `f73f4d6` test: fusao revertida nao se anuncia no log, a busca por nome tem competidor de entidade, e a chave com espaco veta a fusao
8. `1a08bd0` fix: a fusao so se anuncia no log depois do commit da escrita
9. `41e10ad` test: o numero que distingue orgao veta a fusao (L29, L30 e os tres TRF de producao), e o log de cada linha da tabela confere motivo, ids e nivel
10. `a53328a` feat: o numero que distingue orgao veta a fusao na tabela de nome
11. `89be9ca` docs: o veto do numero, o nome livre sem conflito e o veto das chaves entre si no CLAUDE.md e na docstring do modulo
12. `93f2ac4` docs: numero isolado se define pela mesma normalizacao da decisao de entidade, e a falha do proprio commit entra na regra do anuncio da fusao
13. `e743200` docs: o numero igual pelo valor continua fundindo, como prova da L03
14. `7c7eddf` test: o numero em qualquer separador veta a fusao, os dois limites da guarda numerica e a falha do proprio commit sem anuncio de fusao
15. `1bcf4fe` fix: os numeros da guarda saem da mesma normalizacao da decisao de entidade, e o sublinhado deixa de esconder o numero
16. `c92c0f9` docs: o numero isolado pela normalizacao da entidade e a falha do proprio commit no CLAUDE.md e na docstring do modulo
17. `bbaa59b` docs: a L29 se prova em cada relacao de chaves, nao so na chave do item
18. `f1e9d0d` test: o numero distinto veta a fusao em cada relacao de chaves do eixo 2
19. `971c2bf` test: o numero comparado pelo valor, o ano fora da guarda e o limite de tres digitos nos casos do parecer
20. `93d9290` docs: o limite de tres digitos da guarda numerica na coluna de testes da L29

## Padrões

- `git diff --check 37b20fd..HEAD` e `git diff --check f1e9d0d..HEAD` saíram limpos. O diff da volta 4 usa o vocabulário da ADR, o SQLite de teste existente e a API prevista no plano. Lint sem comando configurado.
- **Ressalva de processo.** O histórico tem guardas verdes e trechos fora da sequência genérica `test:` → `fix:`/`feat:` → `docs:` de `kanban/REGRAS.md:28`. A abertura pela ADR segue o R-100. A volta 4 entrega `test:` → `docs:` porque os três casos já passavam no código entregue. Cada guarda nova detectou a regressão correspondente. Registrar na retrospectiva.
- **Possível código duplicado.** `test_numero_distinto_veta_a_fusao_com_chave_so_no_item` (`tests/test_database_manager.py:1630`) repete a montagem de `so_item` (`:1654`). Sugestão de ticket **Consolidar as provas do veto numérico com chave só no item**, nível P−, `toca` `tests/test_database_manager.py` e `docs/adr/0005-identidade-do-concurso.md`. Concentrar as asserções no parâmetro `so_item` e atualizar a referência de L29.

Worktrees temporários removidos. Os arquivos versionados e o status da branch do ticket ficaram como no início. O único arquivo produzido no worktree do ticket foi este relatório.
