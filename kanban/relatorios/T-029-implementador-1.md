ENTREGUE
Esteira: implementador · glm-flash (zai-coding-plan/glm-5.3-flash) · nível P+ · esforço high · 2026-12-02 15:57 → 2026-12-02 16:11 (14 min)
Resumo: As duas correções do ticket já estão na base: o commit `cca0084` («test: a URL-indice do Gran
com uma definicao so, e o passo por nome da ordem sem pci_id em ASCII», 01/12 16:36) entrou pela esteira
do T-028, cujo revisor exigiu na rodada 1 exatamente os dois ajustes do parecer 6 do T-020. O ticket foi
gerado do parecer em 02/12 15:57, depois do conserto. Conferi os seis critérios de aceite um a um na base
e produzi a prova que faltava: a mutação prescrita vermelha no teste consertado, verde no teste antigo
(contraprova) e a suíte inteira verde. Não há diff a commitar; não houve `docs:` porque nada a documentar
(a docstring do próprio teste já explica o nome ASCII).
Arquivos: nenhum arquivo alterado em commit; o «toca» `tests/test_database_manager.py` já está no estado
de aceite. Para a medição houve duas edições temporárias, revertidas em seguida e conferidas com
`git status --porcelain` limpo: `tests/test_database_manager.py` (toca; corpo antigo do teste para a
contraprova) e `src/database/manager.py` (FORA DO «TOCA»; a mutação da prova, efêmera, mandada pelo
próprio ticket, que veda commitar `src/`).
Commits: nenhum — o conteúdo do ticket é o commit `cca0084`, já ancestral de HEAD (`0028b38`) via T-028.
Commitar de novo seria duplicar; commit vazio seria ruído.
Testes:
  Comando: `"C:/Users/Lucas/Documents/automation/monitor_concursos/.venv/Scripts/python.exe" -m pytest -q`
  Suíte inteira, sem mutação → base 805 passed / 0 failed (127,1 s) · ponta 805 passed / 0 failed (93,8 s).
  Mesmo commit nas duas pontas (nada foi alterado). Sem variáveis de ambiente nem marcadores; banco
  temporário em arquivo pela fixture do módulo. Lint: não configurado.
  Prova por mutação (`AND NULLIF(TRIM(pci_id), '') IS NULL` injetada só no passo do nome de
  `buscar_registro`, `src/database/manager.py:597`):
  - Teste consertado + mutação → `1 failed` — `assert 2 == 1`: sem o casamento por nome, a busca escorrega
    para a entidade e devolve o competidor «IFSP» (id 1, mais antigo) em vez de «IFSP - SP» (id 2).
    Vermelho pelo motivo certo: nasce da asserção, não de coleta/importação.
  - Teste antigo (corpo de antes do `cca0084`: `db.buscar_registro(IFSP_NOME.upper())` acentuado, sem
    competidor) + a mesma mutação → `1 passed`. Contraprova: a mutação sobrevive ao teste antigo, que é
    o defeito que o ticket descreve; o conserto tem valor, não é cosmético.
  Critérios conferidos na base: constante única em `tests/test_database_manager.py:1103` (nível de
  módulo), todos os usos `url_indice=URL_INDICE_GRAN` apontando para ela; passo por nome em `:762` busca
  `"ifsp - sp"` (ASCII) contra a linha gravada como `"IFSP - SP"` em `:756`; os três caminhos de R-82
  continuam cobertos — link `:759`, nome `:762`, entidade `:763` — cada um com competidor que só ele
  separa (`:755-757`, asserções `:765-766`). O teste atual é mais forte que o antigo: nenhuma asserção
  removida nem afrouxada.
Testes que nascem verdes: nenhum — o ticket não acrescenta comportamento nem teste novo; a mutação ocupa
o lugar do vermelho, como o plano de testes manda.
Desvios e riscos:
  - Desvio central: o ticket chegou atrasado. As duas ressalvas foram atendidas em 01/12 pela esteira do
    T-028 (`kanban/relatorios/T-028-revisor-1.md` exigência 2 = a segunda ressalva; `T-028-revisor-4.md`
    confirma os dois ajustes) e integradas antes de o T-029 ser liberado (02/12 15:57). Nada de
    comportamento ficou por fazer.
  - A contraprova rodou na base de hoje com o corpo antigo do teste (hunk inverso do `cca0084`), não na
    árvore de 01/12, porque o `src/` mudou desde então. O que ela prova — o teste antigo não exercia o
    passo do nome — é o que importa para o aceite.
  - A mutação passou um instante pelo `src/` (fora do «toca»), sem commit; revertida e o worktree
    conferido limpo antes da medida final.
  - Varredura do padrão da retro (`.upper()` em nome acentuado com `COLLATE NOCASE`): uma busca no arquivo
    (`grep -n "\.upper()" tests/test_database_manager.py`) acha uma única ocorrência, em `:2226`, sobre
    SQL e não sobre nome — nenhum outro caso da armadilha; nada a virar ticket.
  - Para o revisor: a única entrega material desta rodada é a prova no relatório; o valor do ticket já
    estava na base.
Pendências: nenhuma de código. Para o arquiteto/despachante: o T-029 pode ser marcado como resolvido sem
trabalho novo — o conteúdo veio pela leva do T-028.
