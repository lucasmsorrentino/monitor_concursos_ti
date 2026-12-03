---
id: T-038
titulo: Filtro por nome de cargo, por area
tipo: codigo
nivel: M+
status: pronto
repo: principal
spec: [SPEC-005, R-125, R-126, R-127, R-128, R-129, R-130, R-131, R-132, R-133]
depende_de: [T-037]
toca: [config/loader.py, src/core/filtro_cargo.py, src/core/bot.py, .env.example, tests/test_filtro_cargo.py, tests/test_config_loader.py, tests/test_concurso_bot.py]
recursos: []
afinidade:
retornos: 0
atualizado: 2026-12-03T15:24-03:00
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

## Histórico
- 2026-12-03 15:24 backlog → pronto · liberado: dono aprovou as duas primeiras pecas da SPEC-005 em 03/12/2026
