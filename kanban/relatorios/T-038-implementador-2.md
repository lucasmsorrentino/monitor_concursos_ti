ENTREGUE
Esteira: implementador · glm (zai-coding-plan/glm-5.4) · nível M+ · esforço high · 2026-12-03 20:59 → 2026-12-03 21:20 (22 min)
Resumo: Segunda volta do T-038. O loader passou a validar item de `cargos_aceitos` pela mesma função com que o filtro normaliza (`normalizar_nome`), então existe uma definição só de «item válido»; a lista que tinha item e ficou sem molde não é filtro (vira `None`), e só a lista explicitamente vazia (`[]`) continua sendo o filtro que aceita cargo nenhum. A config que o revisor reproduziu (`["中"]`, `["αλφα"]`, `["artes", "中"]`) agora cai no padrão com aviso, e o card do cargo nomeado sai. Fecho também o limite que o arquiteto registrou: card de ATUALIZAÇÃO sem filtro conferido por igualdade. `bot.py` e `.env.example` não foram tocados.
Arquivos: `config/loader.py`, `src/core/filtro_cargo.py`, `tests/test_config_loader.py`, `tests/test_filtro_cargo.py`, `tests/test_concurso_bot.py`. Todos dentro do `toca`; nenhum fora. `.env.example` intocado (a redação «item vazio ou que não é texto» segue verdadeira, como previu o arquiteto).
Commits: 0d5c2f7 test: item que normaliza vazio invalida a chave no loader e lista sem molde nao e filtro, sem suprimir o card; card de atualizacao sem filtro conferido por igualdade · 32ce22e test: o aviso da chave invalida diz o item recusado de cada caso, nao um item fixado so para o caso chines · 3ad0fc8 fix: o loader valida item de cargos_aceitos pelo normalizar_nome, e lista que tinha item e ficou sem molde nao e filtro · 283b8b4 docs: item de cargos_aceitos valido e o que normalizar_nome nao esvazia, e lista sem molde nao e filtro
Testes: `"C:/Users/Lucas/Documents/automation/monitor_concursos/.venv/Scripts/python.exe" -m pytest -q -rs` → base 2dc77e7: 883 passed / 0 failed / 0 skipped, 68.95s · ponta 283b8b4: 893 passed / 0 failed / 0 skipped, 68.34s. `--collect-only -q` na ponta: `893 tests collected`. Sem marcadores nem variáveis de ambiente definidas por mim; ambiente herdado; lint não configurado. Os +10 são exatamente os testes novos: 3 (loader) + 1 (módulo) + 3 (cadeia no bot) + 3 (guarda do card de atualização). Remoções em arquivos de teste na volta: 0 (`git diff 2dc77e7..HEAD -- tests | grep -c '^-[^-]'` → 0).
Testes que nascem verdes: `test_card_de_atualizacao_sem_filtro_sai_identico_ao_de_hoje` (3 casos: área sem a chave, lista sem nome, Gran). É a guarda que o arquiteto pediu no item 4: o texto do card não muda nesta volta, então o teste não pode nascer vermelho. Provei que tem dentes por mutação (M7 abaixo): 3 failed. Os outros 7 novos nasceram vermelhos.

## Retorno do revisor — cada exigência, o que foi feito e onde

**1. O loader decide pela MESMA função que o filtro usa.**
`config/loader.py:139`: `_e_item_de_cargo` passou a ser `isinstance(valor, str) and bool(normalizar_nome(valor))`; import em `config/loader.py:22`. O resto da regra ficou como estava (`config/loader.py:142-172`): um item inválido invalida a chave inteira, que cai em `None` com warning; a lista vazia explícita continua válida e respeitada.
Teste, pela entrada pública (`load_monitor_targets` via `_carregar_alvos`): `tests/test_config_loader.py:637` `test_item_que_normaliza_vazio_invalida_a_chave_inteira_e_avisa`, três casos — isolado `["中"]`, isolado em grego `["αλφα"]`, misto `["artes", "中"]` — conferindo `is None`, exatamente 1 warning com `cargos_aceitos`, e o item recusado dentro do aviso.

**2. O módulo também se protege (parte do arquiteto).**
`src/core/filtro_cargo.py:111`, dentro de `filtro_de_config` (linha 92): lista que tinha item e cujo `FiltroCargo` ficou com `itens == ()` devolve `None`; `[]` continua devolvendo `FiltroCargo(())`. O módulo segue puro: nenhum log nele, quem avisa é o loader.
Teste de módulo: `tests/test_filtro_cargo.py:166` `test_lista_que_tinha_item_e_ficou_sem_molde_nao_e_filtro`.

