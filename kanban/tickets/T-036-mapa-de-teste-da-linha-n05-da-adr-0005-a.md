---
id: T-036
titulo: Mapa de teste da linha N05 da ADR-0005 aponta o teste errado
tipo: docs
nivel: P-
status: backlog
repo: principal
spec: [SPEC-003, R-105]
depende_de: [T-035]
toca: [docs/adr/0005-identidade-do-concurso.md]
recursos: []
afinidade:
retornos: 0
---
# T-036 · Mapa de teste da linha N05 da ADR-0005 aponta o teste errado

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
- [ ] Nenhum arquivo de `src/` nem de `tests/` aparece no diff

## Plano de testes
Costura: nenhuma. E ticket de documento e nao acrescenta comportamento; a verificacao e a busca do aceite,
que prova que cada nome citado existe.
Oráculo: a mutacao E do parecer `kanban/relatorios/T-035-revisor-1.md`, que mediu qual teste morre quando
`regiao` sai dos tipos genericos. **Nao releia o esperado da tabela de hoje:** e justamente ela que esta
errada nesta linha.
- Nenhum teste nasce vermelho. A prova deste ticket e a saida da busca do aceite, mais a suite inteira
  continuando verde, com a contagem antes e depois para mostrar que nada de codigo foi tocado.

## Fora do escopo
- Renomear, mover, editar ou criar qualquer teste. O conserto e no documento.
- Conferir os outros sete ponteiros «por garantia». Se achar outro errado, **liste no relatorio e nao
  conserte**: o arquiteto decide se vira ticket.
- Mexer na regra, no texto das linhas ou na ordem da tabela. So o ponteiro de teste da N05.
- A SPEC-003 e o `CLAUDE.md`, que descrevem a regra e nao o mapa de testes.

## Notas do arquiteto

**De onde vem:** ressalva documental do `kanban/relatorios/T-035-revisor-1.md`, secao «Padroes». O revisor
sugeriu o ticket e eu concordei.

**Por que vira ticket em vez de nevoa declarada:** porque a tabela e o oraculo. Ponteiro errado no oraculo
nao e erro de cosmetica, e erro que se propaga para o proximo ticket que confiar nele. Nevoa serve para
risco residual medido; isto e um fato errado escrito no documento que manda nos testes.

**Por que P−:** uma linha, um arquivo, o teste certo ja nomeado nesta nota, e a verificacao e uma busca.
Nao ha decisao a tomar.
