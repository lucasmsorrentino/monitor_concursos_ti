# SPEC-004 — As areas de conhecimento, e por que so TI filtra

> **Estado:** vigente desde 16/03/2026, escrita em 02/12/2026.
> **O que ela e:** **extracao, nao proposta.** Nenhum requisito desta spec e novo. Todos descrevem
> comportamento que o codigo ja tem e que os testes ja provam; cada um aponta onde mora e o que o prova.
> Ela existe porque esse comportamento estava espalhado por tres lugares e nenhum deles era uma spec.
> **Itens do pedido que atende:** nenhum. Esta spec **nao pede trabalho**. Ticket que nascer dela esta
> errado, a menos que o dono decida mudar uma das decisoes da secao 4.
> **Depende da SPEC-001:** as dez chaves por area nascem na secao 3.6 dela. Esta spec diz o que acontece
> com as **areas que nao usam nenhuma delas**, caso que a SPEC-001 cobre por omissao.
> **Decisoes que a sustentam:** `docs/adr/0001-mcp-como-unica-porta-do-pci.md`,
> `docs/adr/0002-elegibilidade-pelo-teto-do-concurso.md`, `docs/adr/0005-identidade-do-concurso.md`.
> Os termos sao os do `GLOSSARIO.md`.

## 0. Por que esta spec chega oito meses depois do codigo

