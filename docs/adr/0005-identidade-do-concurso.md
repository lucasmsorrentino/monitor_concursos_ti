# ADR-0005 — Identidade do concurso: o pci_id que discorda vence o nome

**Data:** 25/11/2026
**Estado:** aceita
**Spec:** `docs/specs/SPEC-003-identidade-do-concurso-e-cota-da-llm.md`, secoes 2.1, 2.2, 3.1 (R-80 a R-86, R-99 e
R-100) e 4 itens 1 e 6

## Contexto

Em 25/11/2026 o bot mandou 80 notificacoes para quatro concursos: 68 transicoes (IFSP 24, IFMS 24, IFPB 20) e
12 cards de «detectado pela primeira vez» do UNESP. A medida e a cadeia de causa estao na SPEC-003, secao 1.

Nenhuma regra de notificacao estava errada. Estava errada a premissa de que uma linha da tabela `editais` e um
concurso so. Dois editais do mesmo orgao, na mesma area, ocupavam a mesma linha, e cada varredura gravava nela
o prazo de um e depois o do outro. A matriz de decisao via «prazo mudou» duas vezes por varredura, e o
catch-up horario repetia isso a cada hora.

O mecanismo tinha duas metades:

1. **O casamento.** `DatabaseManager.buscar_registro` ja punha o `pci_id` na frente da ordem de identidade.
   Quando o `pci_id` do item nao achava linha, porem, a busca seguia pelos fallbacks (link especifico,
   `(area, nome)` sem caixa, casamento de entidade) e casava com a linha do outro edital do mesmo orgao. A
   chave canonica discordava, e o nome vencia.
2. **A unicidade.** Corrigir so o casamento trocaria spam por silencio: o segundo edital viraria um `INSERT`
   que bate no `UNIQUE(area, nome)` da tabela, cai no `except sqlite3.Error` de `atualizar_concurso` e devolve
   `0`. O concurso deixaria de renotificar e continuaria sem entrar.

## Decisao

### Identidade

Quando o item carrega `pci_id` e a linha candidata tem `pci_id` nao nulo e diferente, **nao e a mesma linha**,
e nenhum fallback mais fraco pode dizer que e. Vale nos tres fallbacks.

- Linha candidata com `pci_id` **nulo** continua casando pelas regras de antes, e recebe o `pci_id` (a
  rechave da ADR-0001, que rechaveou 59 linhas em 24/11 sem perder nenhuma).
- Item **sem** `pci_id` (blog do Gran, portas de HTML de reserva) segue a ordem de sempre, sem restricao.
- `pci_id` vazio e nulo, com um criterio so na escrita, na busca e no indice
  (`COALESCE(pci_id, '')`), e entra no banco como `NULL`. Gravar `""` deixava na linha um valor que a busca
  lia como ausente, e o `COALESCE` do `UPDATE` trocava por ele o `pci_id` ja gravado.
- Nulo e **so** `NULL` ou `''`. Qualquer outro valor, mesmo so de espacos, e chave. O que importa nao e o
  espaco, e que as camadas concordem: quando o Python tirava espacos e o SQL nao, uma camada autorizava o
  que a outra barrava, e uma chave valida se perdia. O criterio vive em `_pci_id_ou_none` (Python) e
  `_PCI_ID_SQL` (SQL), e o indice e a imagem dele.
- Quando mais de uma linha da area casa no mesmo passo (pelo `pci_id`, pelo link, pelo nome ou pela
  entidade), vence a de **menor `id`**, com `ORDER BY id` explicito em toda busca. A linha mais antiga e a
  de historia mais longa, e a que provavelmente carrega a estrela do usuario. Sem a ordem explicita, a
  "primeira linha" era a do indice que o planejador do SQLite escolhia, e a migracao do v7, ao trocar o
  indice usado, passou a mandar a mesma escrita sem `pci_id` para outro edital. O banco de producao nao
  tem empate hoje (medido em 26/11/2026, 1.725 linhas: nenhum nome repetido sem caixa por area, os dois
  links repetidos sao paginas-indice do Gran, que a busca por link recusa, e nenhum `pci_id` repetido
  dentro de uma area). A regra nao muda nenhuma linha existente: e garantia para o futuro.
