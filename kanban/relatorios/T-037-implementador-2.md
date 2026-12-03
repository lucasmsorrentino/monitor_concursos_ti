ENTREGUE
Esteira: implementador · glm (zai-coding-plan/glm-5.4) · nível M+ · esforço high · 2026-12-03 16:18 → 2026-12-03 16:56 (39 min)
Resumo: Volta 2, sem `fix:`, como o arquiteto desenhou. Um teste novo liga a porta do MCP de verdade a escrita: o item nao e escrito a mao, sai do `PciMcpScraper` real lendo a resposta gravada do servidor e segue pela rodada ate a linha do banco de verdade, lida de volta por `buscar_registro`. Os nove concursos da resposta ficam com o cargo que o servidor escreveu, conferido por literal. Nenhuma linha de producao mudou, nenhum teste antigo foi tocado e `mock_deps` segue intacto.
Arquivos: `tests/test_concurso_bot.py` (dentro do `toca`): +96 linhas no `test:`, +5 no `docs:`, 0 removidas. Nenhum arquivo novo, nenhuma fixture nova (reaproveitada `tests/fixtures/pci_mcp/tools_call_analista_de_sistemas.json`, ja no repo desde `768f60d`). Nada fora do `toca`.
Commits:
- `fb4b460 test: a porta do MCP de verdade e a escrita falam a mesma chave de cargo`
- `e2d0694 docs: o cabecalho de test_concurso_bot diz onde o banco e a porta do MCP rodam de verdade`
Testes: `"C:/Users/Lucas/Documents/automation/monitor_concursos/.venv/Scripts/python.exe" -m pytest -q -rs` → base `a23a310` 820 passed / 0 failed / 0 skipped (numero do prompt: o revisor mediu e o arquiteto confirmou; nao medi de novo) · ponta `e2d0694` 821 passed / 0 failed / 0 skipped (`821 passed in 106.37s`; o `-rs` nao listou nada). `--collect-only -q` na ponta: `821 tests collected`. 820 + 1 = 821: so o teste novo entrou. Condicao: suite inteira, Windows, interpretador da venv do repo, sem marcadores e sem variavel de ambiente no comando. Lint: nao configurado, nao rodado.
Testes que nascem verdes: `TestAcordoDaChaveDeCargoEntreAPortaMcpEAEscrita::test_cargo_do_servidor_chega_a_linha_pela_porta_do_mcp` (`tests/test_concurso_bot.py:3210`) nasce verde por desenho: o encanamento existe desde a volta 1 e o arquiteto pediu a volta sem `fix:`. E guarda declarada; o valor dela esta em «Prova», com o vermelho na base `ed2a590` e tres mutantes mortos.
Desvios e riscos: nenhum desvio de escopo. O teste novo ainda usa `mock_deps` para Gran, IA, notificador e callback (o arquiteto mandou nao tocar; o Gran nao e exercitado, devolve `[]`). Existe em `data/` do worktree um `concursos.db` ignorado, com ultima modificacao 15:41 (volta 1); nao e desta volta, nao aparece no `git status` e eu nao apaguei, porque a regra do projeto manda nao tocar nele. Detalhes abaixo.
Pendências: (1) o mesmo buraco de contrato para as chaves do v6 (`regiao`, `uf`, `cargos_total`, `vagas_salario`), medido nesta volta; (2) os 20 pontos anteriores em que `tests/test_concurso_bot.py` substitui uma porta do PCI; (3) contrato da porta real para `PciScraper`, `PciNacionalScraper` e Gran; (4) as duas pendencias da volta 1 (chave ausente no MCP e cargo na fusao de linhas); (5) filtro e card, ticket seguinte.

## Retorno do revisor: exigencia por exigencia

O parecer traz uma **Exigência**, com tres partes. Nenhuma foi ignorada em silencio: as duas que nao fiz sao as que o arquiteto vetou, com a medicao registrada no ticket.

