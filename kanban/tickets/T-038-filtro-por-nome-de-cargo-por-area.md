---
id: T-038
titulo: Filtro por nome de cargo, por area
tipo: codigo
nivel: M+
status: integrado
repo: principal
spec: [SPEC-005, R-125, R-126, R-127, R-128, R-129, R-130, R-131, R-132, R-133]
depende_de: [T-037]
toca: [config/loader.py, src/core/filtro_cargo.py, src/core/bot.py, .env.example, tests/test_filtro_cargo.py, tests/test_config_loader.py, tests/test_concurso_bot.py]
recursos: []
afinidade:
retornos: 1
atualizado: 2026-12-03T21:27-03:00
branch: t/T-038-filtro-por-nome-de-cargo-por-area
executor: script
executor_impl: glm
corpo_lancado: 8a18a14c5256
fora_do_toca: []
ponta: 283b8b4a6601adbc4ed8bf7611a3b69d9682b897
executor_rev: codex-terra
executor_int: script
---
# T-038 · Filtro por nome de cargo, por area

## Contexto

Com o cargo guardado pelo ticket anterior, falta a escolha. Hoje o termo da busca e, ao mesmo tempo, a rede e
a decisao: o que o termo trouxe, entrou. Medido em 02/12/2026 na area de artes, cuja definicao do dono e a
mais estreita das tres («apenas professor de artes»):

```
buscar_por_cargo('arte')               -> 135 concursos
buscar_por_cargo('professor de artes') -> 119 concursos
```

O termo largo traz **15 cargos que nao sao de professor**: ARTESAO, ARTETERAPEUTA, INSTRUTOR DE ARTESANATO,
MONITOR - ARTES PLASTICAS PINTURA EM TELA, TECNICO EM ARTES PLASTICAS. O termo estreito **perde 16
concursos**, e entre eles ha sala de aula de verdade escrita com outro nome: DOCENTE - ARTES VISUAIS,
PEB - ARTE, PEB II - ARTES, PROFISSIONAL DA EDUCACAO - ARTES.

Os dois erram, em sentidos opostos, e nenhum ajuste do termo conserta, porque um unico parametro nao pode ser
rede e peneira. A decisao da SPEC-005, secao 2: **o termo busca largo e o filtro decide pelo nome do cargo
que voltou.**

SPEC-005, secoes 1.2 e 2, e R-125 a R-133.

## Critério de aceite
- [ ] Chave nova de configuracao por area, com **padrao seguro**: area sem a chave **nao recusa cargo
      nenhum** e se comporta exatamente como hoje. Lista vazia explicita e respeitada e e diferente de chave
      ausente, no mesmo molde das dez chaves da SPEC-001 (R-126)
- [ ] O filtro decide pelo **nome do cargo que a porta devolveu**, nunca pelo termo buscado (R-127)
- [ ] **Casamento por palavra inteira, nunca por substring.** Os cinco pares abaixo sao teste, com os nomes
      literais, e vem medidos do servidor (R-128):
      | nome do cargo | a palavra `arte` casa? | a palavra `artes` casa? |
      |---|---|---|
      | `PROFESSOR DE EDUCACAO BASICA - ARTE` | sim | nao |
      | `PEB II - ARTES` | nao | sim |
      | `ARTESAO` | **nao** | nao |
      | `ARTETERAPEUTA` | **nao** | nao |
      | `TECNICO EM ARTES PLASTICAS` | nao | sim |
- [ ] A normalizacao e `normalizar_nome` de `src/utils/text.py`, e a quebra em palavras e por espaco.
      **`tokens_nome` nao se usa aqui**, e o porque esta nas notas (R-128)
- [ ] **Nenhum radical, nenhum plural automatico:** `arte` e `artes` sao duas palavras, e quem quer as duas
      escreve as duas (R-133)
- [ ] O filtro e **deterministico**: zero chamada de LLM e zero acesso a rede. Ele le a lista que ja chegou
      (R-129)
- [ ] Concurso em que **nenhum** cargo passa o filtro nao gera card, e **fica registrado com o motivo**, no
      mesmo molde do `motivo_filtro` da elegibilidade. Filtro que descarta sem rastro nao e auditavel, e ler o
      que ele recusou e a unica forma de corrigir a lista do dono com numero em vez de palpite (R-130)
