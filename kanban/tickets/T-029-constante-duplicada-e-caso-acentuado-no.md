---
id: T-029
titulo: Constante duplicada e caso acentuado no teste da ordem sem pci_id
tipo: codigo
nivel: P+
status: integrado
repo: principal
spec: [SPEC-003, R-82]
depende_de: [T-020, T-026, T-028, T-027]
toca: [tests/test_database_manager.py]
recursos: []
afinidade:
retornos: 0
atualizado: 2026-12-02T16:16-03:00
branch: t/T-029-constante-duplicada-e-caso-acentuado-no
executor: script
executor_impl: glm-flash
corpo_lancado: c078c9f85681
fora_do_toca: []
ponta: 0028b387d2710abd4dbdc3e94b85854deb727c31
executor_rev: codex-terra
executor_int: script
---
# T-029 · Constante duplicada e caso acentuado no teste da ordem sem pci_id

## Contexto

Duas ressalvas do revisor na ultima revisao do ticket da identidade (`kanban/RESSALVAS.md`), as duas no
`tests/test_database_manager.py` e nenhuma de comportamento:

1. A constante `URL_INDICE_GRAN` esta definida **duas vezes** no nivel de modulo, com o mesmo valor.
2. Em `test_item_sem_pci_id_mantem_a_ordem_de_hoje`, o passo `db.buscar_registro(IFSP_NOME.upper())` passa
   texto **acentuado** (`Educacao`, `Ciencia`, `Sao`, no original com acento). O `COLLATE NOCASE` do SQLite
   so dobra ASCII, entao `.upper()` muda a letra acentuada e a busca **nao** casa pelo nome: ela escorrega
   para o fallback de entidade. O teste passa, mas nao prova o que o nome dele diz.

O item 2 e **o mesmo defeito, em outro lugar**. O revisor anterior apontou exatamente isso no caso `[nome]`
de outro teste, aquele foi corrigido, e este ficou. E a razao pela qual ele importa: teste que afirma exercer
um caminho e exerce outro foi o que deixou duas mutacoes passarem pela suite inteira.

O R-82 continua provado sem este conserto, porque a busca por nome `COLLATE NOCASE` sem chave esta coberta em
ASCII por `test_busca_por_nome_ignora_capitalizacao` e pela classe de desempate. Por isso isto e P+, e nao
bloqueou a aprovacao.

## Critério de aceite
- [ ] `URL_INDICE_GRAN` tem **uma** definicao no arquivo, e os dois usos apontam para ela
- [ ] O passo por nome de `test_item_sem_pci_id_mantem_a_ordem_de_hoje` usa um nome **ASCII**, de modo que o
      `COLLATE NOCASE` alcance a variacao de caixa de verdade e a busca case **pelo nome**, nao pela entidade
- [ ] O teste continua afirmando o que o nome dele promete: item **sem** `pci_id` mantem a ordem de
      identidade de hoje (R-82), pelos tres caminhos que ele ja cobria
- [ ] **Nenhuma assercao e removida nem afrouxada.** Se um caminho deixar de ser alcancavel com nome ASCII,
      acrescente o caso, nao apague o antigo
- [ ] A prova de que o passo por nome agora exerce o nome: com a mutacao `NULLIF(TRIM(pci_id), '')` aplicada
      **so** no fallback de nome da busca, este teste tem de **falhar**. O relatorio traz a saida vermelha
      com a mutacao e a verde sem ela
- [ ] Suite inteira verde, com a contagem antes e depois

## Plano de testes
Costura: a mesma de hoje, `DatabaseManager.buscar_registro` e `DatabaseManager.atualizar_concurso`, sobre
banco temporario em arquivo. Pega: a ordem de identidade do item sem chave. Nao pega: nada novo, porque este
ticket nao acrescenta comportamento.
Oráculo: o proprio R-82 e o comportamento ja aprovado na branch da identidade. **Nao releia o esperado do
codigo:** o valor esperado de cada passo e o que o R-82 manda.

Nao ha teste que nasca vermelho, porque nao ha comportamento novo. A prova deste ticket e a **mutacao**, e e
ela que ocupa o lugar do vermelho. As tres medidas, todas no relatorio:

- `NULLIF(TRIM(pci_id), '')` aplicada **so** no fallback de nome de `buscar_registro`: o
  `test_item_sem_pci_id_mantem_a_ordem_de_hoje` **consertado** tem de falhar. E a prova de que o passo por
  nome passou a exercer o nome, e nao a entidade.
