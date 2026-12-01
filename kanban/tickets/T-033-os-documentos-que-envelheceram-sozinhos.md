---
id: T-033
titulo: Os documentos que envelheceram sozinhos: a chave que o loader ja repassa e a contagem de testes escrita a mao
tipo: docs
nivel: P-
status: backlog
repo: principal
spec: [SPEC-001, R-95]
depende_de: [T-031, T-034]
toca: [CLAUDE.md, README.md]
recursos: []
afinidade:
retornos: 0
---
# T-033 · Os documentos que envelheceram sozinhos: a chave que o loader ja repassa e a contagem de testes escrita a mao

## Contexto

Dois documentos do repo dizem coisas que nao sao mais verdade, e os dois envelheceram **sozinhos**, sem
ninguem editar nada: um porque o codigo mudou debaixo dele, outro porque carrega um numero escrito a mao que
cresce a cada ticket.

**1. O `CLAUDE.md:141` afirma um defeito que foi consertado.** A linha do `limite_cards_por_concurso_dia`
termina assim: «Lido pelo bot na configuracao do alvo, mas o `config/loader.py` **ainda nao repassa** esta
chave — `_config_por_area` devolve um conjunto fixo de oito chaves e descarta `dias_fonte_parada` do mesmo
jeito — entao em producao vale sempre o padrao `3` ate o loader repassa-la». O loader repassa desde o merge
`2ad8339`, de 30/11/2026: o conjunto por area passou de oito para dez chaves, e a cadeia inteira foi medida
do `MONITOR_TARGETS_JSON` ate o valor que o bot usa. A frase hoje manda o leitor nao tentar configurar uma
coisa que e configuravel, o que e pior do que nao dizer nada.

Atencao a uma pegadinha nesta linha, e nao a conserte errado: o trecho «valor invalido cai no padrao, com
**erro** no log» continua **verdadeiro**, porque o `_limite_de_cards_do_dia` do bot (`src/core/bot.py:1391`)
loga `error` como segunda linha de defesa. Quem passou a logar **aviso** foi o normalizador do loader
(`config/loader.py:204`), que e outra camada. Se quiser falar das duas, fale das duas; o que nao pode e trocar
«erro» por «aviso» como se fosse uma coisa so.

**2. O `README.md` tem a contagem de testes escrita a mao em quatro lugares, e todos estao errados.** O
cracha da linha 7 (`pytest-539%20passed`), a arvore da linha 257, o comentario da linha 336 e o titulo da
linha 343 dizem **539**. A suite fechou hoje em **696**. Nenhum deles esta errado por descuido de alguem: eles
ficam errados por existirem, porque todo ticket que acrescenta teste os deixa para tras, e nenhum ticket tem
«atualizar quatro numeros no README» no `toca`. Ja aconteceu antes e vai acontecer de novo.

Por isso este ticket nao atualiza o numero: ele **tira o numero** dos quatro lugares. Numero escrito a mao
sobre uma suite que cresce e divida que se paga sozinha com juros.

**3. O `README.md:362`** descreve o `test_config_loader.py` como «as **oito** chaves novas por area». Sao dez.

## Critério de aceite

- [ ] O `CLAUDE.md:141` nao afirma mais que o loader descarta as duas chaves. Ele diz o que e verdade hoje:
      as duas chegam ao alvo por area, com padrao `3` e `21` na ausencia
- [ ] A distincao das duas camadas de validacao fica correta, ou nao e mencionada: o loader loga **aviso** e
      cai no padrao; o `_limite_de_cards_do_dia` do bot loga **erro** e cai no padrao. Nenhuma das duas
      afirmacoes existentes vira mentira
- [ ] A contagem de testes sai dos quatro lugares do `README.md` (cracha da linha 7, arvore da 257,
      comentario da 336, titulo da 343). No lugar dela, ou nada, ou o comando que imprime o numero de
      verdade. O cracha fica sem numero (`pytest-passing`), nao com um numero novo
- [ ] O `README.md:362` diz dez chaves, nao oito
- [ ] `git grep -nE "\b539\b"` nao acha nada no repo, e `git grep -n "oito chaves"` tambem nao
- [ ] Nenhum numero de teste novo escrito a mao em lugar nenhum, nem na mensagem de commit
- [ ] Nada mais muda nos dois arquivos: sem reorganizar secao, sem reescrever paragrafo que esta correto

## Plano de testes

Nao ha codigo aqui, e **nao e para criar teste**: dois arquivos de documentacao, nenhuma linha de Python.
O oraculo e a leitura e as duas buscas do aceite, com a saida colada no relatorio.

- Rode a suite inteira uma vez, so para provar que voce nao encostou em codigo, e relate o numero.
- Cole no relatorio a saida de `git grep -nE "\b539\b"` e de `git grep -n "oito chaves"` (as duas devem sair
  vazias, exit 1) e a de `git diff --stat` (devem aparecer so os dois arquivos do `toca`).

## Fora do escopo

- **Cracha dinamico, CI, workflow do GitHub.** Seria o conserto definitivo do numero e e outro assunto,
  maior que este, e o projeto nao tem CI hoje. Nao crie.
- **Qualquer outro numero escrito a mao no README** que nao seja a contagem de testes (quantidade de fontes,
  de areas, de arquivos de teste). Se achar algum defasado, **relate e nao conserte**.
- **As especificacoes em `docs/specs/`.** Ja estao corretas; a SPEC-001 e a SPEC-003 foram atualizadas nos
  tickets que as mudaram.
- **O `.env.example`.** Ja foi corrigido no T-031.

## Notas do arquiteto

Por que P− e nao P+: dois arquivos de texto, mudanca localizada, nenhum caso de borda. O risco e so o de
conserto mecanico que troca a palavra errada, e por isso a pegadinha das duas camadas de log esta escrita
no contexto, com os dois arquivos e as duas linhas.

Por que tirar o numero em vez de atualizar: esta e a terceira vez na fase que um numero escrito a mao sobre a
suite aparece defasado. Atualizar para 696 significa que o proximo ticket que acrescentar teste recria o
problema, e nenhum ticket vai ter isso no `toca`. Tirar resolve a classe, nao o caso. A decisao do cracha sem
numero e minha e e reversivel numa linha, se o dono preferir o numero de volta.

Nao e porta de mao unica e nao tem gate de aprovacao humana: nao transforma dado, nao muda contrato e nao
toca codigo.