- [ ] Configuracao invalida (tipo errado, item vazio, lista que nao e lista) **cai no padrao e avisa no
      log**: fail-open. Config quebrada nunca silencia uma area (R-131)
- [ ] O filtro de cargo **nao mexe** na elegibilidade por teto salarial. Area pode ter um, o outro, os dois
      ou nenhum, e os quatro casos sao teste (R-132)
- [ ] O card nomeia os cargos que passaram o filtro, e **sai identico ao de hoje** quando a area nao tem
      filtro ou quando a linha nao tem cargo. Card nunca deixa de sair por falta de cargo (R-125)
- [ ] O `.env.example` descreve a chave nova no mesmo formato das outras, com o padrao e um exemplo
- [ ] Suite inteira verde, com a contagem antes e depois

## Plano de testes
Costura: o modulo novo de filtro, direto, que e onde a regra mora; `_config_por_area` do `config/loader.py`
para o padrao seguro e o fail-open; e a costura publica do bot para o card e para o registro do descarte.
Pega: o veredito por cargo, os quatro cruzamentos com a elegibilidade, o texto do card nos dois casos e o
motivo gravado. Nao pega: o que a porta busca, que e do scraper.
Oráculo: a tabela de cinco pares do aceite, escrita a mao, mais os nomes de cargo reais medidos do servidor
em 02/12/2026. **Nao leia o esperado de uma implementacao de substring:** e justamente o que o R-128 proibe.

Vermelhos no commit `test:`:
- `test_area_sem_a_chave_nao_recusa_nenhum_cargo` — o padrao seguro, e e o teste mais importante do ticket.
- `test_lista_vazia_explicita_e_diferente_de_chave_ausente` — o molde da SPEC-001.
- `test_palavra_inteira_nao_casa_substring` — os cinco pares da tabela, um por nome.
- `test_arte_e_artes_sao_palavras_diferentes` — o R-133, sem radical.
- `test_concurso_sem_cargo_aceito_nao_gera_card_e_grava_o_motivo` — o rastro do R-130.
- `test_config_invalida_cai_no_padrao_e_avisa` — fail-open, com o aviso no log.
- `test_filtro_de_cargo_e_elegibilidade_sao_independentes` — os quatro cruzamentos.
- `test_card_nomeia_o_cargo_que_passou` e `test_card_sem_filtro_sai_identico_ao_de_hoje` — o R-125 nos dois
  lados.
- `test_filtro_nao_chama_llm_nem_rede` — o R-129, com os dois dublês falhando se forem chamados.

## Fora do escopo
- **Quais termos e quais cargos cada area usa.** E configuracao e e decisao do dono. O ticket entrega o
  mecanismo e o padrao seguro; a area TI continua sem filtro de cargo, e por isso sem mudanca nenhuma.
- **A area de educacao.** O requisito «licenciatura em qualquer graduacao» nao existe em campo nenhum do
  PCI (medido: 1 de 906 nomes de cargo o cita, e a pagina do concurso tem zero ocorrencia). Tres caminhos na
  secao 5 da SPEC-005, nenhum escolhido pelo dono.
- Separar sociologia de artes em duas areas, migrar as areas que nao sao TI para a porta do MCP, e desligar a
  porta do Gran por area. As tres estao na secao 5 da SPEC-005.
- Mexer na elegibilidade, no corte salarial, no freio de renotificacao ou na identidade do concurso.
- Qualquer leitura ou escrita na producao.

## Notas do arquiteto
**Por que nao o `tokens_nome`, e isto e erro meu corrigido antes de sair.** A primeira redacao da SPEC-005
mandava casar com o `tokens_nome` do `src/utils/text.py`, porque ele existe e e a identidade que o projeto
usa. Rodando a funcao em nome de cargo, ela descarta `analista` e `tecnico` pela `STOPWORDS_ORGAO`: foi feita
para identidade de **orgao**, onde essas duas palavras sao ruido que aparece em centenas de nomes. Em nome de
cargo elas sao o conteudo. Medido em 02/12/2026:

```
tokens_nome('TECNICO EM ARTES PLASTICAS')               -> ['artes', 'plasticas']
normalizar_nome('TECNICO EM ARTES PLASTICAS').split()   -> ['tecnico', 'em', 'artes', 'plasticas']
```

