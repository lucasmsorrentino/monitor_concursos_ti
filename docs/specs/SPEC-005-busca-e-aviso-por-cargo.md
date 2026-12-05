# SPEC-005 — A area acha e avisa por cargo, nao so por concurso

**Caso de uso:** a area de conhecimento e definida por cargo («vaga para sociologo», «professor de artes»), e
hoje o sistema e por concurso de ponta a ponta. Esta spec cobre o que precisa existir para a definicao por
cargo ser implementavel: o cargo sobreviver da porta ate o card, e um filtro por nome de cargo, por area.

**O que esta spec NAO cobre:** quais termos e quais cargos cada area aceita. Isso e configuracao e e decisao
do dono, area por area. A spec define o mecanismo e os padroes seguros, nao o conteudo.

Origem: `docs/PLANO-BUSCA-POR-CARGO.md`, que e proposta, e a decisao do dono de 03/12/2026 aprovando as duas
primeiras pecas dele. As outras tres pecas e as cinco decisoes abertas daquele plano continuam abertas e
estao na secao 5.

## 0. Por que isto nao existia

O projeto nasceu com uma area (TI) e um conceito de area que e «um alvo de monitoramento»: uma URL, uma lista
de chats, uma lista de palavras. Esse conceito funciona enquanto a pergunta e «este orgao abriu concurso?».

Em 02/12/2026 o dono definiu as tres areas pela primeira vez, e as tres definicoes sao por cargo:

| Area | Definicao do dono |
|---|---|
| Sociologia | vaga para sociologia (bacharel) **e** para professor de sociologia |
| Artes | **apenas** professor de artes |
| Educacao | **apenas** vaga que exige licenciatura em qualquer graduacao |

A `SPEC-004` ja havia medido que as areas tinham nome, chat e configuracao, e nao tinham definicao. Agora tem,
e a definicao nao cabe no conceito que existe.

## 1. O que existe, medido em 02/12/2026

### 1.1. O cargo chega e e jogado fora

As tres portas do PCI montam a lista `cargos` no item. O servidor do MCP devolve o nome por extenso
(«PROFESSOR - SOCIOLOGIA»). Dali em diante o nome morre:

| Camada | Unidade | Medida |
|---|---|---|
| Porta do MCP | concurso com a lista de cargos dentro | `cargos`, `cargos_total` no item |
| Consumidores da chave `cargos` | so o prompt da porta nacional | nenhuma linha de `src/core/bot.py`, `src/database/manager.py` ou `src/notifiers/` le a chave |
| Tabela `editais` | concurso | 19 colunas, nenhuma de cargo; so `cargos_total` (inteiro) |
| Card | concurso | Instituicao, Status, Fase, Inscricoes ate, link |

O efeito e o oposto do que se quer: num concurso de prefeitura com 49 cargos, o card nomeia o orgao e nao a
vaga. Quanto melhor a busca fica, pior o card fica, porque acertar passa a significar trazer concurso grande
com uma vaga boa escondida dentro.

### 1.2. O termo de busca nao serve de filtro

Medido na area de artes, cuja definicao e a mais estreita das tres:

| Termo | Concursos | O que erra |
|---|---:|---|
| `arte` | 135 | traz 15 cargos que nao sao de professor: ARTESAO, ARTETERAPEUTA, INSTRUTOR DE ARTESANATO, MONITOR - ARTES PLASTICAS PINTURA EM TELA, TECNICO EM ARTES PLASTICAS |
| `professor de artes` | 119 | perde 16 concursos, entre eles vaga de sala de aula com outro nome: DOCENTE - ARTES VISUAIS, PEB - ARTE, PEB II - ARTES, PROFISSIONAL DA EDUCACAO - ARTES |

Os dois erram, em sentidos opostos, e nenhum ajuste do termo conserta: o termo e ao mesmo tempo a rede e a
escolha. Separar os dois papeis e o conteudo desta spec.

Medido tambem que substring nao serve de casamento: `arte` dentro de `ARTESAO` e `ARTETERAPEUTA` e acaso
ortografico, nao parentesco de cargo.

### 1.3. O filtro nao custa chamada de LLM

