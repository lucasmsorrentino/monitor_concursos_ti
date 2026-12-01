---
id: T-034
titulo: A regressao versionada do dead-man, no molde de teste de shell que o repo ja tem
tipo: codigo
nivel: M-
status: integrado
repo: principal
spec: [SPEC-003, R-103]
depende_de: [T-032]
toca: [tests/test_run_daily.py, README.md]
recursos: []
afinidade:
retornos: 0
atualizado: 2026-12-01T13:35-03:00
branch: t/T-034-a-regressao-versionada-do-dead-man-no-mo
executor: script
executor_impl: glm
corpo_lancado: 524e948e5deb
motivo: volta curta: o teste do freio de uma vez por dia, que o implementador achou e mediu na pendencia 4
fora_do_toca: []
ponta: d226a801f56baf3b558396502a4b57a5af2def99
executor_rev: codex-terra
executor_int: script
---
# T-034 · A regressao versionada do dead-man, no molde de teste de shell que o repo ja tem

## Contexto

O bloco do dead-man do `scripts/run_daily.sh` passou por tres voltas de conserto em 30/11/2026 e **nao tem
uma linha de teste versionado**. Toda a prova viveu em harness temporario, fora do repo, apagado no fim de
cada volta. Funcionou: o comportamento esta certo e foi medido, pelo implementador e pelo revisor, que fez
mutacao. Mas nada disso sobrevive ao proximo commit que encostar no arquivo.

E isso importa mais aqui do que em quase qualquer outro lugar do projeto, por um motivo que ja se provou:
este e o unico aviso que diz que a varredura parou, e os defeitos dele sao invisiveis. Em producao, de
23/09 a 22/10/2026, o `.last_success_date` ficou parado e o bloco registrou «alertando» cerca de 380 vezes
sem nunca conseguir enviar nada, porque o extrator do destinatario nunca devolvia valor. Ninguem percebeu
pelo aviso, porque o silencio dele e indistinguivel de «esta tudo bem».

**A premissa errada que deu origem a este ticket, escrita aqui para nao se repetir:** o plano de testes do
T-032 afirmava que nao existe suite de shell no projeto e proibia criar uma. Isso e falso, e foi o arquiteto
que afirmou sem medir. Existem dois arquivos, hoje:

- `tests/test_run_daily.py` testa o gate de espera **deste mesmo script**, por subprocess, com `REPO_DIR`
  apontando para uma arvore falsa em `tmp_path`, com o `main.py` dublado por um executavel falso e o `flock`
  dublado so para existir. Sao sete testes, e o arquivo tem `pytestmark` que pula tudo quando nao ha `bash`;
- `tests/test_diagnostico_producao.py`, citado na docstring do anterior como o molde que veio antes.

Entao a rede de seguranca nao precisa ser inventada: ela precisa ser estendida. Sem dependencia nova, sem
infraestrutura nova, no molde que o arquivo ja usa.

## Critério de aceite

- [ ] Os testes novos entram em `tests/test_run_daily.py`, no molde que o arquivo ja tem: subprocess,
      `REPO_DIR` para arvore falsa em `tmp_path`, dublês para o que nao pode rodar de verdade, e o mesmo
      `pytestmark` de pular sem `bash`
- [ ] **Nenhum teste toca a rede.** O envio aponta para servidor local, pela variavel
      `MONITOR_TELEGRAM_API_BASE` que o script ja le, ou para uma porta sem ouvinte quando o caso e falha de
      transporte. Nada de `api.telegram.org`, nem com token falso
- [ ] **Nenhum segredo, de ninguem.** Token e chat sao ficticios, montados pelo teste. Um dos testes prova
      que segredo que venha no corpo da resposta **nao** aparece no log
- [ ] Cada teste nasce falhando contra o comportamento que ele cobre. Como o conserto ja esta integrado, a
      prova do laco e por **mutacao**: para cada teste, descreva no relatorio o edit exato de uma linha no
      `scripts/run_daily.sh` que o faz falhar, e cole a saida vermelha. Teste que nao morre com nenhuma
      mutacao nao vale e deve ser reescrito