**3. Os testes que o parecer pediu.**
- Item inválido isolado e misturado → `None` com aviso, no `tests/test_config_loader.py`: exigência 1 acima.
- Cadeia configuração → bot, provando que a config não suprime o card de cargo nomeado: `tests/test_concurso_bot.py:3633` `test_cargos_aceitos_sem_palavra_nenhuma_nao_suprime_o_card`, três casos: `pelo-loader-isolado`, `pelo-loader-misto` (JSON → `load_monitor_targets` de verdade → `ConcursoBot({**base_config, **alvo})`, com o aviso do loader conferido) e `direto-ao-bot` (config escrita à mão, sem loader, que é onde a guarda do item 2 atua). Nos três o card sai e é igual a `CARD_NOVO.format(data=_amanha(), cargo="")`, ou seja, o card de hoje, sem linha de cargo.
- Teste de módulo para o item 2: exigência 2 acima.

**4. Identidade do card de ATUALIZAÇÃO sem filtro, por igualdade.**
`tests/test_concurso_bot.py:3749` `test_card_de_atualizacao_sem_filtro_sai_identico_ao_de_hoje`, com `CARD_ATUALIZACAO.format(data=_amanha(), cargo="")` nos dois casos do MCP e um literal escrito à mão para o caso Gran (mesmos três casos do card de NOVO). Guarda, declarada acima.

**O que NÃO é desta volta** (os quatro cruzamentos do retorno como NOVO, ordem de commits da volta 1, pendências, padrão de dublês): não tocados, conforme o arquiteto.

## Prova

**Base e ponta.** Medidas por mim, na árvore limpa: 883 → 893, zero pulados (números colados acima).

**Vermelho antes do verde.** Rodado em 0d5c2f7, antes de qualquer código: `-k "item_que_normaliza_vazio or lista_que_tinha_item or cargos_aceitos_sem_palavra or card_de_atualizacao_sem_filtro"` → `7 failed, 3 passed`. As sete falhas por asserção do corpo, nenhuma por coleta, importação ou sintaxe:
- loader (3): `assert ['中'] is None`, `assert ['αλφα'] is None`, `assert ['artes', '中'] is None` — o loader aceitava o item cru;
- módulo (1): `assert FiltroCargo(itens=()) is None` — montava o filtro que recusa tudo;
- bot (3): `pelo-loader-isolado` e `direto-ao-bot` com `assert 0 == 1` em `len(textos)` (área silenciada, zero cards); `pelo-loader-misto` com o card saindo **com** a linha `🎯 Cargo: PEB II - ARTES`, quando a área sem filtro deveria dar o card de hoje. É a segunda linha da tabela do arquiteto, visível no card.
- As 3 guardas do card de atualização passaram nesse mesmo commit (declaradas).

**Reprodução da tabela do arquiteto antes do conserto** (mesmo interpretador, `_config_por_area` → `filtro_de_config` → `decidir_cargos` com `PROFESSOR DE ARTES`): `["中"]` → loader devolve cru, `itens=()`, `entra=False nenhum_cargo_aceito`, 0 avisos; `["artes", "中"]` → `itens=('artes',)`, passa, 0 avisos; `[]` → `itens=()`, recusado. Bate linha por linha com o relatório do arquiteto.

**Mutação, um mutante por vez, `git diff -U0` conferido antes de cada teste e `git checkout` depois** (árvore limpa ao final de cada um). Critério de parada do ticket: mutante que faça uma área parar de notificar e passe pela suíte reprova sozinho.

| mutante | onde | resultado |
|---|---|---|
| M1 loader volta a decidir por `isalnum()` | `config/loader.py:139` | testes do loader: **3 failed** (os três do item 1); cadeia no bot: **2 failed** (`pelo-loader-isolado`, `pelo-loader-misto`), 1 passed (`direto-ao-bot`, protegido pela guarda do módulo) |
| M2 guarda do módulo desligada | `src/core/filtro_cargo.py:111` | `tests/test_filtro_cargo.py`: **1 failed** (o teste novo); cadeia no bot: **1 failed** (`direto-ao-bot`), 2 passed (protegidos pelo loader) |
| M3 padrão recusa em vez de aceitar | `decidir_cargos` | **1 failed** (`test_area_sem_a_chave_nao_recusa_nenhum_cargo`) |
| M4 lista vazia tratada como chave ausente | `filtro_de_config` | **1 failed** (`test_lista_vazia_explicita_e_diferente_de_chave_ausente`) |
| M5 config inválida fail-closed (devolve `[]`) | `_normalize_cargos_aceitos` | **13 failed** (os 10 de `test_config_invalida_cai_no_padrao_e_avisa` + os 3 novos) |
| M6 casamento por substring | `_cargo_passa` | **4 failed, 1 passed** (mesma contagem da volta 1) |
| M7 card de ATUALIZAÇÃO ganha texto a mais | `bot.py`, card de atualização | **3 failed** (a guarda do item 4) |

M3, M4, M5 e M6 são os quatro mutantes obrigatórios do ticket, refeitos porque toquei exatamente nas funções onde eles moram; os quatro continuam morrendo nos testes nomeados. Nenhum mutante que silencia área sobrevive.

**Busca do mesmo padrão no repo inteiro** (regra da segunda volta):