A lista de cargos ja vem na resposta da porta, e as portas do PCI sao parse deterministico. Filtrar pelo nome
do cargo nao acrescenta chamada nenhuma. Os 285 blocos de LLM por rodada medidos em 02/12/2026 sao todos da
porta do Gran.

## 2. Decisao: o termo e a rede, o filtro e a escolha

A porta busca largo e o sistema decide depois, pelo nome do cargo que a porta devolveu.

Duas consequencias que sao o ponto da decisao:
- **Um termo estreito e um defeito, nao uma precaucao.** Quem aperta o termo perde o cargo escrito com outro
  nome (PEB, DOCENTE, PROFISSIONAL DA EDUCACAO), e essa perda e invisivel: nao aparece em lugar nenhum.
- **O card passa a poder dizer qual vaga casou.** Sem isso o acerto da busca nao chega em quem recebe.

## 3. Requisitos

### 3.1. O cargo sobrevive da porta ate o card

- **R-121** A tabela `editais` guarda os nomes de cargo que a porta devolveu. A migracao e **aditiva e
  idempotente**, no padrao de `_ensure_schema`: `ALTER TABLE ... ADD COLUMN` guardado por `PRAGMA table_info`.
  Nunca `DROP`, nunca recriar tabela com dado dentro.
- **R-122** Linha anterior a esta spec fica sem cargo, e **sem cargo significa «a porta nao informou»**, nao
  «concurso sem cargo». Nao ha backfill: a linha antiga nao se renotifica, nao se reavalia e nao se apaga.
- **R-123** A costura e `DatabaseManager.atualizar_concurso`, que ja recebe `cargos_total`. Chamada **sem** o
  argumento novo se comporta exatamente como hoje: padrao seguro, no mesmo molde das dez chaves por area da
  `SPEC-001`.
- **R-124** Porta que nao informa cargo grava a ausencia, e isso **nao e falha**. O Gran nao informa cargo:
  area que roda so no Gran continua com card identico ao de hoje.
- **R-125** O card **nomeia os cargos que passaram o filtro da secao 3.2**, e fica identico ao de hoje quando
  a area nao tem filtro configurado ou quando a linha nao tem cargo. O padrao seguro do R-126 vale tambem no
  texto: area sem configuracao nova recebe o card de hoje, palavra por palavra. O card nunca deixa de sair
  por falta de cargo: ausencia de cargo nao vira silencio.

  **Por que o card nao muda junto com a coluna.** Sem filtro, a unica coisa que o card pode fazer com a lista
  e despeja-la: a area TI roda a porta do MCP hoje e um concurso de 41 cargos devolve ate 15 nomes. Isso
  pioraria o card que existe antes de melhorar coisa alguma. Logo o R-125 pertence ao mesmo ticket do filtro,
  nao ao da coluna.

### 3.2. O filtro por nome de cargo, por area

- **R-126** O filtro e **chave de configuracao por area**, com padrao seguro: area sem a chave **nao recusa
  cargo nenhum** e se comporta exatamente como hoje. Lista vazia explicita e respeitada, diferente de chave
  ausente, como as dez chaves da `SPEC-001`.
- **R-127** O filtro decide pelo **nome do cargo que a porta devolveu**, nunca pelo termo que foi buscado. Um
  concurso que entrou por um termo largo e um concurso candidato, nao um concurso aceito.
- **R-128** O casamento e **por palavra inteira do nome do cargo**, nunca por substring. A normalizacao e
  `normalizar_nome` de `src/utils/text.py` (minuscula, sem acento, sem pontuacao) e a quebra em palavras e
  por espaco. **Nao se usa `tokens_nome`**: ele e identidade de ORGAO e descarta `analista` e `tecnico` pela
  `STOPWORDS_ORGAO`, que em nome de cargo sao exatamente o conteudo. Medido: `tokens_nome` transforma
  `TECNICO EM ARTES PLASTICAS` em `['artes', 'plasticas']`, enquanto `normalizar_nome(...).split()` devolve
  `['tecnico', 'em', 'artes', 'plasticas']`.
- **R-129** O filtro e **deterministico**: zero chamada de LLM, zero rede. Ele le a lista que ja chegou.
- **R-130** Concurso em que **nenhum** cargo passa o filtro nao gera card, e **fica registrado** com o motivo,
  no mesmo molde do `motivo_filtro` da elegibilidade. Filtro que descarta sem deixar rastro nao e auditavel, e
  a unica forma de saber se a lista de cargos do dono esta errada e poder ler o que ela recusou.
