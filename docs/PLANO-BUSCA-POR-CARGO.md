# Plano: buscar por cargo nas areas que nao sao TI

**Proposta, nao spec.** Nada aqui esta decidido. Ticket que nascer deste arquivo esta errado: ele existe para
o dono escolher entre caminhos medidos, e so depois disso virar `SPEC-005` e tickets.

Data das medicoes: **02/12/2026**. Toda contagem abaixo foi medida, nao estimada; onde o numero e derivado,
esta dito de onde.

## 0. O pedido do dono, na letra dele

> sociologia e tanto vaga para sociologia como pra professor de sociologia. artes e apenas para professor de
> artes. educacao e apenas para vagas que exigem licenciatura em qualquer graduacao, sao vagas bem
> especificas, eu queria que voce bolasse um plano pra buscar essas vagas, seja no gran, no pci, ou em outro
> lugar.

Tres definicoes, e nenhuma delas existe escrita em lugar nenhum do projeto hoje. A `SPEC-004` mediu isso: as
tres areas tem nome, chat e configuracao, e nao tem definicao. Este arquivo e a primeira vez que a definicao
aparece.

## 1. O achado que manda no plano inteiro

As tres definicoes do dono sao **por cargo**: «vaga para sociologo», «professor de artes», «vaga que exige
licenciatura». O sistema inteiro e **por concurso**:

| Camada | Unidade | Evidencia |
|---|---|---|
| Porta do MCP | concurso, com a lista de cargos dentro | `cargos` e `cargos_total` no item |
| Linha do banco | concurso | nenhuma coluna de cargo em `editais` (19 colunas, so `cargos_total`) |
| Identidade | concurso | `(area, nome, COALESCE(pci_id,''))` |
| Card do Telegram | concurso | Instituicao, Status, Fase, Inscricoes ate, link |

O nome do cargo **chega e e jogado fora**. As tres portas do PCI montam a lista `cargos`; nenhuma linha de
`src/core/bot.py`, `src/database/manager.py` ou `src/notifiers/` le essa chave. O unico consumidor e o prompt
da porta nacional.

Consequencia pratica, e e a dor real: num concurso de prefeitura com 49 cargos, o card diz «Prefeitura de
Jaboticabal - SP» e nada mais. Quem recebe tem que abrir o link e procurar se existe a vaga de artes ali
dentro. Quanto mais a busca acerta, pior fica, porque acertar significa trazer concursao grande com uma vaga
boa escondida no meio.

**Sem carregar o cargo ate o fim, nenhuma das tres definicoes e implementavel.** Esta e a peca 1, e ela nao
depende de decisao nenhuma de produto.

## 2. O que a porta do MCP sabe fazer, e o que o projeto usa dela

O servidor oferece **cinco** ferramentas. O projeto usa **uma**.

| Ferramenta | Parametros | Usada? |
|---|---|---|
| `buscar_por_cargo` | `cargo`, `uf` (opcional) | sim, e so o `cargo` |
| `pesquisar_concursos` | `termo` (livre: titulo, orgao ou cargo), `uf` | nao |
| `listar_concursos` | `regiao`, **`professores` (booleano)** | nao |
| `buscar_por_cidade` | `uf`, `cidade` | nao |
| `pesquisar_provas` | `termo` | nao, e nem serve aqui |

O item cru traz onze campos. O `_mapear` da porta descarta dois: `cargos_resumo` e **`formacao`**
(«Medio / Tecnico / Superior»). O `uf` do `buscar_por_cargo` tambem nao e usado, e e justamente ele que
resolve o corte de 200 itens que a ADR-0001 ja previu.

## 3. Sociologia: a busca ja funciona, o volume e pequeno

Medido hoje, concursos distintos por termo:

| Termo | Concursos |
|---|---:|
| `sociologo` | 10 |
| `sociologia` | 9 |
| `professor de sociologia` | 9 |
| `ciencias sociais` | 3 |
| `antropologia` | 0 |
| `antropologo` | 0 |
| **uniao** | **13** |

