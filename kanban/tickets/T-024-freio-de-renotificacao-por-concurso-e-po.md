---
id: T-024
titulo: Freio de renotificacao por concurso e por dia
tipo: codigo
nivel: M-
status: integrado
repo: principal
spec: [SPEC-003, R-95, R-96, R-102, R-103]
depende_de: [T-021, T-026]
toca: [src/core/bot.py, tests/test_concurso_bot.py]
recursos: []
afinidade:
retornos: 1
atualizado: 2026-11-27T14:45-03:00
branch: t/T-024-freio-de-renotificacao-por-concurso-e-po
executor: script
executor_impl: glm
corpo_lancado: bd6b46f64395
fora_do_toca: [.env.example, CLAUDE.md, README.md]
ponta: 2409baa21eab97f156fcf7727e61b653e3da21a8
executor_rev: codex-terra
motivo: volta curta: falta so o teste guarda do Telegram nao configurado, decidido na nota de 27/11
executor_int: script
---
# T-024 · Freio de renotificacao por concurso e por dia

## Contexto

Em 25/11/2026 um mesmo concurso recebeu 24 cards em um dia, e isso passou treze horas sem ninguem perceber.
Os alertas de varredura ja tem limite de um por dia (`_alerta_uma_vez_por_dia`); o **card de concurso** nao
tem nenhum, porque com identidade correta ele nunca precisou de um.

Este ticket e rede de seguranca para a classe inteira de defeito, nao para a causa de 25/11, que os tickets
da identidade e da cota resolvem. Ele existe para que a proxima causa nova de laco de notificacao seja
percebida no mesmo dia, em vez de depois de treze horas.

## Critério de aceite
- [ ] Um mesmo `id` que notificaria mais de `N` vezes no mesmo dia para de notificar (R-95)
- [ ] Quando o freio trava, sai **um** alerta dizendo qual concurso travou e quantas vezes
- [ ] O freio e por `id` e por dia, **nao** por area (R-96)
- [ ] `N` vem da config, com padrao conservador; valor invalido cai no padrao (fail-open)
- [ ] Concurso que notifica dentro do limite nao muda em nada o comportamento de hoje
- [ ] A contagem do freio vira o dia junto com os outros marcadores de «uma vez por dia»
- [ ] **Card de concurso cuja escrita devolveu `0` nao sai** (R-102). Hoje ele sai com `id_interno=0`, com
      botoes apontando para um id que nao existe, e se repete a cada rodada. A informacao nao se perde: a
      colisao continua no log (R-86) e no alerta do dia (R-97)
- [ ] O contador do freio **nao e alimentado** por card suprimido pelo R-102: card que nao saiu nao notificou
- [ ] **O marcador de «uma vez por dia» e gravado so depois de o envio dar certo** (R-103). Envio recusado
      nao grava, e a rodada seguinte do mesmo dia tenta de novo. Vale para todos os alertas que passam pelo
      `_alerta_uma_vez_por_dia`, nao so o do freio
- [ ] Alerta entregue continua nao repetindo no mesmo dia: o comportamento de hoje, quando o envio da certo,
      fica identico para os cinco alertas que usam a funcao
- [ ] Suite verde; nenhum teste existente afrouxado

## Plano de testes
Costura: `ConcursoBot.executar()`, com notificador e banco dublados, como os testes de `TestResumoSemanal` ja
fazem. Pega: a contagem por `id`, o corte e o alerta. Nao pega: **por que** o concurso notificou tantas
vezes, que e assunto dos outros tickets.
Oráculo: literais escritos a mao; relogio dublado para atravessar a virada do dia.

Testes que nascem vermelhos:

- `test_concurso_para_de_notificar_depois_do_limite_do_dia`
- `test_freio_dispara_um_alerta_so_com_o_nome_e_a_contagem`
- `test_freio_conta_por_id_e_nao_por_area`
- `test_concurso_dentro_do_limite_notifica_como_hoje`
- `test_contagem_do_freio_vira_o_dia`
- `test_limite_invalido_na_config_cai_no_padrao`
- `test_card_de_linha_que_nao_gravou_nao_sai` (R-102): escrita que devolve `0`, nenhum card, e o log da causa
  continua saindo
