---
id: T-037
titulo: O cargo sobrevive da porta ate o card
tipo: codigo
nivel: M+
status: revisando
repo: principal
spec: [SPEC-005, R-121, R-122, R-123, R-124]
depende_de: []
toca: [src/database/manager.py, src/core/bot.py, tests/test_database_manager.py, tests/test_concurso_bot.py, CLAUDE.md, CLASS_DIAGRAM.md]
recursos: []
afinidade:
retornos: 0
atualizado: 2026-12-03T16:10-03:00
branch: t/T-037-o-cargo-sobrevive-da-porta-ate-o-card
executor: codex-terra
executor_impl: glm
corpo_lancado: 5c4f1fa667d9
fora_do_toca: [CLASS_DIAGRAM.md, CLAUDE.md]
ponta: a23a31024902348b158cfe351586190e9047ac9f
executor_rev: codex-terra
---
# T-037 · O cargo sobrevive da porta ate o card

## Contexto

As tres portas do PCI montam a lista `cargos` no item que devolvem, com o nome por extenso que o servidor
escreve (`PROFESSOR - SOCIOLOGIA`, `DOCENTE - ARTES VISUAIS`). Medido em 02/12/2026: **nada le essa chave**.
Nenhuma linha de `src/core/bot.py`, de `src/database/manager.py` ou de `src/notifiers/` a toca; o unico
consumidor no repo e o prompt da porta nacional. A tabela `editais` tem 19 colunas e nenhuma de cargo, so
`cargos_total`, que e um inteiro.

O efeito e que a area de conhecimento nao consegue ser definida por cargo, que e como o dono a define. Num
concurso de prefeitura com 49 cargos o sistema sabe que ha 49 e nao sabe quais.

Este ticket e **so o encanamento**: o cargo passa a ser guardado. Ele nao filtra nada e **nao muda o card**,
pela razao escrita no R-125 da SPEC-005: sem filtro, a unica coisa que o card poderia fazer com a lista e
despeja-la, e a area TI, que roda a porta do MCP hoje, receberia ate 15 nomes por card. O filtro e o card sao
o ticket seguinte.

SPEC-005, secao 1.1 e R-121 a R-124.

## Critério de aceite
- [ ] A tabela `editais` guarda os nomes de cargo que a porta devolveu. A migracao e **aditiva e
      idempotente**, no padrao que `_ensure_schema` ja usa treze vezes: `ALTER TABLE ... ADD COLUMN` guardado
      por `PRAGMA table_info`. Nunca `DROP`, nunca recriar tabela com dado dentro (R-121)
- [ ] **Tres estados distinguiveis, e esta e a parte que se erra:** ausencia (a porta nao informa cargo, ou a
      linha e anterior a este ticket), lista vazia (a porta informou e nao havia nenhum) e lista com nomes.
      Confundir os dois primeiros deixa o filtro do ticket seguinte sem como saber a diferenca entre
      «nao se aplica» e «nada casou» (R-122, R-124)
- [ ] Banco escrito no schema de hoje abre sem perder linha nem coluna, e a linha antiga fica com ausencia.
      **Sem backfill:** linha antiga nao se renotifica, nao se reavalia e nao se apaga (R-122)
- [ ] `DatabaseManager.atualizar_concurso` aceita o cargo por argumento novo com **padrao seguro**: chamada
      sem ele grava e atualiza exatamente como hoje, no mesmo molde do `cargos_total` que ja esta lá (R-123)
- [ ] O bot passa para a escrita o que a porta devolveu, nas tres portas do PCI. Porta que nao informa cargo
      (o Gran) grava ausencia, e isso **nao e falha**: a rodada nao registra erro nem aviso por isso (R-124)
- [ ] **O card sai identico ao de hoje, byte por byte.** Este ticket nao mexe no texto de nenhuma mensagem
- [ ] Suite inteira verde, com a contagem antes e depois
- [ ] `git status` nao traz `data/concursos.db`, `logs/`, `.env` nem `kanban/`

