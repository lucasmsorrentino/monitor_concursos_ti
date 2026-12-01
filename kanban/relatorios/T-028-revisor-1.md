REPROVADO
Esteira: revisor · codex (gpt-6.2-sol) · nível G- · esforço high · 2026-12-01 16:49 → 2026-12-01 17:02 (14 min)
Resumo: Revisei o T-028 na ponta `03a0e4a` contra a base `37b20fd`. A suíte passou com 744 testes, e as duas mutações históricas da nulidade foram detectadas.
A fusão emite um log de sucesso mesmo quando a escrita é revertida. Também reproduzi três lacunas de teste na busca por nome, no motivo do log e na nulidade das chaves durante a fusão.
Arquivos: `CLAUDE.md`, `docs/adr/0005-identidade-do-concurso.md`, `src/database/manager.py`, `tests/test_database_manager.py` e `tests/test_concurso_bot.py` **(fora do toca, autorizado)**.
Commits:
1. `a829301` docs: a regra de nome e de fusao como tabela de decisao enumerada na ADR-0005
2. `cca0084` test: a URL-indice do Gran com uma definicao so, e o passo por nome da ordem sem pci_id em ASCII
3. `87d0ae7` test: cada linha da tabela de nome e de fusao, o invariante e os defeitos da migracao
4. `4bc48b4` feat: o nome da linha casada segue a tabela de decisao, e a fusao volta onde a identidade ja dizia que e o mesmo concurso
5. `03a0e4a` docs: a regra de nome pela tabela da ADR-0005 no CLAUDE.md, na docstring do modulo e no comentario do indice

Testes: `& "C:/Users/Lucas/Documents/automation/monitor_concursos/.venv/Scripts/python.exe" -m pytest -q -rs` → base 706 passed / 0 failed / 0 skipped · ponta 744 passed / 0 failed / 0 skipped. Na base acrescentei `--tb=short`.
Testes que nascem verdes: L00–L02, L07–L12, L16, L18, L20, L22–L28, o invariante e a guarda de nulidade. Essas 21 guardas preservam comportamento do R-99 ou da identidade já entregue. O `cca0084` e os ajustes aos cenários ainda conservadores também ficaram verdes antes do `feat:`.
Desvios e riscos: O teste ASCII continua podendo passar pela busca por entidade. Os testes do log aceitam um motivo incorreto. Os testes da fusão aceitam uma mutação que apaga um edital cuja chave difere apenas por um espaço. O primeiro `docs:` foi exigido pelo R-100. O `test:` de `cca0084` nasceu verde.
Pendências: T-027 (proteção contra outro escritor, R-98) e T-023 (reparo de linhas já colididas). A atualização do trecho do README sobre a fusão e a revisão da redação dos R-99/R-100 ficam com a manutenção documental. A autorização humana para integrar o nível G segue como condição da integração descrita em `.esteira/revisor.md:403`.

## Spec

**Exigência 1 — Registre a fusão concluída após o commit.** A SPEC-003 define o log como parte do resultado de cada linha (`docs/specs/SPEC-003-identidade-do-concurso-e-cota-da-llm.md:177`). A ADR-0005 prevê INFO por linha fundida e retorno integral em caso de falha (`docs/adr/0005-identidade-do-concurso.md:119` e `:199`). Em `src/database/manager.py:830`, o INFO sai antes do UPDATE final e do commit (`:651` e `:678`). Reproduzi pelo `atualizar_concurso`, em banco temporário com o gatilho do cenário de rollback. O log anunciou `Fundido id=2 ('IFSP') em id=1`, depois emitiu `COLISAO DE IDENTIDADE`. A chamada retornou `0`, as duas linhas continuaram legíveis e o nome da casada seguiu `IFSP - SP`. Emita `Fundido` depois de `commit()` e amplie `test_colisao_na_escrita_deixa_as_duas_linhas_como_estavam` (`tests/test_database_manager.py:983`) para capturar INFO e exigir ausência de anúncio de fusão revertida, preservando as asserções de erro e de rollback.

