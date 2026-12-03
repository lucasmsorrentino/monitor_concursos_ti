ENTREGUE
Esteira: implementador · glm (zai-coding-plan/glm-5.4) · nível M+ · esforço high · 2026-12-03 15:24 → 2026-12-03 16:09 (45 min)
Resumo: a tabela `editais` ganhou a coluna `cargos` (TEXT), aditiva e idempotiva no molde do `cargos_total`, nos três lugares onde ele mora (cadeia de `ALTER TABLE` guardada, tabela atual, tabela do v3). Três estados distintos: `NULL` = ausência, `'[]'` = a porta informou e não havia nenhum, o resto = lista JSON de nomes na ordem de entrada. `atualizar_concurso(cargos=None)` segue o padrão seguro (`COALESCE` no `UPDATE`, posição própria no `INSERT`); `buscar_registro` devolve a lista ou `None`, nunca o texto. O bot passa `dados.get("cargos")` em toda escrita; o Gran grava ausência sem erro nem aviso. Nenhuma mensagem mudou: o diff de `src/core/bot.py` é uma linha de código, um comentário e uma docstring.
Arquivos: `src/database/manager.py`, `src/core/bot.py`, `tests/test_database_manager.py`, `tests/test_concurso_bot.py` (todos no «toca») · **fora do «toca»**: `CLAUDE.md` (a coluna e o degrau v8 na cadeia de migração, seção Database; o documento descreve o schema coluna a coluna e ficaria errado) · **fora do «toca»**: `CLASS_DIAGRAM.md` (a assinatura de `atualizar_concurso` ganha `cargos`; um token)
Commits:
- `5c8091e` test: a tabela editais guarda os nomes de cargo que a porta devolveu
- `5d39321` feat: coluna de cargo na tabela editais, por ALTER TABLE guardado
- `b5e0ed1` chore: esqueleto do argumento cargos em atualizar_concurso
- `d3a2b98` test: os tres estados de cargo sao gravados e lidos distintos
- `4a003c3` feat: atualizar_concurso grava o cargo e buscar_registro devolve a lista
- `f6bfbf8` test: o bot passa para a escrita o cargo que a porta devolveu
- `5bb60dc` feat: o bot passa para a escrita o cargo que a porta devolveu
- `a23a310` docs: a coluna de cargo, seus tres estados e o padrao seguro do argumento
Testes: `"C:/Users/Lucas/Documents/automation/monitor_concursos/.venv/Scripts/python.exe" -m pytest -q -rs` → base **805 passed / 0 failed** · ponta **820 passed / 0 failed**. Pulados: 0 nas duas pontas (`-rs` sem saída). Coleta na ponta (`--collect-only -q`): `820 tests collected`. Condição: worktree do ticket, Windows, sem variável de ambiente e sem marcador. Lint: não configurado no projeto, não rodou. Não houve push (regra do projeto; passo 7 da rodada cede a ela).
Testes que nascem verdes: `test_porta_sem_cargo_grava_ausencia_e_nao_registra_falha` (em `tests/test_concurso_bot.py`). Nasceu verde no `test:` da fatia 3 porque a ausência do Gran já é entregue pelo padrão seguro da fatia 2: o bot sem o argumento gravava `NULL` do mesmo jeito. É guarda, e tem valor: a mutação `cargos=dados.get("cargos") or []` no bot a mata (rodado, 1 failed). Os outros 14 testes novos nasceram vermelhos por asserção.

**Como as fatias fecharam** (três pares `test:` → `feat:`, cada um vermelho antes de verde):
- Fatia 1, schema (`5c8091e` → `5d39321`): 6 failed por asserção no `test:` — `Extra items in the right set: 'cargos'`, `assert None is not None`, `assert 0 == 1`. Mais os dois de `TestMigracaoDaUnicidade`: `Right contains 1 more item: {'cargos': None}`. Ponta da fatia: 809 passed.
- Fatia 2, escrita e leitura (`d3a2b98` → `4a003c3`), sobre o esqueleto `b5e0ed1`: 7 failed por asserção — `assert None == ['PROFESSOR - SOCIOLOGIA']`, `assert None == []`, `assert 'nao e lista' is None`. Ponta da fatia: 816 passed.
- Fatia 3, bot (`f6bfbf8` → `5bb60dc`): 3 failed por asserção (as três portas do PCI, `assert None == [...]`) e 1 passed (a guarda acima). Ponta: 820 passed.

**Prova por mutação** (cada mutante aplicado por substituição exata de ocorrência única, testes rodados, arquivo restaurado pelo `git checkout`, árvore conferida limpa):
| Mutante | Morto por |
|---|---|
| (1) guarda `PRAGMA table_info` da coluna nova apagada | `test_migracao_de_cargo_e_idempotente[None]` e `[v5_com_unicidade_de_tabela]` — 2 failed |
| (2) padrão do argumento novo vira `[]` | `test_atualizar_concurso_sem_o_argumento_novo_grava_como_hoje[lista_com_nomes]` e `[lista_vazia]` — 3 failed |
| (3a) escrita funde vazia com ausência (`if not cargos: return None`) | `test_lista_vazia_nao_e_a_mesma_coisa_que_ausencia` — 2 failed |
| (3b) leitura funde vazia com ausência (`cargos or None`) | `test_lista_vazia_nao_e_a_mesma_coisa_que_ausencia` — 2 failed |
| guarda do Gran: bot passa `or []` | `test_porta_sem_cargo_grava_ausencia_e_nao_registra_falha` — 1 failed |
| `UPDATE` sem `COALESCE` (`cargos = ?`) | teste do padrão seguro, 2 parâmetros — 2 failed |
| só grava quando a coluna é `NULL` (`COALESCE(cargos, ?)`) | `test_lista_nova_da_porta_substitui_a_anterior` — 1 failed |
Os três do critério de parada morrem pelos testes que o arquiteto nomeou. Mutante que apague ou funda linha: nenhum sobrevivente. Fora do teto dos três não há pedido de parecer; os três últimos são prova dos meus testes extras.