- [ ] O `scripts/run_daily.sh` **nao muda**. Se um caso parecer impossivel de testar sem mexer no script,
      **nao mexa**: relate qual e, por que, e o que faltaria. Costura nova no script e outro ticket
- [ ] **Acrescentado pelo arquiteto em 01/12/2026, da pendencia 4 do proprio implementador.** O freio de uma
      vez por dia do dead-man tem teste: `test_dead_man_avisa_uma_vez_por_dia_depois_de_entregue`, com a
      varredura quebrada e a API confirmando, dois ticks no mesmo dia e um unico POST. A mutacao que o mata
      e a linha do `&&` do guarda do marcador trocada por `||`, e ela entra na matriz
- [ ] Suite verde, e a contagem nova relatada

## Plano de testes

Costura: a execucao do script por subprocess, igual ao que o arquivo ja faz. Nao teste a funcao
`entrega_confirmada` por extracao com `sed`: isso foi harness de medicao, serve para investigar e nao vira
teste, porque prende o teste ao nome e ao formato interno da funcao em vez do comportamento do script.
Pega: a decisao de gravar ou nao o marcador do dia, e o que vai para o log.
Nao pega: o `flock` de verdade, o `main.py`, o calculo dos dias (ja coberto) e o conteudo do texto do aviso.
Oráculo: instantes e numeros literais escritos a mao pelo teste, no molde da docstring do arquivo.

Os casos, cada um com a mutacao que o deve matar:

- `test_dead_man_marca_o_dia_quando_a_api_confirma` — servidor local com `{"ok":true}`: marcador com a data
  de hoje, e um POST recebido.
- `test_dead_man_nao_marca_o_dia_quando_a_api_recusa` — HTTP 404 com `{"ok":false}`: marcador ausente, linha
  no log, e o dia segue aberto.
- `test_dead_man_nao_marca_o_dia_quando_o_ok_e_falso_com_ok_aninhado_verdadeiro` — HTTP 200 com
  `{"ok":false,"result":{"ok":true}}`. **Este e o caso que a busca por texto errava**, e e o que mais
  precisa de teste.
- `test_dead_man_aceita_ok_com_espaco_depois_do_dois_pontos` — `{"ok": true}`, o outro lado do mesmo erro.
- `test_dead_man_tenta_de_novo_no_mesmo_dia_depois_de_falhar` — duas execucoes no mesmo dia com o envio
  falhando: as duas tentam. E a prova do R-103 pelo lado que importa.
- `test_dead_man_nao_grava_corpo_de_resposta_no_log` — corpo e `description` com um valor ficticio
  reconhecivel; `grep` dele no log sai vazio.
- `test_dead_man_sem_destinatario_fica_em_silencio_sem_queimar_o_dia` — sem `chat_ids` e sem
  `TELEGRAM_CHAT_ID`: nenhum POST, marcador ausente.
- `test_dead_man_tira_o_chat_do_json_de_alvos` — `chat_ids` no JSON e sem fallback: o POST vai para o chat
  esperado. Cubra tambem o JSON de uma linha com **tres** alvos, que e a forma do arquivo de producao, para
  travar a regressao do extrator que emitia um id por alvo.

## Fora do escopo

- **Mexer no `scripts/run_daily.sh`.** Nem para facilitar o teste.
- **O `flock` de verdade.** O Git Bash do Windows nao tem; o arquivo ja dubla.
- **Testar a varredura, o `main.py` ou o `export_known.py`.**
- **O ramo sem interpretador json.** Mexer no `PATH` de um subprocess de teste para apagar todo python e
  fragil e depende da maquina. Fica medido a mao no relatorio do T-032, e nao vira teste aqui.
- **IDs negativos de chat de grupo.** Nevoa aceita, com a condicao escrita no `RESSALVAS.md`.
- **CI.** O projeto nao tem, e nao e deste ticket.

