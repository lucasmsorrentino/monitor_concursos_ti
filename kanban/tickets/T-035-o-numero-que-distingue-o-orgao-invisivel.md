---
id: T-035
titulo: O numero que distingue o orgao, invisivel para a heuristica de identidade
tipo: bug
nivel: M+
status: integrado
repo: principal
spec: [SPEC-003, R-105]
depende_de: [T-028]
toca: [src/utils/text.py, tests/test_text_utils.py, docs/adr/0005-identidade-do-concurso.md, CLAUDE.md, src/database/manager.py]
recursos: []
afinidade:
retornos: 0
atualizado: 2026-12-02T00:20-03:00
branch: t/T-035-o-numero-que-distingue-o-orgao-invisivel
executor: script
executor_impl: glm
corpo_lancado: ad8917295fcc
fora_do_toca: []
ponta: 2481abdb1615aa9a1ffadeff7bb36110b63e6c5b
executor_rev: codex-terra
executor_int: script
---
# T-035 · O numero que distingue o orgao, invisivel para a heuristica de identidade

## Contexto

O `mesma_entidade` do `src/utils/text.py` e o quarto e ultimo passo da ordem de identidade, e o unico que
cruza fontes: o Gran e o PCI escrevem o nome do mesmo orgao de formas diferentes. Ele compara so os tokens
**discriminantes**, descontando os tipos genericos de orgao, e recusa o casamento quando os dois nomes trazem
UF conhecida e as UFs diferem.

O defeito esta no `tokens_nome`, que normaliza o nome, quebra em palavras e **descarta as de menos de dois
caracteres**. O filtro existe para tirar ruido e tira tambem o numero de um digito. Dai saem **dois defeitos
opostos**, os dois reproduzidos em 01/12/2026 rodando a funcao:

```
mesma_entidade("Concurso TRF 2",           "Concurso TRF 6")             -> True   (esperado False)
mesma_entidade("Concurso TRF 3 (MS/SP)",   "Concurso TRF 2")             -> True   (esperado False)
mesma_entidade("Concurso TRF 2",           "Concurso TRF 10")            -> False  (certo: o 10 sobrevive)
mesma_entidade("Concurso TRF 2a Regiao",   "Concurso TRF 6a Regiao")     -> False  (certo: 2a e 6a discriminam)
mesma_entidade("Concurso TRF 2",           "Concurso TRF 2a Regiao")     -> False  (esperado True)
mesma_entidade("Prefeitura de Patis - MG", "Prefeitura de Patis MG 2026")-> False  (esperado True)
```

**Direcao 1, junta orgaos diferentes.** Um item do TRF 2 que chegue sem `pci_id` e sem link ja conhecido cai
no quarto passo da busca e casa com a linha do TRF 6. A escrita vai para a linha errada, com o prazo e a fase
do outro tribunal, e nada no log diz isso, porque para o codigo foi casamento normal. Tres linhas de producao
estao nesse estado: ids 1259, 1318 e 1405, area TI, `pci_id` nulo nas tres.

**Direcao 2, separa o mesmo orgao.** O numero de dois ou mais caracteres e token cheio, entao o ordinal ou o
ano escrito por uma fonte so faz o mesmo orgao parecer dois, e nasce duplicata. Nao esta medido quantas
duplicatas de producao vem daqui; medir e parte do ticket.

As duas erram calada. A regra esta na SPEC-003 como **R-105**, com a tabela dos cinco pares.

Nao e o `siglas_de` (outra funcao, que de fato olha so a CAIXA ALTA) e nao e o `extrair_uf` (exige UF
conhecida nos dois nomes, e o par dos tribunais nao tem nenhuma). Nao tente consertar por esses dois.

## Critério de aceite
- [ ] **A primeira entrega e a tabela de veredito, em commit `docs:`, antes de qualquer teste ou codigo.**
      Ela enumera o que um numero no nome significa, por caso: numero de um digito, de dois ou mais, ordinal,
      ano, numero de edital (`01/2026`), numero presente num nome e ausente no outro. Cada caso diz o
      veredito e o porque. A disciplina e a mesma do R-100, e a razao e a mesma: sem a tabela, cada volta
      conserta o caso que o revisor trouxe e o seguinte fica
- [ ] Os seis pares do Contexto passam a devolver o veredito da coluna «esperado», e cada um e um teste com
      os nomes literais
- [ ] **O veredito de antes e depois, par por par, sobre a lista real de nomes de producao.** O relatorio traz
      a tabela dos pares que mudaram de veredito, e **nenhum par muda sem uma linha escrita que diga por que
      a mudanca esta certa**. Este e o aceite mais importante: a funcao decide quem casa com quem no sistema
      inteiro, e um par que deixa de casar sem motivo vira duplicata nova no banco