- **R-131** Configuracao invalida (tipo errado, item vazio, lista que nao e lista) **cai no padrao e avisa no
  log**: fail-open. Config quebrada nunca silencia uma area.
- **R-132** O filtro de cargo e **independente** da elegibilidade por teto salarial (`SPEC-001`, R-12 em
  diante). Sao dois crivos com perguntas diferentes: um pergunta «esta vaga e da minha area?», o outro «este
  concurso vale o meu tempo?». Area pode ter um, o outro, os dois ou nenhum.
- **R-133** **Nao ha radical nem plural automatico.** A configuracao lista as formas que quer, e `arte` e
  `artes` sao duas. Medido: as duas aparecem em nome de cargo real (`PROFESSOR DE EDUCACAO BASICA - ARTE` e
  `PEB II - ARTES`) e sao palavras diferentes. Derivar radical faria `arte` casar `artesao` por outro caminho,
  que e o erro que o R-128 fecha. O preco e o dono escrever as duas formas, e esse preco e visivel e
  testavel; o preco do radical e invisivel.

## 4. Decisoes do dono

1. **As duas pecas acima entram** (03/12/2026). O resto do plano espera.
2. **O conteudo e dele, nao da spec.** Quais termos cada area busca e quais cargos cada area aceita ou recusa
   sao configuracao, escrita por ele, area por area. A spec garante que area sem configuracao nova continua
   funcionando igual.
3. **O rastro do que foi recusado existe** (R-130) porque a primeira versao da lista de cargos vai estar
   errada, e o jeito de corrigi-la com numero em vez de palpite e poder ler o que ela deixou de fora.

4. **As cinco decisoes de conteudo foram respondidas em 05/12/2026**, e estao na secao 7 do
   `docs/PLANO-BUSCA-POR-CARGO.md` com a medida de cada uma. Em resumo, e para esta spec: a area de
   educacao passa a ser a familia `assuntos educacionais` (o TAE da carreira PCC-TAE), artes aceita so
   docencia e inclui dança, filosofia sai, as duas areas recebem o corte salarial de TI, e o Gran de
   educacao e estreitado por palavra-chave em vez de desligado por codigo. **Nada disso muda um requisito
   desta spec:** os R-121 a R-133 sao o mecanismo, e as cinco respostas sao conteudo, que vive na
   configuracao. A secao 5 abaixo fica historica.

## 5. Fora de escopo (historico: respondido em 05/12/2026, ver a decisao 4 acima)

Era decisao aberta do dono quando esta spec nasceu, listada em `docs/PLANO-BUSCA-POR-CARGO.md`, secao 7. Nenhum ticket desta
spec toca nada disto:

1. **A area de educacao.** Medido que o requisito «licenciatura em qualquer graduacao» nao existe em campo
   nenhum do PCI: 1 de 906 nomes de cargo o cita, e a pagina do concurso tem zero ocorrencia de
   «licenciatura», «requisito», «graduacao» e «habilitacao». A informacao so esta no PDF do edital. Tres
   caminhos no plano, nenhum escolhido.
2. **Separar sociologia de artes em duas areas.** Com os requisitos acima no lugar, isso e so configuracao.
3. **Migrar as areas que nao sao TI para a porta do MCP**, que a ADR-0001 ja decidiu e que nunca aconteceu.
4. **Desligar a porta do Gran por area**, que precisa de codigo: nao existe chave por area, o campo `url` e
   obrigatorio e alvo sem `url` e descartado inteiro, levando as portas do PCI daquela area junto.
5. **As quatro ferramentas do MCP que o projeto nao usa** (`pesquisar_concursos`, `listar_concursos` com o
   booleano de professores, `buscar_por_cidade`) e o parametro `uf` do `buscar_por_cargo`, que e a fatia que
   resolve o corte de 200 itens anotado na ADR-0001.
6. **Se artes inclui musica, teatro, danca e artes visuais; se filosofia conta; e se ha corte geografico.**
   Sao as perguntas de conteudo, e elas mudam a configuracao, nao o mecanismo.