## Plano de testes
Costura: `DatabaseManager.atualizar_concurso` e `DatabaseManager.buscar_registro`, que e o par publico de
escrita e leitura, mais `_ensure_schema` para a migracao. Pega: a escrita, a leitura de volta, os tres
estados, a idempotencia e a abertura de banco antigo. Nao pega: o que cada porta coloca na lista, que e do
scraper e ja tem teste proprio.
Oráculo: literal escrito a mao. Os nomes de cargo entram como constante do teste, medidos do servidor em
02/12/2026: `PROFESSOR - SOCIOLOGIA`, `DOCENTE - ARTES VISUAIS`, `ARTESAO`. Nenhum esperado e recalculado do
jeito que o codigo calcula.

Vermelhos no commit `test:`:
- `test_coluna_de_cargo_nasce_em_banco_novo` — banco criado do zero ja tem a coluna.
- `test_migracao_de_cargo_e_idempotente` — `_ensure_schema` duas vezes seguidas: a coluna existe uma vez e
  nada levanta. E o teste que a guarda `PRAGMA table_info` tem de fazer passar.
- `test_banco_do_schema_anterior_migra_sem_perder_linha` — abre um banco gravado sem a coluna, com linhas
  dentro, e conta o mesmo numero depois; a linha antiga fica com ausencia de cargo.
- `test_atualizar_concurso_sem_o_argumento_novo_grava_como_hoje` — a chamada de hoje produz a mesma linha de
  hoje. E o teste do padrao seguro.
- `test_cargos_voltam_na_ordem_que_entraram` — grava tres nomes e le os tres, na ordem.
- `test_lista_vazia_nao_e_a_mesma_coisa_que_ausencia` — o que separa «nao se aplica» de «nada havia».
- `test_porta_sem_cargo_grava_ausencia_e_nao_registra_falha` — pela costura do bot, com a porta do Gran.

## Fora do escopo
- **O filtro por nome de cargo.** E o ticket seguinte, e depende deste.
- **O texto do card.** Nao se toca aqui, pelo R-125. Se der vontade de mostrar o cargo, e sinal de que o
  ticket certo e o outro.
- Quais cargos cada area aceita. E configuracao, e e decisao do dono, area por area.
- Backfill de linha antiga, e qualquer leitura ou escrita na producao.
- As quatro ferramentas do MCP que o projeto nao usa, e o parametro `uf` do `buscar_por_cargo`. Estao na
  secao 5 da SPEC-005 e nao sao deste ticket.

## Notas do arquiteto
**Onde o padrao a copiar mora.** O `cargos_total` e o irmao exato deste campo: coluna aditiva no
`_ensure_schema`, argumento com padrao `None` em `atualizar_concurso`, `COALESCE(?, cargos_total)` no
`UPDATE` e posicao propria no `INSERT`. Copie esse caminho inteiro em vez de inventar outro. Treze colunas
foram adicionadas assim; a excecao do v7, que recriou a tabela, foi aberta pelo dono para um caso so e esta
na ADR-0005. **Este ticket nao e esse caso.**

**Por que M+ e nao M−:** a regra e conhecida e tem molde no repo, mas sao tres estados a distinguir, uma
migracao que abre banco de producao e quatro arquivos. **Condicao de subir para G−:** se a representacao da
lista exigir mudar a unicidade, o indice ou a fusao de linha, pare e devolva, porque ai o ticket encostou na
ADR-0005.

**Critério de parada da prova por mutacao, escrito antes do parecer.** Este criterio existe para a prova
terminar quando estiver feita, e nao quando o revisor parar de pedir:
- **Cobertura exigida:** tres mutantes, e so tres. (1) apagar a guarda `PRAGMA table_info` da coluna nova tem
  de matar `test_migracao_de_cargo_e_idempotente`; (2) trocar o padrao do argumento novo para algo que nao
  seja ausencia tem de matar `test_atualizar_concurso_sem_o_argumento_novo_grava_como_hoje`; (3) fazer lista
  vazia e ausencia virarem o mesmo valor tem de matar
  `test_lista_vazia_nao_e_a_mesma_coisa_que_ausencia`.