## Notas do arquiteto

Por que M− e nao P+: sao oito testes de subprocess com servidor local e arvore falsa, num arquivo que ja tem
o molde para copiar. Regra conhecida, um modulo, padrao no repo. O trabalho e mecanico; o cuidado esta em
cada teste morrer de uma mutacao nomeada.

Por que mutacao em vez de laco vermelho: o conserto integrou no merge `214f3e0`, antes deste ticket existir.
Nao da para fazer o teste nascer vermelho contra o defeito que nao esta mais la, e inventar um defeito
temporario no script e pior do que descrever a mutacao. Cada teste tem de ter uma mutacao que o mate, e isso
e o aceite, nao sugestao.

Por que este ticket existe: o revisor do T-032 pediu, e ele estava certo. A minha objecao original, de que
seria infraestrutura nova, nasceu da minha propria afirmacao errada de que o projeto nao testa shell. Testa,
em dois arquivos, e um deles e deste script.

Nao e porta de mao unica e nao tem gate de aprovacao humana: so acrescenta teste.

**Decisão do arquiteto (2026-12-01 13:07):** AO IMPLEMENTADOR, volta 2, e e uma volta curta. O relatorio da volta 1 e o melhor que eu li nesta fase: a matriz de mutacao com toda linha e toda coluna com X, oito mutacoes de uma linha cada, cada uma restaurada byte a byte, e quatro delas com um unico teste que as pega. Conferi o que importava: o scripts/run_daily.sh esta intocado, zero linha de diff, e o worktree esta limpo. Aceito o README fora do toca e ja o acrescentei ao campo, com a ordem declarada em relacao ao T-033, que tambem toca o arquivo. O que eu quero nesta volta e so a sua pendencia 4, que voce mesmo achou e ja mediu: o freio de uma vez por dia do dead-man nao tem teste. Isso importa porque e justamente o que parou as 24 entradas por dia de outubro; se regredir, o Lucas passa a levar um aviso por hora enquanto o monitor esta morto, e nao um por dia. Entao: acrescente test_dead_man_avisa_uma_vez_por_dia_depois_de_entregue, no mesmo molde, com a varredura quebrada e a API confirmando, dois ticks no mesmo dia, e assercao de um unico POST. A mutacao que o mata e a que voce ja identificou, a linha 189 trocando && por ||, e ela entra na matriz como M9, com a saida colada. Nada mais muda: nem o script, nem os nove itens que ja existem, nem a sua decisao do HTTP 200 para o teste do corpo no log, que esta certa e bem justificada (medi que o curl com -f nao baixa corpo no 404, e teste que nao morre de mutacao e guarda sem dente). As outras pendencias eu decido e nao sao suas: a contagem de testes do README e do T-033, o skipif da maquina sem python de sistema fica como nevoa declarada, e a falha de transporte segue coberta pelo 404.

## Histórico
- 2026-12-01 12:32 backlog → pronto · liberado: dono liberou em 01/12/2026: a rede de seguranca do unico aviso que diz que o monitor parou
- 2026-12-01 12:32 pronto → fazendo · implementador · glm M-
- 2026-12-01 13:07 fazendo → pronto · manual: volta curta: o teste do freio de uma vez por dia, que o implementador achou e mediu na pendencia 4
- 2026-12-01 13:07 pronto → fazendo · implementador · glm M-
- 2026-12-01 13:26 fazendo → entregue · implementador: ENTREGUE · relatório T-034-implementador-2.md · 19 min
- 2026-12-01 13:26 entregue → revisando · revisor · codex-terra M+ high
- 2026-12-01 13:33 revisando → aprovado · revisor: APROVADO COM RESSALVAS · relatório T-034-revisor-1.md · 7 min
- 2026-12-01 13:33 aprovado → integrando · integrador · script
- 2026-12-01 13:35 integrando → integrado · integrador: INTEGRADO · relatório T-034-integrador-1.md · 2 min
