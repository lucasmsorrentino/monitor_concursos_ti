---
id: T-032
titulo: O dead-man do run_daily.sh marca o dia mesmo quando o aviso nao chega
tipo: bug
nivel: P+
status: integrado
repo: principal
spec: [SPEC-003, R-103]
depende_de: [T-024]
toca: [scripts/run_daily.sh]
recursos: []
afinidade:
retornos: 1
atualizado: 2026-11-30T22:10-03:00
branch: t/T-032-o-dead-man-do-run-daily-sh-marca-o-dia-m
executor: script
executor_impl: glm-flash
corpo_lancado: d3e09d5ab507
fora_do_toca: []
ponta: 265216bd2713549af47726636531f20e7b585144
motivo: arquiteto ampliou o aceite: o extrator de chat_ids nunca devolve valor e o aviso nao sai em producao; medido
executor_rev: codex-terra
executor_int: script
---
# T-032 · O dead-man do run_daily.sh marca o dia mesmo quando o aviso nao chega

## Contexto

O dead-man switch e o aviso que existe para dizer uma coisa so: **o monitor parou de rodar**. Se ele se
perde, ninguem descobre que nao ha mais varredura, porque todos os outros avisos vem de dentro da varredura
que nao esta acontecendo.

E ele se perde. Em `scripts/run_daily.sh`, a funcao `alerta_atraso` manda a mensagem com
`curl -s -m 20 -o /dev/null ... || true`, e o chamador grava o marcador do dia na linha seguinte, sem olhar o
resultado:

```
alerta_atraso "$DIAS" "$ULTIMO"
echo "$HOJE" > "$DEAD_MAN_MARK"
```

Tres coisas erradas, somadas:

1. **O `curl` nao tem `-f`.** Sem ele, uma resposta HTTP 400 ou 404 da API do Telegram (token errado, chat
   errado, bot bloqueado) sai com codigo 0, ou seja, le como sucesso.
2. **O `|| true` engole** qualquer falha que sobrasse, inclusive queda de rede e o timeout de 20s.
3. **O marcador e gravado de qualquer jeito.** Entao o aviso daquele dia esta queimado: a proxima rodada ve o
   marcador com a data de hoje e nao tenta mais.

Resultado: num dia em que a rede do notebook oscilou ou o token caducou, o Lucas nao recebe o aviso de que o
monitor esta parado, e nao recebe de novo no mesmo dia. E o pior cenario possivel para este aviso em
particular, porque o silencio dele e indistinguivel de «esta tudo bem».

Achado pelo implementador do freio, em 27/11/2026, ao consertar exatamente o mesmo defeito no bot (R-103:
alerta que nao foi entregue nao conta como entregue). Conferido na linha pelo arquiteto. O bot ja esta
consertado; este e o mesmo defeito no unico lugar do projeto que nao tem suite para proteger.

## Critério de aceite

- [ ] A reproducao vem **primeiro** e e medida: com o envio falhando, hoje o marcador fica com a data de hoje
      e o codigo de saida da funcao e `0`
- [ ] O marcador do dead-man e gravado **somente** quando o envio deu certo
- [ ] «Deu certo» e verificado de verdade: `curl -f` e a resposta da API dizendo `"ok":true`. Codigo de saida
      `0` sozinho nao basta, porque sem `-f` o `curl` devolve `0` em HTTP 4xx
- [ ] Envio que falha deixa uma linha no log dizendo que o aviso nao saiu e por que, e **nao** grava o
      marcador, para a rodada seguinte do mesmo dia tentar de novo
- [ ] Nada mais do `run_daily.sh` muda de comportamento: o `flock`, o marcador de sucesso, o calculo dos dias
      e o fail-open do marcador ilegivel ficam como estao
- [ ] Token ou chat ausentes continuam saindo em silencio pelo `return 0` que ja existe, **sem** gravar o
      marcador: nao ha o que entregar, e nao se queima o dia