Treze concursos no pais inteiro. A definicao do dono (bacharel **e** professor) sai dos dois primeiros termos
juntos: `sociologo` pega a vaga de analista/tecnico em sociologia, `professor de sociologia` pega a de sala de
aula. Isso cabe num card por semana, nao precisa de filtro geografico e nao gasta LLM.

## 4. Artes: a busca erra nos dois sentidos, e por isso precisa de regra

A definicao e estreita («apenas professor de artes»), e os termos nao sao.

| Termo | Concursos |
|---|---:|
| `arte` | 135 |
| `professor de arte` | 124 |
| `artes` | 128 |
| `professor de artes` | 119 |
| `educacao artistica` | 5 |
| `artes visuais` | 2 |
| `arte educador` | 0 |
| **uniao** | **135** |

O termo largo (`arte`, 135) traz **15 cargos que nao sao de professor**: ARTESAO (2), ARTETERAPEUTA, INSTRUTOR
DE ARTESANATO, INSTRUTOR DE ARTES MANUAIS, MONITOR DE OFICINAS DE ARTESANATO E PINTURA, MONITOR - ARTES
CENICAS, MONITOR - ARTES PLASTICAS PINTURA EM TELA, TECNICO EM ARTES PLASTICAS, e por ai.

O termo estreito (`professor de artes`, 119) **perde 16 concursos** que o largo acha, e entre eles ha vaga de
sala de aula de verdade, escrita com outro nome: DOCENTE - ARTES VISUAIS, PEB - ARTE, PEB II - ARTES,
PROFISSIONAL DA EDUCACAO - ARTES.

Dai a regra do plano, e ela vale para as tres areas: **termo largo na porta, filtro no nome do cargo do nosso
lado.** O termo e a rede; o filtro e a escolha. Hoje o termo e as duas coisas, e por isso nao da para acertar.
O filtro e deterministico, le uma lista que ja chega na resposta e nao custa chamada nenhuma.

Atencao: a palavra «professor» nao serve de teste. PEB quer dizer Professor de Educacao Basica, e um teste por
palavra classificou esses quatro como nao-professor. A regra tem que ser escrita e testada, nao chutada.

## 5. Educacao: aqui tem um muro, e ele e de dado, nao de codigo

A definicao e «vaga que exige licenciatura em qualquer graduacao». Medido:

- **Nenhum campo do PCI carrega o requisito.** `pesquisar_concursos` com `licenciatura`, `licenciatura em
  qualquer` e `qualquer licenciatura` devolve **1 concurso**, sempre o mesmo (Prefeitura de Palmital), e so
  porque aquele edital batizou o cargo de «PROFESSOR - LICENCIATURA PLENA».
- De **906 nomes de cargo** em **259 concursos** de educacao abertos hoje, exatamente **1** cita licenciatura.
- O campo `formacao` e a faixa de escolaridade do concurso («Superior», «Fundamental / Medio / Superior»), nao
  o requisito do cargo. Na amostra: Superior 112, Fundamental/Medio/Tecnico/Superior 64, e assim por diante.
- A **pagina do concurso no PCI nao tem o requisito**. Baixei uma (139 KB): zero ocorrencia de «licenciatura»,
  «requisito», «graduacao» e «habilitacao». «Escolaridade» aparece 3 vezes, todas em texto de chamada.

Ou seja: **a informacao que define a area so existe no PDF do edital.** Nenhuma porta hoje abre PDF, e o
projeto proibe dependencia nova.

Volume do universo, para dimensionar: a uniao de dez termos de educacao da **259 concursos** abertos, e o
termo `professor` sozinho **bate no corte de 200** do servidor (a ADR-0001 ja anotou isso em 22/11 e disse que
area com termo generico precisa fatiar a busca; o parametro `uf` do `buscar_por_cargo` e a fatia). No banco a
area tem **1134 linhas** acumuladas desde agosto, cerca de 10 por dia de crescimento medio (acumulo liquido,
nao fluxo diario: o campo `ultima_atualizacao` registra toque, nao nascimento, e nao da para tirar fluxo dele).

