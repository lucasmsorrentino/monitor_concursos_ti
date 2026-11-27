---
id: T-031
titulo: As chaves por area que o loader descarta: o limite do freio e os dias de fonte parada
tipo: bug
nivel: P+
status: backlog
repo: principal
spec: [SPEC-001, SPEC-003, R-95]
depende_de: [T-024]
toca: [config/loader.py, tests/test_config_loader.py, .env.example, docs/specs/SPEC-001-pci-mcp-e-elegibilidade.md]
recursos: []
afinidade:
retornos: 0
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
- [ ] Valor invalido nao derruba a varredura e nao segura card nenhum (fail-open): cai no padrao, com `ERROR`
      no log, igual ao que as outras chaves por area ja fazem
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
- `test_valor_invalido_nas_duas_chaves_cai_no_padrao_com_erro_no_log`.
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
