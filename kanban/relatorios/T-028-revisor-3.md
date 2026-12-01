REPROVADO
Esteira: revisor · codex (gpt-6.2-sol) · nível G- · esforço high · 2026-12-01 19:40 → 2026-12-01 19:50 (10 min)
Resumo: Revisei a volta 3 do T-028 na ponta `f1e9d0d`. A correção do sublinhado e a prova da falha do próprio commit passam.
A ponta implementa corretamente os três limites numéricos que exercitei. A prova ainda deixa passar três regressões da terceira exigência, inclusive uma que voltaria a apagar uma linha.
Arquivos: `CLAUDE.md`, `docs/adr/0005-identidade-do-concurso.md`, `src/database/manager.py`, `tests/test_database_manager.py` e `tests/test_concurso_bot.py` (fora do `toca`, autorizado em `.esteira/revisor.md:442`). A volta 3 toca apenas os quatro primeiros.
Commits: 18 na ordem listada em Prova, da base comum `37b20fd` à ponta `f1e9d0d`.
Testes: `python -m pytest -q -p no:cacheprovider -rs` → base de integração 706 passaram / 0 falharam / 0 pulados · base da volta 3 753 / 0 / 0 · ponta 769 / 0 / 0. Lint sem configuração.
Testes que nascem verdes: `cca0084` (busca por nome em ASCII); em `f73f4d6`, busca em ASCII com competidor e chave com espaço na fusão; em `7c7eddf`, quatro separadores, chave só no item, número em um nome só, números de mesma grafia numérica e falha do próprio commit; os cinco casos por relação de chaves em `f1e9d0d`. As guardas da volta 3 foram exercitadas pelas mutações abaixo.
Desvios e riscos: a suíte passa se a guarda comparar a grafia dos números, aceitar anos ou ignorar números de três dígitos. O histórico também termina num `test:` de guardas já verdes, uma ressalva de processo.
Pendências: fechar a prova da terceira exigência com os casos descritos abaixo. T-023 trata das linhas já colididas, T-027 da concorrência e T-035 da heurística de entidade. A integração de letra G aguarda autorização escrita do dono conforme `.esteira/revisor.md:438`.

## Spec

- **Exigência 1 atendida.** A ADR define o número isolado pela normalização usada por `tokens_nome` (`docs/adr/0005-identidade-do-concurso.md:92`, `src/utils/text.py:69` e `:77`). O commit `93f2ac4` fixa a definição antes de `7c7eddf` e `1bcf4fe`. `src/database/manager.py:179` aplica `normalizar_nome(nome).split()`. Em `tests/test_database_manager.py:1601`, o caso `_` e os quatro outros separadores exigem dois ids, nomes e chaves originais, o WARNING com motivo numérico e ausência de `Fundido`.
- **Exigência 2 atendida.** O teste em `tests/test_database_manager.py:1738` usa SQLite em arquivo com chave estrangeira diferida. O gatilho roda no `UPDATE` final, e a violação é recusada no commit. O teste exige retorno 0, erro `COLISAO DE IDENTIDADE` com a mensagem da chave estrangeira, ausência de `Fundido` e os registros restaurados. `src/database/manager.py:727` faz o commit antes do INFO e `:759` faz rollback no erro, conforme `docs/adr/0005-identidade-do-concurso.md:135`.
- **Exigência 3 incompleta.** L03 permite fundir com o mesmo número e quando só um nome tem número. L29 veta conjuntos numéricos distintos. A ADR manda comparar pelo valor e considerar de um a três dígitos (`docs/adr/0005-identidade-do-concurso.md:95`, `:144` e `:170`, e `.esteira/revisor.md:328` e `:354`). Os testes novos comprovam o veto nas cinco relações de chave e os casos simples de L03. Os dois cenários de número igual em `tests/test_database_manager.py:1712` dão a mesma grafia numérica dos dois lados. Três mutações em `src/database/manager.py:188`–`189` mudaram o resultado pela API e passaram pela suíte.