- **Tabela e escopo dos estados.** `a829301` contém a tabela antes dos testes e do código. As linhas L00–L28 particionam a pré-condição, os dois casos sem ocupante, os dez pares com um ocupante e os conjuntos possíveis com vários ocupantes (`docs/adr/0005-identidade-do-concurso.md:87` e `:124`). A cardinalidade refina os três eixos do R-100 (`docs/specs/SPEC-003-identidade-do-concurso-e-cota-da-llm.md:177`, `.esteira/revisor.md:284`). A chave efetiva mantém a chave de M quando o item chega sem uma e impede fusão de editais com chaves discordantes, como orienta a ADR (`:80`) e exige a identidade (SPEC-003 `:134` e `:140`). O código usa a consulta da área com `COLLATE NOCASE`, o mapa de chaves e entidade, e o veto pelo conjunto de chaves (`src/database/manager.py:749`–`:776`). Cada linha tem um ID em `test_linha_da_tabela_de_nome` (`tests/test_database_manager.py:1335` e `:1425`).
- **Invariante e deleção.** `test_invariante_nunca_devolve_nome_novo_com_conflito_nao_fundido` percorre os 29 casos da tabela e 320 casos gerados, verifica sobrevivência pela interface e confere a estrela quando a linha some (`tests/test_database_manager.py:1397` e `:1463`). O único DELETE novo é executado com as linhas devolvidas pela decisão (`src/database/manager.py:640`, `:776` e `:813`). A mutação que funde só a primeira linha derrubou o invariante e o caso específico de múltiplos conflitos.
- **Preservação.** A prioridade `seguindo > ignorado > ativo`, a fase acumulada e o preenchimento de lacunas pela primeira fundida em ordem de ID estão em `src/database/manager.py:787` e nos testes das linhas `1565` e `1593`. A chave final segue no mesmo UPDATE do nome (`src/database/manager.py:643` e `:651`), com prova pelo cenário das três linhas e pela mutação de escrita separada. Conforme a precedência expressa na ADR (`docs/adr/0005-identidade-do-concurso.md:187`), os campos do item são aplicados depois. Medi que um item com fase `previsto` substitui a fase `inscricoes_encerradas` herdada da fundida. O UPDATE que sucedia o antigo `_fundir` já dava essa precedência ao item (`d871bbe^`).
- **Identidade e documentação.** A busca continua usando menor `id` em cada passo e o diff preserva a busca, a migração e o DDL do índice (`src/database/manager.py:122`, `:368` e `:457`; `tests/test_database_manager.py:1828` e `:1854`). A nulidade na escrita e na decisão usa o mesmo normalizador (`src/database/manager.py:138`, `:631` e `:761`). A guarda do parecer 5 sobre o nome de outro órgão passou sem mudança (`tests/test_database_manager.py:1239`, L12). O `CLAUDE.md:183` remete à ADR sem reproduzir a tabela.
- **Ajustes autorizados.** O R-99 temporário (`docs/specs/SPEC-003-identidade-do-concurso-e-cota-da-llm.md:169`) prevalece sobre a vedação literal do ticket (`.esteira/revisor.md:321`, com decisão em `:405`). Os quatro casos retirados afirmavam ausência de fusão no R-99 e agora correspondem a L03, L13, L06 e L05. Os outros casos do teste permaneceram (`tests/test_database_manager.py:1198`). Em `tests/test_concurso_bot.py:1472`, a mudança fora do `toca` se limita às duas chaves plantadas e à docstring, com autorização em `.esteira/revisor.md:407`. As asserções do alerta permanecem.

## Prova

**Exigência 2 — Separe a busca por nome da busca por entidade no teste de regressão.** A parte ASCII de `test_item_sem_pci_id_mantem_a_ordem_de_hoje` (`tests/test_database_manager.py:740`) usa uma só linha apta, então ambas as buscas devolvem o mesmo ID. Removi `COLLATE NOCASE` apenas da busca por nome e o teste passou. Em banco temporário criado pelas APIs públicas, gravei `IFSP` primeiro (ID 1, chave `296044`) e `IFSP - SP` depois (ID 2, chave `296538`). Buscar `ifsp - sp` sem chave retornou 2 na ponta e 1 com a mutação. Inclua esse competidor e exija o ID 2 para o passo por nome, conservando a cobertura dos passos por link e entidade. Isso fecha a segunda ressalva do parecer 6 e prova R-82 (SPEC-003 `:138`). A primeira ressalva foi atendida, com uma única definição de `URL_INDICE_GRAN` (`tests/test_database_manager.py:1087`).

**Exigência 3 — Confira o resultado do log por linha da tabela.** Em `tests/test_database_manager.py:1450`–`:1461`, o oráculo cobre a quantidade e os nomes, mas o motivo descrito pela ADR (`docs/adr/0005-identidade-do-concurso.md:119`–`:156`) pode estar errado. Forçar `outro orgao` em toda colisão manteve 285 testes verdes. Acrescente ao oráculo literal de cada cenário o motivo e confira os identificadores e o nível do log. L07 deve exigir `outro edital do mesmo orgao`, L16 ou L20 devem exigir `as linhas em conflito sao editais distintos entre si` e L12 deve exigir `outro orgao`. Nas fusões, confira o INFO com o ID específico da fundida e o da casada.

**Exigência 4 — Cubra a nulidade na decisão de fusão.** As duas mutações históricas foram detectadas, mas aplicar `strip()` só às chaves dos ocupantes em `src/database/manager.py:765` e `:770` manteve os mesmos 285 testes verdes. Reproduzi pela interface: gravei `IFSP - SP` com chave `"296538"` e `IFSP` com chave `"296538 "`, depois atualizei o primeiro para `IFSP` pela chave dele. A ponta preservou os dois IDs e o nome `IFSP - SP`. A mutação renomeou a casada e apagou o segundo edital. Acrescente o cenário a L07 em `tests/test_database_manager.py:1350`, com a leitura das duas chaves e seus IDs após a atualização. A ADR-0005 exige que o espaço componha a chave (`:42`–`:47` e `:85`).

