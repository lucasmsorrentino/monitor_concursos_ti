ENTREGUE
Esteira: implementador · glm-flash (zai-coding-plan/glm-5.3-flash) · nível P- · esforço padrão · 2026-12-01 14:32 → 2026-12-01 14:37 (5 min)
Resumo: Volta 2. Atendi a exigência única do revisor: a frase do `CLAUDE.md` que agrupava «ausente ou inválido» e sugeria que um valor inválido produz os dois logs virou três casos distintos, na redação prescrita pelo arquiteto (decisão de 14:32), conferida contra `config/loader.py` e `src/core/bot.py`. Commit `docs:` novo, sem reescrever história; o que o revisor aprovou (README inteiro, crachá, o quinto lugar do CLAUDE.md) ficou intocado.
Arquivos: `CLAUDE.md` (toca). Nenhum arquivo fora do toca.
Commits: ef400f6 docs: separa ausencia de valor invalido no limite de cards, com os tres casos de log distintos
Testes: `"C:/Users/Lucas/Documents/automation/monitor_concursos/.venv/Scripts/python.exe" -m pytest -q -rs` → base 0d2631c 706 passed / 0 failed / 0 skipped (medida pelo revisor e trazida no prompt; minha base é esse commit, não medi de novo) · ponta ef400f6 706 passed / 0 failed / 0 skipped (94,26 s; sem variáveis de ambiente adicionais nem marcadores selecionados; medido na árvore final idêntica ao commit, segundos antes de `git commit`, que não alterou conteúdo). Lint: não configurado.
Testes que nascem verdes: nenhum; ticket de documentação, sem código e sem teste novo, conforme o plano («não é para criar teste»).

Desvios e riscos: nenhum material. (1) O plano de testes pedia as buscas sem escopo, e rodo-as escopadas a `CLAUDE.md README.md`: o aceite foi corrigido pelo arquiteto em 01/12/2026 e a decisão de 14:26 diz que a versão sem escopo é impossível e errada (o `539` verdadeiro quando medido vive em `kanban/` e num registro datado de `docs/DIAGNOSTICO-POS-DEPLOY.md`, que não se apaga e que eu não posso tocar). (2) A suíte da ponta foi medida na árvore de trabalho final imediatamente antes do commit; o commit gravou exatamente esse conteúdo, sem edição posterior. O revisor deve conferir a redação nova contra os dois trechos de código citados na exigência, como a spec pede.

Pendências: crachá dinâmico e CI continuam fora do escopo (marcados «Fora do escopo» no ticket); nenhuma outra.

## Retorno do revisor — exigência a exigência

**Exigência 1 (a única):** «introduz uma afirmação incorreta sobre logs na ausência da chave... Exige correção localizada em CLAUDE.md» — a redação agrupava «ausente ou inválido» e sugeria que o mesmo valor inválido produz os dois logs.
- **O que fiz e onde:** `CLAUDE.md`, linha 141 (achei por conteúdo, como o arquiteto mandou na decisão de 14:17). A frase «Valor ausente ou inválido (0, negativo, fração, booleano, lixo) cai no padrão, em duas camadas: o normalizador ... loga **aviso** ... e o `_limite_de_cards_do_dia` do bot ... loga **erro** ...» virou três frases, com os três casos distintos:
  1. **Chave ausente** cai no padrão **sem log nenhum, nas duas camadas**;
  2. **Valor inválido escrito no `MONITOR_TARGETS_JSON`** loga **aviso** no normalizador do `config/loader.py`, que entrega o padrão ao bot **como valor válido, sem logar nada**;
  3. O `_limite_de_cards_do_dia` do bot revalida como segunda linha de defesa e loga **erro** **só para valor inválido que chegue sem passar pelo loader**.
- Fontes da conferência (leitura, conforme a spec): `config/loader.py:196-197` (`_AUSENTE` → retorna o padrão, sem log) e `:204-205` (inválido → `logger.warning` e padrão); `src/core/bot.py:1382-1384` (`bruto is None` → retorna o padrão, sem log) e `:1390-1396` (inválido → `logger.error` e padrão).bate com os três fatos medidos pelo arquiteto na decisão de 14:32 e com a SPEC-003 R-95 (`docs/specs/SPEC-003-identidade-do-concurso-e-cota-da-llm.md:220-230`).
- O que **não** toquei, para não transformar afirmação verdadeira em mentira (aceite, item 2): o trecho do freio na linha 77 («valor inválido cai no padrão, com erro no log»), que o ticket declara continuar verdadeiro pela segunda linha de defesa do bot; e todo o resto do arquivo.
- **Mesmo padrão no repo inteiro (uma busca por padrão):**
  - `git grep -niE "ausente ou inv" -- .` → saída vazia, exit 1. Nenhum outro lugar do repo carrega o agrupamento.
  - Busca complementar do marcador do defeito, `git grep -niE "em duas camadas" -- .` → uma única ocorrência: `kanban/tickets/T-020-identidade-do-concurso-o-pci-id-que-disc.md:186`, registro histórico sobre nulidade de `pci_id` na fusão — outro assunto, escrito em tempo passado, e `kanban/` é proibido ao implementador pela regra comum. Nada a corrigir.

## Prova

- Buscas do aceite na ponta `ef400f6`, escopo corrigido pelo arquiteto (os dois arquivos do toca):
  - `git grep -nE "\b539\b" -- CLAUDE.md README.md` → saída vazia; exit 1.
  - `git grep -n "oito chaves" -- CLAUDE.md README.md` → saída vazia; exit 1.
- `git diff --stat 12fd88b..HEAD` (ticket inteiro, base da fase → ponta): só os dois arquivos do toca.
  ```text
   CLAUDE.md |  4 ++--
   README.md | 10 +++++-----
   2 files changed, 7 insertions(+), 7 deletions(-)
  ```
- `git diff --stat 0d2631c..HEAD` (só esta volta 2):
  ```text
   CLAUDE.md | 2 +-
   1 file changed, 1 insertion(+), 1 deletion(-)
  ```
- `git diff --check` na árvore: sem apontamentos.
- A prova deste ticket é leitura e buscas, conforme o plano; não há ciclo vermelho/verde nem mutação porque não há código nem teste novo. Suíte medida na base (número do revisor, no prompt) e na ponta (minha), contas fechando: 706 + 0 = 706 nas duas.
- Sem `push`, pela regra do projeto: o trabalho fica em commit local na branch do worktree.