```
grep -rn "isalnum" --include=*.py src config main.py scripts
→ (sem saída)
grep -rn "normalizar_nome\|_NAO_ALFANUM" --include=*.py src config main.py scripts | grep "import\|loader.py"
→ src/core/filtro_cargo.py:48 · src/database/manager.py:138 · src/scrapers/pci_comum.py:22
  src/utils/esfera.py:38 · config/loader.py:22 (mais as linhas de docstring do loader)
grep -n "normalizar_nome" src/scrapers/pci_comum.py
→ 81: t = normalizar_nome(titulo)   ·   121: mes = _MESES.get(normalizar_nome(mes_txt))
```

Não havia outro `isalnum()` em código de produção: o que troquei era o único. Os outros consumidores de `normalizar_nome` são identidade de órgão, esfera, título e nome de mês — nenhum valida item de configuração. Os demais itens de config do loader (`chat_ids`, `keywords_*`, `pci_slugs`, `pci_mcp_cargos`, linhas 28/42/50/95) são aceitos quando não estão em branco, e não são consumidos por `normalizar_nome`, então não têm uma segunda definição com que discordar. A fenda era só desta chave.

Desvios e riscos:
- **Dois `test:` seguidos.** O primeiro (0d5c2f7) saiu com um erro meu: no caso grego eu afirmava `"中" in avisos[0]`, quando o aviso traz corretamente `['αλφα']`. O produto estava certo; corrigi o teste para procurar o item ruim de cada caso (32ce22e), **antes** do `fix:`, e reconfirmei o vermelho com a correção guardada em stash: `-k item_que_normaliza_vazio` → `3 failed`, todos em `is None`. Não reescrevi história.
- **Leitura da guarda do módulo, para o revisor contestar se quiser.** O arquiteto escreveu «lista que tinha item e cujos itens todos normalizam para vazio». Apliquei a forma geral: lista **com entradas** cujo `FiltroCargo` fica sem molde devolve `None`, o que inclui item que não é texto (`[5, None]`). Motivo: `itens == ()` é o único estado que recusa tudo, e o loader também recusa esses; fazer o módulo devolver `FiltroCargo(())` para `[5]` seria preservar justamente o caminho calado. Está fixado no teste (`filtro_de_config([5, None]) is None`).
- **Módulo não invalida a chave inteira.** `filtro_de_config(["artes", "中"])` continua `("artes",)`: invalidar a chave por um item ruim é regra do loader (um aviso, no lugar certo), e o teste do módulo fixa essa divisão para a guarda não parecer que estende mais do que deve.
- **Dois acréscimos além da letra do pedido**, ambos pequenos: o caso `direto-ao-bot` no teste da cadeia (para provar a guarda do item 2 através do bot, e não só no módulo) e o literal do card de ATUALIZAÇÃO do Gran (o teste do card NOVO já tem o caso Gran; escrevi o literal à mão a partir do texto do bot, não de uma execução).
- **`config/loader.py` passou a importar `src.utils.text`.** Antes a pasta `config/` não dependia de `src/`. O módulo importado é stdlib puro e não importa `config`, então não há ciclo; `main.py`, único importador fora dos testes, já importa os dois pacotes. Mudança de 1 linha no `fix:`.
- **Um `docs:` além do «fix: + test:».** As docstrings de contrato descreviam o predicado antigo («texto com alguma letra ou digito»); como código e documentação não vão no mesmo commit, ficaram em 283b8b4. Só docstring: 25 inserções, 10 remoções, zero linha de código.
- **Ordem de «suíte inteira antes de comitar o fix».** Comitei o `fix:` depois de rodar só os três arquivos (280 testes, todos verdes), e rodei a suíte inteira logo em seguida (893 verdes, 3ad0fc8). O resultado é o mesmo, mas a ordem foi invertida em relação à regra.
- **Escopo fechado.** `src/core/bot.py` foi mutado só para a prova M7 e restaurado com `git checkout`; `git status --short` limpo depois de cada mutante. Nenhum arquivo de `kanban/`, `.esteira/` ou `.env*` comitado. Sem push, pela regra do projeto.
- **Fora do alcance da prova:** não medi guarda por guarda da volta 1, e não remediei os vermelhos intermediários da volta 1. O mutante M7 foi aplicado com a ferramenta de edição e não pelo script (a âncora do script estava errada e ele não aplicou); a contagem «3 failed» é da rodada com a ferramenta.

Pendências:
- Rótulo legível do motivo `nenhum_cargo_aceito` no resumo semanal (`resumo_filtrados._rotulo_de`), fora do `toca` — já registrada na volta 1.
- Conflação de lista ausente e lista vazia em `src/scrapers/pci_mcp_scraper.py`, fora do `toca` — já registrada; com as duas guardas desta volta, segue sendo imprecisão (sobra um card), não silêncio.
- Documentação fora do `toca` (README e afins) ainda sem a chave `cargos_aceitos`.
- Decisões do dono sobre conteúdo por área (música/teatro/dança, filosofia, corte geográfico) e sobre bypass do filtro para `seguindo`.
- Nenhuma pendência nova aberta por esta volta.