- `test_card_suprimido_nao_conta_no_freio` (R-102 com R-95): tres rodadas com a escrita falhando nao travam o
  freio, porque nada foi notificado
- `test_alerta_recusado_pelo_telegram_tenta_de_novo_na_rodada_seguinte` (R-103): primeiro envio recusado,
  segunda rodada do mesmo dia entrega, e so entao para de repetir
- `test_alerta_entregue_nao_repete_no_mesmo_dia` (R-103): guarda do comportamento de hoje, que nao pode
  mudar quando o envio da certo
- `test_telegram_nao_configurado_nao_grava_marcador_e_nao_manda_nada` (R-103, guarda): duas rodadas no mesmo
  dia com o Telegram sem token ou sem chat, nenhuma mensagem, nenhum marcador, e a rodada marcando `falhou`
  nas duas. Pina o efeito colateral aceito na decisao do arquiteto de 27/11

## Fora do escopo
- Consertar a **causa** das repeticoes. Sao os tickets da identidade e da cota.
- Mexer na matriz de decisao ou na elegibilidade.

## Notas do arquiteto

**Por que M−:** regra simples, um modulo, mas toca o caminho de notificacao, que e o caminho que o Lucas ve.

**A dependencia e por conflito de arquivo, nao por logica:** este ticket e o da cota escrevem os mesmos dois
arquivos (`src/core/bot.py` e `tests/test_concurso_bot.py`). Nao espere comportamento do outro ticket, e nao
construa nada em cima do que ele fez.

**Este e o ticket a cortar se a fase ficar grande.** Sem ele, a fase ainda resolve o PED-07. Sugestao de `N`:
`3` por dia, que da folga para avanco de fase e mudanca de prazo no mesmo dia.

**Nao implemente o freio apagando notificacao: ele suspende e avisa.** Freio silencioso trocaria um defeito
ruidoso por um silencioso, que e pior pela regra de fail-open do projeto.

**Decisão do arquiteto (2026-11-27):** o `N` entra com **3** como padrao, e isso nao espera o dono. O R-95 ja
manda o `N` vir da config com padrao conservador, entao o valor vive num arquivo e o dono muda sem toque em
codigo; a sugestao de `3` esta na SPEC-003 secao 4 item 3, com o motivo (um concurso legitimo quase nunca passa
de uma notificacao por dia, e tres da folga para avanco de fase e mudanca de prazo no mesmo dia). Siga a
convencao de nome das outras chaves de config por area; nao invente formato novo.

**Decisão do arquiteto (2026-11-27), o card com id 0:** virou requisito proprio, o R-102, e esta no `spec`
deste ticket. Nao e extensao de escopo que voce possa recusar: e item de aceite. Duas coisas que eu fixo aqui
para voce nao decidir no escuro. Primeira: suprimir o card nao cria silencio, porque a causa continua no log do
R-86 e no alerta do dia do R-97, que acabou de integrar; o que nao tem acao possivel e um card com botoes
apontando para id que nao existe. Segunda: card suprimido **nao** conta no freio do R-95, porque ele nao
notificou ninguem; se contasse, o freio travaria sozinho e o alerta dele mentiria. Verifique no codigo a ordem
entre `_decidir_e_notificar` e o retorno `0` do `atualizar_concurso` antes de escrever o teste.

**Origem do achado (2026-11-26 21:17):** Achado do implementador do T-026, 26/11/2026: quando a escrita colide na unicidade, o bot JA mandou o card de NOVO/ATUALIZACAO com id_interno=0, e esse card se repete a cada rodada enquanto a colisao persistir. Ou seja, existe hoje um card que anuncia um concurso que nao esta no banco, com botoes que apontam para o id 0. O T-026 nao tocou nisso (fora do escopo dele, e e desta classe). Entra aqui como caso obrigatorio do freio: o freio tem de cobrir o card de linha que nao gravou, e os botoes do id 0 nao podem sair. Verificar no codigo antes de implementar: a ordem entre _decidir_e_notificar e o retorno 0 do atualizar_concurso.

