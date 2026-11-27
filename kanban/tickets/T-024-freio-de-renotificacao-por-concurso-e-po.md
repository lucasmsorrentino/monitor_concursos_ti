---
id: T-024
titulo: Freio de renotificacao por concurso e por dia
tipo: codigo
nivel: M-
status: backlog
repo: principal
spec: [SPEC-003, R-95, R-96, R-102]
depende_de: [T-021, T-026]
toca: [src/core/bot.py, tests/test_concurso_bot.py]
recursos: []
afinidade:
retornos: 0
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