- **O que bloqueia:** mutante que apague ou funda linha do banco e passe pela suite. E a unica classe que
  reprova sozinha, porque e dano que nao volta.
- **Mutante sobrevivente equivalente nao bloqueia, e ressalva** com destino escrito.
- **Teto:** mutacao pedida no parecer que nao caiba nos tres itens acima nao e deste ticket. Escreva como
  pendencia e devolva para o arquiteto.

**O que o arquiteto ja errou nesta spec, e que fica registrado:** a primeira redacao do R-128 mandava usar o
`tokens_nome` do `src/utils/text.py` para casar nome de cargo. Rodando a funcao, ela descarta `analista` e
`tecnico` pela `STOPWORDS_ORGAO`, porque foi feita para identidade de **orgao**, onde essas palavras sao
ruido; em nome de cargo elas sao o conteudo. Medido: `tokens_nome('TECNICO EM ARTES PLASTICAS')` devolve
`['artes', 'plasticas']`. Corrigido na spec antes de o ticket sair. Nao e deste ticket, e esta aqui porque o
mesmo modulo aparece nos dois.

**Nao versione dado de producao.** O banco nao entra no repo. Se precisar de banco antigo para o teste de
migracao, construa um no proprio teste com o `CREATE TABLE` do schema anterior.


**Desvio aceito, e o `toca` corrigido depois da entrega (arquiteto, 03/12/2026).** O `CLAUDE.md` e o
`CLASS_DIAGRAM.md` entraram no `toca`. O erro foi meu, na redacao: o `CLAUDE.md` descreve a tabela `editais`
coluna a coluna e enumera a cadeia de migracao degrau por degrau, e o `CLASS_DIAGRAM.md` traz a assinatura de
`atualizar_concurso` inteira. Acrescentar coluna e argumento sem tocar os dois deixa dois documentos do repo
errados, e o implementador avisou em vez de escolher calado. **A licao e a mesma do ticket do numero no nome:**
aceite que acrescenta campo a um contrato pede, dentro do `toca`, todo arquivo que descreve esse contrato.
Conferi os dois diffs: um token no diagrama, e no `CLAUDE.md` o degrau v8, a descricao dos tres estados e a
linha da cadeia de migracao. Nenhum dos dois cita id de ticket, so o artefato. Isto resolve ESCOPO e nada
mais: se a coluna, a serializacao e as mutacoes provam o que dizem e julgamento do revisor, e nao antecipo
nenhum dos tres.

**Decisoes de implementacao que a spec nao fixava, e que aceito como estao:** nome `cargos` (a chave que os
itens ja usam), serializacao em JSON da stdlib (sem dependencia nova, ordem preservada, `'[]'` diferente de
`NULL` por construcao), decodificacao no `buscar_registro` para o filtro nunca ver JSON, e o schema numerado
v8. As quatro estao dentro do molde do `cargos_total` e nao pedem volta.

**Conferido por mim, nao aceito de relatorio (arquiteto, 03/12/2026).** O diff de `src/core/bot.py` e uma
linha de codigo, um comentario e um paragrafo de docstring: **nenhum texto de mensagem mudou**, que era o
aceite de risco deste ticket. Suite inteira em 820 verdes, rodada por mim no interpretador do projeto.
Registro tambem o meu proprio tropeco, porque ele quase virou uma reprovacao falsa: na primeira vez rodei o
pytest do Python do sistema e colhi 11 vermelhos em `TestFiltroSobreTextoVisivel` e `TestBackendLiteLLM`, que
sao falta de dependencia opcional, nao defeito da entrega. O comando que vale e o do `esteira.json`.

## Histórico
- 2026-12-03 15:24 backlog → pronto · liberado: dono aprovou as duas primeiras pecas da SPEC-005 em 03/12/2026
- 2026-12-03 15:24 pronto → fazendo · implementador · glm M+ high
- 2026-12-03 16:09 fazendo → entregue · implementador: ENTREGUE · relatório T-037-implementador-1.md · 45 min · fora do toca: 2 arquivo(s)
- 2026-12-03 16:10 entregue → revisando · revisor · codex-terra M+ high
