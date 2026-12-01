---
id: T-033
titulo: Os documentos que envelheceram sozinhos: a chave que o loader ja repassa e a contagem de testes escrita a mao
tipo: docs
nivel: P-
status: integrado
repo: principal
spec: [SPEC-001, R-95]
depende_de: [T-031, T-034]
toca: [CLAUDE.md, README.md]
recursos: []
afinidade:
retornos: 1
atualizado: 2026-12-01T14:42-03:00
branch: t/T-033-os-documentos-que-envelheceram-sozinhos
executor: script
executor_impl: glm-flash
corpo_lancado: be933c8b0a56
fora_do_toca: []
ponta: ef400f6795b085c2be21abd867b24185c5dbbef1
executor_rev: codex-terra
executor_int: script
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
- [ ] A distincao fica correta nos TRES casos, que eu medi em 01/12/2026 (ver a nota), ou nao e mencionada:
      chave ausente cai no padrao **sem log nenhum**, nas duas camadas; valor invalido escrito no
      `MONITOR_TARGETS_JSON` vira **aviso no loader**, que entrega o padrao ao bot; e o **erro do bot** so
      sai para valor que chegue sem passar pelo loader, porque depois do loader o bot sempre recebe valor
      valido. Nao agrupe «ausente ou invalido», e nao sugira que um valor invalido produz os dois logs.
      Nenhuma das duas afirmacoes existentes vira mentira
- [ ] A contagem de testes sai dos quatro lugares do `README.md` (cracha da linha 7, arvore da 257,
      comentario da 336, titulo da 343). No lugar dela, ou nada, ou o comando que imprime o numero de
      verdade. O cracha fica sem numero (`pytest-passing`), nao com um numero novo
- [ ] O `README.md:362` diz dez chaves, nao oito
- [ ] `git grep -nw 539 -- CLAUDE.md README.md` e
      `git grep -n "oito chaves" -- CLAUDE.md README.md` saem vazios. **Corrigido pelo arquiteto em
      01/12/2026, e o implementador estava certo:** a redacao anterior pedia as buscas vazias **no
      repo**, o que e impossivel e seria errado. O `539` vive em dezenas de relatorios de rodadas
      passadas em `kanban/`, onde ele era verdade quando foi medido, e num registro datado em
      `docs/DIAGNOSTICO-POS-DEPLOY.md`; apagar isso falsificaria historico, e `kanban/` e proibido para
      implementador pela regra comum. O «oito chaves» que sobra esta no paragrafo da divida paga da
      SPEC-003, em tempo passado, e esta correto assim. O criterio vale para os dois arquivos do `toca`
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

**Decisão do arquiteto (2026-12-01 14:17):** AO IMPLEMENTADOR: dois ajustes de fato desde que eu escrevi o corpo, nenhum muda o que fazer. (1) O contexto diz que a suite fechou em 696; hoje ela esta em 706, porque o ticket da regressao do dead-man integrou depois. Nao atualize numero nenhum: o aceite manda TIRAR a contagem dos quatro lugares, e e por isso mesmo, porque ela envelhece sozinha a cada ticket. Se voce precisar citar o numero no relatorio, rode e cite o que medir. (2) O README mudou desde o corpo do ticket: o ticket da regressao acrescentou a linha do run_daily na tabela de testes e passou o «19 arquivos» do titulo para «20». Entao as linhas que eu citei por numero sairam de lugar; ache por conteudo, nao por linha. O que ele NAO tocou foi a contagem de testes nem o «oito chaves», que seguem defasados e sao seus. Confira com as duas buscas do aceite no fim.

**Decisão do arquiteto (2026-12-01 14:26):** ARQUITETO: o desvio que voce declarou nao e desvio, e o criterio que estava errado, e voce acertou em nao obedecer a letra. Eu pedi as buscas vazias no repo inteiro, o que e impossivel e seria errado: o 539 aparece em dezenas de relatorios de rodadas passadas em kanban/, onde ele era verdade quando medido, e num registro datado do DIAGNOSTICO-POS-DEPLOY. Apagar isso falsificaria historico, e kanban/ e proibido para implementador pela regra comum. Voce fez a coisa certa duas vezes: respeitou o limite e declarou em vez de escolher em silencio. Ja corrigi o criterio no corpo do ticket, escopado aos dois arquivos do toca, com o porque escrito. Sobre o quinto lugar que voce achou, o 'full suite (539 tests)' do CLAUDE.md linha 39: certo tirar, o arquivo esta no toca e o numero e da mesma classe. E certo tambem ter tirado o 'em 20 arquivos' do titulo da suite, pelo motivo que voce deu: o T-034 acabou de ter de consertar esse numero de 19 para 20, o que prova que ele envelhece igual. Nada a mudar nesta entrega; vai para revisao como esta.

