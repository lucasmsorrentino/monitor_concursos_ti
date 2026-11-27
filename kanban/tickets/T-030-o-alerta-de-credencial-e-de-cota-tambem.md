---
id: T-030
titulo: O alerta de credencial e de cota tambem sai na rodada interrompida
tipo: codigo
nivel: M-
status: backlog
repo: principal
spec: [SPEC-003, R-101]
depende_de: [T-019]
toca: [src/core/bot.py, tests/test_concurso_bot.py]
recursos: []
afinidade:
retornos: 0
---
# T-030 · O alerta de credencial e de cota tambem sai na rodada interrompida

## Contexto

A R-101 nasceu de um achado do implementador do T-026, na segunda volta, com reproducao medida em
26/11/2026. O relatorio esta em `kanban/relatorios/T-026-implementador-2.md`, na secao «O mesmo padrao no
repo». Leia antes de comecar: a reproducao ja esta escrita, nao precisa redescobrir.

O que ele mediu: `self.ai.falha_autenticacao` e `self.ai.cota_volta_em` nascem na unidade de inteligencia,
em `src/intelligence/langchain_unit.py`, e sao lidos **so dentro do `try`** do `executar`, depois de todas as
fontes, no `_mensagem_final`. Se a rodada morrer de excecao depois da falha, o fluxo pula para o
`except Exception` e sai **uma mensagem so**, o «Falha na varredura» generico. O alerta que nomeia a causa
(«IA sem acesso», «Cota da IA esgotada», este com a hora de volta) nao sai.

A reproducao: a LLM recusa a credencial na fase do Gran, a lista nacional do PCI derruba a rodada depois.
Resultado, uma mensagem, a generica, com a rodada marcada como falha. No controle, a mesma rodada sem a
queda da lista manda o alerta que nomeia a causa. Igual com a cota.

Por que isso importa, e nao e detalhe: esses dois alertas sao os unicos que trazem **instrucao de conserto**
(trocar a chave, esperar a hora de volta). Quando a causa da excecao e persistente, o alerta nunca chega em
nenhum dia, e o Lucas recebe todo dia um «Falha na varredura» que nao diz o que fazer. Isso e a regra de
fail-open do projeto, que e: erro nunca vira silencio.

O T-026 ja resolveu o mesmo defeito para a colisao de identidade, e deixou no arquivo a forma de fazer isso.
Este ticket aplica a mesma forma aos dois sinais da LLM.

## Critério de aceite

- [ ] Quando a rodada morre de excecao **depois** de a credencial ser recusada, saem os dois alertas: o de
      excecao, como ja e hoje, e o que nomeia a falha de credencial.
- [ ] O mesmo para a cota, e o alerta da cota continua trazendo a **hora de volta**.
- [ ] O alerta de excecao fica intocado: mesmo texto, mesma chave, e sai **primeiro**. Ele e a manchete; os
      outros sao o detalhe.
- [ ] O limite de uma vez por dia, por area, vale para os alertas que passam a sair no caminho da excecao, e
      e o mesmo `_alerta_uma_vez_por_dia` com as mesmas chaves que o fim normal usa. Nada de chave nova nem
      de alerta duplicado quando a rodada termina normal.
- [ ] Rodada que termina normal nao muda em nada: mesma ordem, mesmos textos, mesmas chaves.
- [ ] A excecao continua nao sendo engolida: `self.falhou` fica `True`, e o log com `exc_info=True` continua.
- [ ] Falha ao enviar um desses alertas **nao** levanta de dentro do `except` e nao impede os outros. O
      `MultiAreaRunner` roda as areas em sequencia sem isolar uma da outra, e uma excecao ali derrubaria as
      areas seguintes. A falha vai para o log.
- [ ] Os sinais de extracao degradada e de fonte doente **nao** mudam. Estao fora da R-101, de proposito.

## Plano de testes

Costura: a entrada de rodada do `ConcursoBot`, a mesma que o T-026 usou na exigencia 2, com o dublê do
Telegram lido pela ordem das tentativas. O erro da LLM entra pelo dublê da unidade de inteligencia, e a
excecao posterior pela fronteira seguinte (a lista nacional do PCI), como na reproducao.
Pega: que o alerta que nomeia a causa chega ao Telegram quando a rodada morre depois da falha, uma vez por
dia, por area, sem mexer no alerta de excecao.
Nao pega: se a deteccao da falha de credencial e da cota esta correta. Isso e do T-021 e da unidade de
inteligencia, e ja tem teste. Aqui o erro e fabricado de proposito.
Oráculo: literais escritos a mao, e os literais de alerta que o modulo de teste ja tem.

- `test_credencial_recusada_avisa_mesmo_em_rodada_interrompida`: saem os dois alertas, na ordem excecao →
  credencial, e `bot.falhou is True`.
- `test_cota_esgotada_avisa_mesmo_em_rodada_interrompida`: idem, e o texto traz a hora de volta.
- `test_alertas_da_rodada_interrompida_saem_uma_vez_por_dia`: duas rodadas interrompidas no mesmo dia com a
  mesma causa, um alerta de cada por dia; no dia seguinte, de novo.
- `test_rodada_interrompida_sem_falha_de_llm_nao_ganha_alerta_novo`: so o alerta de excecao, como hoje.
- `test_rodada_normal_nao_muda_a_ordem_nem_o_texto_dos_alertas`: guarda do caminho que ja funciona.
- `test_falha_ao_enviar_o_alerta_novo_nao_derruba_a_rodada`: o dublê entrega o alerta de excecao e cai no
  seguinte; `executar` retorna e a queda vai para o log.

## Fora do escopo

- **Extracao degradada e fonte doente.** Mesmo formato, mas sao diagnostico e nao trazem instrucao de
  conserto. A R-101 os deixa fora de proposito. Nao toque.
- **Reestruturar o `executar`** para um descarregamento generico dos alertas da rodada, num `finally`. Veja a
  nota do arquiteto: foi considerado e recusado nesta altura.
- **A colisao de identidade.** Ja entregue no T-026. Nao mexa, e nao reaproveite a chave dela.
- **A deteccao da cota e da credencial.** E do T-021, integrado.

## Notas do arquiteto

Por que M−: depois do T-026 a forma existe no proprio arquivo, em
`_alertar_colisoes_da_rodada_interrompida`. O trabalho e repetir a forma para dois sinais e provar com teste
pela entrada de rodada. Regra conhecida, um modulo, padrao no repo para copiar.

**A alternativa que eu recusei, e por que.** Da para resolver os quatro sinais de uma vez, com um
descarregamento unico dos alertas da rodada no fim, num `finally`. Seria mais bonito e eu nao vou fazer
agora: isso muda o fluxo de alertas que ja funcionam em producao, pede reordenar o que hoje esta preso por
teste, e o risco e maior que o dos dois sinais que conserta. Se um terceiro sinal precisar do mesmo, a conta
muda: ai vira ticket de reestruturacao, nivel acima, com a ordem dos alertas enumerada antes do codigo.
Nao antecipe isso aqui.

Ordem dos alertas: excecao primeiro, causa depois. Nao e gosto, e continuidade: o de excecao e o que ja
existe e nao pode se perder, e e a manchete. O T-026 fixou essa ordem para a colisao; siga a mesma.

Serializacao do `src/core/bot.py`: este e o ultimo da cadeia da fase, T-020 → T-026 → T-024 → T-019 → T-030.
A dependencia e de arquivo e de forma: sem o T-026 integrado, o padrao que este ticket copia nao existe.

Nao e porta de mao unica e nao tem gate de aprovacao humana: nao transforma dado e nao muda contrato
consumido de fora.