**Exigência para o próximo commit.** Acrescente a `tests/test_database_manager.py`, nas provas de L03 e L29, os casos abaixo pela mesma API. Plante os ids 1 e 2 na área TI, ambos sem `pci_id` e com links distintos. Atualize pelo link do id 1 com o nome do id 2. Use `buscar_registro` para conferir ids e nomes. Nas fusões, exija nome novo no id 1, ausência do id 2 e INFO `Fundido`. No veto, exija os dois registros originais, WARNING com `Motivo: numero distinto no nome.` e ausência de `Fundido`. Meça cada mutação novamente e registre o caso que falha.

| Linha | Nome atual (id 1) | Nome novo, já ocupado pelo id 2 | Resultado medido na ponta | Resultado medido com a mutação |
| --- | --- | --- | --- | --- |
| L03 | `Concurso TRF 02` | `Concurso TRF 02 2` | Funde no id 1. O zero inicial e o `2` dão o mesmo valor. | Comparar palavras em vez de inteiros veta a fusão e mantém os dois ids. |
| L03 | `Concurso TRF 2026` | `Concurso TRF 2 2026` | Funde no id 1. Excluído o ano, só o nome novo tem número isolado. | Aceitar quatro dígitos veta a fusão e mantém os dois ids. |
| L29 | `Concurso TRF 123` | `Concurso TRF 2 123` | Veta a fusão e mantém os dois ids. Os conjuntos são {123} e {2, 123}. | Limitar a dois dígitos renomeia o id 1 e apaga o id 2. |

O relatório do implementador descreve a rejeição de `TRF 02` contra `TRF 2` pelo casamento de entidade. O primeiro caso da tabela torna a comparação por valor observável mantendo `02` nos dois nomes. O token adicional `2` é descartado pela heurística (`src/utils/text.py:77`), e a guarda continua decidindo pela L03. Os três casos fecham a prova numérica desta volta com a heurística atual.

**Aceite preservado das voltas anteriores.** A SPEC-003, R-100 (`docs/specs/SPEC-003-identidade-do-concurso-e-cota-da-llm.md:177`), manda escrever a tabela primeiro. `a829301` foi o primeiro commit, e L00–L30 têm nomes de teste na ADR (`docs/adr/0005-identidade-do-concurso.md:141`), com execução em `tests/test_database_manager.py:1456`. O invariante é exercitado sobre as 31 linhas e 320 combinações adicionais em `:1427` e `:1506`. Os cenários verificam fusão de todos os conflitos, escrita de nome e chave no mesmo UPDATE, prioridade do estado do usuário e preservação da fase e dos campos (`:1775`, `:1801`, `:1843` e `:1860`, implementados em `src/database/manager.py:700`, `:787` e `:843`). O desempate por menor id e a interpretação única de nulidade continuam cobertos (`tests/test_database_manager.py:1895` e `:2084`). Os dois ajustes do parecer 6 estão em `:740` e `:1099`, e o caso do parecer 5 segue verde (`:1251`). O `CLAUDE.md:183` aponta para a ADR.

O requisito transitório R-99 da SPEC-003 (`docs/specs/SPEC-003-identidade-do-concurso-e-cota-da-llm.md:169`) explica a retirada dos quatro casos que proibiam toda fusão, apesar da redação original de `.esteira/revisor.md:356`. A decisão de `.esteira/revisor.md:440` resolve o conflito. A coleta confirmou que saíram somente duas e três grafias sem chave, casada com chave e ocupante sem chave, e casada sem chave com ocupante com chave. A tabela cobre esses estados em L03/L13, L06 e L05, respectivamente. O diff fora do `toca` troca duas chaves da montagem e a docstring do teste do bot, conforme autorizado, com asserções idênticas. O diff mantém `src/utils/text.py`, a ordem de busca e o esquema fora das alterações de comportamento desta volta.

## Prova

Usei `C:/Users/Lucas/Documents/automation/monitor_concursos/.venv/Scripts/python.exe` como `python`. Windows, sem filtro de marcador, sem `PYTEST_ADDOPTS`, com `PYTHONDONTWRITEBYTECODE=1` do ambiente e cache do pytest desativado pelo comando. `git merge-base main HEAD` retornou `37b20fd64661b7e217fa3b3d7831e745554b838b`. T-020, T-026 e T-033 são ancestrais de HEAD. Medi as bases em worktrees destacados.