- Escrita que, mesmo assim, bate na unicidade e logada como erro com nome proprio, `COLISAO DE IDENTIDADE`,
  com area, nome, `pci_id` e link. Nunca vira silencio (R-86). Com as regras acima, a busca resolve toda
  colisao que enxerga; a que sobra e a linha gravada por outro escritor entre a busca e a escrita. O alerta
  do dia para esse erro (R-97), a outra metade do requisito na SPEC-003, veio em entrega separada: no fim da
  rodada o `bot.py` le as colisoes que o banco acumulou e avisa no chat da area, uma vez por dia, com a
  contagem e ate cinco linhas por area, nome e `pci_id`.

### Nome da linha casada: a tabela de decisao (R-100)

Esta secao substitui a regra conservadora do R-99, que valia "enquanto a regra de nome nao estiver escrita
como tabela". A tabela abaixo e a regra. O codigo a executa; quando o codigo e a tabela discordarem, o
codigo esta errado, e um estado que a tabela nao preveja e um defeito da tabela, que se conserta aqui antes
de se consertar no codigo.

**Por que tabela, e nao guardas.** A versao anterior decidia tres coisas ao mesmo tempo (qual nome fica, se
funde, se herda a chave) por uma sequencia de guardas, e cada revisao achou um caso em que a ordem das
guardas estava errada: fundir um conflito quando havia varios; herdar a chave com o nome antigo e colidir
no meio da fusao; aceitar o nome de outro orgao quando as chaves discordavam, e com isso a busca sem chave
por esse orgao passava a achar a linha errada. A causa comum e que a regra nunca foi escrita como regra.

#### Termos

- **Linha casada (M):** a linha que `buscar_registro` achou para o item, pela ordem de identidade acima.
  Ela sempre sobrevive: o `id` dela e o que `atualizar_concurso` devolve e o que viaja nos botoes.
- **Nome novo:** o `nome` do item. **Nome atual:** o `nome` gravado em M.
- **Linha em conflito (C):** outra linha da area cujo `nome` e o nome novo, sem diferenca de caixa
  (`COLLATE NOCASE`, que dobra so ASCII), em ordem de `id`.
- **Chave efetiva do item (k):** a chave que M tera depois da escrita sem fusao, isto e, o `pci_id` do
  item, ou, quando o item vem sem `pci_id`, o de M (o `UPDATE` faz `COALESCE(?, pci_id)`). E contra ela, e
  nao contra o `pci_id` cru do item, que a chave de C e comparada: e ela que o indice de unicidade e a
  busca vao ver. Sem isso, o caso do parecer que achou o quarto defeito (item sem chave, M com `296538`, C
  com `296044`) cairia em "so a linha em conflito tem chave", quando sao dois editais de chaves
  discordantes. Nula, aqui, e o criterio unico de nulidade: `NULL` ou `''`; qualquer outro valor e chave.

#### Os eixos

1. Existe linha em conflito pelo nome novo na area: **nao** / **sim**.
2. A chave de C contra k: **nulas** (as duas nulas) / **iguais** / **so C** (so a linha em conflito tem
   chave) / **so k** (so o item tem chave) / **diferentes** (as duas tem chave e discordam).