- [ ] A direcao 2 fica medida: quantos pares de producao hoje nao casam por causa de ordinal ou de ano, e
      quantos passam a casar depois. Se o numero for alto, **pare e diga no relatorio**, porque passar a
      casar o que hoje nao casa muda linha que existe
- [ ] Nenhum teste de identidade do ticket da migracao afrouxado, renomeado ou apagado. «Prefeitura de Ponta
      Grossa» x «Prefeitura de Ponta Pora» e «Camara de Tres Coracoes - MG» x «Camara de Tres Lagoas - MS»
      continuam nao casando, pelos mesmos motivos de hoje
- [ ] O veto do numero que o ticket da tabela de nome deixou no `manager.py` continua valendo e **nao sai
      aqui**. Ele e guarda de nao apagar linha, e sobrevive ao conserto: so o dono decide tirar
- [ ] Suite inteira verde
- [ ] A ADR-0005 e o `CLAUDE.md` descrevem o numero como token discriminante, no mesmo lugar em que hoje
      descrevem o desconto dos tipos genericos e o veto por UF

## Plano de testes
Costura: `mesma_entidade` e `tokens_nome` do `src/utils/text.py`, direto, que e onde a regra mora; mais um
teste pela costura publica `DatabaseManager.buscar_registro`, que prova que o item do TRF 2 nao casa mais com
a linha do TRF 6. Pega: o veredito de identidade e o casamento. Nao pega: a fusao, que e do `manager.py` e
tem guarda propria.
Oráculo: a tabela de veredito escrita no primeiro commit, mais os nomes reais de producao. **Nao leia o
esperado da funcao de hoje:** e justamente ela que esta errada, e nos dois sentidos.

Vermelhos no commit `test:`:
- `test_trf_de_numeros_diferentes_nao_e_o_mesmo_orgao` — a direcao 1, com os tres pares de producao.
- `test_item_de_trf_2_nao_casa_com_a_linha_de_trf_6` — pela costura publica, com as tres linhas plantadas
  como estao em producao.
- `test_ordinal_e_numero_cru_do_mesmo_orgao_casam` — a direcao 2, «TRF 2» com «TRF 2a Regiao».
- `test_ano_no_nome_nao_separa_o_mesmo_orgao` — a direcao 2, o par de Patis.
- `test_numero_de_dois_digitos_continua_discriminando` — «TRF 2» x «TRF 10», que hoje ja acerta e nao pode
  regredir.
- `test_zero_a_esquerda_nao_cria_orgao_novo` — «Concurso TRF 02» x «Concurso TRF 2», que hoje devolve False
  e devia devolver True. Achado em 01/12/2026 pelo implementador do ticket da tabela de nome, ao escrever um
  teste de «numero igual pelo valor» que falhou pelo motivo errado: o `02` tem dois caracteres e vira token,
  o `2` tem um e some, entao os dois nomes caem em «outro orgao». E a direcao 2 deste ticket num par curto,
  e e a prova de que a comparacao de numero tem de ser **pelo valor**, nao pela string.

## Fora do escopo
- A fusao e a tabela de decisao do nome: entregues no ticket do R-100, que tem guarda propria para a direcao
  1. Aqui a correcao e no casamento, nao na fusao, e a guarda de la fica.
- A ordem de identidade (`pci_id`, link especifico, `(area, nome)`, entidade) e o desempate por menor `id`.
  Provados em seis pareceres; nao se reescrevem.
- Reparar as linhas que ja foram gravadas na linha errada, e juntar as duplicatas que a direcao 2 criou.
  Pede julgamento do dono e e outro ticket.
- O indice de unicidade e a migracao.

## Notas do arquiteto
**Criterio de parada da prova por mutacao, escrito ANTES do parecer (arquiteto, 02/12/2026).** O
implementador mediu oito mutacoes, A a H. Este criterio existe para a prova terminar quando estiver feita, e
nao quando o revisor parar de pedir:
- **Cobertura exigida:** cada linha da tabela do numero na ADR, de N01 a N08, tem ao menos um teste que morre
  sob uma mutacao que apaga a regra daquela linha, **ou** uma linha escrita dizendo por que aquela linha nao
  tem mutante que a distinga. A N07 (sigla colada e nome por extenso, que nem separa nem junta) ja esta nesse
  segundo caso por desenho.
- **Mutante sobrevivente equivalente nao bloqueia, e ressalva.** Quando nenhuma entrada real distingue o
  mutante do original, como o `return palavra[:-1]` que o implementador achou na mutacao C, isso se escreve e
  segue. Exigir teste para entrada que nao existe e inventar requisito.