Por isso o R-128 pede `normalizar_nome` e a quebra por espaco. **Nao «melhore» reaproveitando o
`tokens_nome`:** parece reuso e e perda de informacao. Se achar que a lista de palavras ignoradas devia ser
compartilhada, escreva como pendencia e devolva, porque isso mexe na identidade do concurso, que tem ADR.

**Onde o molde da chave mora.** O `_config_por_area` do `config/loader.py` monta as dez chaves por area com
padrao seguro, e `test_alvo_sem_as_chaves_novas_recebe_os_padroes` e
`test_uma_area_filtrando_nao_afeta_a_outra` sao os dois testes a imitar. O segundo prova a propriedade que
este ticket mais precisa preservar: configuracao de uma area nao vaza para outra.

**O modulo separado e de proposito.** O `src/core/elegibilidade.py` e o irmao: regra de decisao em modulo
proprio, com teste proprio, e o bot so a chama. Siga esse desenho em vez de acrescentar a regra dentro do
`bot.py`, que ja tem mais de mil linhas.

**Por que M+:** a regra e curta, mas tem padrao seguro, fail-open, rastro de descarte, quatro cruzamentos com
a elegibilidade e dois casos de card. **Condicao de subir para G−:** se aparecer necessidade de o filtro
mudar a identidade da linha, a unicidade ou a renotificacao, pare e devolva, porque ai o ticket encostou na
ADR-0005 e na SPEC-003.

**Critério de parada da prova por mutacao, escrito antes do parecer:**
- **Cobertura exigida:** quatro mutantes. (1) trocar o casamento por palavra para `in` de substring tem de
  matar `test_palavra_inteira_nao_casa_substring`; (2) fazer o padrao recusar em vez de aceitar tem de matar
  `test_area_sem_a_chave_nao_recusa_nenhum_cargo`; (3) tratar lista vazia como chave ausente tem de matar
  `test_lista_vazia_explicita_e_diferente_de_chave_ausente`; (4) trocar o fail-open por fail-closed na config
  invalida tem de matar `test_config_invalida_cai_no_padrao_e_avisa`.
- **O que bloqueia:** mutante que faca uma area parar de notificar e passe pela suite. Area silenciada e
  dano que ninguem ve: e a unica classe que reprova sozinha.
- **Mutante sobrevivente equivalente nao bloqueia, e ressalva** com destino escrito. Mutante que so muda
  texto de log tambem.
- **Teto:** mutacao pedida no parecer que nao caiba nos quatro itens acima nao e deste ticket. Escreva como
  pendencia e devolva.

**O que o dono ainda nao decidiu, e que nao se adivinha aqui.** Se artes inclui musica, teatro, danca e
artes visuais; se filosofia conta; e se ha corte geografico. As tres mudam a configuracao, nao o mecanismo, e
o ticket tem de ficar pronto para qualquer resposta das tres. Se o aceite parecer pedir uma delas, leia de
novo: nao pede.


**Decisao do arquiteto: lista vazia NAO silencia (03/12/2026).** O ticket anterior mediu uma conflacao uma
camada acima: em `src/scrapers/pci_mcp_scraper.py`, o mapeamento faz `list(bruto.get("cargos") or [])`, entao
**chave ausente na resposta do servidor e lista de verdade vazia chegam as duas como lista vazia**. Sob o
R-130 cru, lista vazia seria «nada casou» e o concurso nao geraria card: uma resposta incompleta do servidor
viraria vaga perdida, calada. Isso briga com a regra do projeto de que erro nunca vira silencio.

Portanto, para este ticket:
- **So silencia concurso cuja lista tem nome e nenhum nome casa.** Esse e o caso que o R-130 quer: o filtro
  olhou os cargos e recusou todos, e isso se registra com o motivo.
- **Lista vazia e ausencia passam pelo filtro**, e o card sai como o de hoje (o R-125 ja manda isso para
  ausencia; aqui a lista vazia recebe o mesmo tratamento). O motivo gravado, se houver, diz que a porta nao
  informou cargo, nao que o filtro recusou. Sao coisas diferentes e o rastro tem de distinguir as duas.
- **O conserto da conflacao nao e deste ticket.** Mexer no scraper esta fora do `toca`, e com a decisao acima
  ela deixa de ser risco de silencio e passa a ser imprecisao: sobra um card em vez de faltar. Se der vontade
  de consertar o scraper aqui, nao conserte: escreva como pendencia.