Tres caminhos, e a escolha e do dono:

**(a) Lista de cargos, escrita pelo dono.** Ele diz quais nomes de cargo, na pratica, exigem licenciatura em
qualquer area. O filtro da peca 1 passa a valer para educacao tambem. Custo zero de LLM, deterministico,
testavel. Perde a vaga cujo nome nao revela o requisito. E o unico caminho que comeca hoje.

**(b) Ler o edital.** O unico caminho que responde a definicao ao pe da letra. Precisa de tres coisas que nao
existem: achar o link do edital a partir da noticia, abrir PDF (dependencia nova, decisao do dono) e uma
chamada de LLM por concurso novo, na mesma cota que a esteira e o Hermes dividem. Em cima de ~10 concursos
novos por dia na area, e ~10 chamadas por rodada, o que e barato; o caro e a dependencia e o codigo.

**(c) Nao buscar educacao como area propria.** Quem tem licenciatura em ciencias sociais ou em artes recebe
essas vagas pelas duas outras areas, que ficam precisas depois das pecas 1 e 2. A area de educacao hoje e a
mais barulhenta do sistema (1134 linhas, card sem cargo) e a que menos aponta vaga concreta.

Recomendacao: **(a) agora, (b) nunca como primeira versao.** Se (a) deixar passar vaga que ele queria, o
proprio registro do que passou e o material para decidir (b) depois, com numero.

## 6. O plano, em quatro pecas

**Peca 1. Carregar o cargo ate o fim.** Guardar na linha os cargos que casaram o filtro e mostra-los no card.
Migracao aditiva e idempotente, como manda a regra do projeto. Sem isso nada do resto existe. Nao depende de
decisao nenhuma. Nivel estimado M+, porque toca schema, bot, card e teste.

**Peca 2. Filtro por nome de cargo, por area.** Chave nova de configuracao, com padrao seguro (area sem a
chave se comporta como hoje), que aceita e recusa cargo pelo nome. Termo largo na porta, decisao no filtro.
Deterministico. Nivel estimado M+.

**Peca 3. Separar sociologia de artes.** Hoje e uma area so, com uma lista de palavras so, e as definicoes do
dono sao diferentes (sociologia aceita bacharel, artes nao). Com as pecas 1 e 2 no lugar, isso e **so
configuracao**: duas areas, dois conjuntos de termos, dois filtros. Zero codigo.

**Peca 4. Ligar a porta do MCP nas areas que nao sao TI, e desligar o que sobra.** A ADR-0001 ja decidiu que o
MCP e a unica porta do PCI e que as portas de HTML sao reserva. As areas que nao sao TI nunca foram migradas:
elas ainda rodam em `pci_slugs`. Isso nao e ideia nova, e divida de uma decisao ja tomada.

### O custo cai, nao sobe

Medido no log da rodada de hoje, por ancora `Executando area`: **285 blocos para a LLM por rodada**, TI 77,
educacao 54, sociologia/artes 154. **Todos os 285 sao da porta do Gran.** As portas `pci_slugs` e `pci_mcp`
sao parse deterministico e gastam zero.

O Gran de sociologia/artes aponta para a pagina generica de concursos abertos e filtra por palavra: 154 blocos
por rodada, 54% do custo de LLM do bot inteiro, e **2 linhas no banco em toda a vida**, a ultima em 23/09.
Trocar essa area para a porta do MCP com filtro de cargo tira 154 chamadas por rodada e ainda aumenta a
precisao. O Gran de educacao (54 blocos, 71 linhas) e pagina topica, entao a decisao e separada.

Desligar o Gran de uma area so **precisa de codigo**: nao existe chave por area, o campo `url` e obrigatorio e
alvo sem `url` e descartado inteiro em `config/loader.py`, levando as portas do PCI daquela area junto.

### Ordem

1. Peca 1, que nao espera ninguem.
2. Peca 2, em cima da 1.
3. Peca 3 e peca 4 para sociologia e artes, que ja ficam prontas com as definicoes que o dono deu.
4. Educacao entra quando o dono escolher entre (a), (b) e (c).