- A mesma mutacao com o teste **de hoje**, sem o conserto: ele continua verde. E a contraprova, e e ela que
  mostra que o conserto tem valor em vez de ser cosmetico.
- Suite inteira sem mutacao nenhuma: verde, com a contagem antes e depois.

## Fora do escopo
- Qualquer linha de `src/`. Este ticket nao toca codigo de producao.
- Reescrever outros testes do arquivo, mesmo que pareçam ter o mesmo problema. Se achar mais casos, liste-os
  no relatorio e **nao** conserte: o arquiteto decide se viram ticket.
- Renomear, mover ou apagar teste existente.

## Notas do arquiteto

**Por que P+ e nao P−:** a edicao e mecanica, mas escolher o nome ASCII certo pede entender por que o
`COLLATE NOCASE` do SQLite nao dobra acento, e pede conferir que os tres passos do teste continuam alcancando
os caminhos que eles afirmam. Nao e copiar um padrao.

**Por que depende de tanta coisa:** so para nao disputar o `tests/test_database_manager.py` com os tickets do
alerta, da tabela de decisao e da transacao, que mexem no mesmo arquivo. Nao ha dependencia de conteudo. Se o
quadro estiver livre, pode andar antes.

**O padrao para a retro:** `.upper()` em nome acentuado dentro de teste que depende de `COLLATE NOCASE` e uma
armadilha com dois casos conhecidos neste arquivo. Vale checagem automatica, nao vigilancia.

**Decisão do arquiteto (2026-12-02 15:58):** Esclarecimento do arquiteto, 02/12/2026, escrito depois do lancamento: o 'Fora do escopo' diz 'qualquer linha de src/', e o plano de testes MANDA aplicar a mutacao NULLIF(TRIM(pci_id), '') no fallback de nome de buscar_registro, que mora em src/database/manager.py. As duas coisas convivem, e e assim que se le: a mutacao e MEDIDA, nao entrega. Aplique, rode o teste, registre o vermelho, DESFACA. O que 'fora do escopo' proibe e linha de src/ no diff final, nao a mutacao temporaria que prova o conserto. Se voce ja parou por causa desta contradicao, nao e culpa sua: era ambiguidade do ticket, e esta nota e a correcao dela. Confira com 'git diff -- src/' antes de fechar o relatorio: tem de vir vazio.

**Decisão do arquiteto (2026-12-02 16:11):** Erro do arquiteto, reconhecido em 02/12/2026: este ticket nasceu vencido. Eu o gerei do parecer 6 do T-020 sem conferir a base, e as duas ressalvas ja tinham sido atendidas em 01/12 pelo commit cca0084, exigidas pelo revisor do T-028 na rodada 1 e integradas ANTES de eu liberar o T-029 em 02/12 15:57. Conferi as tres afirmacoes do implementador por medida propria, sem acreditar no relatorio: cca0084 e ancestral de HEAD e mexeu so no arquivo do toca; URL_INDICE_GRAN tem UMA definicao de modulo, na linha 1103; e o passo por nome busca 'ifsp - sp' em ASCII contra a linha gravada 'IFSP - SP', com competidor 'IFSP' de id menor, afirmando por_nome==substituto e por_entidade==competidor, que e exatamente o aceite. Para o revisor: a entrega material desta rodada e a PROVA, nao codigo. Julgue se os seis aceites estao de fato cumpridos na base e se a mutacao prova o que diz; diff vazio e o esperado aqui, nao um implementador que faltou. O padrao para a retro nao e o do .upper() acentuado, que o implementador varreu e nao achou outro caso: e este, que ressalva de parecer antigo tem de ser conferida contra a base antes de virar ticket, porque outra esteira pode ter passado por cima dela.

## Histórico
- 2026-12-02 15:57 backlog → pronto · liberado: T-027 e T-035 integrados; o quadro esta limpo
- 2026-12-02 15:57 pronto → fazendo · implementador · glm-flash P+ high
- 2026-12-02 16:11 fazendo → entregue · implementador: ENTREGUE · relatório T-029-implementador-1.md · 14 min · ticket mudou depois do prompt
- 2026-12-02 16:11 entregue → revisando · revisor · codex-terra M- medium
- 2026-12-02 16:14 revisando → aprovado · revisor: APROVADO · relatório T-029-revisor-1.md · 4 min
- 2026-12-02 16:14 aprovado → integrando · integrador · script
- 2026-12-02 16:16 integrando → integrado · integrador: INTEGRADO · relatório T-029-integrador-1.md · 1 min
