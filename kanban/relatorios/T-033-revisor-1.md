REPROVADO
Esteira: revisor · codex-terra (gpt-6.1-terra) · nível M- · esforço medium · 2026-12-01 14:27 → 2026-12-01 14:32 (6 min)
Resumo: A entrega remove as contagens e documenta as duas chaves por área, mas introduz uma afirmação incorreta sobre logs na ausência da chave. Exige correção localizada em CLAUDE.md.
Arquivos: CLAUDE.md e README.md, ambos no toca; nenhum fora. Relatório de revisão em .esteira/relatorio-revisor.md, não versionado.
Commits: 0d2631c docs: o loader repassa as duas chaves por area e o README perde a contagem de testes escrita a mao.
Testes: `"C:/Users/Lucas/Documents/automation/monitor_concursos/.venv/Scripts/python.exe" -m pytest -q -rs` → base 12fd88b: 706 passed / 0 failed / 0 skipped (113,35 s); ponta 0d2631c: 706 passed / 0 failed / 0 skipped (115,82 s). Ambiente herdado, sem variáveis adicionadas nem marcadores selecionados. Implementador alegou 706 / 0 / 0 em ambas; confere. Conta: 706 + 0 = 706. Lint não configurado.
Testes que nascem verdes: nenhum; ticket exclusivamente de documentação, sem testes novos.

## Spec

- **Exigência:** em CLAUDE.md:141, separe ausência de valor inválido: a chave ausente usa o padrão sem log; valor inválido no loader gera aviso e usa o padrão; o bot só gera erro se receber valor inválido diretamente. A redação atual agrupa «ausente ou inválido» com as duas mensagens de log. O loader retorna silenciosamente para ausência em config/loader.py:196-197 e avisa para valor inválido em config/loader.py:204-205; o bot retorna silenciosamente para ausência em src/core/bot.py:1382-1384 e só registra erro para valor inválido em src/core/bot.py:1390-1396. No fluxo normal o loader já entrega ao bot o padrão válido, portanto não se deve sugerir que o mesmo valor inválido produz obrigatoriamente os dois logs. A SPEC-003 R-95, docs/specs/SPEC-003-identidade-do-concurso-e-cota-da-llm.md:220-230, distingue ausência de valor inválido. Por ser documentação, o plano do ticket prescreve leitura e buscas, não teste novo; conferir a redação contra os dois trechos após corrigir.
- As duas chaves e os padrões 3 e 21 constam em CLAUDE.md:141 e na SPEC-001, docs/specs/SPEC-001-pci-mcp-e-elegibilidade.md:157-170; o repasse é previsto pela SPEC-003:223-231. README.md:7,257,336,343 remove as contagens, com crachá `pytest-passing`; README.md:362 diz dez chaves. A remoção adicional em CLAUDE.md:39 e a retirada de «20 arquivos» foram autorizadas na decisão do arquiteto registrada no ticket. Não identifiquei outras mudanças fora do escopo.
- Dependências T-031 e T-034: `git merge-base --is-ancestor <branch> HEAD` retornou 0 para ambas.

## Prova

- Buscas na ponta, escopo corrigido pelo arquiteto:
  - `git grep -nE "\b539\b" -- CLAUDE.md README.md` → saída vazia; exit 1.
  - `git grep -n "oito chaves" -- CLAUDE.md README.md` → saída vazia; exit 1.
- `git diff --stat 12fd88b..HEAD`:
  ```text
   CLAUDE.md |  4 ++--
   README.md | 10 +++++-----
   2 files changed, 7 insertions(+), 7 deletions(-)
  ```
- A prova deste ticket é leitura e buscas, conforme plano. Não se aplica ciclo de testes vermelhos ou mutação: não há código nem teste novo; o único commit é `docs:`. A suíte foi medida na base destacada e na ponta. `git diff --check 12fd88b..HEAD` saiu sem apontamentos.

## Padrões

- Conferidos o glossário e kanban/REGRAS.md; o diff não apresenta violação adicional identificada nem cheiro de código aplicável. A branch é a indicada; nenhum arquivo versionado foi alterado na revisão.

Desvios e riscos: a afirmação sobre log na ausência contraria o comportamento e a distinção da SPEC; pode induzir diagnóstico incorreto. Não é uma decisão de produto em aberto.
Pendências: corrigir a redação exigida e repetir leitura e buscas do aceite; crachá dinâmico e CI permanecem fora do escopo.