**Decisão do arquiteto (2026-11-27 13:36):** RESPOSTA DO ARQUITETO a pendencia 1 do relatorio, 27/11/2026, para o revisor ler antes de julgar.

Opcao (a): ticket proprio. O repasse de 'limite_cards_por_concurso_dia' e de 'dias_fonte_parada' no config/loader.py NAO entra aqui. Virou o T-031, nivel P+, com a tabela da SPEC-001 secao 3.6, o .env.example e o helper de teste das oito chaves.

E eu estava errado, e o implementador acertou em medir em vez de acreditar. A minha nota de ontem dizia que o dono muda o N num arquivo sem toque em codigo. Isso e falso hoje: o _config_por_area devolve um conjunto fixo de oito chaves e descarta a nona. Ele conferiu rodando o load_monitor_targets com a chave no JSON. Entao o freio entra em producao com N fixo em 3.

Por que isso NAO e motivo de reprovacao deste ticket, e o revisor nao deve trata-lo como tal: o aceite pede que o N venha da config com padrao conservador e que valor invalido caia no padrao, e isso esta cumprido na costura do ticket, provado com N=2. O que falta e o repasse, que mora em arquivo fora do 'toca', e 'toca' e contrato: implementador que sai dele sem o ticket pedir e o desvio que a esteira existe para impedir. Ele fez a coisa certa: mediu, nao consertou, declarou e perguntou. E o valor que ficaria fixo e 3, que e exatamente o padrao que eu escolhi. A rede de seguranca funciona inteira com 3.

O defeito irmao do 'dias_fonte_parada' (documentado como chave por area, descartado pelo loader, producao sempre com 21) foi achado por ele no mesmo lugar e vai no mesmo T-031: mesma causa, mesmo arquivo, uma correcao.

SOBRE OS PONTOS 4a A 4g, as decisoes que a redacao do R-95, R-96 e R-102 nao fechava. Confirmo todas as sete, e as duas que eu mais queria ver decididas assim foram decididas assim: 'so conta o card que o Telegram aceitou' (sem isso, Telegram fora liga o freio sozinho e o aviso dele nao sai, que e o freio silencioso que eu proibi no ticket) e 'rodada que reteve card nao manda o heartbeat de nada relevante' (um 'nada relevante' num dia em que um concurso nao gravou seria mentira). As sete viram texto de requisito na SPEC-003 por minha mao depois da integracao, como fiz com o R-97; nao e trabalho do implementador nem do integrador.

PONTO 5, o resumo por UF. Fica como esta nesta volta, e nao e lacuna de aceite: o R-102 fala do card com botoes, e o resumo por UF nao tem botao, entao nao produz o defeito que o requisito mata. Registro como nevoa conhecida.

PONTO 3, o duble ajustado. Concordo que e correcao de duble e nao afrouxamento, e o motivo e verificavel: o duble devolvia id=42 para toda escrita, entao quatro editais distintos eram, para um freio que conta por id, o mesmo concurso. A assercao nao mudou. O revisor confere por conta propria, como manda o papel.

PONTO 2, os '539 testes' do README em tres lugares, com a suite em 667: ja estava defasado na base. Nao e deste ticket. Anoto para a retro, porque numero de teste escrito a mao em doc envelhece sozinho a cada ticket.

**Decisão do arquiteto (2026-11-27 13:42):** DECISAO DO ARQUITETO sobre o BLOQUEIO, 27/11/2026. Leia isto antes de qualquer coisa; ele responde as duas coisas que o parecer levantou.

