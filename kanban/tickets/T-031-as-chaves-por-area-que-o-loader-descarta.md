---
id: T-031
titulo: As chaves por area que o loader descarta: o limite do freio e os dias de fonte parada
tipo: bug
nivel: P+
status: integrado
repo: principal
spec: [SPEC-001, SPEC-003, R-95]
depende_de: [T-024]
toca: [config/loader.py, tests/test_config_loader.py, .env.example, docs/specs/SPEC-001-pci-mcp-e-elegibilidade.md]
recursos: []
afinidade:
retornos: 0
atualizado: 2026-11-30T11:34-03:00
branch: t/T-031-as-chaves-por-area-que-o-loader-descarta
executor: script
executor_impl: glm-flash
corpo_lancado: ecbf82d992fc
fora_do_toca: []
ponta: 298a99407c44683993d1cc6acdc2e29bc3be63ab
motivo: correcao do arquiteto: o criterio do nivel de log se contradizia; volta de uma linha, nao reprovacao
executor_rev: codex-terra
executor_int: script
---
# T-031 · As chaves por area que o loader descarta: o limite do freio e os dias de fonte parada

## Contexto

Duas chaves de config estao documentadas como ajustaveis por area e **nao fazem nada**. O
`_config_por_area` (`config/loader.py:186`) monta um conjunto fixo de oito chaves e devolve so elas; qualquer
outra chave escrita no `MONITOR_TARGETS_JSON` e descartada em silencio. Quem le a documentacao mexe no valor,
nada muda, e nao sai aviso nenhum.

As duas:

- **`limite_cards_por_concurso_dia`**, o `N` do freio de renotificacao (R-95). O bot le a chave da config e
  cai no padrao `3` quando ela falta, e isso esta provado por teste; so que ela sempre falta, porque o loader
  nao a repassa. Achado e **medido** pelo implementador do freio, rodando o `load_monitor_targets` com a chave
  no JSON e conferindo que ela nao chega ao alvo. Ele fez a coisa certa: nao consertou, porque o arquivo esta
  fora do `toca` dele, declarou e perguntou.
- **`dias_fonte_parada`**, os dias de conteudo identico antes de a fonte ser dada como congelada. Documentada
  em `.env.example:146` e no `CLAUDE.md:141`, lida em `src/core/bot.py:130` com `config.get(...)`, e tambem
  descartada pelo loader. Em producao vale sempre o padrao de 21 dias. Mesma causa, mesmo arquivo, mesma
  correcao: por isso as duas vem no mesmo ticket, e nao em dois.

Por que isso importa mais do que parece: nao e so um ajuste indisponivel. E documentacao que mente. Alguem
que precise frear mais rapido num dia de laco vai editar o JSON, reiniciar, e continuar levando tres cards
por concurso, sem nenhuma pista do porque.

## Critério de aceite

- [ ] O teste vermelho vem **primeiro** e reproduz o defeito pelo caminho publico (`load_monitor_targets`,
      com as duas chaves escritas no JSON de entrada), antes de qualquer hipotese sobre a causa
- [ ] As duas chaves chegam ao alvo montado pelo loader, por area, com o valor escrito no JSON
- [ ] Chave ausente continua caindo no padrao de hoje: `3` para o limite do freio, `21` para os dias de
      fonte parada. Nada de `None` vazando para o bot
- [ ] Valor invalido nao derruba a varredura e nao segura card nenhum (fail-open): cai no padrao, com
      `WARNING` no log, igual aos quatro normalizadores irmaos, e o `.env.example` diz «aviso», sem hedge.
      **Correcao do arquiteto, 30/11/2026:** a redacao anterior pedia `ERROR` e, na mesma frase, «igual ao que
      as outras chaves por area ja fazem». As duas coisas se contradiziam, e eu medi: no commit `4686c4d` os
      quatro normalizadores de valor invalido logam `warning` (`config/loader.py:70`, `:140`, `:161`, `:180`),
      e o `error` esta reservado para config que mata funcionalidade em silencio (`pci_mcp` ligado sem termo,
      `:196`) e para o JSON inteiro invalido, que derruba o modo multi-area (`:315`). Valor que cai no padrao
      e aviso. Quem errou foi o ticket, nao a entrega
- [ ] O conjunto de chaves por area passa de oito para dez em **todos** os lugares que afirmam «oito»: a
      docstring do `_config_por_area`, o helper de teste que compara o conjunto (`_so_as_oito_chaves`, em
      `tests/test_config_loader.py:227`, usado em `:233` e `:265`) e a tabela de chaves da SPEC-001 secao 3.6
- [ ] O `.env.example` fica verdadeiro para as duas chaves, com o padrao de cada uma escrito
- [ ] O modo legado (variaveis de ambiente soltas, sem `MONITOR_TARGETS_JSON`) nao muda de comportamento
- [ ] Suite verde, nenhum teste existente afrouxado

## Plano de testes

Costura: `load_monitor_targets`, a interface publica do loader, a mesma que os testes de config ja usam. Nao
teste o `_config_por_area` direto: ele e privado, e o defeito aparece no caminho que a producao percorre.
Pega: que o valor escrito no JSON chega ao alvo, por area, e que a ausencia continua caindo no padrao.
Nao pega: se o freio usa o `N` corretamente, que e do ticket do freio e ja tem teste la; nem o calculo dos
dias de fonte parada, que e do modulo de saude das fontes.
Oráculo: literais escritos a mao, um valor por area diferente do padrao, para que um repasse que ignore a
area apareca.

