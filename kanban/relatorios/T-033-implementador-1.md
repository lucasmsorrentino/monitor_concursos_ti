ENTREGUE
Esteira: implementador · glm-flash (zai-coding-plan/glm-5.3-flash) · nível P- · esforço padrão · 2026-12-01 14:17 → 2026-12-01 14:26 (10 min)
Resumo: O `CLAUDE.md` deixou de afirmar que o loader descarta `limite_cards_por_concurso_dia`/`dias_fonte_parada`: agora diz que as duas chegam ao alvo por área (dez chaves), com padrão `3`/`21` na ausência, e distingue as duas camadas de log — o normalizador do loader loga **aviso**, o `_limite_de_cards_do_dia` do bot loga **erro**; conferi as duas contra o código (`config/loader.py`, `_normalize_inteiro_positivo` com `logger.warning`; `src/core/bot.py`, `self.logger.error`) e contra a SPEC-001 §3.6 e a SPEC-003 R-95 (dívida paga 30/11/2026). O `README.md` perdeu a contagem de testes escrita à mão nos quatro lugares do ticket (crachá sem número, `pytest-passing`), e a tabela de testes agora diz **dez** chaves. Ticket docs: nenhum teste novo, nenhum número novo escrito à mão, diff só nos dois arquivos do `toca`.
Arquivos: `CLAUDE.md` · `README.md` (os dois no `toca`; nada fora dele)
Commits: `0d2631c` docs: o loader repassa as duas chaves por area e o README perde a contagem de testes escrita a mao
Testes: `"C:/Users/Lucas/Documents/automation/monitor_concursos/.venv/Scripts/python.exe" -m pytest -q` → base `12fd88b` 706 passed / 0 failed (medida por mim antes de qualquer edição; o prompt não trouxe base medida pelo integrar) · ponta `0d2631c` 706 passed / 0 failed. Lint: não configurado (nada a rodar). Condição: sem variáveis de ambiente nem marcadores; 0 skipped nas duas medidas; nenhum teste novo (conta fecha: 706 + 0 = 706). Sem `push` (regra do projeto: quem mescla é o integrador local, quem publica é o Lucas).
Testes que nascem verdes: nenhum — plano de testes do ticket manda não criar teste (dois arquivos de documentação); o oráculo é a leitura e as buscas do aceite, coladas abaixo.

Buscas do aceite (condição: `git grep` sobre a árvore da ponta `0d2631c`, worktree limpo):

- `git grep -nE "\b539\b" -- CLAUDE.md README.md` → saída vazia, exit 1.
- `git grep -n "oito chaves" -- CLAUDE.md README.md` → saída vazia, exit 1.
- `git diff --stat` (HEAD~1 → HEAD): `CLAUDE.md | 4 ++--`, `README.md | 10 +++++-----` — só os dois arquivos do `toca`, 7 inserções / 7 remoções.

**Desvio documentado: as duas buscas NÃO saem vazias repo-wide.** `git grep -nE "\b539\b"` e `git grep -n "oito chaves"` no repo inteiro ainda acham ocorrências, todas fora do `toca`, e eu não toquei nelas:

- `kanban/**` (`base.json:48`, `MAPA.md:25,121`, `relatorios/T-006..T-034`, `tickets/T-006..T-033`): o quadro é do despachante e a regra comum proíbe editar `kanban/`; os números aí são registros históricos de rodadas passadas (um relatório que dizia «539 passed» disse a verdade quando medido — apagá-lo falsificaria o histórico).
- `docs/DIAGNOSTICO-POS-DEPLOY.md:65-66`: registro datado de uma medição real de 23–26/11 («viraram 539 com a fiação da fase»), fora do `toca`.
- `docs/specs/SPEC-003-identidade-do-concurso-e-cota-da-llm.md:224`: «oito chaves por area e descartava» — tempo passado, parágrafo da dívida paga pelo R-95; as specs estão fora do escopo do ticket e o próprio texto já diz «passou de oito para dez».

O aceite fecha integralmente nos dois arquivos que o ticket autoriza mudar («Nada mais muda nos dois arquivos»); se o dono quiser as buscas vazias repo-wide, precisa de decisão do arquiteto sobre `docs/DIAGNOSTICO-POS-DEPLOY.md` (os hits de `kanban/` continuam proibidos para qualquer implementador).

O que mudou, ponto a ponto:

1. `CLAUDE.md:141` — reescrita: o loader repassa as duas chaves até o alvo por área (dez chaves), padrão `3`/`21` na ausência; valor inválido cai no padrão em duas camadas nomeadas (loader loga **aviso**; `_limite_de_cards_do_dia` do bot revalida e loga **erro**). Nenhuma afirmação existente virou mentira.
2. `README.md:7` — crachá `pytest-539%20passed` → `pytest-passing`, sem número, como o aceite manda.
3. `README.md:257` (árvore) — «Suíte com 539 testes (...)» → «Suíte de testes (100% offline; nenhuma rede, nenhuma LLM)».
4. `README.md:336` (comentário) — «(539 testes, sem rede e sem LLM)» → «(sem rede e sem LLM)».
5. `README.md:343` (título) — «## 🧪 Suíte de Testes (539 testes em 20 arquivos)» → «## 🧪 Suíte de Testes». Removi o parêntese inteiro: «em 20 arquivos» é contagem escrita à mão da mesma classe — o T-034 acabou de ter de consertá-la de 19 para 20 — e o aceite manda «no lugar dela, ou nada».
6. `README.md:362` — «as oito chaves novas por área» → «as dez chaves novas por área».

Linhas que o revisor deve olhar de propósito:

- **`CLAUDE.md:39` (quinto lugar, dentro do `toca`):** o ticket lista quatro lugares no README, mas o `CLAUDE.md` tinha um quinto «full suite (539 tests)» no bloco de comandos, que a busca do aceite repo-wide pega. Como o arquivo está no `toca`, tirei o número também (`pytest  # full suite`).
- **`CLAUDE.md:77` intocado de propósito:** a seção do freio diz «valor inválido cai no padrão, com erro no log». O ticket declara essa frase ainda verdadeira (camada do bot) e o aceite manda «nada mais muda»; não toquei.
- Fatos novos conferidos no código antes de escrever: `_config_por_area` devolve dez chaves (docstring e retorno), o normalizador `_normalize_inteiro_positivo` loga `warning`, o `_limite_de_cards_do_dia` loga `error` e ambos caem no padrão (`3`/`21`); SPEC-001 §3.6 (tabela com as dez chaves) e SPEC-003 R-95 (dívida paga em 30/11/2026) dizem o mesmo.
- Dependências: `git merge-base --is-ancestor` de `t/T-031-as-chaves-por-area-que-o-loader-descarta` e `t/T-034-a-regressao-versionada-do-dead-man-no-mo` sobre o HEAD → ambos ancestrais.
- Números defasados fora do `toca` e fora da contagem de testes: nenhum outro encontrei nos dois arquivos editados («4 portas», «schema v6», «19 dos 20 arquivos» na linha do `test_run_daily` não existe mais como número solto — a tabela não carrega contagem; se o revisor achar algum, é para relatar e não consertar, e não achei).

Pendências: nenhum número de teste escrito à mão sobrou nos dois arquivos; a decisão de limpar (ou não) os hits históricos de `docs/DIAGNOSTICO-POS-DEPLOY.md` fica para o arquiteto, se um dia o aceite repo-wide precisar fechar de verdade. Crachá dinâmico/CI segue fora do escopo, como o ticket manda.