- [ ] **Acrescentado pelo arquiteto em 30/11/2026, medido em producao (ver a nota).** O `chat` sai do
      `MONITOR_TARGETS_JSON` de verdade. O extrator de hoje nunca devolve valor: o primeiro estagio
      (`grep -m1 -oE '"chat_ids"\s*:\s*\[\s*"[0-9]+"'`) termina na aspa, e o segundo
      (`grep -oE '[0-9]+$'`) exige digito no fim da linha. Com isso o `chat` fica vazio, o
      `[[ -z "$token" || -z "$chat" ]] && return 0` dispara e **o aviso nunca sai**. Reproduza primeiro com
      env falso, depois conserte: com `chat_ids` no JSON e **sem** a linha `TELEGRAM_CHAT_ID=`, o aviso tem
      destinatario e o envio e tentado
- [ ] O fallback para `TELEGRAM_CHAT_ID=` continua valendo quando o JSON nao tem `chat_ids`, e chat
      genuinamente ausente nos dois lugares segue em silencio pelo `return 0`, sem gravar o marcador
- [ ] **Acrescentado pelo arquiteto em 30/11/2026, apos a reprovacao (ver a nota).** O «deu certo» le o
      campo `ok` do objeto de resposta, com parser de JSON, e nao por busca de texto no corpo. Busca de texto
      erra nos dois sentidos, e as duas foram medidas pelo revisor: `{"ok":false,"result":{"ok":true}}` passa
      por entrega e queima o dia, e `{"ok": true}`, com espaco, recusa uma resposta boa
- [ ] Resposta que nao pode ser confirmada **nao** grava o marcador, inclusive quando o proprio parser nao
      pode rodar. Nao confirmado e nao entregue (R-103): repetir o aviso na hora seguinte e o lado seguro
- [ ] O log do caminho de falha nao carrega corpo de resposta externa, URL nem o stderr cru do `curl`. Motivo
      curto e montado por nos: codigo de saida do `curl` e, quando houver, o status HTTP. Provado com
      servidor local que devolve um segredo ficticio no corpo e no `description`, e com o `grep` desse
      segredo no log saindo vazio
- [ ] Nenhum segredo entra no repo, no log ou na saida do teste

## Plano de testes

**ERRADO, e o erro e do arquiteto. Corrigido no registro em 30/11/2026, depois da integracao.** A frase
abaixo dizia que nao ha suite de shell neste projeto. Ha, e em dois arquivos: `tests/test_run_daily.py`
testa o gate de espera DESTE MESMO script por subprocess, com `REPO_DIR` apontando para uma arvore falsa em
`tmp_path`, com o `main.py` dublado e o `flock` dublado, e a propria docstring dele cita
`tests/test_diagnostico_producao.py` como molde anterior de teste de script de shell no repo. Eu afirmei a
ausencia sem rodar um `grep`, e a conta disso foram tres voltas de medicao manual num bloco que podia ter
regressao versionada desde a primeira, sem dependencia nova nenhuma. O comportamento entregue esta certo e
foi medido, e por isso integrou; o que faltou foi a rede de seguranca, e ela tem ticket proprio. O texto
original fica abaixo, sem edicao, porque ticket nao se reescreve para parecer melhor:

Nao ha suite de shell neste projeto, e **nao e para criar uma**: sem dependencia nova. Entao o oraculo e
medicao manual, feita por voce, com os numeros no relatorio, e o criterio de prova e o laco vermelho do tipo
`bug`: a reproducao falha antes e passa depois.

Como reproduzir sem mandar mensagem para ninguem e sem usar o token do Lucas:

- Monte um `env_file` de mentira numa pasta temporaria, com um token sintaticamente valido mas falso e um
  `chat_ids` qualquer. A API responde HTTP 404 com `{"ok":false,...}` e **nada e enviado**. Esse e o caso que
  prova o item do `-f`.
- Para o caso sem rede, aponte o envio para `http://127.0.0.1:1/`, que recusa a conexao na hora. Isso exige
  que a URL base saia de uma variavel com o valor de hoje como padrao; se voce achar jeito melhor de forcar a
  falha sem tocar na URL, proponha no relatorio e justifique.