1. O BLOQUEIO. O revisor estava certo, e o erro era meu. Ele apontou que o R-95 exige N configuravel, que a SPEC-003 diz que o dono muda o valor num arquivo sem toque em codigo, e que uma nota minha mandava aceitar a entrega com N fixo em 3. Nota de ticket nao sobrepoe requisito: a hierarquia e spec normativa, depois SPEC-NNN, depois ticket, depois codigo, e eu tentei inverter os dois do meio. Bloquear foi o comportamento correto do papel.

O caminho nao e argumentar: e fazer a spec dizer a verdade. Ja esta feito. O R-95 agora traz a divida declarada, com prazo de uma onda, com a medicao e com o ticket que a paga nomeado (o T-031, que tambem conserta o dias_fonte_parada). A secao 4 ganhou o item 7 registrando a decisao e a licao, que e minha: quando eu afirmar que algo e configuravel, medir a cadeia inteira ate a producao antes de escrever a nota.

Entao: NAO refaca nada por causa do bloqueio. O codigo que voce entregou para o R-95, o R-96 e o R-102 esta aceito, e o parecer confirmou com nove mutacoes, todas mortas, e com o primeiro vermelho conferido por ele. O que falta e so o item 2.

2. A EXIGENCIA INDEPENDENTE, e essa e trabalho de verdade. Virou requisito proprio, o R-103, e esta no spec, no aceite e no plano de testes deste ticket. O _alerta_uma_vez_por_dia grava o marcador logo depois de chamar o envio, sem olhar o resultado; eu conferi na linha, e o revisor esta certo. Uma recusa do Telegram apaga o alerta do dia inteiro em silencio, e um freio cujo aviso pode se perder e o freio silencioso que eu proibi no proprio ticket.

Tres coisas que eu fixo para voce nao decidir no escuro:

(a) Conserte na funcao compartilhada, nao so para o freio. Vale para os cinco alertas que passam por ela, e nao existe motivo para o aviso do freio ser o unico confiavel. O padrao certo ja esta no repo, documentado, uma funcao abaixo: o _enviar_resumo_semanal nao grava o marcador quando o envio e recusado, e a docstring dele diz isso em palavras. Siga aquele.

(b) A verificacao ficou barata por causa do seu proprio trabalho: voce fez o _notificar devolver bool para contar so o card aceito. Use o mesmo retorno aqui.

(c) O aceite tem uma guarda obrigatoria: alerta ENTREGUE continua nao repetindo no mesmo dia, identico ao de hoje, para os cinco. Se o seu teste novo passar e essa guarda nao existir, o verde nao vale nada, porque a regressao que importa e justamente a dos alertas que ja funcionam.

Antes de escrever, confira uma coisa e relate: em que casos o _notificar devolve False. Se ele devolver False por algo que nao e recusa de entrega, diga no relatorio em vez de contornar.

3. O QUE NAO ENTRA, para nao haver duvida: o repasse da chave no loader (e do T-031), o resumo por UF (o R-102 fala de card com botao, e aquele nao tem), e os 539 testes do README (defasado desde antes deste ticket, vai para a retro).

**Decisão do arquiteto (2026-11-27 14:02):** RESPOSTA DO ARQUITETO as tres pendencias da volta do R-103, 27/11/2026. Falta uma coisa pequena e so ela; leia o item 1.

PENDENCIA 1, Telegram nao configurado: opcao (a), fica assim. Nesse estado nenhuma mensagem sai nem antes nem agora, e em producao o Telegram esta configurado, senao nenhum card teria saido nunca. Nao vale mexer no notifier para distinguir 'recusado' de 'nao configurado' e ganhar uma linha de log a menos numa configuracao em que o bot nao avisa nada de qualquer jeito.

MAS o teste guarda entra AQUI, nesta volta, e nao em ticket proprio. E um teste, no arquivo em que voce ja esta, sobre comportamento que acabou de nascer: Telegram nao configurado, duas rodadas no mesmo dia, nenhuma mensagem, nenhum marcador gravado, e a rodada marcando falhou nas duas. Abrir ticket para isso custaria um ciclo inteiro de implementador, revisor e integrador por um teste. Comportamento aceito sem teste e comportamento que a proxima mudanca quebra em silencio, e eu acabei de escrever um requisito contra silencio.