| Exigencia do parecer | O que fiz | Onde |
|---|---|---|
| Exercitar `ConcursoBot` com as portas e os componentes internos reais, substituindo so fronteiras externas (`:3051` e `:3084`; portas substituidas em `:3097`, `:3104`, `:3116`) | Atendida no recorte do arquiteto (veredito, itens 1 e 2). As tres portas **nao** foram refeitas pela rede: nao e deste ticket. O nucleo real do achado (nenhum teste provava que a chave que a porta escreve e a que a escrita le) fechou com **um** teste: `PciMcpScraper` de verdade, resposta gravada, rede como unica fronteira dublada na porta, banco de verdade | `tests/test_concurso_bot.py:3143` (classe), `:3210` (teste), `:3216` (duble da rede); commit `fb4b460` |
| Para o Gran, verificar ausencia sem aviso/falha **e o card completo por literal independente** | Ausencia sem falha ja estava provada e segue igual (`registro["cargos"] is None`, `problemas == []`, `bot.falhou is False`). Igualdade de card **nao** foi escrita: item 3 do veredito («Nao escreva teste de igualdade de card nesta volta») | `tests/test_concurso_bot.py:3057`, inalterado |
| Preservar a proibicao de rede real | Preservada. O teste novo dubla `src.scrapers.pci_mcp_scraper.requests.post`; nenhuma outra chamada sai da maquina | `tests/test_concurso_bot.py:3216` |

Os 15 testes da volta 1 (o delta 805 → 820) estao intactos: o diff `a23a310..e2d0694` so acrescenta linhas (96 + 5, nenhuma removida).

## O teste novo

- **Costura:** `ConcursoBot(config).executar()` ate `DatabaseManager.buscar_registro`, o par publico, com a porta real no meio. Sobrevive a refatoracao que nao mude o comportamento.
- **Dubles:** so o `requests.post` da porta (rede, fronteira de terceiro). `mock_deps` cuida de Gran, IA, notificador e callback, sem alteracao. O banco e o de verdade, em arquivo temporario (`_banco_de_verdade`, helper que ja existia no arquivo).
- **Oraculo:** `LINHAS` (`:3167`), nove entradas `pci_id -> (nome, cargos)`, copiadas a mao da resposta gravada. Nenhuma esperanca relê a fixture nem sai do mapeador.
- **Nao depende do relogio:** hoje (03/12/2026) dois itens (TRF3 e Camara de Unai) tem prazo passado e sao gravados em silencio; os outros sete seguem para o card pelo notificador dublado. Todo caminho da rodada grava o cargo, e e isso que a assercao confirma.
- **O literal pegou erro meu:** duas transcricoes erradas (Banestes e UFMS com `INFORMÁTICA` onde a resposta diz `INFORMAÇÃO`) ficaram vermelhas antes do commit e foram corrigidas contra a fixture. E a evidencia de que o oraculo e mesmo escrito a mao.

## Prova

- **Vermelho na base.** Worktree temporario destacado em `ed2a590` (antes do encanamento) com o arquivo de teste novo por cima: `pytest -q tests/test_concurso_bot.py::TestAcordoDaChaveDeCargoEntreAPortaMcpEAEscrita` → `1 failed`, `KeyError: 'cargos'` na linha da assercao. A linha existe, mas nao carrega cargo: falha do corpo do codigo sob teste, nao de coleta nem de importacao. Worktree removido em seguida (`git worktree list` sem ele).
- **Mutantes.** Cada um aplicado na arvore sobre `fb4b460`, com o diff conferido antes de rodar, desfeito com `git checkout --` e a arvore conferida limpa depois (`git status --short` vazio).