- Em cada caso, meca e relate: codigo de saida da funcao, se o arquivo do marcador existe, o que tem dentro,
  e a linha que foi para o log.
- Meca tambem o caso de sucesso, para nao consertar a falha quebrando o caminho bom. Use um servidor local
  que devolva `{"ok":true}` (`python -m http.server` nao serve, porque precisa responder JSON; um
  `nc -l` com resposta fixa ou um script de uma linha com `http.server` bastam) ou explique como provou.

## Fora do escopo

- **O `install_schedule.*`.** As regras do projeto proibem toca-lo sem o ticket pedir, e este nao pede.
- **Mexer no bot.** O mesmo defeito ja foi consertado la, pelo R-103.
- **Mandar o aviso por outro canal** (e-mail, segundo chat) se o Telegram falhar. Seria bom e e outro
  assunto, maior que este.
- **Criar infraestrutura de teste de shell.**

## Notas do arquiteto

Por que P+ e nao P−: a mudanca e de poucas linhas, mas nao tem rede de seguranca nenhuma. Todo o risco esta
em medir certo, e o `run_daily.sh` e o arquivo que a producao executa sem ninguem olhando, de madrugada. Erre
aqui e a varredura para de rodar.

**Nao refatore o `run_daily.sh`.** Ele e curto e esta correto no resto. Mexa so no caminho do dead-man.

**Nao use o token do Lucas para provar nada.** Token falso e servidor local bastam, e a regra do projeto e
clara: segredo nunca entra no repo nem no log.

Dependencia: e de ordem, nao de codigo. O conserto do bot (R-103) entra primeiro para que o requisito esteja
escrito e integrado quando este ticket citar.

**Decisão do arquiteto (2026-11-30 11:31):** AO IMPLEMENTADOR, volta 2 (1 de 2) - O QUE EU MEDI EM PRODUCAO. Seu achado do extrator de chat_ids esta certo e e pior do que 'sugiro ticket'. Conferi o padrao aqui com arquivo sintetico (od -c no estagio 1: a saida termina na aspa; o pipeline sai 1; soltando a aspa final do padrao devolve o numero) e depois medi no notebook de producao, sem imprimir segredo nenhum: o monitor.env tem TELEGRAM_TOKEN nao vazio, tem chat_ids no JSON, e NAO tem a linha TELEGRAM_CHAT_ID. Ou seja, o fallback nao existe la. O extrator atual, rodado contra o arquivo real, devolve vazio; com a aspa solta, devolve valor. Logo, hoje, em producao, alerta_atraso cai no return 0 e o aviso do dead-man nao sai. Nunca. A linha quebrada esta no repo desde o commit db37eea, de 08/08/2026, sem alteracao. E ela ja custou: em producao, logs/.last_success_date ficou em 20260923 ate 22/10, e ha linha '[dead-man] ultima varredura ok em 20260923 (N dias atras); alertando.' em 19 arquivos de log, 24 por dia (um por tick) antes de 22/10, porque o freio do DEAD_MAN_MARK so entrou em 22/10 no commit 29075ef. Sao cerca de 380 entradas de 'alertando' durante quase um mes sem varredura completa, e nenhuma mensagem saiu.