**Decisão do arquiteto (2026-12-01 14:32):** ARQUITETO sobre a reprovacao, volta 2. O revisor esta certo e eu MEDI para nao decidir por leitura. Rodei o loader com duas areas, uma sem as chaves e outra com lixo ('lixo' e -5), capturando os logs de cada camada em separado, e depois chamei o _limite_de_cards_do_dia com o que o loader entregou. Os tres fatos, medidos: (1) CHAVE AUSENTE: nenhum log, em nenhuma das duas camadas; o valor fica no padrao, 3 e 21. (2) VALOR INVALIDO PASSANDO PELO LOADER: o loader loga WARNING ('limite_cards_por_concurso_dia invalido para invalido: lixo. Usando 3.') e entrega 3 ao bot; o bot recebe um valor VALIDO e nao loga nada. Os dois logs nunca saem para o mesmo valor invalido. (3) O ERROR DO BOT so sai quando o bot recebe lixo DIRETO, sem passar pelo loader, e ai devolve 3 e loga ERROR. Chave ausente direto no bot tambem nao loga. Entao a frase da entrega esta errada em duas coisas: juntou 'ausente ou invalido' numa coisa so, e sugeriu que um valor invalido produz os dois logs. O que escrever, com a sua redacao, nao a minha: chave ausente cai no padrao em silencio; valor invalido escrito no MONITOR_TARGETS_JSON vira aviso no loader, que entrega o padrao; e a revalidacao do bot, que loga erro, e segunda linha de defesa para valor que chegue sem passar pelo loader. Se achar jeito melhor de dizer isso em uma frase, prefira o seu, desde que os tres casos fiquem distintos. Nada mais muda: o README esta aprovado como esta, o cracha e o quinto lugar do CLAUDE.md tambem, e o commit novo e docs:. Refaca as duas buscas do aceite e cole a saida.

**Decisão do arquiteto (2026-12-01 14:44):** ARQUITETO, fechamento. APROVADO limpo na volta 2, e e o primeiro APROVADO limpo genuino do codex-terra em 11 pareceres (o outro da coluna e artefato de um erro de digitacao no veredito do T-032). Integrado no merge ce537c6. O integrar pulou a suite porque o caminho e so texto; rodei no main integrado de todo jeito, 706 verdes, e as duas buscas do aceite saem vazias nos dois arquivos. NEVOA DECIDIDA, para ninguem achar que passou batido: a linha 77 do CLAUDE.md, na secao do freio, diz que valor invalido cai no padrao com ERRO no log. Pela regua que reprovou a linha 141, isso e impreciso, porque pelo loader o que sai e aviso. Deixei como esta de proposito, por uma razao de audiencia e nao de preguica: a 141 descreve a chave de configuracao do ponto de vista de quem a escreve, e a frase antiga dizia que os dois logs saem, o que e falso e engana quem for diagnosticar; a 77 descreve o contrato do proprio _limite_de_cards_do_dia dentro da secao de comportamento do bot, e nessa camada ela e literal. A condicao que me faz mexer: se alguem reescrever aquela secao, a camada do loader entra junto. Recado para o T-028, que e o proximo a tocar o CLAUDE.md.

## Histórico
- 2026-12-01 14:17 backlog → pronto · liberado: dono liberou em 01/12/2026: as duas dependencias integraram e o README mente em quatro lugares
- 2026-12-01 14:17 pronto → fazendo · implementador · glm-flash P-
- 2026-12-01 14:26 fazendo → entregue · implementador: ENTREGUE · relatório T-033-implementador-1.md · 10 min · ticket mudou depois do prompt
- 2026-12-01 14:27 entregue → revisando · revisor · codex-terra M- medium
- 2026-12-01 14:32 revisando → pronto · revisor: REPROVADO · relatório T-033-revisor-1.md · 6 min · ticket mudou depois do prompt
- 2026-12-01 14:32 pronto → fazendo · implementador · glm-flash P-
- 2026-12-01 14:37 fazendo → entregue · implementador: ENTREGUE · relatório T-033-implementador-2.md · 5 min
- 2026-12-01 14:37 entregue → revisando · revisor · codex-terra M- medium
- 2026-12-01 14:42 revisando → aprovado · revisor: APROVADO · relatório T-033-revisor-2.md · 5 min
- 2026-12-01 14:42 aprovado → integrando · integrador · script
- 2026-12-01 14:42 integrando → integrado · integrador: INTEGRADO · relatório T-033-integrador-1.md · 0 min