3. O orgao do nome novo contra o do nome atual: **mesmo orgao** / **numero distinto** / **outro orgao**.
   **Outro orgao** e `mesma_entidade(nome novo, nome atual)` falso. Quando ela e verdadeira, o valor e
   **numero distinto** se os **dois** nomes trazem numero isolado de 1 a 3 digitos e os conjuntos desses
   numeros diferem, e **mesmo orgao** em qualquer outro caso. Numero isolado se define pela **mesma
   normalizacao** que a decisao de entidade usa: e cada palavra de `normalizar_nome(nome).split()` feita so
   de digitos, com 1 a 3 digitos, comparada pelo valor (`02` e `2` sao o mesmo numero). A normalizacao troca
   todo caractere que nao seja letra ou digito por espaco, entao `TRF 2`, `TRF_2`, `TRF-2`, `TRF.2`,
   `TRF/2` e `01/2026` trazem numero, e `TRF2`, `2a` (e `2ª`) e o ano `2026` nao. Assim a guarda e a
   heuristica de entidade nunca discordam sobre quais sao as palavras do nome, e nenhum separador fica de
   fora (um regex proprio sobre o nome cru tratava `_` como letra, e `TRF_2` contra `TRF_6` fundia).
   Nome com numero contra nome sem numero e
   **mesmo orgao**: a regra estreita foi medida em producao em 01/12/2026, cobre todos os pares de risco
   observados e nao veta nenhuma das fusoes legitimas medidas.
4. Quantas linhas estao em conflito: **uma** / **mais de uma**.

Com o eixo 1 em **nao** nao ha C, entao os eixos 2 e 4 nao tem valor: as linhas L01, L02 e L30 cobrem as
combinacoes dele. Com **mais de uma** linha em conflito, cada C tem o seu valor do eixo 2, e a linha da
tabela e escolhida pelo **conjunto** de valores presentes. Esse conjunto e fechado: com k nula, cada C so
pode ser **nulas** ou **so C**; com k nao nula, cada C so pode ser **iguais**, **so k** ou **diferentes**.
As linhas L13 a L28 enumeram todos os conjuntos possiveis. Com o eixo 3 em **numero distinto**, a linha
L29 cobre qualquer valor dos eixos 2 e 4.

#### A regra, em duas frases

- **Uma linha em conflito funde** quando e o mesmo orgao (eixo 3 em **mesmo orgao**) e as chaves nao
  discordam (eixo 2 em nulas, iguais, so C ou so k). E o mesmo criterio do R-80/R-81 para casar: chave que discorda e outro edital;
  chave nula casa com qualquer uma.
- **O nome novo so vence quando todas as linhas em conflito fundem**, e, juntas com k, elas tem no maximo
  uma chave (senao M precisaria de duas). Em qualquer outro caso nenhuma linha funde, M fica com o nome
  atual e o conflito vai para o log. Nao ha fusao parcial.

No codigo (`src/database/manager.py`), a primeira frase e o dicionario `_VEREDITO_DO_CONFLITO`, um caso
por par dos eixos 2 e 3 (cinco valores por tres), sem caso padrao; a segunda e `_decidir_nome`, que nao
escreve nada e devolve o nome final, as linhas a fundir e a chave herdada; a fusao e `_fundir_na_casada`.

#### A tabela

Pre-condicao **L00**: nome novo vazio, ou igual ao atual byte a byte. Nao ha troca de nome e nada a decidir.

"Chave final" e o `pci_id` de M depois da escrita. "Funde" diz quais linhas somem; M sobrevive sempre. No
log, `Fundido` e uma linha INFO por linha fundida (`Fundido id=<C> (<nome>) em id=<M>; estado preservado:
<estado>.`), e `COLISAO DE NOME` e uma linha WARNING so, com o nome novo, os ids e nomes em conflito, o nome
mantido, o id de M e o motivo (`outro orgao`, `outro edital do mesmo orgao` ou `as linhas em conflito sao
editais distintos entre si` ou `numero distinto no nome`). `Fundido` so sai depois do commit da escrita:
escrita revertida nao anuncia fusao nenhuma, nem quando quem falha e o proprio `commit()`, depois de o
`UPDATE` final ter passado (`test_commit_que_falha_nao_anuncia_a_fusao`).

