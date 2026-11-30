APROVADO COM RESSALVAS
Esteira: revisor · codex-terra (gpt-6.1-terra) · nível M- · esforço medium · 2026-11-30 11:30 → 2026-11-30 11:33 (4 min)
Resumo: A revisão confirmou o repasse por área das duas chaves, os padrões, o aviso para valores inválidos e a preservação do modo legado. As duas regressões falham pelo sintoma original no commit de testes e a suíte passa na base e na ponta.
Arquivos: config/loader.py, tests/test_config_loader.py, .env.example e docs/specs/SPEC-001-pci-mcp-e-elegibilidade.md; todos no toca. Este relatório fica em .esteira/, fora do diff versionado.
Commits:
- f350bf2 test: as chaves do freio e de fonte parada escritas no json chegam ao alvo
- e84db44 fix: loader repassa limite do freio e dias de fonte parada por area
- 45c1d02 docs: dez chaves por area na spec, no env.example e nos docstrings do loader
- 5678f69 test: valor invalido nas duas chaves cai no padrao com aviso, nao erro, no log
- d4f0001 fix: valor invalido nas duas chaves loga warning, como os quatro normalizadores irmaos
- 298a994 docs: valor invalido por area e aviso, sem hedge de erro nos textos

Spec:
- O caminho público e os testes em tests/test_config_loader.py:350 demonstram os dois valores escritos; o teste de áreas distintas verifica isolamento. O loader normaliza e entrega as duas chaves em config/loader.py:208. Ausência, valores inválidos com WARNING e modo legado têm testes específicos em tests/test_config_loader.py. Os padrões 3 e 21 constam da tabela em docs/specs/SPEC-001-pci-mcp-e-elegibilidade.md:169 e da documentação do ambiente. O comportamento atende à configuração de N exigida em docs/specs/SPEC-003-identidade-do-concurso-e-cota-da-llm.md:220. A nota histórica de dívida da SPEC-003 aplica-se até a integração.
- A dependência T-024 é ancestral de HEAD; o diff não inclui arquivos fora do toca. Não identifiquei alteração fora do escopo ou conflito normativo.

Prova:
- Comando medido na base 4686c4d e na ponta 298a994, em worktree destacado e no worktree do ticket respectivamente, sem variáveis de ambiente ou marcadores adicionais: "C:/Users/Lucas/Documents/automation/monitor_concursos/.venv/Scripts/python.exe" -m pytest -q -rs. Base: 690 passed, 0 failed, 0 skipped; ponta: 696 passed, 0 failed, 0 skipped. A diferença corresponde aos seis testes acrescentados. O implementador relatou 696 na base 45c1d02 da segunda volta e 696 na ponta; essa base é posterior à base de integração aqui medida, por isso os números são compatíveis. Lint não configurado.
- No worktree destacado em f350bf2, o mesmo Python com -m pytest -q tests/test_config_loader.py -k 'test_limite_do_freio_escrito_no_json_chega_ao_alvo or test_dias_fonte_parada_escrito_no_json_chega_ao_alvo' produziu 2 failed, 39 deselected: ambas falharam com KeyError para a respectiva chave ausente. É o sintoma original na interface pública. A sequência test/fix/docs está visível nas duas voltas. Não foi feita mutação; para o nível P+ a prova dos vermelhos foi verificada diretamente.
- Testes que nascem verdes: nenhum declarado; os dois testes do sintoma foram medidos vermelhos. Não medi isoladamente o nascimento dos demais testes.
- git grep -n "[DEBUG-" com o colchete escapado não encontrou registros; worktrees temporários foram removidos. O estado do worktree do ticket permaneceu limpo antes deste relatório.

Padrões:
- A alteração segue as regras de idioma, sem nova dependência e sem acesso real à rede nos testes novos. REGRAS.md não existe na raiz; foram conferidas as regras do projeto fornecidas na instrução do revisor e as ADRs pertinentes. Nenhum cheiro de código relevante identificado.
- Ressalva de processo: a decisão do arquiteto pediu um único commit novo na segunda volta; houve três commits para separar teste, código e documentação. A história está preservada e o desvio não compromete o comportamento; cabe à retrospectiva.

Desvios e riscos: A comprovação de ausência de WARNING em cada entrada individual não é feita: o teste exige ao menos um aviso para cada chave, embora a implementação registre um aviso para cada valor inválido. A SPEC-003 mantém a nota histórica até a integração. O relato do implementador sobre o vermelho da segunda volta não foi medido separadamente.
Pendências: Nenhuma exigência para esta entrega. As pendências anteriores aceitas pelo arquiteto permanecem fora do escopo.
