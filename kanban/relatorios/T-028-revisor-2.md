REPROVADO
Esteira: revisor · codex (gpt-6.2-sol) · nível G- · esforço high · 2026-12-01 19:16 → 2026-12-01 19:26 (11 min)
Resumo: Revisei o T-028 na ponta `89be9ca` contra a base de integração `37b20fd`. A suíte passou com 753 testes.
Em banco temporário, a ponta fundiu `Concurso TRF_6` e `Concurso TRF_2`. Três mutações também passaram pela suíte inteira e demonstraram lacunas de prova na guarda numérica e no anúncio de fusão.

Arquivos: `CLAUDE.md`, `docs/adr/0005-identidade-do-concurso.md`, `src/database/manager.py`, `tests/test_database_manager.py` e `tests/test_concurso_bot.py` **(fora do toca, autorizado em .esteira/revisor.md:424)**. O diff muda duas linhas de dados e a docstring desse último teste. As asserções foram preservadas.

Commits:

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

Testes: `& 'C:/Users/Lucas/Documents/automation/monitor_concursos/.venv/Scripts/python.exe' -m pytest -q` → base `706 passed in 123.95s` · ponta `753 passed in 125.35s`. Zero falhas e zero pulados nas duas. A base da segunda volta, `03a0e4a`, deu `744 passed in 124.70s` com `-q -rs`.

Testes que nascem verdes: o ajuste em ASCII de `cca0084`, reforçado com competidor em `f73f4d6`, detecta a perda de `COLLATE NOCASE` na busca. A guarda da chave com espaço detecta a normalização indevida na fusão. O oráculo de log reforçado detecta o motivo fixo. L30 exercita o nome livre e o invariante já passava sob R-99, mas detecta a fusão parcial. Os resultados das mutações estão em **Prova**.

Desvios e riscos: a seleção do nome pode apagar um edital de outro tribunal quando os números vêm após `_`. O verde atual admite tanto uma fusão proibida em L29 quanto um veto mais amplo do que o aprovado. O teste de rollback existente exercita a falha no `UPDATE` final.

Pendências: T-023 para reparar linhas já colididas, T-027 para concorrência e T-035 para a heurística de identidade. O ticket de letra G exige a autorização escrita do dono para integrar, conforme `.esteira/revisor.md:420`.

## Spec

**Exigência 1. Tratar o sublinhado como separador de número.** A definição de número isolado em `docs/adr/0005-identidade-do-concurso.md:92`–`99` exclui vizinhos que sejam letras ou dígitos. L29 exige manter o nome atual, preservar as linhas e registrar o veto. Em `src/database/manager.py:177`–`184`, `\w` também inclui `_`, portanto a guarda perde os dois números. Plantei duas linhas sem chave em TI, id 1 `Concurso TRF_6` e id 2 `Concurso TRF_2`, cada uma com seu link. A atualização com o nome da segunda pelo link da primeira devolveu 1, renomeou a primeira para `Concurso TRF_2`, apagou a id 2 e anunciou `Fundido id=2`. Em worktree descartável, aceitando `_` como separador, ambas sobreviveram com os nomes originais e saiu `COLISAO DE NOME` com `Motivo: numero distinto no nome.`. Corrija a fronteira em `src/database/manager.py:179` e acrescente à prova de L29 um cenário pela API pública que exija os dois ids, nomes e chaves originais, o WARNING e ausência de `Fundido`.

Conferência dos demais critérios:

- **Tabela primeiro e espaço de estados.** `a829301` e `37d191d` alteram apenas a ADR e antecedem os respectivos testes e código. L00–L30 enumeram os casos simples, os conjuntos possíveis de chaves com múltiplos conflitos e o veto numérico, com nome, sobrevivência e log em cada linha. Cada linha aponta para um caso coletado em `tests/test_database_manager.py:1455`. Os seis pares ordenados dos três TRF de produção têm os ids e as chaves nulas exigidos (`:1570`–`1598`).
- **Invariante e preservação.** O teste em `tests/test_database_manager.py:1506` usa a tabela e os cenários gerados para verificar o nome, a sobrevivência e a estrela. A prioridade do estado e a conservação de fase, prazo, link e fonte são exercitadas em `:1656`–`1718`. A adoção da chave aparece em L05/L15/L19 e no teste das três linhas (`:1626`). A escrita agrega o nome e a chave no mesmo `UPDATE` (`src/database/manager.py:686`–`720`), e o único `DELETE` novo recebe as linhas aprovadas pela decisão (`:825`–`827`, `:865`–`867`).
- **Identidade e nulidade.** O desempate por `ORDER BY id` e os fallbacks permanecem conforme a ADR (`docs/adr/0005-identidade-do-concurso.md:32`–`46`, `src/database/manager.py:497`–`570`). Os testes de desempate estão em `tests/test_database_manager.py:1909`. O critério de chave mantém `NULL` e `''` como ausência e conserva espaços na busca, no índice e na fusão. A mutação de cada caminho foi detectada. `URL_INDICE_GRAN` tem uma definição, em `:1099`. A consulta em ASCII com competidor prova a precedência da busca por nome (`:740`–`763`). O caso do parecer 5 segue verde (`:1251`).
- **Escopo e transição do R-99.** As três dependências T-020, T-026 e T-033 são ancestrais de `HEAD`. A busca de identidade, o esquema e o alerta mantêm a lógica da base. Os quatro casos removidos afirmavam a proibição de fundir do R-99, cujo prazo acaba no R-100 (`SPEC-003:169`–`185`, decisão em `.esteira/revisor.md:422`). Seus estados constam de L03, L13, L06 e L05. O diff fora do toca preserva o cenário de colisão resolvida. `CLAUDE.md:183` aponta para a ADR e resume a regra. A guarda fica no manager e a alteração de `mesma_entidade` segue no T-035.

## Prova

Windows, Python da venv indicada, sem marcadores nem variáveis extras. Suítes e coleta em worktrees destacados. As durações de execução abaixo foram medidas em paralelo.

| Revisão | Implementador | Revisão independente | `-m pytest --collect-only -q` |
| --- | --- | --- | --- |
| Base de integração `37b20fd` | Base do relatório da volta 2 é `03a0e4a` | `706 passed in 123.95s` | `706 tests collected in 2.73s` |
| Base da volta 2 `03a0e4a` | `744 passed in 103.92s` | `744 passed in 124.70s` | `744 tests collected in 2.87s` |
| Ponta `89be9ca` | `753 passed in 94.52s` | `753 passed in 125.35s` | `753 tests collected in 7.61s` |

A comparação dos ids coletados fecha em 706 + 42 − 4 = 744, e 744 + 9 = 753. Os nove casos novos da volta 2 são chave com espaço, L29, L30 e os seis pares de TRF.

**TDD G−.** Medi cada commit `test:`, com `-m pytest -q` e as seleções abaixo. `B` é `tests/test_database_manager.py` e `C` é `tests/test_concurso_bot.py`.

| Commit | Seleção | Saída e motivo |
| --- | --- | --- |
| `cca0084` | `B -k test_item_sem_pci_id_mantem_a_ordem_de_hoje` | `1 passed, 84 deselected`. Guarda em commit próprio, acompanhada da remoção da constante duplicada. |
| `87d0ae7` | `B C --tb=short` | `21 failed, 264 passed`. O R-99 deixou o nome antigo em casos de fusão, como L03/L05, e o estado e os campos esperados ficaram nas linhas que deveriam fundir. |
| `f73f4d6` | `B -k 'colisao_na_escrita_deixa_as_duas_linhas_como_estavam or item_sem_pci_id_mantem_a_ordem_de_hoje or chave_que_difere_so_por_espaco'` | `1 failed, 2 passed, 121 deselected`. A nova asserção registrou o anúncio da fusão revertida. |
| `41e10ad` | `B` | `7 failed, 125 passed`. L29 e os seis pares falharam por renomeação ou por desaparecimento de linha. |

**Mutações.** Conferi cada alteração com `git diff` em worktree destacado de `89be9ca`. Comando comum `-m pytest -q -p no:cacheprovider --tb=no -rf` seguido de `B` nos ensaios do módulo. Executei os dois ensaios selecionados com `--tb=short` no lugar de `--tb=no`.

