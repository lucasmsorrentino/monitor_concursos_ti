---
id: T-035
titulo: O numero que distingue o orgao, invisivel para a heuristica de identidade
tipo: bug
nivel: M+
status: backlog
repo: principal
spec: [SPEC-003, R-105]
depende_de: [T-028]
toca: [src/utils/text.py, tests/test_text_utils.py, docs/adr/0005-identidade-do-concurso.md, CLAUDE.md]
recursos: []
afinidade:
retornos: 0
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