| Mutante | Diff | Teste novo | Suite inteira (`pytest -q --tb=no`) |
|---|---|---|---|
| A: a porta renomeia a chave do item (`"cargos"` → `"cargos_mcp"`, 4 pontos; a leitura do payload bruto segue `"cargos"`) | `src/scrapers/pci_mcp_scraper.py:111-113, 201` | morre: `AssertionError: concurso 295546`, `None == ['ANALISTA DE SISTEMAS']` | `3 failed, 818 passed`: o teste novo + 2 de `tests/test_pci_mcp_scraper.py`. **Os 15 da volta 1 seguem verdes** |
| B: a escrita le outra chave (`dados.get("cargos_da_porta")`) | `src/core/bot.py:1153` | morre: `None == ['ANALISTA DE SISTEMAS']` | `4 failed, 817 passed`: o teste novo + os 3 parametrizados da volta 1 |
| C: a porta devolve `[]` em vez do cargo do servidor | `src/scrapers/pci_mcp_scraper.py:201` | morre: `[] == ['ANALISTA DE SISTEMAS']` | `3 failed, 818 passed`: o teste novo + 2 de `tests/test_pci_mcp_scraper.py`. Os 15 seguem verdes |

O mutante A e a prova do buraco que o arquiteto descreveu: com a porta renomeada, antes desta volta nenhum teste do bot caia, e a producao gravaria ausencia de cargo em todo concurso, calada.

## Mesmo padrao no repo (busca)

**1. O padrao que o revisor apontou** (substituir uma porta do PCI dentro de `src.core.bot`):

```
grep -rnoE 'mocker\.patch\(\s*"src\.core\.bot\.(Pci|Gran)[A-Za-z]+' tests/ | wc -l
23
grep -rlE 'src\.core\.bot\.(PciScraper|PciMcpScraper|PciNacionalScraper|GranScraper)' tests/
tests/test_concurso_bot.py
```

As 23 linhas, todas em `tests/test_concurso_bot.py`: 34 (o `GranScraper` da fixture `mock_deps`), 1037, 1300, 1534, 1558, 1575, 1595, 1611, 1681, 1824, 1855, 1900, 1916, 1933, 2040, 2087, 2335, 2422, 2569, 2715, e as tres deste ticket em 3103, 3110 e 3122. Os 20 pontos anteriores ao ticket nao foram tocados: e a costura estabelecida do arquivo, atravessada por 33 tickets, e refaze-la e mudanca de nivel G (veredito do arquiteto, item 1).

```
grep -c "mock_deps" tests/test_concurso_bot.py      → 676 linhas
grep -c "^class Test" tests/test_concurso_bot.py    → 21 classes
git show a23a310:tests/test_concurso_bot.py | grep -c "mock_deps"          → 672
git show a23a310:tests/test_concurso_bot.py | grep -c "^class Test"        → 20
```

Antes desta volta: 672 linhas em 20 classes, como o arquiteto mediu. O teste novo acrescenta 4 linhas e 1 classe; `mock_deps` em si nao mudou.

**2. Onde a fronteira de rede de uma porta ja era dublada, e quem sobe o bot:**

```
grep -rnoE "src\.[a-z_.]+\.requests\.(get|post)|requests\.(get|post|Session)\(" tests/ | grep -v test_telegram_notifier
tests/test_concurso_bot.py:3216:src.scrapers.pci_mcp_scraper.requests.post      (o teste novo)
tests/test_concurso_bot.py:3743:src.notifiers.telegram.requests.post             (o notificador, anterior)
tests/test_pci_mcp_scraper.py:63:src.scrapers.pci_mcp_scraper.requests.post     (os testes da propria porta)
tests/test_pci_mcp_scraper.py:234:src.scrapers.pci_mcp_scraper.requests.post
tests/test_pci_mcp_scraper.py:251:src.scrapers.pci_mcp_scraper.requests.post
tests/test_pci_mcp_scraper.py:288:src.scrapers.pci_mcp_scraper.requests.post

grep -rlE "ConcursoBot\(" tests/
tests/test_concurso_bot.py
grep -rnoE "\b(PciMcpScraper|PciScraper|PciNacionalScraper|GranScraper)\(" tests/ | sed -E 's/:[0-9]+:/:/' | sort | uniq -c
      5 tests/test_gran_scraper.py:GranScraper(
     22 tests/test_pci_mcp_scraper.py:PciMcpScraper(
      5 tests/test_pci_nacional_scraper.py:PciNacionalScraper(
      6 tests/test_pci_scraper.py:PciScraper(
grep -nE "get_html|_chamar\(|capturar_html|BaseScraper" tests/test_concurso_bot.py | head -n 5
(sem saida)
```