| Linha | Eixo 1 | Eixo 4 | Eixo 2 (conjunto) | Eixo 3 | Nome final | Funde | Chave final | Log | Teste |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| L00 | (pre-condicao) | - | - | - | atual | nada | k | nenhum | `test_linha_da_tabela_de_nome[L00]` |
| L01 | nao | - | - | mesmo orgao | novo | nada | k | nenhum | `test_linha_da_tabela_de_nome[L01]` |
| L02 | nao | - | - | outro orgao | novo | nada | k | nenhum | `test_linha_da_tabela_de_nome[L02]` |
| L03 | sim | uma | nulas | mesmo orgao | novo | C | nula | `Fundido` | `test_linha_da_tabela_de_nome[L03]`, `test_numero_em_um_nome_so_continua_fundindo`, `test_numero_igual_pelo_valor_continua_fundindo` |
| L04 | sim | uma | iguais | mesmo orgao | novo | C | k | `Fundido` | `test_linha_da_tabela_de_nome[L04]` |
| L05 | sim | uma | so C | mesmo orgao | novo | C | a de C (herdada) | `Fundido` | `test_linha_da_tabela_de_nome[L05]` |
| L06 | sim | uma | so k | mesmo orgao | novo | C | k | `Fundido` | `test_linha_da_tabela_de_nome[L06]` |
| L07 | sim | uma | diferentes | mesmo orgao | atual | nada | k | `COLISAO DE NOME` (outro edital do mesmo orgao) | `test_linha_da_tabela_de_nome[L07]`, `test_chave_que_difere_so_por_espaco_e_outro_edital_na_fusao` |
| L08 | sim | uma | nulas | outro orgao | atual | nada | nula | `COLISAO DE NOME` (outro orgao) | `test_linha_da_tabela_de_nome[L08]` |
| L09 | sim | uma | iguais | outro orgao | atual | nada | k | `COLISAO DE NOME` (outro orgao) | `test_linha_da_tabela_de_nome[L09]` |
| L10 | sim | uma | so C | outro orgao | atual | nada | nula | `COLISAO DE NOME` (outro orgao) | `test_linha_da_tabela_de_nome[L10]` |
| L11 | sim | uma | so k | outro orgao | atual | nada | k | `COLISAO DE NOME` (outro orgao) | `test_linha_da_tabela_de_nome[L11]` |
| L12 | sim | uma | diferentes | outro orgao | atual | nada | k | `COLISAO DE NOME` (outro orgao) | `test_linha_da_tabela_de_nome[L12]` |
| L13 | sim | mais de uma | {nulas} | mesmo orgao | novo | todas | nula | `Fundido` por linha | `test_linha_da_tabela_de_nome[L13]` |
| L14 | sim | mais de uma | {iguais} | mesmo orgao | novo | todas | k | `Fundido` por linha | `test_linha_da_tabela_de_nome[L14]` |
| L15 | sim | mais de uma | {so C}, uma chave entre as C | mesmo orgao | novo | todas | a das C (herdada) | `Fundido` por linha | `test_linha_da_tabela_de_nome[L15]` |
| L16 | sim | mais de uma | {so C}, chaves que discordam entre as C | mesmo orgao | atual | nada | nula | `COLISAO DE NOME` (editais distintos entre si) | `test_linha_da_tabela_de_nome[L16]` |
| L17 | sim | mais de uma | {so k} | mesmo orgao | novo | todas | k | `Fundido` por linha | `test_linha_da_tabela_de_nome[L17]` |
| L18 | sim | mais de uma | {diferentes} | mesmo orgao | atual | nada | k | `COLISAO DE NOME` (outro edital do mesmo orgao) | `test_linha_da_tabela_de_nome[L18]` |
| L19 | sim | mais de uma | {nulas, so C}, uma chave entre as C | mesmo orgao | novo | todas | a das C (herdada) | `Fundido` por linha | `test_linha_da_tabela_de_nome[L19]` |
| L20 | sim | mais de uma | {nulas, so C}, chaves que discordam entre as C | mesmo orgao | atual | nada | nula | `COLISAO DE NOME` (editais distintos entre si) | `test_linha_da_tabela_de_nome[L20]` |
| L21 | sim | mais de uma | {iguais, so k} | mesmo orgao | novo | todas | k | `Fundido` por linha | `test_linha_da_tabela_de_nome[L21]` |
| L22 | sim | mais de uma | {diferentes} com iguais e/ou so k | mesmo orgao | atual | nada | k | `COLISAO DE NOME` (outro edital do mesmo orgao) | `test_linha_da_tabela_de_nome[L22]` |
| L23 | sim | mais de uma | {nulas} | outro orgao | atual | nada | nula | `COLISAO DE NOME` (outro orgao) | `test_linha_da_tabela_de_nome[L23]` |
| L24 | sim | mais de uma | {iguais} | outro orgao | atual | nada | k | `COLISAO DE NOME` (outro orgao) | `test_linha_da_tabela_de_nome[L24]` |
| L25 | sim | mais de uma | {so C} | outro orgao | atual | nada | nula | `COLISAO DE NOME` (outro orgao) | `test_linha_da_tabela_de_nome[L25]` |
| L26 | sim | mais de uma | {so k} | outro orgao | atual | nada | k | `COLISAO DE NOME` (outro orgao) | `test_linha_da_tabela_de_nome[L26]` |
| L27 | sim | mais de uma | {diferentes} | outro orgao | atual | nada | k | `COLISAO DE NOME` (outro orgao) | `test_linha_da_tabela_de_nome[L27]` |
| L28 | sim | mais de uma | qualquer conjunto misto | outro orgao | atual | nada | k | `COLISAO DE NOME` (outro orgao) | `test_linha_da_tabela_de_nome[L28]` |
| L29 | sim | uma ou mais de uma | qualquer conjunto | numero distinto | atual | nada | k | `COLISAO DE NOME` (numero distinto no nome) | `test_linha_da_tabela_de_nome[L29]`, `test_numero_que_distingue_orgao_veta_a_fusao_dos_tres_trf`, `test_numero_em_qualquer_separador_veta_a_fusao`, `test_numero_distinto_veta_a_fusao_com_chave_so_no_item`, `test_numero_distinto_veta_a_fusao_com_qualquer_chave`, `test_numero_de_tres_digitos_veta_a_fusao` |
| L30 | nao | - | - | numero distinto | novo | nada | k | nenhum | `test_linha_da_tabela_de_nome[L30]` |

