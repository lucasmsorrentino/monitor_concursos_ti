APROVADO
Esteira: revisor · codex-terra (gpt-6.1-terra) · nível M- · esforço medium · 2026-12-02 16:11 → 2026-12-02 16:14 (4 min)
Resumo: Os seis critérios estão atendidos no código já integrado à base. A entrega desta rodada é a prova: a mutação falhou no teste atual e sobreviveu ao corpo anterior, como exigido. Base e ponta são o mesmo commit, sem diff de entrega.
Arquivos: nenhum no diff `main...HEAD`; `tests/test_database_manager.py` já contém as correções dentro do toca. A mutação temporária em `src/database/manager.py` ficou fora do toca, mas foi apenas medida em worktree destacado e desfeita; `git diff -- src/` está vazio.
Commits: nenhum na rodada (`git log main..HEAD` vazio). O commit anterior `cca0084 test: a URL-indice do Gran com uma definicao so, e o passo por nome da ordem sem pci_id em ASCII` é ancestral da ponta e já integra a base.
Testes: `"C:/Users/Lucas/Documents/automation/monitor_concursos/.venv/Scripts/python.exe" -m pytest -q -rs` → base e ponta, ambas `0028b38`: 805 passed, 0 failed, 0 skipped, medidos uma vez em 100,33 s; nenhum teste novo, portanto 805 + 0 = 805. Sem variáveis de ambiente ou marcadores adicionais. Implementador afirmou base 805 passed / 0 failed e ponta 805 passed / 0 failed. Lint: não configurado.
Testes que nascem verdes: nenhum teste novo; o ticket substitui o vermelho por prova de mutação.

## Spec
- `tests/test_database_manager.py:1103` tem uma única definição de `URL_INDICE_GRAN`; a busca por referências confirma que os usos recorrem a ela.
- Em `tests/test_database_manager.py:742`, os três caminhos são exercidos pela interface pública: link, nome ASCII com caixa diferente e entidade, com competidor de id menor e asserções distintas nas linhas 755–766. A implementação mantém a ordem em `src/database/manager.py:577`, `:587`, `:597` e `:605`, em acordo com R-82 em `docs/specs/SPEC-003-identidade-do-concurso-e-cota-da-llm.md:138` e `docs/adr/0005-identidade-do-concurso.md:24` e `:41`. A comparação com o teste anterior e o histórico mostra que as asserções não foram removidas nem afrouxadas: o caso atual distingue o resultado por entidade do resultado por nome e link.
- As dependências T-020, T-026, T-027 e T-028 são ancestrais de HEAD, verificadas por `git merge-base --is-ancestor`. Não há alteração fora do escopo no diff final.

## Prova
- Em worktree destacado de `0028b38`, apliquei apenas ao fallback de nome a condição `AND NULLIF(TRIM(pci_id), '') IS NULL`; o diff confirmou a alteração em `src/database/manager.py:598`. Com `python -m pytest -q tests/test_database_manager.py -k test_item_sem_pci_id_mantem_a_ordem_de_hoje`, o teste atual produziu `1 failed, 158 deselected`, com `assert 2 == 1` na linha 765: vermelho na asserção esperada. O implementador também informou `1 failed`, `assert 2 == 1`.
- Com a mesma mutação e o corpo do teste extraído de `cca0084^`, no código atual, o mesmo comando produziu `1 passed, 158 deselected`; o implementador informou `1 passed`. Sem mutação e com o teste atual, o comando produziu `1 passed, 158 deselected`. As três medições usaram o mesmo executável Python indicado acima, sem marcadores ou variáveis adicionais. O worktree temporário foi removido.
- O teste usa banco temporário e as interfaces públicas, com resultados esperados explícitos e competidor que distingue os caminhos. Não há teste novo nem commits TDD nesta rodada; a decisão do arquiteto reconhece que o trabalho já estava integrado e determina a mutação como prova.

## Padrões
- Não há diff de código nesta rodada a confrontar com as regras ou a examinar por novos cheiros. A varredura de `.upper()` no arquivo encontrou apenas a ocorrência sobre SQL em `tests/test_database_manager.py:2226`, sem outro caso de nome acentuado.

Desvios e riscos: o ticket foi aberto depois de o conteúdo já ter sido integrado; a contraprova usa o corpo histórico sobre a implementação atual, isolando o defeito do teste. Nenhuma falha ou desvio de processo adicional identificado.
Pendências: nenhuma de código; para a retrospectiva, conferir ressalvas antigas contra a base antes de abrir tickets.