Esse e o unico trabalho que falta. Nao mexa em mais nada.

PENDENCIA 3, re-tentar excecao, degradado e heartbeat: confirmo os tres, inclusive o heartbeat. O R-103 que eu escrevi diz 'todos os alertas que passam por ele', e isso foi deliberado. Para o heartbeat eu concordo com a sua leitura: receber a confirmacao do dia atrasada e melhor que um silencio que parece bot morto. Nao tire nenhum da tabela.

ENTREGA PARCIAL, do seu item 2: aceito, e registro como nevoa conhecida. Com mais de um chat, um chat que falha faz os outros ganharem copia na rodada seguinte. E o mesmo contrato do resumo semanal, e consertar isso exigiria marcador por chat, que e complexidade maior que o problema. Fica escrito aqui para a proxima pessoa nao achar que e defeito novo.

PENDENCIA 2, o dead-man do run_daily.sh: achado seu, bom, e virou ticket proprio. Nao e deste ticket: e shell, fora do toca, e sem suite. Registro o motivo de eu ter aberto na hora em vez de deixar para a retro: o dead-man e justamente o aviso que diz que o bot parou de rodar: se o alerta dele se perde, ninguem descobre que nao ha mais varredura.

SEU ITEM 5, a spec defasada na base do worktree: certo, e nao e divergencia. Voce fez o certo lendo o R-103 em main com git show, e fez melhor ainda registrando isso no relatorio. Eu digo ao revisor na nota de revisao, para ele nao abrir a spec do worktree e concluir que o requisito nao existe.

SEU ITEM 1, cobertura alem do plano (nove casos por teste em vez da tabela reduzida): fica. Cobertura a mais nao e desvio quando os nomes do plano estao lá e os casos sao do mesmo requisito.

**Decisão do arquiteto (2026-11-27 14:14):** AO REVISOR (1 de 2), 27/11/2026. O BLOQUEIO ESTA RESOLVIDO, E VOCE ESTAVA CERTO. Era erro meu: nota de ticket nao sobrepoe requisito. Eu nao argumentei, fiz a spec dizer a verdade. O R-95 agora traz a divida declarada, com prazo de uma onda, a medicao e o ticket que a paga nomeado (T-031); a secao 4 ganhou o item 7 com a decisao e a licao. Nesta revisao, N fixo em 3 esta CONFORME a spec, e nao contra ela. ATENCAO: a copia da spec no worktree esta DEFASADA, porque a base e anterior aos meus commits. Ela nao tem o R-103, nem a divida do R-95, nem o item 7. O implementador percebeu isso sozinho e leu o requisito em main com git show main:docs/specs/SPEC-003-identidade-do-concurso-e-cota-da-llm.md. Faca o mesmo. Trazer main para a branch e proibido: nao conserte a base, leia por git show.

**Decisão do arquiteto (2026-11-27 14:14):** AO REVISOR (2 de 2): o que mudou desde o seu parecer. A exigencia independente que voce achou virou requisito proprio, o R-103, e esta no aceite: o marcador de uma vez por dia e gravado so depois de o envio dar certo, na funcao compartilhada e nao so para o freio, com guarda de que alerta entregue continua nao repetindo. Mais o teste guarda do Telegram nao configurado, que eu pedi na ultima volta. Quatro decisoes minhas: trate como dadas, nao como lacuna. (1) Re-tentar excecao, degradado e heartbeat quando recusados: CONFIRMADO por mim, o R-103 diz todos e foi deliberado. (2) Entrega parcial que reenvia para todos os chats na rodada seguinte: ACEITA como nevoa conhecida, porque consertar exigiria marcador por chat. (3) Telegram nao configurado nunca gravar o marcador: ACEITO, e o teste guarda pina isso. (4) O dead-man do run_daily.sh, mesmo defeito em shell, virou o T-032 e nao e deste ticket.