**Duas outras pendencias do ticket anterior, medidas, que NAO mudam nada aqui.** Registro para o revisor nao
as cobrar deste ticket:
1. **A ultima porta vence.** Duas portas do PCI escrevendo a mesma linha na mesma rodada: a segunda lista
   substitui a primeira. Hoje isso so acontece em TI, que roda `pci` e `pci_mcp` juntas, e TI **nao tera
   filtro de cargo configurado**, entao nenhuma area filtrada corre esse risco agora. Depois da migracao da
   secao 5 da SPEC-005, cada area nao TI fica com uma porta so, que e o que a ADR-0001 manda.
2. **A fusao de linhas nao leva o cargo.** O `_fundir_na_casada` preserva estado do usuario, fase, prazo,
   link e fonte, pela tabela da ADR-0005, e o cargo fica de fora como as colunas do v6. Na rodada seguinte a
   porta regrava o cargo da linha que sobreviveu, entao a perda dura uma rodada. **Nao encoste na fusao:** ela
   tem ADR, e mexer nela aqui e sair do escopo.


**Depois da entrega, antes da revisao (arquiteto, 03/12/2026).** Tres blocos: o que eu medi por mim, o que
aceito como decisao do implementador, e o que eu NAO antecipo.

**(1) Conferido por mim, nao aceito de relatorio.**
- Suite em **883 verdes** no interpretador do `esteira.json`, rodada por mim no worktree. A base era 821.
- O diff `63300d8..HEAD` toca **sete arquivos, todos do `toca`**, nenhum fora. **Zero linha removida dos
  testes:** os 821 anteriores estao intactos, nenhum afrouxado, nenhum renomeado. As 16 remocoes de producao
  sao docstring e comentario, mais as duas linhas de codigo reais (a quebra do card de atualizacao e a
  condicao do `inedito`).
- **O padrao seguro esta onde tem de estar:** o alvo de exemplo da area TI no `.env.example` **nao** recebeu
  `cargos_aceitos`. TI segue sem filtro, que e o R-126 na letra, e por isso o card dela nao ganha linha.
- **O card de atualizacao sem filtro sai byte a byte igual**, e isso eu conferi lendo a concatenacao, nao o
  relatorio: `Status
` + `""` + `
🔗` da exatamente o `Status

🔗` de antes.
- **O rastro do R-130 existe no banco, e nao so no log.** A recusa grava pelo mesmo `salvar`, que desde o
  ticket do cargo carrega `cargos=`, entao a linha recusada fica com a lista inteira na coluna e
  `motivo_filtro='nenhum_cargo_aceito'`. Como nesse motivo **todos** os nomes foram recusados, a coluna ja e
  «o que o filtro recusou», sem duplicar dado. Os nomes no log sao extra.
- **A pendencia do resumo semanal nao e defeito desta entrega:** o `resumo_filtrados._rotulo_de` usa
  `ROTULOS_MOTIVO.get(motivo, motivo)`, entao o motivo novo sai cru e **nao levanta `KeyError`**. E cosmetico,
  o arquivo esta fora do `toca`, e o implementador fez certo em deixar como pendencia.

**(2) Decisoes do implementador que o ticket nao fixava, e que aceito como estao.**
- Nome da chave `cargos_aceitos`, e a posicao da linha de cargo depois do Status nos dois cards.
- **E dentro do item, OU entre os itens** (item de varias palavras exige todas). Aceito, e e mais que
  aceitavel: e o unico mecanismo que expressa «apenas professor de artes» sem listar cargo por cargo, que e
  exatamente a definicao do dono. `professor arte` casa `PROFESSOR DE EDUCACAO BASICA - ARTE` e nao casa
  `PEB - ARTE`; conferi as duas.
- **`"cargos_aceitos": []` e filtro ligado que aceita cargo nenhum.** Nao e invencao: o R-126 diz «lista vazia
  explicita e respeitada», e o proprio `config/loader.py` ja trazia essa regra no docstring do modulo, no
  molde do `ufs_sem_corte`. E coisa distinta da lista de cargos DO CONCURSO vazia, que passa pelo filtro pela
  minha decisao de 03/12. As duas estao escritas no `.env.example` lado a lado, o que era o risco de confusao.
