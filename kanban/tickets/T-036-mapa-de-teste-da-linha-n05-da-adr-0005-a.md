---
id: T-036
titulo: Dois textos errados: o mapa de teste da N05 e a grafia do erro nomeado
tipo: codigo
nivel: P-
status: integrado
repo: principal
spec: [SPEC-003, R-105]
depende_de: [T-035, T-027, T-029]
toca: [docs/adr/0005-identidade-do-concurso.md, src/database/manager.py, tests/test_database_manager.py]
recursos: []
afinidade:
retornos: 0
atualizado: 2026-12-02T16:31-03:00
branch: t/T-036-dois-textos-errados-o-mapa-de-teste-da-n
executor: script
executor_impl: glm-flash
corpo_lancado: 556888a0bf73
fora_do_toca: []
ponta: 51352b1444a6e817659f34a5dddec89fdb929ae0
executor_rev: codex-terra
executor_int: script
---
# T-036 · Dois textos errados: o mapa de teste da N05 e a grafia do erro nomeado

## Contexto

A tabela «O numero no nome» da ADR-0005, linhas N01 a N08, e o **oraculo** dos testes da regra do numero:
cada linha traz logo abaixo o teste que a prova. O ponteiro da **N05** esta errado.

A N05 e o desconto de `regiao` como tipo generico de orgao. A tabela aponta o
`test_ordinal_entra_pelo_valor`, que confere os tokens que a funcao devolve e **nao** confere que `regiao`
seja descontada na comparacao de entidade. Quem cobre o desconto e o
`test_ordinal_e_numero_cru_do_mesmo_orgao_casam`. Isso foi medido, nao deduzido: na mutacao que tira
`regiao` de `TIPOS_ORGAO`, quem morre e esse teste, e nao o que a tabela aponta.

Nenhum comportamento muda aqui. O defeito e no mapa. Ele importa porque o proximo ticket que consultar a
tabela para saber qual teste proteger vai proteger o teste errado, e vai achar que cobriu a linha quando
nao cobriu.

## Critério de aceite
- [ ] A linha N05 aponta o `test_ordinal_e_numero_cru_do_mesmo_orgao_casam`
- [ ] Se o `test_ordinal_entra_pelo_valor` continuar citado na tabela, que seja na linha que ele de fato
      prova (o numero entrando pelo valor), nunca na N05
- [ ] As outras sete linhas da tabela, N01 a N04 e N06 a N08, **nao mudam**. A correcao e de uma linha
- [ ] Todo teste citado na tabela existe com o nome escrito: para cada um,
      `git grep -c "def <nome>" -- tests/` devolve 1. Cole a saida no relatorio
- [ ] Fora das cinco ocorrencias da grafia, **nenhuma outra linha** de `src/` ou de `tests/` aparece no diff
- [ ] **Segundo texto errado, acrescentado em 02/12/2026: a grafia do erro nomeado.** A string e
      `TRANSACAO AJA ABERTA`, com um «AJA» que deveria ser «JA». Troque as **cinco** ocorrencias, contadas
      por mim e confirmadas pelo revisor do ticket da transacao: `src/database/manager.py` nas linhas 106,
      739 e 758, `tests/test_database_manager.py:2476` e `docs/adr/0005-identidade-do-concurso.md:66`
- [ ] A prova da troca e uma busca, com as duas saidas no relatorio: `git grep -c "AJA ABERTA" -- src tests
      docs` nao devolve nada, e `git grep -c "TRANSACAO JA ABERTA" -- src tests docs` devolve as cinco
- [ ] Suite inteira verde, com a contagem antes e depois. Nenhum teste muda de nome e nenhuma assercao
      afrouxa: a do `:2476` so passa a esperar a grafia certa

## Plano de testes
Costura: nenhuma costura nova. Os dois consertos sao de texto e nao acrescentam comportamento: um e
linha de tabela na ADR, o outro e a grafia de um erro nomeado que o teste da linha 2476 ja afirma. A
verificacao sao as buscas do aceite, que provam que todo nome citado existe e que a grafia velha
nao sobrevive.
Oráculo: a mutacao E do parecer `kanban/relatorios/T-035-revisor-1.md`, que mediu qual teste morre quando
`regiao` sai dos tipos genericos. **Nao releia o esperado da tabela de hoje:** e justamente ela que esta
errada nesta linha.
- Nenhum teste nasce vermelho, porque nenhum comportamento muda. A prova sao as buscas do aceite, mais
  a suite inteira continuando verde, com a contagem antes e depois.