**Decisão do arquiteto (2026-11-30 11:31):** AO IMPLEMENTADOR, volta 2 (2 de 2) - O QUE FAZER. Por que eu dobro isto dentro deste ticket em vez de abrir outro: e o mesmo arquivo, a mesma funcao e o mesmo harness que voce ja montou, e sem isso o proposito do ticket nao se cumpre. Entregar um dead-man que nao queima mais o dia, mas que continua sem conseguir enviar, e um cao de guarda que late para o vazio. Um ticket separado teria depende_de neste, serializaria a mesma funcao e custaria um ciclo inteiro por um caractere. O criterio de aceite novo ja esta no corpo do ticket, com os dois itens. Nesta volta, e nada mais: (1) reproduza primeiro, com env falso, que o extrator devolve vazio quando o JSON tem chat_ids e nao ha linha TELEGRAM_CHAT_ID, e que por isso o envio nem e tentado; (2) conserte o padrao; a emenda que eu medi e soltar a aspa final, mas se voce achar forma mais robusta (chat_ids com espaco depois do dois-pontos, numero sem aspas, lista com varios ids) prefira a robusta e justifique no relatorio; (3) prove que o fallback do TELEGRAM_CHAT_ID continua valendo quando nao ha chat_ids, e que chat ausente nos dois lugares segue em silencio pelo return 0 sem gravar o marcador; (4) prove o caminho bom de ponta a ponta com o seu servidor local que devolve ok:true, agora com o chat vindo do JSON. Tres limites: nao toque no monitor.env de producao, que e do Lucas e esta fora do repo; nao use o token dele para provar nada, token falso e servidor local bastam; e nao mexa em nada fora do bloco do dead-man. Os commits fc2f1d6 e eb2c8a9 ficam como estao, e esta volta entra em commits novos no molde que o projeto manda, como voce fez no T-031. Sobre o seu desvio declarado do commit unico: voce fez certo, a regra normativa do projeto vale mais que a letra da minha nota.

**Decisão do arquiteto (2026-11-30 11:41):** ARQUITETO, depois da volta 2, duas coisas para o revisor ler. PRIMEIRA: a emenda minima que eu sugeri na nota anterior (soltar a aspa final do padrao) estava ERRADA, e o implementador acertou em medir em vez de aceitar. O argumento dele e que -m1 limita linha e nao ocorrencia, entao num JSON de uma linha com varios alvos o grep -o emite uma ocorrencia por alvo e o chat sairia multilinha. Conferi no monitor.env de producao, sem imprimir id nenhum: o arquivo tem 3 alvos e o grep -o emite 3 ocorrencias. Ou seja, a minha emenda teria entregue tres ids colados num campo chat_id e o aviso continuaria nao saindo, agora por outro motivo. A forma robusta que ele escolheu (conteudo do colchete mais head -n1) e a certa, e a justificativa esta medida no anexo B, M5 e M6. Terceira vez na fase que um implementador me corrige medindo: minha sugestao de conserto de uma linha vale como hipotese, nao como instrucao, e vou escrever isso na retro. SEGUNDA, nevoa declarada, aceita, SEM pedir volta: o pipeline extrai [0-9]+, sem sinal. Id de grupo do Telegram e negativo, e nesse caso o extrator devolveria o numero sem o menos, ou seja, um destino errado em silencio. Medi em producao: nenhum dos chat_ids de hoje tem sinal de menos, e o id que o extrator devolve e identico ao que um pipeline que aceita sinal devolveria. Entao nao e defeito vivo, e o defeito que este ticket conserta e o que impede o aviso de sair. O remendo seria de quatro caracteres, e eu nao gasto uma volta por hipotese. A condicao que me faz abrir ticket: qualquer area passar a apontar para um chat de grupo, que tem id negativo. Isso fica no RESSALVAS com a condicao escrita.