## 7. As cinco decisoes, RESPONDIDAS pelo dono em 05/12/2026

Cada uma vem com o que ele respondeu e com a medida que sustentou ou corrigiu a pergunta. Medidas de
05/12/2026, pela porta do MCP, sem LLM.

1. **Educacao: nenhum dos tres caminhos como estavam escritos.** Ele deu o nome do cargo que a definicao
   queria dizer: **TECNICO EM ASSUNTOS EDUCACIONAIS**, da carreira PCC-TAE dos institutos e universidades
   federais, e pediu que eu procurasse os semelhantes («nao devem ser muitos»). Procurei, e ele estava certo:
   - No PCI hoje, `assuntos educacionais` da **3 concursos**: `TECNICO EM ASSUNTOS EDUCACIONAIS` (IFFar,
     federal) e `ESPECIALISTA EM ASSUNTOS EDUCACIONAIS` (prefeituras de Sao Bento do Sul e Biguacu, SC).
   - Procurei outras familias e **nenhuma serve**: `ESPECIALISTA EM EDUCACAO` em MG e RS e supervisao ou
     orientacao escolar (pede Pedagogia), `TECNICO ADMINISTRATIVO EDUCACIONAL` e administrativo, e
     `analista educacional` e `analista de educacao basica` dao **zero** concursos.
   - Na web, o requisito nao tem forma fixa: o edital do IFSC 02/2026 pede «Pedagogia ou Licenciatura em
     qualquer area do conhecimento», a UFPel diz «Pedagogia ou Licenciaturas», e o concurso da PF de 2004
     distribuiu as vagas de TAE entre licenciaturas **especificas**. A frase «licenciatura em qualquer area»
     nao e padronizada em edital; o que se padronizou foi «graduacao em qualquer area», que e outra coisa e
     nao e licenciatura. **Consequencia:** o card e candidato, e o edital ainda tem de ser lido. Isso e o
     mesmo limite que o R-127 ja declara para o termo de busca.
   - Portanto o caminho e o **(a)**, com a lista sendo uma unica entrada, `assuntos educacionais`, que por
     casar por palavra inteira pega os dois prefixos (`TECNICO EM` e `ESPECIALISTA EM`) e recusa todo o
     resto medido. Isso derruba a area de **259 concursos e 1134 linhas** para **3 concursos**.
2. **Artes: so a docencia, e dança entra.** Palavras dele: «Professor de dança ou artes do ensino medio».
   Medido: `artes visuais` (4) e `educacao artistica` (2) **ja vem 100% por `artes`**, entao sao termos
   redundantes; musica, teatro e dança trazem 42 nomes que um filtro de artes nao pega, e a maioria **nao e
   docencia** (educador social, facilitador de oficinas, instrutor de curso, oficineiro, monitor). A lista
   final cobre **54 dos 67** nomes reais e recusa os 13 restantes, dos quais 9 sao exatamente oficina e
   instrutor. **«Ensino medio» nao entrou como palavra exigida**, e essa leitura e minha: nome de cargo
   quase nunca diz o nivel, e exigir a palavra mataria todos os 54. O nivel esta implicito na docencia de
   educacao basica, que e o que os nomes dizem.
   - **Um limite que o mecanismo nao resolve, e e escolha dele:** `PROFESSOR - EDUCACAO ARTISTICA` e
     `PROFESSOR DE EDUCACAO BASICA - GINASTICA ARTISTICA` tem as mesmas duas palavras (`educacao` e
     `artistica`), e o filtro nao tem como excluir. Entrei com `educacao artistica` e **aceitei 1 card falso
     de ginastica** para nao perder os de educacao artistica, que sao reais e recorrentes. Reverter e tirar
     uma palavra da config.
3. **Filosofia: fora.** Resposta dele, «nao, so sociologia», e ela **reduz** o que ela recebe hoje: medi que
   9 dos 13 concursos de filosofia a busca de sociologia nao acha. Fica registrado que o plano **supunha
   errado** que edital junta sociologia e filosofia no mesmo cargo: dos 7 nomes com filosofia, **zero**
   citam sociologia. O slug `professor-de-filosofia` sai da config.