| Ref | Saída de `python -m pytest -q -p no:cacheprovider -rs` | Saída de `python -m pytest --collect-only -q -p no:cacheprovider` | Implementador |
| --- | --- | --- | --- |
| `37b20fd`, base de integração | `706 passed in 99.87s (0:01:39)` | `706 tests collected in 2.04s` | Sem medida no relatório da volta 3 |
| `89be9ca`, volta 2 | `753 passed in 104.98s (0:01:44)` | `753 tests collected in 2.09s` | `753 passed in 97.03s` |
| `f1e9d0d`, ponta | `769 passed in 105.49s (0:01:45)` | `769 tests collected in 2.14s` | `769 passed in 78.90s`, `769 tests collected in 1.29s` |

Zero falhas e zero pulados nas três execuções. A coleta confirma `706 + 67 − 4 = 769` desde a base de integração e `753 + 16 = 769` nesta volta, sem remoções.

**TDD G−.** Rodei cada `test:` num worktree destacado com `python -m pytest -q -p no:cacheprovider -rs --tb=short -rf tests/test_database_manager.py` e a seleção abaixo. As falhas vieram de asserções do comportamento.

| Commit | Seleção de `-k` | Saída | Falha observada |
| --- | --- | --- | --- |
| `cca0084` | `item_sem_pci_id_mantem_a_ordem_de_hoje` | `1 passed, 84 deselected` | Guarda verde. |
| `87d0ae7` | `TestTabelaDeNome or nulidade_do_pci_id_sobrevive` | `21 failed, 21 passed, 81 deselected` | O R-99 ainda impedia a fusão. L03 ficou com o nome anterior, e outros casos deixaram o estado e os campos nas linhas que deveriam fundir. |
| `f73f4d6` | `colisao_na_escrita_deixa_as_duas_linhas_como_estavam or item_sem_pci_id_mantem_a_ordem_de_hoje or chave_que_difere_so_por_espaco` | `1 failed, 2 passed, 121 deselected` | O rollback após falha no UPDATE deixou um INFO `Fundido`. |
| `41e10ad` | `TestTabelaDeNome` | `7 failed, 44 passed, 81 deselected` | L29 e os seis pares de TRF falharam por fusão indevida. |
| `7c7eddf` | `qualquer_separador or chave_so_no_item or um_nome_so or igual_pelo_valor or commit_que_falha` | `1 failed, 10 passed, 132 deselected` | `AssertionError: 'Concurso TRF_2' sumiu`, com INFO `Fundido id=2`. Confere com o relato do implementador. |
| `f1e9d0d` | `numero_distinto_veta_a_fusao_com_qualquer_chave` | `5 passed, 143 deselected` | Guardas verdes. Cada mutação de célula provoca falha no teste correspondente. |

As expectativas dos testes são dados da ADR e as saídas são lidas por `atualizar_concurso`, `buscar_registro` e pelo log. SQL direto monta os dados legados e simula a falha na fronteira de SQLite. Ele fica fora das asserções sobre o resultado. Os testes rodam a lógica real do projeto.

**Mutações.** Alterei uma condição por vez em worktrees destacados de `f1e9d0d` e conferi cada mudança com `git diff --unified=0`. Comando do módulo `python -m pytest -q -p no:cacheprovider --tb=no -rf tests/test_database_manager.py`.