**Decisão do arquiteto (2026-11-30 11:46):** ARQUITETO sobre a reprovacao, volta 3. As duas exigencias do revisor estao aceitas e eu as reproduzi por leitura: o grep de substring '"ok":true' casa dentro de {"ok":false,"result":{"ok":true}}, que grava o marcador numa resposta que declara falha, e nao casa em {"ok": true} com espaco, que recusa uma resposta boa. A primeira e a pior e e exatamente a classe de defeito que este ticket existe para matar: queimar o dia do aviso. Como satisfazer, e esta e a minha decisao para voce nao ter de escolher no escuro: (1) leia o campo de verdade, com json da biblioteca padrao do python3 do sistema, nao do venv. Medi no notebook: /usr/bin/python3 e 3.12.3 e o json da stdlib responde. Por que o do sistema e nao o do venv: o dead-man e o aviso de que a varredura quebrou, e a varredura roda no venv; amarrar o aviso ao mesmo interprete que pode estar quebrado tira o sentido dele. Resolva o interprete por 'command -v python3 || command -v python' para voce poder medir no Git Bash tambem, e relate os dois ramos. (2) Se o interprete nao existir, ou se a resposta nao puder ser confirmada por qualquer motivo, NAO grave o marcador. Nao confirmado e nao entregue, e repetir o aviso na proxima hora e o lado seguro: duplicata incomoda, dia queimado cega. Isso e o R-103 e nao e negociavel. (3) A sanitizacao: pare de gravar corpo de resposta externa no log. O que vai para o log e motivo curto e seguro, feito por voce: o codigo de saida do curl e, quando houver, o status HTTP. Nunca o corpo, nunca a URL, nunca o stderr cru do curl. Prove com medicao: servidor local que devolve um segredo ficticio reconhecivel no corpo e no campo description, e depois grep desse segredo no log, que tem de sair vazio. A regra do projeto e clara e o script escreve direto no arquivo, sem passar pelo FormatterSemSegredos do python, que e justamente por isso que ninguem o protege aqui. Limites: so o bloco do dead-man, so o scripts/run_daily.sh, nada de suite de shell, nada de dependencia nova (jq existe no notebook mas nao e garantido e nao entra). Os quatro commits ja feitos ficam.

**Decisão do arquiteto (2026-11-30 21:49):** ARQUITETO, emenda a nota da volta 3, e de novo um erro meu que a propria medicao mostrou. Eu mandei resolver o interpretador por 'command -v python3 || command -v python'. Isso e armadilha no Windows: a saida do agente que caiu mostra que 'command -v python3' acha /c/Users/Lucas/AppData/Local/Microsoft/WindowsApps/python3, que e o atalho da Microsoft Store e nao um python; rodar ele imprime 'Python nao foi encontrado' e nao executa nada. Quem funciona nesta maquina e 'python', em /c/Python314/python. No notebook de producao, que e Linux, /usr/bin/python3 e real e e 3.12.3, medido. Entao a resolucao nao pode olhar existencia: ela tem de PROVAR que o interpretador roda, executando algo minimo e conferindo o codigo de saida, e so entao usar aquele. Tente python3 primeiro, caia para python, e se nenhum dos dois rodar o campo nao pode ser confirmado, o que pelo item 2 do aceite significa nao gravar o marcador. Relate os dois ramos com a medicao de cada um, e diga qual interpretador foi usado em cada caso que voce mediu. Nada mais muda na decisao anterior.

**Decisão do arquiteto (2026-11-30 22:06):** ARQUITETO: a pendencia que o implementador me passou esta fechada, medida na maquina de producao. Ele nao pode medir o ramo do python3 porque aqui so existe o atalho da Microsoft Store. Peguei a funcao entrega_confirmada VERBATIM do worktree, por sed da assinatura ate o fecha-chaves, mandei para o notebook num arquivo de /tmp, rodei e apaguei. Nao toquei repo, banco, log nem o monitor.env, e nenhum corpo tinha segredo. Resultado da prova de execucao la: python3 resolve para /usr/bin/python3, 3.12.3, e PASSA; python nao existe no PATH e e reprovado. Ou seja, o primeiro ramo e o que vale em producao, e o segundo e o que vale na maquina de desenvolvimento, onde o atalho da Store sai com codigo 49 sem executar. Os dois ramos estao medidos, cada um na maquina onde ele acontece. E a funcao contra sete corpos sinteticos, com o python3 real: ok compacto 0, ok com espaco 0, {"ok":false,"result":{"ok":true}} 1, ok ausente 1, ok como string 1, corpo ilegivel 2, lista no topo 1. Os dois casos que o revisor reproduziu na reprovacao sao os dois do meio, e os dois agora dao o resultado certo no interpretador que a producao vai usar. Esta nota entrou depois do lancamento da revisao desta volta, entao o revisor desta passada nao a viu.