**Contagens próprias e alegadas.** Usei Windows, Python 3.12.9 do executável indicado, sem marcadores nem variáveis de ambiente adicionais. Nas linhas abaixo, os argumentos seguem `-m pytest`. Base e commits de teste rodaram em worktrees destacados.

| Revisão | Argumentos usados | Medida do revisor | Alegação do implementador |
| --- | --- | --- | --- |
| Base `37b20fd` | `-q -rs --tb=short` | `706 passed in 161.56s` | `706 passed in 66.69s` |
| Primeiro `test:` `cca0084` | `-q -rs --tb=short` | `706 passed in 161.88s` | Registrou só o módulo |
| `cca0084`, módulo | `-q -rs tests/test_database_manager.py` | `85 passed in 3.46s` | `85 passed in 1.36s` |
| Segundo `test:` `87d0ae7` | `-q -rs --tb=short` | `21 failed, 723 passed in 173.58s` | `21 failed, 723 passed in 65.42s` |
| Ponta `03a0e4a` | `-q -rs` | `744 passed in 171.36s` | `744 passed in 66.28s` |
| Coleta da ponta | `--collect-only -q` | `744 tests collected in 2.00s` | `744 tests collected in 1.35s` |

A conta fecha em 706 + 42 − 4 = 744. Nenhuma execução acima reportou testes pulados. O vermelho de `87d0ae7` veio de asserções em L03–L06, L13–L15, L17, L19, L21, na fusão de todos os conflitos, no cenário do mesmo UPDATE, nos sete casos de estado e nos dois de fase. Os testes escrevem e leem pela interface pública em SQLite real temporário. O SQL de fixture prepara estados legados. Os valores esperados do nome, da chave e da sobrevivência são literais independentes da decisão do código.

**Mutações medidas.** Worktree destacado na ponta, cada diff conferido e restaurado. Comando comum `-m pytest -q -p no:cacheprovider --tb=no -rf`, com a seleção abaixo.

| Mudança | Seleção e resultado próprios | Testes que detectaram a mudança |
| --- | --- | --- |
| M1 — `COALESCE(TRIM(pci_id), '')` no índice | Banco · `2 failed, 121 passed in 18.36s` | `test_chave_com_espaco_no_fim_e_outro_edital_na_unicidade` e `test_nulidade_do_pci_id_sobrevive_as_duas_mutacoes_do_parecer_5` |
| M2 — `TRIM` só no filtro SQL por nome | Banco · `2 failed, 121 passed in 11.05s` | `test_pci_id_legado_nao_vazio_recusa_outro_pci_id_nos_tres_fallbacks[nome]` e `test_nulidade_do_pci_id_sobrevive_as_duas_mutacoes_do_parecer_5` |
| M3 — motivo do log fixado em `outro orgao` | Banco e bot · `285 passed in 27.01s` | Nenhum na seleção |
| M4 — busca por nome exige a mesma caixa | `test_item_sem_pci_id_mantem_a_ordem_de_hoje` · `1 passed in 0.23s` | Nenhum na seleção |
| M5 — funde só a primeira linha | Banco · `11 failed, 112 passed in 4.07s` | L13, L14, L15, L17, L19 e L21, invariante, fusão de todos os conflitos, um caso de estado e os dois de fase |
| M6 — grava a chave herdada antes do nome | Banco · `1 failed, 122 passed in 10.02s` | `test_nome_e_chave_finais_no_mesmo_update` |
| M7 — retira espaços só na decisão de fusão | Banco e bot · `285 passed in 21.86s` | Nenhum na seleção |

M1, M2, M5 e M6 confirmaram os resultados equivalentes do implementador. «Banco» e «bot» correspondem a `tests/test_database_manager.py` e `tests/test_concurso_bot.py`. As reproduções de rollback e de fase, e as comparações antes e depois de M4 e M7, usaram o mesmo Python com `-u -`, em bancos temporários em arquivo e chamadas às APIs públicas.

## Padrões

- Conferi `kanban/REGRAS.md`, o glossário e a ADR-0005. O diff mantém o vocabulário da identidade e da estrela, usa a biblioteca padrão e reaproveita `fase_mais_avancada`. O caminho de rollback continua emitindo o erro nomeado. A exigência 1 trata do anúncio de sucesso que contradiz esse erro.
- **Ressalva de processo.** A abertura com `docs:` atende ao R-100. O `cca0084` é a guarda que nasceu verde. O `03a0e4a` separa a atualização da documentação do módulo e da ADR do commit de implementação. O `test:` verde fica como desvio de processo para a retrospectiva.
- **Ressalva de redação.** A docstring do módulo (`src/database/manager.py:67`) resume a troca como se houvesse sempre uma fusão. A troca para nome livre está nas linhas L01/L02 da ADR. O resumo do `CLAUDE.md:183` omite o veto de L16/L20 quando as chaves dos ocupantes discordam entre si. Ao corrigir esses trechos, mantenha a ADR como referência.
- Lint sem configuração no repo. `git diff --check 37b20fd..HEAD` saiu limpo. As worktrees destacadas foram removidas e a branch do ticket permaneceu limpa. A revisão escreveu este relatório.