Por que cada decisao:

- **L01, L02.** Sem conflito, o nome novo vence mesmo quando parece outro orgao: M foi casada por chave ou
  por link, que sao mais fortes que o nome, e um nome livre nao faz nenhuma busca achar a linha errada. E o
  comportamento de sempre (o LLM varia o nome do mesmo edital).
- **L03 a L06, L13 a L15, L17, L19, L21.** E a duplicata legada do mesmo orgao: grafias de antes do
  casamento por entidade, ou a linha do Gran ao lado da do PCI. A ordem de identidade ja diz que elas sao o
  mesmo concurso (chave nula casa com qualquer chave, R-81), e a fusao so poe no banco o que a busca ja
  decide. Em L05, L15 e L19, M herda a chave das linhas fundidas, pelo mesmo motivo da rechave.
- **L07, L18, L22.** Outra chave e outro edital, ainda que do mesmo orgao (R-80, R-83). Fundir apagaria o
  outro edital, e trocar o nome deixaria M com o nome dele: o invariante abaixo proibe as duas coisas.
- **L16, L20.** Cada C, sozinha, fundiria; juntas, deixariam M com duas chaves. Sao editais distintos entre
  si, e nenhum deles e escolhido no palpite.
- **L08 a L12, L23 a L28.** O nome novo e de outro orgao que o nome atual, e uma linha desse outro orgao ja
  tem esse nome. O item chegou com o nome de um e a identidade de outro; quem tem a identidade (M) fica com
  o nome que tem, e a linha do outro orgao fica intacta. Vale com qualquer chave, iguais inclusive: a regra
  de fusao exige o mesmo orgao. E a classe do quarto defeito: o cenario exato do parecer que o achou e a
  linha L12, e `test_nome_nao_vira_de_outro_orgao_o_caso_do_parecer_5` continua sendo a prova dele.