**Decisão do arquiteto (2026-11-27 14:19):** ARQUITETO, antes da volta do retorno 1, 27/11/2026. A exigencia e legitima e e UMA SO. Nao abra mais nada.

O defeito: o _cards_de_hoje consulta a data uma vez, quando o cache nasce, e a gravacao mantem a data antiga. Entao uma rodada que comeca antes da meia-noite e atravessa a virada conta os cards do dia novo sob a data velha. O revisor reproduziu pela entrada publica executar(), com quatro blocos do mesmo id, tres no dia 25 e o quarto no dia 26, trocando o relogio dentro da MESMA chamada: esperavam-se quatro cards, sairam tres, e o log anunciou tres cards 'hoje'.

Por que isso nao e teoria, e por que eu aceito a reprovacao: o aceite deste ticket diz que a contagem vira o dia junto com os outros marcadores de uma vez por dia, e os outros consultam date.today() no momento do envio. O seu nao. E em producao o catch-up roda de hora em hora, entao uma rodada que comeca as 23h5x existe. Nao e o caso comum, mas e o caso em que o freio bloqueia um concurso que ainda nao recebeu card nenhum naquele dia, que e justo o contrario do que ele existe para fazer.

O que a correcao precisa ter:
- a data conferida a cada acesso ao contador, nao so quando o cache nasce. Vira o dia no meio da rodada, o contador do dia novo comeca em zero;
- card gravado depois da virada contado no dia NOVO, nao no anterior;
- a linha de log que anuncia quantos cards sairam hoje dizendo a verdade depois da virada;
- teste permanente com a virada dentro de UMA chamada de executar(). O teste que existe hoje (tests/test_concurso_bot.py:3079) cria outro bot por rodada, e por isso nao pega: o cache nasce de novo. Nao adapte aquele, escreva o novo.

Cuidado com uma coisa: o relogio e consultado em mais de um lugar nesse caminho. Garanta que o corte e a gravacao olham o MESMO instante dentro de uma decisao, senao voce troca um defeito de virada por outro, mais sutil, em que o card e barrado por um dia e gravado em outro.

Nada mais muda. O R-95, o R-96, o R-102, o R-103 e os guardas estao confirmados pelo parecer, com as mutacoes medidas. Nao mexa no que passou.

**Decisão do arquiteto (2026-11-27 14:40):** AO REVISOR, terceira passada, 27/11/2026. A sua exigencia da virada da meia-noite era a unica, e eu mandei consertar so ela: o contador confere o dia a cada card, card gravado depois da virada conta no dia novo, e o corte e a gravacao olham o mesmo instante dentro de uma decisao, que e o cuidado que eu acrescentei ao seu parecer para nao trocar um defeito de virada por outro mais sutil. Tres testes novos, 687 para 690. Ele tambem corrigiu, por iniciativa propria, um trecho do CLAUDE.md que tinha escrito em ingles contra a regra de idioma do projeto. O que voce ja confirmou nas duas passadas anteriores (R-95, R-96, R-102, R-103 e os guardas) nao foi tocado: confira que nao foi, mas nao o reexamine do zero. Lembrete que vale de novo: a spec do worktree e anterior ao R-103; leia por git show main:docs/specs/SPEC-003-identidade-do-concurso-e-cota-da-llm.md.

**Decisão do arquiteto (2026-11-28 12:36):** DEPLOY EM PRODUCAO, 28/11/2026 12:30 BRT. Subiu junto com o T-026. origin/main de 339ae0d para 43ea695, 44 commits; pull --ff-only no notebook, limpo, sem conflito. Nao houve migracao: nenhum dos dois mexe em schema.

Verificacao, sem gastar cota de LLM e sem tocar dado: a suite inteira rodou NA MAQUINA DE PRODUCAO, 690 passed, 0 failed, em 242s. O sha256 do data/concursos.db e identico antes e depois (91e0028d...), logs/ seguiu com os mesmos 145 arquivos, e o git status ficou limpo: a suite nao encostou no banco nem no log de producao.