O suporte a varias areas entrou em **16/03/2026**, no commit `21b8f38` ("adicionado suporte para multiplas
areas de conhecimento, incluindo sociologia e artes"). A primeira spec do projeto e de **23/11/2026**,
commit `768f60d`, 36 commits depois. **Oito meses.** A esteira guiada por especificacao chegou quando as
areas de Educacao e de Sociologia/Artes ja estavam em producao havia dois trimestres, e as tres specs que
existiam foram escritas para o trabalho que vinha dali pra frente, que era todo de TI.

Nada foi perdido no caminho: `git log --all --diff-filter=D` e `--diff-filter=R` sobre `docs/**` voltam
vazios, nos dois casos. **Nenhuma spec foi apagada nem renomeada em nenhum commit, em nenhuma branch.**
Nao houve perda; houve uma ausencia que ninguem tinha notado, porque o comportamento estava escrito, so nao
estava num lugar com numero de requisito para ticket citar. Ele estava em tres:

| Onde | O que tem | Tamanho |
| :-- | :-- | :-- |
| `CLAUDE.md`, secao de configuracao | os dois modos, as dez chaves com padrao e comportamento em valor invalido, os slugs vivos por area, e a regra de que elegibilidade e so de TI | 27 linhas, ~694 palavras |
| `.env.example` | a superficie de configuracao documentada, com o exemplo das tres areas inteiro e a documentacao chave por chave | o arquivo quase todo |
| `SPEC-001 §3.6` e requisitos avulsos | a tabela das dez chaves, e seis requisitos escritos em linguagem por area | R-05, R-14, R-20, R-83, R-96, R-97 |

Desses seis requisitos, **quatro valem para as tres areas** (R-05, do `keywords_exclude`; R-83, R-96 e R-97,
de identidade e colisao). Os outros dois, **R-14 e R-20, estao escritos por area mas valem so para TI** pela
regra da secao 2.1. Esse descasamento, mecanismo generico e regra de produto restritiva, e a razao principal
de esta spec existir: ele so era visivel para quem lesse as tres fontes juntas.

## 1. O que existe, medido

### 1.1. As tres areas

| Area | `display_name` | Porta principal | Portas de reserva (08/08/2026) | Elegibilidade |
| :-- | :-- | :-- | :-- | :-- |
| `TI` | Tecnologia da Informacao | porta do MCP, 13 termos em `pci_mcp_cargos` (136 linhas) | `pci_slugs` **removida** desde a onda do MCP (ADR-0001); Gran, 113 linhas | `filtro_salarial: ativo` |
| `EDUCACAO` | Educacao | `pci_slugs`, 5 slugs e 220 orgaos (**1063 linhas**) | Gran de concursos de educacao, 71 linhas | nenhuma chave |
| `SOCIOLOGIA_ARTES` | Sociologia, Artes e Licenciaturas | `pci_slugs`, 4 slugs e 56 orgaos (**432 linhas**) | Gran de concursos abertos, **2 linhas** | nenhuma chave |

**Corrigido em 02/12/2026, no mesmo dia em que esta spec nasceu.** A versao de manha dizia que a porta
principal das duas areas nao TI era a pagina do Gran, lido do `.env.example`, onde o Gran e o campo `url`
obrigatorio do alvo. **Medido na producao, e falso por volume:** em EDUCACAO o `pci_slugs` responde por 1063
linhas contra 71 do Gran, e em SOCIOLOGIA_ARTES por 432 contra 2. O campo `url` ser obrigatorio na
configuracao nao faz dele a porta que rende; quem rende nas duas areas e a porta de cargo do PCI. A licao e
a de sempre: o `.env.example` diz o que e configuravel, nao o que acontece.

De onde vem cada coluna, para nao confundir exemplo com producao: as **portas** e os `display_name` sao do
`.env.example`, que e o exemplo versionado das tres areas; as **contagens de slug e de orgao** sao do
`CLAUDE.md`, medidas em 08/08/2026; a **elegibilidade** e a regra da secao 2.1. A configuracao de producao
vive fora do repo (`~/concursos-secrets/monitor.env`) e **nao e citada aqui**, porque carrega os chat_ids.

### 1.2. As areas sem spec carregam mais dado que a area com spec

Medido no banco de producao em **02/12/2026**, 1969 linhas em `editais`:

| Area | Linhas | Com `pci_id` | Colisoes de identidade por dia |
| :-- | :-: | :-: | :-: |
| `EDUCACAO` | 1134 | 94% | 4 a 6 |
| `SOCIOLOGIA_ARTES` | 434 | 99,8% | nao medido no periodo |
| `TI` | 401 | 76% | 0 a 3 |

**As duas areas que nao tinham spec respondem por 1568 das 1969 linhas**, quase 80% do dado. A area que
tinha tres specs e a menor das tres, e e tambem a de pior cobertura de chave, 76% contra 94% e 99,8%. Essa
assimetria explica por que os defeitos de identidade de 11/2026 e de 12/2026 apareceram em TI: a chave forte
falta mais la, entao a decisao cai mais vezes na heuristica de nome, que e onde os defeitos moravam. O mesmo
codigo roda nas tres areas, e as outras duas simplesmente batem menos na parte fragil.

### 1.3. O codigo nao conhece area nenhuma pelo nome

Medido em 02/12/2026, sobre `src/`, `config/` e `main.py`: **nao existe um unico ramo condicionado a nome de
area.** A busca por `area ==` e por comparacao com `"TI"`, `"EDUCACAO"` ou `"SOCIOLOGIA_ARTES"` nao devolve
nada. As **nove** ocorrencias do literal `"TI"` em codigo Python sao todas valor padrao ou heranca de
esquema antigo, nunca desvio de fluxo:

- `src/core/bot.py:113` e `src/database/manager.py:299`: padrao de parametro, para config sem area.
- `src/database/manager.py:353`: a migracao v1→v3 marca as linhas velhas como TI, porque TI era a unica area
  que existia quando elas foram gravadas.
- `src/database/manager.py:536`: expressao SQL de queda para esquema anterior a coluna `area`.
- `src/intelligence/langchain_unit.py:113`: `area_context` padrao.
- `config/loader.py:364`, `:366`, `:367` e `:376`: o modo legado de area unica, que **e** a area TI.

Isto importa para ler o resto da spec: **a area e dado, nao codigo.** Tudo que distingue uma area da outra
esta no `MONITOR_TARGETS_JSON`, fora do repo.

## 2. Decisao: a area e um alvo, nao um modo do programa

### 2.1. Por que so TI filtra

A regra esta no `CLAUDE.md` em uma frase: *chaves de elegibilidade sao so de TI; as outras areas ficam com
`pci_slugs`/`pci_nacional` e nunca recebem nenhuma das chaves novas.* Ela parece arbitraria lida sozinha, e
nao e. Tres motivos, todos ja registrados em outro lugar:

1. **A elegibilidade nasceu de um problema de TI.** A ADR-0002 decide o silencio por teto salarial para
   quem acompanha concursos de TI e nao quer ver concurso de prefeitura pequena fora do Sul. As outras duas
   areas sao acompanhadas por outra pessoa, com outro criterio, que nunca foi levantado.
2. **So itens da porta do MCP carregam `regiao`**, e por isso so eles sao avaliados pela elegibilidade
   (`CLAUDE.md`, item 5 da arquitetura). Hoje so TI tem `pci_mcp` ligado. Entao mesmo que uma area nao TI
   recebesse `filtro_salarial: ativo`, o filtro nao teria o que avaliar: os itens do Gran e das portas de
   reserva passariam direto, exatamente como hoje.
3. **Filtro que cala e perigoso em area que nao e sua.** Item filtrado e salvo em silencio e **nunca**
   notifica. Ligar isso numa area cujo criterio nao foi levantado trocaria ruido por buraco, e buraco nao
   aparece no log.

Por isso a regra e de **produto**, nao de configuracao: ela diz o que nao se escreve no
`MONITOR_TARGETS_JSON`, e a razao e a ausencia de um criterio levantado, nao uma limitacao tecnica.

### 2.2. Por que a regra nao precisa de veto, e nao tem

Nao existe guarda no codigo que recuse `filtro_salarial: ativo` numa area nao TI, e **nao deve existir.**
O `_config_por_area` (`config/loader.py:208`) monta as dez chaves para **toda** area, com o mesmo padrao
seguro, e o padrao de cada chave de elegibilidade e "desligado":

| Chave | Padrao | O que o padrao significa para uma area nao TI |
| :-- | :-- | :-- |
| `pci_mcp` | `False` | a porta do MCP nao abre, e sem ela nao ha `regiao` para avaliar |
| `filtro_salarial` | `desligado` | nada e filtrado; a area se comporta exatamente como antes (R-14) |
| `resumo_filtrados` | `nunca` | nenhuma mensagem semanal |
| `corte_fora_sul` | so lido com o filtro ativo | inerte |
| `limite_cards_por_concurso_dia` | `3` | o freio vale igual nas tres areas, e isso e proposital |
| `dias_fonte_parada` | `21` | a sonda de fonte parada vale igual nas tres |

**O padrao e a restricao.** Uma area que nao diz nada sobre elegibilidade recebe o comportamento antigo por
construcao, e um veto seria uma segunda afirmacao da mesma regra, que poderia discordar da primeira. Isso
tem prova medida, dois testes em `tests/test_config_loader.py`:

- `test_alvo_sem_as_chaves_novas_recebe_os_padroes` (linha 242) confere o alvo inteiro contra a tabela da
  secao 3.6 da SPEC-001, tipos incluidos.
- `test_uma_area_filtrando_nao_afeta_a_outra` (linha 341) carrega TI com `filtro_salarial: ativo` e
  EDUCACAO sem chave nenhuma, e afirma que EDUCACAO sai `desligado`. **E a regra desta secao, provada.**

O efeito colateral e bom: o dia em que o dono quiser ligar elegibilidade em EDUCACAO, o trabalho e escrever
a politica da area no `MONITOR_TARGETS_JSON` e ligar `pci_mcp`, sem mexer em codigo. A decisao continua
sendo de produto, e continua sendo dele.

## 3. Requisitos

Todos os requisitos abaixo **descrevem o que ja existe**. Cada um nomeia onde mora e o que o prova. Nenhum
deles pede implementacao.

### 3.1. A area como alvo

- **R-106** Nenhum comportamento do sistema e condicionado ao **nome** de uma area. Nao existe ramo
  `if area == "..."` em `src/`, em `config/` nem no `main.py`; todo literal `"TI"` no codigo e valor padrao
  ou queda de esquema antigo (secao 1.3). Area nova entra por configuracao, sem tocar codigo.
- **R-107** As areas rodam **em sequencia**, uma lista de bots num ciclo (`MultiAreaRunner.executar`), e
  uma area que falha **nao interrompe** a seguinte, mas contamina o resultado: `executar()` devolve False se
  qualquer area falhou, o `main.py` sai com codigo diferente de zero, e o `run_daily.sh` entao **nao grava o
  marcador de sucesso**, de modo que o tick horario seguinte repete o ciclo **inteiro**, inclusive as areas
  que foram bem. E essa repeticao que motiva R-115.
- **R-108** O dado de cada area e separado pela coluna `area`, e a unicidade e por
  `(area, nome, COALESCE(pci_id, ''))` (indice `idx_editais_identidade`, v7). **O mesmo orgao em duas areas
  sao duas linhas legitimas, e isso nao e colisao de identidade.** Toda busca de identidade acontece dentro
  de uma area.
- **R-109** O modo legado de area unica **e** a area TI: o `load_monitor_targets` monta o alvo de queda com
  `area: "TI"` e `display_name: "TI"` a partir de `URL_ALVO` e das variaveis soltas, e esse alvo passa pelo
  mesmo `_config_por_area` que os alvos do JSON. Prova: `test_padroes_valem_no_modo_legado` e
  `test_chaves_por_area_no_modo_legado_via_variaveis`.

### 3.2. A configuracao por area

- **R-110** O `MONITOR_TARGETS_JSON` **tem de estar em uma linha so**. O python-dotenv nao suporta valor
  multilinha, entao formatar o JSON com indentacao quebra o carregamento **em silencio** e o sistema cai no
  modo legado, isto e, vira uma area TI com a URL antiga. Esta e a armadilha de operacao mais caruda do
  arquivo de configuracao, e e por isso que ela esta num requisito.
- **R-111** As dez chaves por area sao montadas pelo **mesmo** `_config_por_area` para **toda** area, do
  objeto do `MONITOR_TARGETS_JSON` ou das variaveis do modo legado. Nao existe caminho de configuracao que
  entregue um alvo com chave faltando: o que falta vira padrao, e o alvo que chega ao bot sempre tem as dez.
- **R-112** **Chave ausente cai no padrao**, e ausencia e distinguida de valor nulo pelo sentinela
  `_AUSENTE`, nao por `None`. A tabela de padroes e a da SPEC-001 §3.6, conferida inteira, com tipos, por
  `test_alvo_sem_as_chaves_novas_recebe_os_padroes`.
- **R-113** **Valor invalido cai no mesmo padrao, com registro no log, nunca no modo mais agressivo.**
  Falha de configuracao pousa sempre no comportamento mais conservador: `filtro_salarial` invalido vira
  `desligado`, `pci_primeira_carga` invalido vira `individual` com aviso (um erro de digitacao nunca pode
  virar silencio), e `pci_mcp` ligado sem `pci_mcp_cargos` vira desligado **com erro no log**, porque porta
  aberta sem termo nenhum e fonte morta.

### 3.3. O que vale igual para as tres areas

- **R-114** **Identidade e colisao valem nas tres areas.** A SPEC-003 inteira (ordem de resolucao, o
  `pci_id` que discorda vencendo o nome, o numero no nome comparado por valor, o indice unico) e cross-area.
  R-83, R-96 e R-97 nao tem recorte por area, e o R-96 e explicito: o freio e por dia e por `id`, **nao por
  area**, porque existe para a classe inteira de defeito.
- **R-115** **Alerta e por area, com tres excecoes globais.** Todo alerta do bot sai no maximo uma vez por
  area por dia, com marcador em `logs/.alerta_<area>_<tipo>`. Sao globais o alerta de LLM sem login, o de
  cota esgotada (uma cota serve todas as areas, e os chats de Educacao e Sociologia/Artes nao podem receber
  copia de instrucao de terminal) e o dead-man do `run_daily.sh`. A colisao de identidade e **por area**, de
  proposito: a colisao e dado de uma area e quem age sobre ela precisa saber de qual. O freio e por area
  **e por concurso**.
- **R-116** As **portas de reserva** sao por area e independentes: `pci_slugs` vazia ou ausente desliga a
  porta de cargo daquela area, e `pci_nacional` e desligada por padrao porque ligar custa uma chamada de LLM
  por item novo. Area com a porta do MCP ligada junto com porta de HTML recebe **aviso** no log, e nada e
  desligado: a escolha e de quem configura (`_avisar_portas_reserva`, ADR-0001).
- **R-117** A **primeira carga** e por area e detectada no banco (`contar_por_fonte('pci') == 0`), nao por
  arquivo de marcacao: `individual` (padrao), `resumo_uf` ou `silencioso`. Da segunda rodada em diante,
  sempre o fluxo normal de um card por novidade. Isso existe porque uma area nova recebe dezenas ou centenas
  de editais de uma vez, e foi o caso de EDUCACAO e de SOCIOLOGIA_ARTES em 03/2026.

### 3.4. O que e so de TI, e por que isso nao precisa de guarda

- **R-118** **As chaves de elegibilidade sao escritas so para a area TI.** Sao elas: `pci_mcp`,
  `pci_mcp_cargos`, `filtro_salarial`, `corte_fora_sul`, `ufs_sem_corte`, `esferas_sem_corte`,
  `cargos_total_inflado` e `resumo_filtrados`. As outras areas ficam com `pci_slugs` e `pci_nacional`.
  **Isto e decisao de produto** (secao 2.1), nao limitacao tecnica, e o motivo e a ausencia de um criterio
  levantado para as outras areas, nao a impossibilidade de aplica-lo.
- **R-119** **A regra do R-118 nao tem veto no codigo, e nao deve ganhar um.** Ela e sustentada pelo padrao
  seguro de cada chave: area que nao declara nada recebe elegibilidade desligada, resumo nunca e porta do
  MCP fechada. Prova medida em `test_uma_area_filtrando_nao_afeta_a_outra`. Ticket que propuser recusar
  essas chaves em area nao TI esta **contrariando esta spec**: ele trocaria uma regra provada por duas
  afirmacoes que podem discordar, e fecharia a porta de o dono mudar de ideia sem mexer em codigo.
- **R-120** A elegibilidade so avalia item que carrega `regiao`, e **so a porta do MCP carrega**. Itens do
  Gran e das portas de reserva de HTML passam sem avaliacao, em qualquer area. Consequencia pratica: ligar
  `filtro_salarial` numa area sem `pci_mcp` nao filtraria nada. R-14 ja diz a metade disso (area com o
  filtro desligado se comporta exatamente como antes); este requisito diz a outra metade, que o filtro ligado
  tambem seria inerte sem a porta.

## 4. Decisoes do dono

Estas decisoes estao **tomadas** e esta spec so as registra. Mudar qualquer uma e decisao dele, e cada
mudanca abre trabalho de verdade.

1. **Elegibilidade continua so em TI** (R-118). **Condicao que reabre:** o dono levantar o criterio de uma
   area nao TI com quem a acompanha. Enquanto o criterio nao existir, ligar o filtro trocaria ruido por
   buraco silencioso.
2. **Nenhum veto no codigo** (R-119). Fica como esta enquanto o padrao seguro continuar sendo o padrao.
3. **O freio e a sonda de fonte parada valem igual nas tres areas**, com padrao `3` e `21`. Nao sao chaves
   de elegibilidade e nao seguem o R-118: eles protegem contra defeito, nao escolhem conteudo.
4. **A regra de ouro das UFs e dos slugs nao e desta spec.** Os valores vivos de `pci_slugs` por area sao de
   08/08/2026 e vivem na configuracao, fora do repo. Esta spec registra que eles existem e quantos sao, nao
   quais.

## 5. Fora de escopo

- **Criar filtro por area fora de TI.** Esta spec registra por que ele nao existe (secao 2.1) e **nao o
  especifica.** Especificar exige o criterio de quem acompanha a area, que ninguem levantou.
- **Mexer no `CLAUDE.md` ou no `.env.example` para "mover" o conteudo para ca.** Os tres lugares continuam
  validos e tem publicos diferentes: o `CLAUDE.md` e para quem programa, o `.env.example` e para quem
  configura, e esta spec e para quem escreve ticket. O que esta spec acrescenta e **numero de requisito**,
  que nenhum dos outros dois tinha.
- **Renumerar R-14 e R-20** para marcar que sao de TI. Eles estao corretos como estao: descrevem o
  mecanismo, que e generico. O recorte de produto e o R-118, e agora existe um numero para apontar.
- **Area nova.** Entra por configuracao (R-106) e nao precisa de spec propria. O que precisaria de spec e
  uma area com **criterio de elegibilidade proprio**, que seria uma SPEC nova, nao uma emenda nesta.