- **O que bloqueia:** mutacao que apaga ou funde linha do banco e passa pela suite. Essa e a unica classe que
  reprova sozinha, porque e dano que nao volta. As mutacoes G e H, nas guardas do `manager.py`, sao dessa
  familia e por isso tem de continuar matando teste.
- **Deixar de agir e ressalva, nao reprovacao:** mutacao que so muda motivo no log, ou texto de documento,
  entra como ressalva com destino escrito.
- **Teto:** se o parecer pedir mutacao nova que nao caiba em nenhum dos quatro itens acima, ela nao e deste
  ticket. Escreva como pendencia e devolva para o arquiteto, que decide se vira ticket.

**Desvio 1 aceito, e o `toca` corrigido depois da entrega (arquiteto, 02/12/2026).** O
`src/database/manager.py` passou a constar no `toca`. O erro foi meu, na redacao deste ticket: dois aceites
dele, «o veto do numero continua valendo e nao sai aqui» e «nenhum teste de identidade do ticket da migracao
afrouxado», so sao verdadeiros ao mesmo tempo se o veto for conferido ANTES da heuristica, e o veto mora
naquele arquivo. A alternativa seria trocar o motivo esperado nos 18 testes da L29, que este mesmo ticket
veda. O implementador escolheu a opcao que nao afrouxa o ticket anterior, e avisou.
**A licao, que vale para o proximo ticket:** aceite que manda «X continua funcionando» pede o arquivo onde X
mora dentro do `toca`. Senao a unica saida honesta do implementador e sair do escopo.
Isto resolve a questao de ESCOPO e nada mais. Se a troca de ordem esta certa, se a definicao nova do eixo 3
na ADR ficou coerente com ela, e se as mutacoes G e H provam o que dizem, e julgamento do revisor: nao
antecipo nenhum dos tres.


**Por que M+ com a tabela primeiro:** a regra e curta, mas tem duas direcoes opostas e interage com a regra
de «sobra legitima» do `mesma_entidade`, que hoje aceita sigla de UF e sigla de orgao como ruido. Enumerar
antes de codificar foi o que resolveu o ticket do R-100 depois de seis pareceres gastos sem tabela.
**Condicao de subir para G−:** se a tabela de veredito passar de uma dezena de linhas, ou se o antes-e-depois
mudar mais do que uns poucos pares, a regra nao e curta como esta nota supoe. Pare e devolva para o
arquiteto em vez de seguir no chute.

**A medida de producao, de 01/12/2026, em leitura, sem escrever nada:** 1945 linhas em `editais`, 60 grupos
de mesma entidade na mesma area, 47 deles com chaves que discordam. Tres linhas na direcao 1. E 17 linhas com
ordinal no nome (distritos navais, regioes de TRT, conselhos regionais) que hoje escapam **por acidente**: ou
o ordinal lhes da token de dois caracteres, ou a chave distinta ja veta. Escapar por acidente nao e estar
certo, e por isso elas entram no antes-e-depois.

**O que o arquiteto errou antes, e que fica registrado:** a primeira redacao deste ticket dizia que o
`tokens_nome` extrai so tokens em CAIXA ALTA. Isso e o `siglas_de`, outra funcao. E dizia que o ordinal
estava em risco, quando o ordinal e justamente o caso que hoje acerta. Os dois erros vieram de ler o arquivo
em volta da funcao errada em vez de rodar a funcao. A causa real, medida, e o filtro de menos de dois
caracteres.

**Nao versione a lista de nomes de producao.** O banco nao entra no repo. Rode a medida contra um caminho de
banco passado por argumento, e leve para o repo so os nomes dos casos que viraram teste.

## Histórico
- 2026-12-01 23:19 backlog → pronto · liberado: defeito medido em producao: tres linhas (1259, 1318, 1405) sendo escritas na linha do orgao errado, calado. Prioridade sobre o resto do backlog.
- 2026-12-01 23:19 pronto → fazendo · implementador · glm M+ high
- 2026-12-02 00:10 fazendo → entregue · implementador: ENTREGUE · relatório T-035-implementador-1.md · 51 min · ticket mudou depois do prompt
- 2026-12-02 00:10 entregue → revisando · revisor · codex-terra M+ high
- 2026-12-02 00:17 revisando → aprovado · revisor: APROVADO COM RESSALVAS · relatório T-035-revisor-1.md · 8 min
- 2026-12-02 00:17 aprovado → integrando · integrador · script
- 2026-12-02 00:20 integrando → integrado · integrador: INTEGRADO · relatório T-035-integrador-1.md · 2 min