| Alteração | Saída | Evidência |
| --- | --- | --- |
| `COALESCE(TRIM(pci_id), '')` no índice | `2 failed, 130 passed` | `test_nulidade_do_pci_id_sobrevive_as_duas_mutacoes_do_parecer_5` e `test_chave_com_espaco_no_fim_e_outro_edital_na_unicidade` |
| `TRIM` só no filtro SQL da busca por nome | `2 failed, 130 passed` | `test_nulidade_do_pci_id_sobrevive_as_duas_mutacoes_do_parecer_5` e `test_pci_id_legado_nao_vazio_recusa_outro_pci_id_nos_tres_fallbacks[nome]` |
| `strip()` nas chaves das linhas em conflito | `1 failed, 131 passed` | `test_chave_que_difere_so_por_espaco_e_outro_edital_na_fusao` |
| Retirar `COLLATE NOCASE` só do passo de busca por nome | `2 failed, 130 passed` | `test_item_sem_pci_id_mantem_a_ordem_de_hoje` e `test_nome_em_conflito_so_de_caixa_tambem_mantem_o_nome_atual` |
| Fixar o texto do motivo em `outro orgao` | `12 failed, 120 passed` | L07/L16/L18/L20/L22/L29 e os seis pares de TRF |
| Tratar números distintos como mesmo órgão | `7 failed, 125 passed` | L29 e os seis pares de `test_numero_que_distingue_orgao_veta_a_fusao_dos_tres_trf` |
| Mover `Fundido` para antes do `UPDATE` final | `1 failed, 131 passed` | `test_colisao_na_escrita_deixa_as_duas_linhas_como_estavam` |
| Ignorar chaves divergentes entre ocupantes com k nula | `2 failed, 130 passed` | L16 e L20 |
| Fundir apenas a última linha antes de renomear (`-k 'invariante_nunca_devolve_nome_novo or funde_todos_os_conflitos'`) | `2 failed, 130 deselected` | O teste do invariante encontrou id 2 ao lado do nome novo, e `test_funde_todos_os_conflitos_nao_um_so` detectou colisão de identidade. |
| Gravar a chave antes do nome (`-k nome_e_chave_finais_no_mesmo_update`) | `1 failed, 131 deselected` | `test_nome_e_chave_finais_no_mesmo_update` recebeu 0 pela violação do índice. |

**Exigência 2. Provar a fronteira do commit em `tests/test_database_manager.py:992`.** Mover o log para depois do `UPDATE` final e antes de `commit()` deixou a suíte completa verde (`753 passed in 133.15s`, comando comum sem seleção). Reproduzi a diferença com um gatilho em SQLite temporário que insere uma referência inválida com chave estrangeira diferida. O `UPDATE` termina e o commit falha. Pela API, tanto a ponta quanto o mutante devolvem 0, preservam as duas linhas e registram o erro. O mutante também anuncia `Fundido`. Acrescente um caso que force a falha no commit e exija o erro, o rollback completo e ausência de INFO de fusão.

**Exigência 3. Provar os dois limites da guarda numérica em `tests/test_database_manager.py:1455` e `:1570`.**

- **Número em um só nome.** Comparar os conjuntos sem exigir que os dois sejam preenchidos deixou a suíte completa verde (`753 passed in 133.20s`). Com `Concurso TRF` e `Concurso TRF 2`, ambos sem chave, a ponta funde e o mutante veta. Acrescente à prova de L03 esse par pela API pública, exigindo a sobrevivência da linha casada com o nome novo, a fusão da ocupante e o INFO correspondente, conforme `docs/adr/0005-identidade-do-concurso.md:94`–`99`.
- **Números distintos com chave só no item.** Trocar apenas a célula `(_SO_ITEM, _NUMERO_NO_NOME)` em `src/database/manager.py:214` por permissão de fusão deixou a suíte completa verde (`753 passed in 133.14s`). Com `Concurso TRF 6` e `Concurso TRF 2` sem chave no banco e item com `296538` pelo link da primeira, a ponta preserva as duas linhas e o mutante apaga a segunda. Acrescente o caso à prova de L29, exigindo veto, os dois ids, o nome original e a nova chave na linha casada, a chave nula na ocupante e o WARNING com motivo numérico.

## Padrões

- Lint sem configuração. `git diff --check 37b20fd..HEAD` e `git diff --check 03a0e4a..HEAD` saíram limpos. O diff reaproveita SQLite e a comparação de fases existente, segue o vocabulário do projeto e mantém as mudanças de lógica separadas dos commits de documentação.
- A explicação da guarda em `src/database/manager.py:168`–`172` e `docs/adr/0005-identidade-do-concurso.md:185`–`187` atribui o caso a tokens de letras. Ao ajustar a guarda, corrija a explicação para o filtro de tokens com menos de dois caracteres em `src/utils/text.py:77`–`82`, conforme R-105 em `main:docs/specs/SPEC-003-identidade-do-concurso-e-cota-da-llm.md:274`. Conferi a decisão sobre ordinais (`.esteira/revisor.md:432`): `TRF 2ª Região` e `TRF 6ª Região` geram `2a` e `6a`, e `mesma_entidade` devolve `False`.
- Removi os worktrees temporários. O estado Git do ticket coincide com o inicial, e este relatório está em `.esteira/`, ignorado pelo Git.
