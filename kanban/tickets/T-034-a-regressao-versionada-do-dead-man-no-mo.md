---
id: T-034
titulo: A regressao versionada do dead-man, no molde de teste de shell que o repo ja tem
tipo: codigo
nivel: M-
status: backlog
repo: principal
spec: [SPEC-003, R-103]
depende_de: [T-032]
toca: [tests/test_run_daily.py]
recursos: []
afinidade:
retornos: 0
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