- **A estrela nao contorna o filtro de cargo.** Esta certo: o R-130 nao abre excecao, e `seguindo` e regra da
  elegibilidade, que o R-132 manda manter independente. Bypass, se o dono quiser, e ticket novo, nao defeito
  desta entrega.

**(3) Para o revisor nao gastar a volta no que ja esta decidido.**
- **O padrao de dubles (`mock_deps`) e decisao registrada do dono**, de 03/12/2026, com a linha e a condicao
  de reabertura no `kanban/RESSALVAS.md`. Reapontar o padrao nao e achado novo e nao e deste ticket. A
  composicao porta→escrita ja tem teste de contrato proprio, da volta 2 do ticket do cargo, e esta volta
  acrescentou o contrato config→bot (`test_chave_do_json_chega_ao_bot_no_mesmo_carregamento`), que e o
  mesmo buraco uma camada acima. Se aparecer um SEGUNDO defeito de composicao que esses dois nao peguem, com
  reproducao, isso sim e achado novo e eu quero ver.
- **O literal de card com igualdade (`CARD_NOVO`) e devido aqui, e nao contradiz o veto do ticket anterior.**
  La o card nao mudava e o literal seria custo sem prova; aqui o aceite e «o card de hoje mais uma linha», e o
  molde com `{cargo}`, usado pelos casos com e sem filtro, e o que prova «palavra por palavra». O preco e um
  literal a manter quando o card mudar de verdade, e eu aceito esse preco. **Registro o limite:** a igualdade
  cobre o card NOVO; o de ATUALIZACAO sem filtro eu conferi lendo, e se isso basta e julgamento seu.

**O que eu NAO antecipo, e e o julgamento que eu quero:** se o casamento por palavra inteira fecha mesmo o
buraco do `artesao` em todos os casos que a spec nomeia; se os quatro mutantes do ticket morrem nos testes
nomeados; se «linha recusada que volta a entrar sai como NOVO uma vez» esta certo nos quatro cruzamentos com
o teto; e se os 62 testes novos provam comportamento, nao encanamento.


**Veredito do arquiteto sobre a reprovacao, volta 1 (03/12/2026): a reprovacao esta certa e eu reproduzi o
defeito.** O parecer e bom trabalho: conferiu a base em 821 e a ponta em 883 por conta propria, aplicou as
quatro mutacoes obrigatorias **uma a uma** em worktree destacado, conferindo o `git diff` antes de cada teste
e restaurando depois, e respeitou a decisao do dono sobre os dubles em vez de reapontar o padrao. Tambem
declarou os proprios limites em vez de escondê-los (nao mediu guarda por guarda, nao remediu a contagem dos
vermelhos intermediarios). Isso e o que um parecer deve ser.

**O defeito, medido por mim e nao aceito do relatorio.** O `_e_item_de_cargo` do loader decide por
`isalnum()`, que aceita qualquer alfanumerico Unicode; o filtro decide por `normalizar_nome`, cujo
`_NAO_ALFANUM` e `[^a-z0-9\s]` e so preserva ASCII. Os dois modulos tem definicoes diferentes de «item
valido», e e dessa fenda que o silencio sai:

| config | o loader devolve | o filtro fica | concurso com cargo nomeado | avisos |
|---|---|---|---|---|
| `["中"]`, `["αλφα"]` | aceita cru | `itens=()` | **recusado** | **0** |
| `["artes", "中"]` | aceita cru | `('artes',)` | passa | **0** |
| `[]` explicita | `[]` | `itens=()` | recusado | 0 |

**A terceira linha e a que condena.** A config quebrada cai no **mesmo estado observavel** da escolha
deliberada de nao aceitar cargo nenhum, que e o unico estado que legitimamente silencia tudo. Logo o estado
perigoso nao tem guarda alguma, e um erro de digitacao e indistinguivel de uma decisao. Isso e o R-131 e a
regra cardinal do `kanban/REGRAS.md` («erro nunca vira silencio»). A segunda linha e menor, mas tambem e
defeito: o proprio docstring do `_normalize_cargos_aceitos` promete que «um item invalido invalida a lista
inteira, porque lista pela metade recusaria cargo que a area quis aceitar, e ninguem veria onde», e o codigo
nao cumpre a propria promessa.