So um arquivo constroi o bot, e ele nao instanciava nenhum scraper real nem dublava a rede de porta por outra costura (`get_html`, `_chamar`, `BaseScraper` nao aparecem nele). Antes desta volta, nenhuma porta real alimentava o bot em teste algum do repo; a unica e a do MCP, agora.

**3. O mesmo buraco de contrato para outras chaves (medido, fora do teto do ticket).** O bot le do item, alem de `cargos`, as chaves `regiao`, `uf`, `cargos_total` e `vagas_salario`, e os testes do v6 tambem as plantam a mao (`_item_mcp`, `tests/test_concurso_bot.py:2354`). Medi com um mutante so para isso, a porta renomeando `"regiao"` → `"regiao_mcp"` em `src/scrapers/pci_mcp_scraper.py:203`:

```
pytest -q --tb=no    → 2 failed, 819 passed   (os 2 em tests/test_pci_mcp_scraper.py; nenhum no bot)
```

E o mesmo defeito, com consequencia maior: `regiao` e a porta de entrada do filtro salarial (`_avaliar_e_notificar`, `src/core/bot.py:1528`), e com a chave renomeada o filtro pararia de avaliar todo item do MCP sem nenhum teste do bot cair. Desfeito com `git checkout`, arvore conferida limpa. Nao corrigi: muda o sujeito do teste de cargo para o item inteiro, e isso e decisao do arquiteto (pendencia 1).

## Desvios e riscos

- Nenhum arquivo de resposta gravada novo: o arquiteto pediu que eu declarasse se criasse um, e nao criei.
- Os numeros de linha dos testes da volta 1 andaram +6 (import de `Path` e cabecalho): o Gran foi de `:3051` para `:3057`, o parametrizado de `:3084` para `:3090`, as tres portas para `:3103`, `:3110`, `:3122`.
- `data/concursos.db` ignorado no worktree (ver Resumo). Se alguma suite ou script da volta 1 escreveu no caminho padrao, vale o arquiteto olhar; os testes desta volta usam `tmp_path`.
- Documentacao: so o cabecalho de `tests/test_concurso_bot.py` mudou (dizia que **todos** os subsistemas sao dublados). `CLAUDE.md` e `CLASS_DIAGRAM.md` nao citam testes nem contagem, e a assinatura de `atualizar_concurso` nao mudou; nao havia o que tocar.
- Sem push, como manda a regra do projeto. `.esteira/` nao entra em commit.

## Pendências

1. **Contrato das chaves do v6 entre a porta do MCP e a escrita** (medido acima). Recomendo um ticket curto que estenda o teste novo com literais de `uf`, `regiao` e `cargos_total` lidos da mesma resposta gravada: as linhas ja estao la, o custo e de tres assercoes. Custo de nao fazer: um renomeio na porta desliga o filtro salarial em silencio.
2. **Os 20 pontos anteriores** em que `tests/test_concurso_bot.py` substitui uma porta do PCI, e o `mock_deps` (676 linhas, 21 classes): ressalva com destino escrito, como o arquiteto decidiu.
3. **Contrato da porta real para `PciScraper`, `PciNacionalScraper` e Gran**: o arquiteto escolheu «uma porta basta»; as outras seguem provadas so por itens escritos a mao.
4. **Da volta 1, para o arquiteto** (o revisor tambem as listou): `src/scrapers/pci_mcp_scraper.py:201` converte chave ausente em lista vazia na porta; a fusao em `src/database/manager.py:1050` nao preserva a coluna `cargos` da linha fundida.
5. **Filtro por cargo e card com cargos**: ticket seguinte (R-125).