| Alteração | Saída na ponta | Teste que falha |
| --- | --- | --- |
| Voltar ao regex sobre o nome cru | `1 failed, 147 passed` | `test_numero_em_qualquer_separador_veta_a_fusao[_]` |
| Mover o INFO para depois do UPDATE e antes de `commit()` | `1 failed, 147 passed` | `test_commit_que_falha_nao_anuncia_a_fusao` |
| Retirar a guarda numérica | `18 failed, 130 passed` | L29, os seis casos de `test_numero_que_distingue_orgao_veta_a_fusao_dos_tres_trf` e os demais vetos numéricos |
| Vetar quando só um nome tem número | `2 failed, 146 passed` | `test_numero_em_um_nome_so_continua_fundindo`, nos dois sentidos |
| Vetar sempre que ambos trazem número | `2 failed, 146 passed` | `test_numero_igual_pelo_valor_continua_fundindo`, ambos os casos |
| Aplicar `TRIM` no índice | `2 failed, 146 passed` | `test_nulidade_do_pci_id_sobrevive_as_duas_mutacoes_do_parecer_5` e `test_chave_com_espaco_no_fim_e_outro_edital_na_unicidade` |
| Aplicar `TRIM` apenas no filtro por nome | `2 failed, 146 passed` | `test_nulidade_do_pci_id_sobrevive_as_duas_mutacoes_do_parecer_5` e `test_pci_id_legado_nao_vazio_recusa_outro_pci_id_nos_tres_fallbacks[nome]` |
| Permitir fusão na célula `nulas` de L29 | `13 failed, 135 passed` | Inclui `test_numero_distinto_veta_a_fusao_com_qualquer_chave[nulas]` |
| Permitir fusão na célula `iguais` de L29 | `1 failed, 147 passed` | `test_numero_distinto_veta_a_fusao_com_qualquer_chave[iguais]` |
| Permitir fusão na célula `só C` de L29 | `1 failed, 147 passed` | `test_numero_distinto_veta_a_fusao_com_qualquer_chave[so_conflito]` |
| Permitir fusão na célula `só k` de L29 | `2 failed, 146 passed` | `test_numero_distinto_veta_a_fusao_com_chave_so_no_item` e `test_numero_distinto_veta_a_fusao_com_qualquer_chave[so_item]` |
| Remover o motivo numérico na célula `diferentes` de L29 | `1 failed, 147 passed` | `test_numero_distinto_veta_a_fusao_com_qualquer_chave[diferentes]`. A chave ainda veta e o teste detecta o motivo incorreto. |

As diferenças de contagem com o implementador nas primeiras mutações se devem à revisão ter usado a ponta de 148 testes de banco, após as cinco guardas de `f1e9d0d`. As mutações abaixo foram verificadas também com a suíte completa (`python -m pytest -q -p no:cacheprovider -rs`). Reproduzi o efeito de cada uma pela API com as montagens da seção Spec, em bases SQLite descartáveis.

| Mutação que sobreviveu | Módulo de banco | Suíte completa |
| --- | --- | --- |
| Retirar `int(palavra)` da comparação | `148 passed in 6.32s` | `769 passed in 105.18s (0:01:45)` |
| Retirar o limite de comprimento e incluir o ano | `148 passed in 5.80s` | `769 passed in 105.17s (0:01:45)` |
| Trocar o máximo de 3 por 2 dígitos | `148 passed in 10.61s` | `769 passed in 105.17s (0:01:45)` |

**Commits** (`git log --reverse --format='%h %s' 37b20fd..HEAD`).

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

## Padrões

- `git diff --check 37b20fd..HEAD` e `git diff --check 89be9ca..HEAD` saíram limpos. A guarda usa a normalização existente, a prova usa o SQLite do projeto e o tratamento da falha mantém o erro nomeado. Consultei `kanban/REGRAS.md:4`, `:12`, `:15` e `:19`, a ADR-0005 e o `GLOSSARIO.md`. Lint sem comando configurado.
- **Ressalva de processo.** O último par `bbaa59b`/`f1e9d0d` é `docs:` seguido de `test:` verde, fora da sequência de fechamento de `kanban/REGRAS.md:28`. A tabela precisava anteceder os casos novos segundo o R-100. As cinco mutações de célula conferem valor às guardas. A ressalva fica no histórico, sem exigência de reescrita.
- **Possível código duplicado.** O cenário avulso em `tests/test_database_manager.py:1630` repete a montagem de `so_item` em `:1655`. Consolidar os dois no parâmetro `so_item` preservaria a prova da chave só no item. A exigência deste parecer se limita à cobertura dos limites numéricos.

Worktrees temporários removidos. O status da branch do ticket ficou igual ao inicial. O único arquivo produzido no worktree do ticket é este relatório, em `.esteira/`.