- **Mutacao nao se aplica, e isto esta escrito para o revisor nao a pedir.** Trocar o texto de um erro
  nomeado nao tem mutante que distinga comportamento, e ponteiro de teste numa tabela nao e codigo.
  Quem faz as vezes da mutacao e a busca: a grafia velha nao sobrevive em lugar nenhum do repo, e
  todo nome citado na tabela existe.

## Fora do escopo
- Renomear, mover, editar ou criar qualquer teste. O conserto e no documento.
- Conferir os outros sete ponteiros «por garantia». Se achar outro errado, **liste no relatorio e nao
  conserte**: o arquiteto decide se vira ticket.
- Mexer na regra, no texto das linhas ou na ordem da tabela. So o ponteiro de teste da N05.
- A SPEC-003 e o `CLAUDE.md`, que descrevem a regra e nao o mapa de testes.

## Notas do arquiteto
**Ampliado em 02/12/2026, e por isso deixou de ser `tipo: docs`.** O ticket nasceu so para o mapa de teste
da N05. Entrou o segundo texto errado, a grafia do erro nomeado, que vive em `src/` e no teste, e por isso
o `toca` cresceu e o tipo virou `codigo`. Os dois sao a mesma especie de defeito: **texto que afirma algo
falso dentro do documento ou do contrato que os testes consultam.** O do mapa manda proteger o teste
errado; o da grafia faz o teste da linha 2476 afirmar o erro de digitacao. Juntar os dois num P- custa
menos que dois ciclos, e nenhum dos dois muda comportamento.

**Passou a depender tambem do T-027**, porque a grafia nasceu la e o `manager.py` e o `toca` central dele.


**De onde vem:** ressalva documental do `kanban/relatorios/T-035-revisor-1.md`, secao «Padroes». O revisor
sugeriu o ticket e eu concordei.

**Por que vira ticket em vez de nevoa declarada:** porque a tabela e o oraculo. Ponteiro errado no oraculo
nao e erro de cosmetica, e erro que se propaga para o proximo ticket que confiar nele. Nevoa serve para
risco residual medido; isto e um fato errado escrito no documento que manda nos testes.

**Por que P−:** uma linha, um arquivo, o teste certo ja nomeado nesta nota, e a verificacao e uma busca.
Nao ha decisao a tomar.

**Decisão do arquiteto (2026-12-02 16:17):** Conferido na base em 02/12/2026, antes de liberar, e os dois defeitos estao vivos. Medi, nao afirmei. (1) A grafia errada esta nas cinco linhas exatas que o aceite cita, e a grafia certa 'TRANSACAO JA ABERTA' nao aparece em lugar nenhum de src, tests ou docs. (2) O mapa de teste da N05 esta errado, e aqui esta a CAUSA, que o aceite nao dizia: a regra da N05 (descontar tipo generico) NAO mora no tokens_nome, mora no mesma_entidade, na linha 187 de src/utils/text.py, que faz 'da, db = ta - TIPOS_ORGAO, tb - TIPOS_ORGAO'. O tokens_nome devolve o tipo generico INTACTO: rodei a funcao e tokens_nome('Concurso TRF 2a Regiao') devolve ['trf', '2', 'regiao'], com 'regiao' presente, e 'regiao' in TIPOS_ORGAO e True. Por isso o test_ordinal_entra_pelo_valor, que afirma exatamente esse ['trf', '2', 'regiao'] e vive em TestTokensNome, prova o CONTRARIO do veredito da N05. ATENCAO ao conserto: nao troque o ponteiro por outro teste de TestTokensNome, porque nenhum deles pode provar a N05, por construcao. O teste que prova a N05 e da classe de mesma_entidade, e o candidato e o terceiro caso da N01 ('Concurso TRF 2' x 'Concurso TRF 2a Regiao' = mesmo orgao), que so da mesmo orgao porque o 'regiao' foi subtraido. Confira isso rodando, antes de escrever o ponteiro. Nao mexa em src/utils/text.py: o comportamento esta certo, so o ponteiro do documento esta errado.

## Histórico
- 2026-12-02 16:17 backlog → pronto · liberado: T-035, T-027 e T-029 integrados; os dois defeitos conferidos vivos na base
- 2026-12-02 16:17 pronto → fazendo · implementador · glm-flash P-
- 2026-12-02 16:25 fazendo → entregue · implementador: ENTREGUE · relatório T-036-implementador-1.md · 9 min
- 2026-12-02 16:25 entregue → revisando · revisor · codex-terra M- medium
- 2026-12-02 16:29 revisando → aprovado · revisor: APROVADO COM RESSALVAS · relatório T-036-revisor-1.md · 5 min
- 2026-12-02 16:30 aprovado → integrando · integrador · script
- 2026-12-02 16:31 integrando → integrado · integrador: INTEGRADO · relatório T-036-integrador-1.md · 2 min