**Nao escondo a probabilidade:** para chegar nesse estado o dono precisa escrever um item alfanumerico fora
do ASCII (grego, cirilico, CJK), e isso na pratica nao acontece com este projeto. O que sustenta a volta nao e
a probabilidade, e o custo: o conserto sao tres linhas e a regra que ele viola e a primeira do projeto.

**A volta, e o que ela contem. Nao expanda.**
1. **O loader decide pela MESMA funcao que o filtro usa.** `_e_item_de_cargo` passa a ser «texto cujo
   `normalizar_nome` nao e vazio». Assim existe uma definicao so de «item valido», em vez de duas que
   discordam. O resto da regra fica como esta: um item invalido invalida a chave inteira, que cai em `None`
   com warning, e a lista vazia explicita continua valida e respeitada.
2. **O modulo tambem se protege, e essa parte e minha, nao do parecer.** No `filtro_de_config`, lista que
   **tinha** item e cujos itens todos normalizam para vazio **nao e filtro**: devolve `None`. Lista vazia
   explicita (`[]`) continua filtro ligado que aceita cargo nenhum. Motivo: `itens=()` e o unico estado que
   recusa tudo, e quem o constroi direto (teste, codigo futuro) merece a mesma guarda que o loader da. O
   modulo **continua puro**: quem avisa no log e o loader, nao ele.
3. **Os testes que o parecer pediu**, pela entrada publica: item invalido isolado e item invalido misturado
   com item valido, os dois caindo em `None` com aviso, no `tests/test_config_loader.py`; e um teste pela
   cadeia configuracao → bot, no `tests/test_concurso_bot.py`, provando que essa configuracao **nao suprime**
   o card de um cargo nomeado. Mais um teste de modulo para o item 2, no `tests/test_filtro_cargo.py`.
4. **Fecha tambem o limite que eu mesmo registrei** (pequeno, mesmo arquivo, literal que ja existe): a
   identidade do card de **ATUALIZACAO sem filtro**, por igualdade com o `CARD_ATUALIZACAO` e o molde
   `{cargo}`, como o card NOVO ja faz. Eu havia conferido isso lendo o diff, e o parecer registrou com razao
   que leitura nao e prova executada.

**O que NAO e desta volta, para o parecer da volta 2 nao o cobrar:**
- **Os quatro cruzamentos do retorno como NOVO.** O parecer observa que o teste do retorno nao percorre os
  quatro cruzamentos de configuracao com teto. Julguei e **nao e defeito**: o ramo do retorno decide por
  `decisao is None` e por `motivo_filtro == 'nenhum_cargo_aceito'`, e os dois testes que existem cobrem os
  dois lados dessa decisao (recusa de cargo desfeita, recusa de teto nao desfeita); o cruzamento com item
  avaliado cai no caminho da elegibilidade, que e anterior a este ticket e tem teste proprio. Fica como
  observacao, sem destino.
- **A ordem dos commits** (dois `test:` seguidos, um `refactor:` antes do `docs:`). Desvio de processo ja
  commitado, e o proprio parecer nao exige reescrita. Nao reescreva historia por isso.
- **As pendencias** (rotulo legivel no resumo semanal, doc fora do `toca`, conflacao no scraper) e as
  decisoes de conteudo do dono. Seguem fora.
- **O padrao de dubles.** Decisao registrada do dono no `kanban/RESSALVAS.md`.

**Esta volta e `fix:` mais `test:`**, e o `fix:` e de verdade: o loader muda de predicado. Nao mexa em
`src/core/bot.py` nem no `.env.example`, que ja estao certos; o `.env.example` so precisa de ajuste se a
redacao dele passar a mentir sobre o que e config invalida, e hoje ela diz «item vazio ou que nao e texto»,
que continua verdade com o predicado novo.


**Antes da revisao da volta 2 (arquiteto, 03/12/2026).** Duas coisas: o que eu ja medi nesta volta, e o
desvio que eu aceito de antemao para o parecer nao gastar volta nele.

**(1) Conferido por mim, nao aceito de relatorio.**
- Suite em **893 verdes** no interpretador do `esteira.json` (883 da volta 1 mais 10 novos). Diff da volta
  (`2dc77e7..HEAD`) em cinco arquivos, **todos do `toca`**, e **zero linha removida dos testes**.