- `test_limite_do_freio_escrito_no_json_chega_ao_alvo`: **nasce vermelho**, e e a reproducao do defeito.
- `test_dias_fonte_parada_escrito_no_json_chega_ao_alvo`: **nasce vermelho**, o irmao.
- `test_as_duas_chaves_ausentes_caem_no_padrao`: `3` e `21`, nunca `None`.
- `test_valor_invalido_nas_duas_chaves_cai_no_padrao_com_aviso_no_log`.
- `test_cada_area_recebe_o_seu_valor`: duas areas com valores diferentes, para pegar repasse que vaza entre
  areas.
- `test_modo_legado_nao_muda`: guarda do caminho sem `MONITOR_TARGETS_JSON`.

## Fora do escopo

- **Mexer no freio.** O freio le a config e cai no padrao, e isso ja esta provado por teste no ticket dele.
  Aqui so se entrega o valor na porta.
- **Mexer no calculo de fonte parada.**
- **Validar chave desconhecida no JSON.** Avisar sobre chave que o loader nao conhece seria util e e outro
  assunto, maior que este: se quiser, abre ticket proprio. Nao faca aqui.
- **Os «539 testes» do README.** Numero defasado desde antes deste ticket, em tres lugares. Nao e daqui.

## Notas do arquiteto

Por que P+ e nao P−: a mudanca no loader e de duas chaves, mecanica, com padrao copiado das outras oito. O
sinal de mais vem do rastro: tres lugares afirmam «oito chaves» e um deles e uma tabela de spec, e e
justamente o tipo de rastro que um ticket mecanico esquece.

Por que `bug` e nao `codigo`: a rodada do tipo `bug` manda o laco vermelho vir antes de qualquer hipotese, e
e isso que eu quero aqui. A causa ja esta medida no relatorio do freio, mas a prova de que o conserto
conserta tem de nascer de um teste que falhava.

**Nao conserte isto no bot.** A tentacao e ler a chave direto do ambiente dentro do bot e pular o loader.
O loader existe para ser o unico lugar que monta a config por area; furar isso troca um defeito visivel por
um caminho paralelo que ninguem acha depois.

Dependencia: o ticket do freio toca o `.env.example` no commit de documentacao, e este ticket tambem. E
serializacao de arquivo, nao de logica. Nao espere comportamento do outro ticket.

**Decisão do arquiteto (2026-11-30 11:21):** AO IMPLEMENTADOR, volta 2. Voce acertou em declarar a contradicao do item 1 dos desvios, e o ticket e que estava errado: eu pedi ERROR e, na mesma frase, 'igual ao que as outras chaves ja fazem'. Medi o arquivo e as duas coisas nao batem. No commit 4686c4d os quatro normalizadores de valor invalido logam warning (loader.py:70, :140, :161, :180); o error esta reservado para config que mata funcionalidade em silencio (pci_mcp ligado sem termo, :196) e para o JSON inteiro invalido, que derruba o modo multi-area (:315). Valor invalido que cai no padrao e aviso. O criterio de aceite ja esta corrigido no corpo do ticket. O que fazer nesta volta, e nada mais: (1) trocar o logger.error de _normalize_inteiro_positivo por logger.warning, mantendo o texto da mensagem; (2) renomear o teste para test_valor_invalido_nas_duas_chaves_cai_no_padrao_com_aviso_no_log e ajustar o nivel que ele exige, de forma que ele falhe se alguem voltar para error; (3) tirar o hedge do .env.example e do docstring do modulo: e 'aviso', nao 'aviso ou erro'. Nao mexa em mais nada. Os tres commits que voce ja fez ficam como estao; este e um commit novo, fix: ou docs: conforme o que ele toca. Rode a suite inteira de novo e relate os numeros. As outras quatro pendencias do seu relatorio estao aceitas como fora do escopo e eu as trato no quadro; nao as encoste.

**Decisão do arquiteto (2026-12-01 12:23):** DEPLOY, 01/12/2026 12:21 BRT: integrado e em producao no 636a29a, junto com o ticket do dead-man. Detalhe completo do deploy na nota do T-032. As duas chaves por area chegam ao alvo em producao pelo mesmo codigo cuja cadeia eu medi aqui; o valor segue no padrao porque o MONITOR_TARGETS_JSON do notebook nao escreve nenhuma das duas, e agora escrever passou a ter efeito.

## Histórico
- 2026-11-30 11:11 backlog → pronto · liberado: dono liberou em 30/11/2026: os dois pagam divida criada pelo T-024
- 2026-11-30 11:11 pronto → fazendo · implementador · glm-flash P+ high
- 2026-11-30 11:20 fazendo → entregue · implementador: ENTREGUE · relatório T-031-implementador-1.md · 10 min
- 2026-11-30 11:21 entregue → pronto · manual: correcao do arquiteto: o criterio do nivel de log se contradizia; volta de uma linha, nao reprovacao
- 2026-11-30 11:21 pronto → fazendo · implementador · glm-flash P+ high
- 2026-11-30 11:30 fazendo → entregue · implementador: ENTREGUE · relatório T-031-implementador-2.md · 9 min
- 2026-11-30 11:30 entregue → revisando · revisor · codex-terra M- medium
- 2026-11-30 11:33 revisando → aprovado · revisor: APROVADO COM RESSALVAS · relatório T-031-revisor-1.md · 4 min
- 2026-11-30 11:33 aprovado → integrando · integrador · script
- 2026-11-30 11:34 integrando → integrado · integrador: INTEGRADO · relatório T-031-integrador-1.md · 1 min