**Decisão do arquiteto (2026-12-01 12:23):** DEPLOY, 01/12/2026 12:21 BRT. origin/main de 4686c4d para 636a29a, 20 commits, so o main empurrado. Pull --ff-only no notebook com guarda: conferi antes que nao havia run_daily nem main.py em execucao, e abortaria se houvesse. HEAD de 43ea695 para 636a29a, fast-forward limpo, arvore limpa, sha256 do banco identico antes e depois e logs/ em 148 arquivos nos dois momentos. A varredura de hoje ja tinha rodado e terminado com sucesso as 00h30 no codigo antigo, e o cron e de hora em hora no minuto 20 com guarda do last_success_date, entao nenhum tick util foi interrompido. VERIFIQUEI O DEAD-MAN NA PROPRIA MAQUINA DE PRODUCAO, com as duas funcoes lidas verbatim do script deployado, env falso em /tmp, token e chat ficticios, servidor local e MONITOR_TELEGRAM_API_BASE apontado para ele. Nada foi enviado para ninguem e o monitor.env real nunca foi lido. Resultados: api com ok:true devolve rc 0, grava o marcador do dia e o servidor recebe 1 POST; api com ok:false em HTTP 200 devolve rc 1 e nao grava marcador; o corpo {"ok":false,"result":{"ok":true}}, que era o caso da reprovacao, devolve rc 1 e nao grava marcador; HTTP 404 devolve rc 1, nao grava e loga curl exit=22 http_status=404; porta sem ouvinte devolve rc 1, zero POST e loga curl exit=7 http_status=000. O extrator, contra um JSON de uma linha com tres alvos como o do arquivo real, devolve um unico id, o do primeiro alvo. O interpretador aprovado pela prova de execucao la e /usr/bin/python3, 3.12.3. A prova do segredo eu tive de refazer, porque o meu primeiro contador estava errado: grep -c seguido de || echo 0 dispara o echo quando o grep acha zero e sai 1, e o valor saia como duas linhas. Remedido com contador correto e com arquivo de controle para provar que a busca acharia a marca se ela estivesse la: nos dois modos de falha, com a marca ficticia no corpo e no campo description, o log fica com uma linha e zero ocorrencias da marca. O aviso do dead-man volta a funcionar hoje, depois de nao funcionar desde 08/08/2026.

## Histórico
- 2026-11-30 11:11 backlog → pronto · liberado: dono liberou em 30/11/2026: os dois pagam divida criada pelo T-024
- 2026-11-30 11:11 pronto → fazendo · implementador · glm-flash P+ high
- 2026-11-30 11:27 fazendo → entregue · implementador: ENTREGUE · relatório T-032-implementador-1.md · 17 min
- 2026-11-30 11:31 entregue → pronto · manual: arquiteto ampliou o aceite: o extrator de chat_ids nunca devolve valor e o aviso nao sai em producao; medido
- 2026-11-30 11:31 pronto → fazendo · implementador · glm-flash P+ high
- 2026-11-30 11:41 fazendo → entregue · implementador: ENTREGUE · relatório T-032-implementador-2.md · 11 min · ticket mudou depois do prompt
- 2026-11-30 11:41 entregue → revisando · revisor · codex-terra M- medium
- 2026-11-30 11:46 revisando → pronto · revisor: REPROVADO · relatório T-032-revisor-1.md · 5 min
- 2026-11-30 11:46 pronto → fazendo · implementador · glm-flash P+ high
- 2026-11-30 21:49 fazendo → pronto · relançado: agente caiu com codigo 4 depois de ler o ticket e antes de escrever qualquer linha; worktree limpo em 9e9c4f9
- 2026-11-30 21:49 pronto → fazendo · implementador · glm-flash P+ high
- 2026-11-30 22:05 fazendo → entregue · implementador: ENTREGUE · relatório T-032-implementador-3.md · 16 min
- 2026-11-30 22:05 entregue → revisando · revisor · codex-terra M- medium
- 2026-11-30 22:09 revisando → aprovado · revisor: APROVADO · relatório T-032-revisor-2.md · 4 min · ticket mudou depois do prompt
- 2026-11-30 22:09 aprovado → integrando · integrador · script
- 2026-11-30 22:10 integrando → integrado · integrador: INTEGRADO · relatório T-032-integrador-1.md · 1 min