- **O defeito morreu, e eu reproduzi os seis casos pela entrada publica.** Config `['中']`,
  `['αλφα']`, `['---']` e a lista mista `['artes', '中']` agora caem todas em `None`
  com **um aviso** que nomeia a lista recusada, e o concurso de cargo nomeado **entra** (`sem_filtro`), que e
  o fail-open do R-131. A lista vazia explicita (`[]`) continua filtro ligado que recusa (`itens=()`), e a
  lista boa continua igual. O estado que silencia tudo passou a nascer **so** de escolha deliberada, que era
  o buraco.
- **O modulo tambem se protege sozinho**, como eu pedi: `filtro_de_config(['中'])` devolve `None` sem
  passar pelo loader, e `filtro_de_config(['artes', '中'])` devolve `('artes',)` — o molde bom nao se
  perde, e invalidar a chave inteira por um item ruim segue sendo regra do loader, nao do modulo. A reparticao
  esta certa: o loader e o porteiro e avisa, o modulo so se recusa a nascer num estado que recusa tudo.

**(2) O desvio que eu aceito, com motivo, para nao virar exigencia.** O conserto acrescenta
`from src.utils.text import normalizar_nome` no `config/loader.py`, e com isso o `config/` passa a importar do
`src/` pela primeira vez. **Eu aceito, e era a unica saida boa:** as alternativas seriam repetir a
normalizacao dentro do loader, que e exatamente o defeito que acabamos de consertar (duas definicoes de «item
valido» que discordam), ou mover `normalizar_nome`, que e refatoracao fora do ticket. Medi o que importa:
nao ha ciclo (o `src/utils/text.py` importa so `hashlib`, `re` e `unicodedata`), os dois `__init__.py` do
caminho estao **vazios**, entao nao ha efeito colateral de import, e nao e dependencia nova, e codigo do
proprio projeto. Nao ha regra de camada declarada no `CLAUDE.md` nem no `CLASS_DIAGRAM.md` que isso quebre.
Ao contrario: o `CLAUDE.md` ja documenta este mesmo desenho para o limite de cards, em que o loader normaliza
e avisa e o consumidor **revalida como segunda linha de defesa**. A guarda que eu pedi no modulo e a mesma
figura, e por isso ela e padrao da casa, nao invencao desta volta.

**O que NAO e desta volta, repetido para o parecer nao o cobrar:** os quatro cruzamentos do retorno como NOVO
(julgado, e observacao sem destino); a ordem dos commits; as pendencias (rotulo do resumo semanal, doc fora do
`toca`, conflacao no scraper); e o padrao de dubles, que e decisao registrada do dono no `kanban/RESSALVAS.md`.

**O que eu NAO antecipo, e e o julgamento que eu quero:** se o predicado novo recusa algum item que o dono
legitimamente quereria (letra acentuada entra, e eu conferi `educação` virar `educacao`, mas conferir
nao e provar os limites); se os dez testes novos provam a regra pela entrada publica e nao pelo detalhe da
implementacao; se a igualdade do card de atualizacao sem filtro fecha mesmo o limite que eu havia registrado;
e se o conserto do loader tem mutante vivo.

## Histórico
- 2026-12-03 15:24 backlog → pronto · liberado: dono aprovou as duas primeiras pecas da SPEC-005 em 03/12/2026
- 2026-12-03 17:03 pronto → fazendo · implementador · glm M+ high
- 2026-12-03 18:18 fazendo → entregue · implementador: ENTREGUE · relatório T-038-implementador-1.md · 75 min
- 2026-12-03 20:52 entregue → revisando · revisor · codex-terra M+ high
- 2026-12-03 20:58 revisando → pronto · revisor: REPROVADO · relatório T-038-revisor-1.md · 7 min
- 2026-12-03 20:59 pronto → fazendo · implementador · glm M+ high
- 2026-12-03 21:20 fazendo → entregue · implementador: ENTREGUE · relatório T-038-implementador-2.md · 22 min · ticket mudou depois do prompt
- 2026-12-03 21:21 entregue → revisando · revisor · codex-terra M+ high
- 2026-12-03 21:25 revisando → aprovado · revisor: APROVADO COM RESSALVAS · relatório T-038-revisor-2.md · 4 min
- 2026-12-03 21:26 aprovado → integrando · integrador · script
- 2026-12-03 21:27 integrando → integrado · integrador: INTEGRADO · relatório T-038-integrador-1.md · 1 min