- **L29.** `mesma_entidade` diz que "Concurso TRF 2" e "Concurso TRF 6" sao o mesmo orgao: `tokens_nome`
  descarta toda palavra de menos de dois caracteres, entao o numero de um digito, que e o que distingue um
  tribunal do outro, nao entra nos tokens, e os dois nomes ficam com o mesmo conjunto discriminante
  (`{trf}`). Medido em producao em
  01/12/2026: tres linhas da area TI, "Concurso TRF 3 (MS/SP)", "Concurso TRF 2" e "Concurso TRF 6", todas
  sem chave, formam um grupo que a fusao apagaria. Quando os dois nomes trazem numero e os numeros
  discordam, o caso e duvidoso, e caso duvidoso nao apaga linha: nada funde, M fica com o nome atual e o
  conflito vai para o log, com qualquer chave e qualquer quantidade de C. O conserto de `mesma_entidade`,
  que tambem decide o casamento de identidade, e outra decisao; esta linha so impede a fusao.
- **L30.** Sem conflito nada se funde, entao o numero distinto nao tem o que vetar: vale o mesmo que em L01
  e L02.

#### O invariante

**A funcao nunca devolve o nome novo deixando atras de si um conflito que ela nao fundiu.** Quando o nome
final de M e diferente do atual, nenhuma outra linha da area tem esse nome, sem diferenca de caixa. A
tabela o cumpre por construcao (o nome novo so vence quando todas as C fundem), e ele tem teste proprio,
de propriedade, sobre a bateria de cenarios
(`test_invariante_nunca_devolve_nome_novo_com_conflito_nao_fundido`), alem do teste de cada linha. Dois
corolarios entram no mesmo teste: so linha em conflito some, e so quando o nome novo vence; e uma estrela
(`seguindo`) nunca some, nem com a linha fundida.

#### O que a fusao preserva

Das linhas fundidas para M, na mesma transacao, antes de o item ser aplicado por cima (ele segue as regras
de `COALESCE` de toda atualizacao):

- `estado_usuario`: o de **maior prioridade entre M e todas as fundidas**, `seguindo` > `ignorado` >
  `ativo`, venha de qual linha vier. A estrela e o "nao tenho interesse" sao marcados a mao pelo Lucas, e
  uma fusao automatica nunca pode descarta-los. Perder uma estrela numa fusao e falha, nao detalhe.
- `fase`: a mais avancada (`fase_mais_avancada`).
- `data_fim_inscricao`, `link`, `fonte` e `pci_id`: o de M; quando M nao tem (`NULL`, ou `''`, pelo criterio
  de nulidade), o da primeira fundida que tem, em ordem de `id`.

#### Como a escrita acontece

Uma transacao so: as linhas fundidas sao apagadas primeiro, os campos preservados vao para M, e o **nome
final e a chave final de M entram no mesmo `UPDATE`**. Assim nunca ha um estado intermediario com a chave
nova e o nome antigo (ou o contrario) que bata no indice de unicidade: foi o terceiro defeito, provado no
cenario das tres linhas pelo link (`test_nome_e_chave_finais_no_mesmo_update`). Se a escrita falhar, a
transacao volta inteira, as linhas fundidas voltam, e o erro sai como `COLISAO DE IDENTIDADE` (R-86). O log
`Fundido` so sai depois do commit: anunciar uma fusao que o rollback desfez faria do erro uma mentira no log
(`test_colisao_na_escrita_deixa_as_duas_linhas_como_estavam`).

O custo de nao fundir foi medido no log de producao em 26/11/2026, enquanto valia o R-99: o caminho
conservador disparou 109 vezes na historia do bot; a fusao, 7 vezes, a ultima em 15/09/2026. A tabela
devolve essa limpeza so nos estados em que a identidade ja dizia que as linhas sao o mesmo concurso.

### Unicidade: as duas opcoes e a escolha do dono

A SPEC-003, secao 4 item 1, pos duas opcoes:

1. **Indice unico por expressao**, `(area, nome, COALESCE(pci_id, ''))`, no lugar do `UNIQUE(area, nome)` de
   tabela. Em SQLite um `UNIQUE` de tabela so sai recriando a tabela, o que colide com a regra «migracao e
   aditiva, nunca recriar tabela com dado dentro». O `COALESCE` e necessario: em SQLite `NULL` nao colide com
   `NULL` numa chave unica, e sem ele duas linhas do Gran com o mesmo nome passariam a ser aceitas, que e a
   duplicata que o `_resolver_nome_sem_colisao` existe para nao criar.
2. **Desambiguar o `nome`** na escrita, acrescentando ao nome da segunda linha algo do proprio edital. Nao
   mexe no schema, mas polui o campo que o Lucas le no card, e e o campo pelo qual o Gran e as portas de HTML
   casam.

**O dono escolheu a primeira**, no chat, em 25/11/2026: «Recria a tabela». A excecao a regra de migracao
aditiva foi aberta por escrito, com escopo de um caso so: a unicidade da tabela `editais`. Qualquer outra
recriacao de tabela segue proibida.

### Como a migracao roda (schema v7)

Em `DatabaseManager._abrir_unicidade`, chamada por `_ensure_schema` depois das colunas aditivas:

- So roda se a tabela ainda tem o `UNIQUE` de tabela (`PRAGMA index_list`, `origin = 'u'`). Sem ele, so
  garante que o indice existe. Rodada duas vezes, a segunda nao escreve nada no arquivo.
- Uma transacao so, pelo procedimento documentado do SQLite, com o `_migrate_to_v3` como molde: cria
  `editais_v7` sem o `UNIQUE`, copia **todas** as colunas, `id` inclusive, troca os nomes e cria o indice.
- Devolve ao `sqlite_sequence` o maior `id` ja emitido. Sem isso, o `id` de uma linha apagada numa fusao
  antiga voltaria a circular, e um botao antigo do Telegram passaria a apontar para outro concurso.
- Nenhuma linha e apagada, fundida ou dividida (R-84, R-85). A troca de unicidade nao pode falhar por dado:
  todo banco que cumpria `UNIQUE(area, nome)` cumpre `(area, nome, COALESCE(pci_id, ''))`, que e mais frouxa.
- Se algo falhar, a transacao volta inteira e o banco fica no formato anterior, com o erro no log.

O backup do arquivo do banco antes da primeira execucao em producao e passo do deploy, nao do codigo.

## Consequencias

- Dois editais do mesmo orgao viram duas linhas, cada uma com o seu `pci_id`, prazo, fase e botoes. O laco
  de renotificacao de 25/11 deixa de ter onde se apoiar.
- As linhas que **ja** colidiram ficam como estao: a migracao nao as divide, porque separar exige julgamento
  sobre qual dado pertence a qual edital. O reparo delas e separado (SPEC-003, secao 3.3). Depois desta
  mudanca, uma linha colidida fica com o `pci_id` que tinha por ultimo, e o outro edital entra como linha
  nova, uma vez.
- Item do Gran ou das portas de HTML que casa por nome com um orgao de dois editais casa com uma das duas
  linhas, como antes casava com a unica. Ele nao traz `pci_id` para desempatar, e a ordem de identidade dele
  nao muda (R-82).
- O `UNIQUE` saiu da definicao da tabela. Quem procurar a unicidade no `CREATE TABLE` nao a acha: ela esta
  em `idx_editais_identidade`.

## O que nao se vai fazer

- Reescrever o `_buscar_por_entidade`. Ele continua necessario para o mesmo orgao escrito de formas
  diferentes entre o Gran e o PCI; o que muda e so que um `pci_id` discordante o bloqueia.
- Usar `UNIQUE(area, nome, pci_id)` cru, sem `COALESCE`: deixaria passar nome repetido entre linhas sem
  `pci_id`.
- Recriar outra tabela, ou recriar esta de novo, apoiado nesta excecao.
- Fundir linha por caminho que a tabela de decisao acima nao preveja, nem «so para o caso obvio».
  Estado novo entra primeiro como linha da tabela, com o seu teste, e so depois no codigo.