4. **Corte geografico: igual ao de TI.** Palavras dele: «Federais e sul todos, o resto so acima de 10mil
   (que talvez seja impossivel nessas areas)». A previsao dele esta **errada, e util**: dos 85 concursos
   fora do Sul e nao federais, 78 tem teto conhecido e **17 passam de 10 mil** (maior: R$ 25.000 em SP;
   mediana fora do Sul: R$ 5.130). Com a politica de TI, a area recebe **70 dos 152**, e silencia 61 abaixo
   do corte, 16 municipais inflados e 5 pelo cargo. Repare na geografia real: dos 70, a maioria e do Sul, e
   o **PR tem so 3**; SC lidera com 44 e SP tem 40.
5. **Gran: focar no federal.** Achado que mudou a pergunta: o filtro de palavra-chave do Gran roda **antes**
   da chamada de LLM (`src/core/bot.py`, o filtro antes da extracao), entao calar o Gran e **config, nao
   codigo**. Medido na pagina de educacao agora: **54 blocos** hoje (54 chamadas de LLM por rodada), **1**
   bloco com `assuntos educacionais` so, e **13** com a lista que ele escolheu (`assuntos educacionais`,
   `instituto federal`, `universidade federal`). Escolha dele: os 13, para manter o Gran util onde o TAE
   mora. Corte de 76% no unico custo de LLM do sistema.

**O que estas respostas fazem com a secao 6:** as pecas 1 e 2 estao entregues (os tickets do cargo e do
filtro, integrados em 03/12). As pecas 3 e 4 **viraram config**, e a 4 muda de natureza: eu havia escrito que
desligar o Gran por area «precisa de codigo», e precisa **se o objetivo for remover a porta**; para o
objetivo real, que era parar de gastar LLM e de mandar ruido, a palavra-chave resolve hoje. Erro meu,
corrigido aqui. O que sobra de codigo e opcional: remover a porta de vez, e o parametro `uf` do
`buscar_por_cargo` para fatiar busca que bate no corte de 200, que nenhuma destas areas bate.

## 8. A config que as cinco decisoes produzem, validada pelo loader

Validada em 05/12/2026 pelo `config/loader.py` deste repo: **zero aviso**. O objeto de TI nao mudava aqui;
mudou em 06/12/2026, pelo pedido da secao 9. Quem edita o arquivo de segredos e o dono. Os `chat_ids` sao
os que ja estao la.

**EDUCACAO** (de 259 concursos e 1134 linhas para 3 concursos):

```json
{"area": "EDUCACAO", "display_name": "Educacao", "url": "https://blog.grancursosonline.com.br/concursos-educacao/", "chat_ids": ["O_SEU_DE_HOJE"], "keywords_include": ["assuntos educacionais", "instituto federal", "universidade federal"], "keywords_exclude": [], "pci_mcp": true, "pci_mcp_cargos": ["assuntos educacionais", "tecnico em educacao", "especialista em educacao"], "cargos_aceitos": ["assuntos educacionais"], "filtro_salarial": "ativo", "corte_fora_sul": 10000, "ufs_sem_corte": ["PR", "SC", "RS"], "esferas_sem_corte": ["federal"], "cargos_total_inflado": 10, "resumo_filtrados": "semanal"}
```

**SOCIOLOGIA_ARTES** (70 cards de um universo de 152, e 7 ineditos na primeira rodada):

```json
{"area": "SOCIOLOGIA_ARTES", "display_name": "Sociologia e Artes", "url": "https://blog.grancursosonline.com.br/concursos-abertos/", "chat_ids": ["O_SEU_DE_HOJE"], "keywords_include": ["sociologia", "artes", "arte", "danca"], "keywords_exclude": [], "pci_mcp": true, "pci_mcp_cargos": ["arte", "artes", "danca", "sociologia"], "cargos_aceitos": ["sociologia", "sociologo", "sociologa", "professor arte", "professor artes", "peb arte", "peb artes", "docente arte", "docente artes", "professor danca", "peb danca", "profissional artes", "educacao artistica"], "filtro_salarial": "ativo", "corte_fora_sul": 10000, "ufs_sem_corte": ["PR", "SC", "RS"], "esferas_sem_corte": ["federal"], "cargos_total_inflado": 10, "resumo_filtrados": "semanal"}
```