Desvios e riscos:
- **Testes existentes alterados, sem afrouxar** (a igualdade continua exata; só o esperado ganhou a coluna): o oráculo `COLUNAS_V6` virou `COLUNAS_ATUAIS = COLUNAS_V6 | {"cargos"}` em `test_creates_table_on_fresh_db` e `test_migracao_e_idempotente`. Em `TestMigracaoDaUnicidade`, os literais `LINHA_*_ANTIGA` tinham dois papéis (plantar a linha no banco antigo e ser a linha esperada); separei: eles só plantam, e a expectativa é `LINHA_*_MIGRADA = {**LINHA_*_ANTIGA, "cargos": None}`. O revisor deve olhar se aceita essas edições de oráculo.
- **Decisões que a spec e o T-038 não fixam** e eu tomei dentro do molde: nome da coluna `cargos` (a chave que os itens já usam); serialização em JSON da stdlib (preserva a ordem, aceita qualquer caractere em nome de cargo, `'[]'` ≠ `NULL` por construção; `json` já é usado no repo, sem dependência nova); `buscar_registro` decodifica, para o filtro do T-038 nunca ver JSON; a versão do schema foi numerada **v8** na docstring do módulo e no `CLAUDE.md` (cada leva aditiva tem número: v4, v5, v6; o v7 foi a unicidade). Se o arquiteto preferir outro nome ou não numerar, é renomear.
- **Comportamento além dos 7 testes do plano**: dado ilegível (argumento que não é lista de nomes, ou texto na coluna que não é lista JSON) vira ausência **com aviso no log**, e a linha é gravada do mesmo jeito. É a regra do projeto (erro nunca vira silêncio; modo conservador), não decisão nova; sem isso um valor inválido viraria um quarto estado. Quatro testes além do plano: `test_lista_nova_da_porta_substitui_a_anterior`, `test_cargo_que_nao_e_lista_de_nomes_nao_derruba_a_linha_e_avisa`, `test_cargo_ilegivel_na_coluna_le_como_ausencia_e_avisa`, e `test_cargo_que_a_porta_devolveu_chega_a_linha` parametrizado pelas três portas do PCI (sem ele, remover o argumento do bot não mataria nenhum teste, porque o Gran grava ausência de qualquer jeito).
- **Risco para o T-038, fora do «toca»**: `src/scrapers/pci_mcp_scraper.py:201` faz `list(bruto.get("cargos") or [])`, ou seja, chave `cargos` ausente na resposta do servidor vira `[]`. Neste schema `[]` significa «a porta informou e não havia nenhum», que sob o filtro vira «nada casou» (sem card). Não verifiquei se as duas portas de HTML fazem o mesmo quando a célula não é legível.
- **A última porta vence.** Duas portas do PCI escrevendo a mesma linha na mesma rodada: a lista da segunda substitui a da primeira (o molde do `cargos_total`: valor novo vence). Uma porta com lista mais estreita pode encolher o que a outra viu. A spec diz «a porta» (singular) e a ADR-0001 faz do MCP a porta que substitui as de HTML; não mudei.
- **Fusão de linhas não leva o cargo.** `_fundir_na_casada` preserva só `estado_usuario`, fase, prazo, link e fonte (tabela da ADR-0005); `cargos` fica de fora como as colunas do v6. Não encostei, porque o ticket manda parar se a representação exigir mexer na fusão — e não exige. Na rodada seguinte a porta do PCI regrava o cargo da linha que sobrevive.
- **O `test:` da fatia 1 foi ampliado uma vez por amend local, antes de o `feat:` da fatia existir como commit** (o código já escrito ficou guardado no `git stash` enquanto isso): descobri os dois testes de `TestMigracaoDaUnicidade` ao rodar o arquivo inteiro. Os hashes acima são os finais.
- Os «19 colunas» em `docs/specs/SPEC-005:41` e `docs/PLANO-BUSCA-POR-CARGO.md:28` são medições datadas de 02/12/2026 (o «antes»); não toquei.
- Único ponto de escrita do bot é o `salvar()` (`src/core/bot.py:1145`); o coletor da primeira carga só acumula para notificar. Todo item passa pelo argumento novo.
- Aceite conferido: `git status` limpo, sem `data/concursos.db`, `logs/`, `.env` nem `kanban/`.

Pendências:
- T-038: o filtro por nome de cargo e o texto do card (R-125 a R-131).
- Decidir se a porta do MCP deve distinguir «chave `cargos` ausente» de «lista vazia» (`pci_mcp_scraper.py:201`); hoje as duas viram `[]`. É do scraper e importa ao filtro, não a este ticket.
- Decidir, com a ADR-0005, se a fusão de linhas deve levar o cargo da linha fundida para a que sobrevive.
- Se o arquiteto quiser outro nome de coluna ou outra numeração de schema, é renomear em `manager.py`, `CLAUDE.md` e `CLASS_DIAGRAM.md`.