Medido de passagem, e isso fecha uma duvida do relatorio da volta 1: producao roda Python 3.12.3 e SQLite 3.45.1, e o sqlite_errorcode EXISTE aqui (SQLITE_CONSTRAINT_UNIQUE numa violacao real, mensagem 'UNIQUE constraint failed: t.a'). O implementador escolheu classificar pela mensagem em parte porque o atributo so existe no 3.11+ e o README declara 3.10+, e nao achou a versao do notebook em nenhum lugar do repo. Agora esta medida. O outro motivo dele continua valendo e e o que sustenta a escolha: o codigo ..._UNIQUE nao cobre violacao de chave primaria, e a mensagem cobre as duas.

A varredura de hoje (last_success 20261128) rodou de madrugada no codigo ANTIGO e terminou com sucesso; o pull entrou depois dela. A primeira rodada com o freio e com o alerta de colisao e a de hoje a noite, por volta de 00h20. Nenhum marcador .freio_* existe ainda, como esperado.

## Histórico
- 2026-11-27 12:56 backlog → pronto · liberado: dono liberou no chat: Libera o T-024 (27/11/2026)
- 2026-11-27 12:56 pronto → fazendo · implementador · glm M-
- 2026-11-27 13:35 fazendo → entregue · implementador: ENTREGUE · relatório T-024-implementador-1.md · 40 min · fora do toca: 3 arquivo(s)
- 2026-11-27 13:36 entregue → revisando · revisor · codex-terra M+ high
- 2026-11-27 13:41 revisando → bloqueado · revisor: BLOQUEADO · relatório T-024-revisor-1.md · 5 min
- 2026-11-27 13:42 bloqueado → entregue · manual: bloqueio respondido: era divergencia de hierarquia, resolvida na spec (R-95 com divida declarada, secao 4 item 7). Sobra a exigencia independente, que virou o R-103 e esta no aceite
- 2026-11-27 13:43 entregue → pronto · manual: volta ao implementador: sobra codigo a escrever (R-103, o marcador do alerta so depois da entrega). O que ele entregou para R-95, R-96 e R-102 esta aceito; nao e reprovacao, e requisito novo no mesmo ticket
- 2026-11-27 13:43 pronto → fazendo · implementador · glm M-
- 2026-11-27 14:02 fazendo → entregue · implementador: ENTREGUE · relatório T-024-implementador-2.md · 19 min · ticket mudou depois do prompt · fora do toca: 3 arquivo(s)
- 2026-11-27 14:02 entregue → pronto · manual: volta curta: falta so o teste guarda do Telegram nao configurado, decidido na nota de 27/11
- 2026-11-27 14:02 pronto → fazendo · implementador · glm M-
- 2026-11-27 14:13 fazendo → entregue · implementador: ENTREGUE · relatório T-024-implementador-3.md · 12 min · fora do toca: 3 arquivo(s)
- 2026-11-27 14:14 entregue → revisando · revisor · codex-terra M+ high
- 2026-11-27 14:18 revisando → pronto · revisor: REPROVADO · relatório T-024-revisor-2.md · 5 min
- 2026-11-27 14:19 pronto → fazendo · implementador · glm M-
- 2026-11-27 14:40 fazendo → entregue · implementador: ENTREGUE · relatório T-024-implementador-4.md · 21 min · fora do toca: 3 arquivo(s)
- 2026-11-27 14:40 entregue → revisando · revisor · codex-terra M+ high
- 2026-11-27 14:44 revisando → aprovado · revisor: APROVADO COM RESSALVAS · relatório T-024-revisor-3.md · 4 min
- 2026-11-27 14:44 aprovado → integrando · integrador · script
- 2026-11-27 14:45 integrando → integrado · integrador: INTEGRADO · relatório T-024-integrador-1.md · 1 min