**As portas de HTML saem das duas areas.** O loader avisa, citando a ADR-0001, que rodar `pci_mcp` junto com
`pci_slugs` duplica trabalho na mesma rodada, e por isso `pci_slugs` sai. Isso **completa a migracao que a
ADR-0001 decidiu em 22/11 e que nunca aconteceu**, que era a peca 3 do plano. Cobertura nao se perde: a
busca pelo MCP devolve 152 concursos na area de artes, contra os 56 orgaos que os slugs rendiam.

### A ordem importa, e ela nao e «colar a config»

Medido em 05/12/2026, por leitura pura: a producao esta em `88263fc` (02/12) e o
`config/loader.py` de la tem **zero** ocorrencia de `cargos_aceitos`. Faltam **64 commits** e **quatro
tickets integrados** (a transacao protegida da identidade, os dois textos errados, o cargo que
sobrevive da porta ate o card, e o filtro por nome de cargo). O `origin` esta no mesmo atraso.

**Colar a config antes de publicar e implantar piora o sistema**, nao melhora: o `pci_mcp` liga a porta nova
e a chave `cargos_aceitos` e ignorada por codigo que nao a conhece, entao a area recebe a busca larga **sem
filtro nenhum**. A ordem e:

1. `push` para o `origin` (decisao do dono, nunca de agente);
2. implantar no notebook, pelo roteiro `docs/DEPLOY-BUSCA-POR-CARGO.md`;
3. so entao editar o `MONITOR_TARGETS_JSON` do `~/concursos-secrets/monitor.env`;
4. conferir que o loader aceitou, e olhar o log da primeira rodada.

**A primeira rodada nao faz enxurrada:** dos 70 cards possiveis em SOCIOLOGIA_ARTES, **63 ja estao no banco**
e nao saem como novos (a linha deles tem `elegibilidade` nula, nao `filtrado`, entao o caminho e o de
atualizacao, que so notifica com mudanca de status). Ineditos: **7**. Em EDUCACAO, os 3 ja sao conhecidos,
entao **0**. Medido por leitura pura do banco de producao em 05/12/2026.

**A lista de cargos vai estar errada na primeira versao, e o jeito de corrigi-la e o `resumo_filtrados`
semanal**, ligado nas duas areas: ele lista o que o filtro silenciou, com motivo. E o material para ajustar
com numero em vez de palpite, que e a razao do R-130 existir.

## 9. TI sem nivel medio: o pedido do dono em 06/12/2026

Na letra dele: «Preciso que exclua o cargos de nivel medio/tecnico em TI, ou, se for mais facil, apenas
ignorar o "tecnico em informatica". Pagam muito pouco.»

Medido em 06/12/2026 na porta do MCP com os 13 termos que a TI usa hoje: **110 concursos, 98 grafias de
cargo**. Tudo abaixo sai dessa captura, e o veredito e o do `src/core/filtro_cargo.py` deste repo, nao
estimativa.

### 9.1 As 98 grafias, classificadas pelo nome (a unica evidencia que a porta da)

| classe | grafias | como se reconhece no nome |
|---|---|---|
| nivel superior | 48 | `analista`, `tecnologo`, `auditor`, `perito`, `oficial`, `gerente`, `cientista`, ou `nivel superior` escrito |
| professor | 25 | `professor`, `magisterio`, `formador` |
| nivel medio/tecnico | 21 | `tecnico`, `auxiliar`, `assistente`, `monitor`, `instrutor`, `oficineiro` |
| duvidoso | 4 | as quatro grafias de `programador`, que nao dizem o nivel |

**A porta nao informa escolaridade.** O item do MCP tem `cargos`, `cargos_total` e `vagas_salario`, e nao
tem campo de nivel (o `pci_nacional_scraper` tem um `nivel`, a porta do MCP nao). Entao filtrar por nivel
e filtrar por nome, com o erro que isso carrega. Esse e o mesmo limite do R-127.

### 9.2 A ideia mais simples nao funciona, e o numero que prova e zero

Tirar `tecnico em informatica` dos termos de busca **nao muda nada do que chega**: dos 110 concursos,
**zero** sao achados so por esse termo. Os 28 que ele acha, outro termo acha tambem, quase sempre
`informatica` (61 concursos) ou `tecnologia da informacao` (29). Prefeitura de Pinhais, Tapes, Imbuia,
CRO/PR: todas vem por dois termos. O termo fica, porque custa **uma chamada HTTP deterministica, sem LLM**,
e e o que alimenta o `resumo_filtrados` com os nomes recusados. Esse resumo e como um filtro errado
aparece.

### 9.3 Uma regra pela palavra «tecnico» mataria cargo de nivel superior

Cinco grafias desta captura dizem «tecnico» e sao de nivel superior:

- `TECNICO DE NIVEL SUPERIOR - ANALISTA DE SISTEMAS`
- `TECNICO DE NIVEL SUPERIOR - ANALISTA DE REDE`
- `TECNICO DE NIVEL SUPERIOR - DESENVOLVEDOR C# FULL STACK`
- `TECNICO DE NIVEL SUPERIOR - INFRAESTRUTURA DE TECNOLOGIA DA INFORMACAO`
- `TECNICO DE NIVEL SUPERIOR - SUPORTE TECNICO E INFRAESTRUTURA DE TI`

mais `TECNOLOGO EM INFORMATICA` e `ANALISTA DE SUPORTE TECNICO`. Por isso a regra nao pode ser «recuse
quem tem tecnico no nome», e por isso o item `nivel superior` entra na lista: ele resgata os cinco pela
propria grafia.

### 9.4 O crivo salarial roda antes, e isso muda o tamanho do ganho

No `src/core/bot.py` a elegibilidade decide antes do filtro de cargo. Com a politica de hoje
(`corte_fora_sul: 10000`, `ufs_sem_corte: [PR, SC, RS]`, `esferas_sem_corte: [federal]`,
`cargos_total_inflado: 10`):

| etapa | concursos |
|---|---|
| a porta devolve | 110 |
| o crivo salarial ja barra hoje | 57 (41 `abaixo_do_corte`, 16 `municipal_inflado`) |
| chegam ao filtro de cargo | 53 |
| silenciados por nivel medio/tecnico | **8** |
| silenciados por docencia (decisao da secao 9.7) | **23** |
| card continua, nomeando menos cargos | 7 |
| **cards que sobram** | **22** |

**Os 8 do nivel medio sao todos do Sul**, e isso explica o incomodo: Urubici/SC, Matos Costa/SC, Pinhais/PR, Imbuia/SC,
Tapes/RS, CRO-PR, Arararangua/SC e Passos Maia/SC. O corte de R$ 10 mil nunca os olhou, porque PR, SC e RS
estao em `ufs_sem_corte` por decisao do dono, que quer ver o que e local. O filtro de cargo e a ferramenta
certa justamente aqui: ele corta por cargo, e nao mexe na isencao do Sul.

As quatro grafias de `programador` ficam fora da lista, e isso **nao custa concurso nenhum**: os quatro
concursos delas ja sao barrados pelo crivo salarial. Medido: zero voltam se `programador` entrar na lista.

### 9.5 A config de TI, validada pelo loader (zero aviso, 06/12/2026)

```json
{"area": "TI", "display_name": "Tecnologia da Informacao", "url": "https://blog.grancursosonline.com.br/concursos-ti/", "chat_ids": ["O_SEU_DE_HOJE"], "keywords_include": ["ti", "tecnologia", "informacao", "sistemas"], "keywords_exclude": ["sociologia", "artes", "pedagogia"], "pci_mcp": true, "pci_mcp_cargos": ["analista de sistemas", "tecnologia da informacao", "desenvolvedor", "programador", "tecnico em informatica", "informatica", "analista de dados", "ciencia da computacao", "banco de dados", "redes", "suporte tecnico", "computacao", "software"], "cargos_aceitos": ["analista", "tecnologo", "nivel superior", "auditor", "perito", "oficial", "gerente", "cientista"], "filtro_salarial": "ativo", "corte_fora_sul": 10000, "ufs_sem_corte": ["PR", "SC", "RS"], "esferas_sem_corte": ["federal"], "cargos_total_inflado": 10, "resumo_filtrados": "semanal"}
```

A unica chave que muda e `cargos_aceitos`. Auditoria de falso negativo nesta captura: a lista **aceita 48
das 98 grafias** e recusa 50, que sao as 21 de nivel medio, as 25 de docencia e as 4 de `programador`.
**Nenhuma grafia de nivel superior e recusada.**

Os 22 que sobram, para dar cara ao numero: TCE-ES, Cofen, DPDF, SEAD-MA, IFG, IFFar, IFSP, Camara de
Paranagua, Prefeitura de Lages, Camara de Sao Francisco do Sul, IMA-SC, Pedras Grandes, Coren-SP, Camara
de Osasco, Camara de Sertaozinho, FAMESP, SP-Aguas, IPREJUN, Policia Civil do Acre (perito criminal em
informatica forense), Comando do 6o Distrito Naval, APS e Ministerio da Saude.

### 9.6 O que esta mudanca nao toca

- **A porta do Gran nao muda.** O `extrair_dados` devolve `ignorar`, `nome`, `status` e `link`, e nao
  devolve `cargos`. Item sem lista de cargo passa pela regra 2 (`porta_sem_cargo`), entao os cards que vem
  da pagina do Gran continuam identicos.
- **Concurso misto continua chegando.** O filtro so recusa quando a lista tem nome e **nenhum** casa. Um
  edital com `ANALISTA DE SISTEMAS` e `TECNICO EM INFORMATICA` passa, e o card nomeia so o analista. Sao os
  7 «card continua, nomeando menos».
- **O que foi silenciado nao desaparece.** Vai para o log com `[FILTRADO]` e os nomes recusados (R-130), e
  para o `resumo_filtrados` semanal.
- **As linhas que ja estao no banco** com `elegibilidade` nula seguem o caminho de atualizacao. Uma linha
  que virar `filtrado` para de notificar, e volta a notificar sozinha se a lista mudar
  (`recusa_de_cargo_desfeita`).

### 9.7 Professor de informatica sai, decidido pelo dono em 06/12/2026

A primeira versao da lista **aceitava** professor, porque o pedido era sobre nivel medio e docencia nao e
nivel medio. O numero mostrou que isso era meia area: dos 45 cards que a lista daquela versao deixava
passar, **23 eram professor de informatica ou de ciencia da computacao** (IFSP, UFABC, IFG, UFDPar, UFLA,
UTFPR, USP, UERR, UFRA, IF Baiano, IFMG, mais prefeituras de SC e RS). Posto o numero, o dono decidiu
tirar: `professor` e `magisterio` sairam da lista, e a TI ficou com 22 cards.

**Tres dos 13 termos de busca passam a render zero**, porque so achavam docencia: `ciencia da computacao`
(acha 9, sobrevive 0), `computacao` (acha 17, sobrevive 0) e `software` (acha 2, sobrevive 0). Os tres
ficam na config por enquanto. Motivo: isto e uma captura de um dia, o custo deles e uma chamada HTTP
deterministica sem LLM, e enquanto estao ali os nomes que eles trazem aparecem no `resumo_filtrados`, que
e a evidencia para cortar com numero em vez de palpite. Reavaliar depois de algumas semanas de resumo.

O termo `tecnico em informatica` fica pela mesma razao (secao 9.2), com um detalhe que vale registrar: ele
ainda **sobrevive em 5 concursos**, que sao os mistos, onde o card nomeia o analista e cala o tecnico.
