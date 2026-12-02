---
id: T-027
titulo: Identidade e escrita na mesma transacao protegida
tipo: codigo
nivel: M+
status: integrado
repo: principal
spec: [SPEC-003, R-98]
depende_de: [T-020, T-026, T-028, T-035]
toca: [src/database/manager.py, tests/test_database_manager.py, docs/adr/0005-identidade-do-concurso.md]
recursos: []
afinidade:
retornos: 1
atualizado: 2026-12-02T01:50-03:00
branch: t/T-027-identidade-e-escrita-na-mesma-transacao
executor: script
executor_impl: glm
corpo_lancado: 034eddde805a
fora_do_toca: []
ponta: e4edca34c440d598883f29fa9146d0613a602107
executor_rev: codex-terra
executor_int: script
---
# T-027 · Identidade e escrita na mesma transacao protegida

## Contexto

O revisor do T-020 (Codex, G-, 26/11/2026) reproduziu, em banco SQLite em arquivo com duas conexoes e
sincronizacao determinista, uma janela entre a decisao de identidade e a escrita dela. A busca le uma linha
sem chave canonica; antes do `UPDATE`, outra conexao atribui um `pci_id` a essa linha; o `UPDATE` grava pelo
id ja escolhido e **sobrescreve a chave sem revalidar**. No cenario dele, as duas chamadas devolveram `1`, o
edital `296044` desapareceu da busca e o `296538` ficou no id `1` com o prazo do segundo. Ou seja: a chave
canonica de um edital foi sobrescrita pela de outro, em silencio.

**Isto NAO e defeito vivo hoje, e e por isso que esta num ticket separado.** Medido em producao em
26/11/2026: nao ha thread, async nem multiprocessing em `src/` nem no `main.py`; o `flock -n` do
`scripts/run_daily.sh` impede duas varreduras simultaneas; o notebook nao tem servico residente (nenhum
`systemd`, nenhum processo do monitor entre varreduras); e os callbacks do Telegram, que tambem escrevem no
banco, rodam DENTRO da varredura, chamados por `ConcursoBot._processar_callbacks_telegram`. Um escritor so,
por construcao.

O requisito R-98 existe porque **tres mudancas plausiveis** quebram essa garantia, e nenhuma delas pareceria
perigosa na hora: por um servico residente de Telegram (para o botao responder na hora, em vez de na proxima
varredura), por paralelizar as tres areas da varredura, ou por qualquer segundo processo escrevendo no mesmo
arquivo. Quem fizer uma dessas tres precisa achar este ticket.

## Critério de aceite

- [ ] A decisao de identidade e a escrita que decorre dela ficam na mesma transacao protegida contra outro
      escritor, ou a linha e revalidada no momento da escrita e a resolucao refeita se ela mudou.
- [ ] Com duas conexoes e sincronizacao determinista no cenario do revisor, os dois editais continuam em ids
      distintos, cada um com o seu prazo, e o id legado continua com o edital que o ocupava.
- [ ] Nenhuma chave canonica e sobrescrita por outra sem que a resolucao de identidade seja refeita.
- [ ] O caminho de um escritor so nao fica mais lento de forma observavel na suite, e nao muda de resultado.
- [ ] Falha de bloqueio no banco nao vira silencio: entra no log com nome proprio, pela regra de fail-open.

## Plano de testes

Costura: `DatabaseManager.atualizar_concurso` e `buscar_registro`, as mesmas interfaces publicas do T-020.
Pega: que duas escritas intercaladas nao se sobrescrevem e que o caminho sequencial nao muda.
Nao pega: concorrencia real com o relogio solto. A sincronizacao e determinista de proposito, porque teste de
corrida com `sleep` e teste intermitente, que e pior que teste ausente.
Oráculo: os ids, prazos e chaves escritos a mao no fixture.

- `test_duas_escritas_intercaladas_nao_trocam_a_chave`: o cenario exato do revisor, com os dois ids
  preservados e cada prazo no seu edital.
- `test_rechave_revalida_a_linha_antes_de_gravar`: a linha ganha `pci_id` entre a busca e a escrita; a
  segunda escrita refaz a resolucao em vez de sobrescrever.
- `test_caminho_de_um_escritor_nao_muda`: os casos de identidade do T-020 seguem com o mesmo resultado.
- `test_falha_de_bloqueio_entra_no_log`: bloqueio simulado produz erro nomeado, nao silencio.

## Fora do escopo

- **Mexer na ordem de identidade ou no desempate.** E do T-020, ja decidido e provado.
- **Trocar o SQLite por outro banco, ou ligar WAL globalmente.** Se o conserto pedir WAL, proponha no
  relatorio com medida, e nao o ligue de passagem: muda o comportamento de todo o resto.
- **Criar o servico residente de Telegram.** Este ticket so deixa o banco pronto para quando ele existir.

## Notas do arquiteto
**Achado do arquiteto na volta 2, antes do parecer (02/12/2026): o nome do erro esta escrito errado.** A
string e `TRANSACAO AJA ABERTA`, com um «AJA» que deveria ser «JA». Esta em cinco lugares, medidos:
`src/database/manager.py` nas linhas 106, 739 e 758, `tests/test_database_manager.py:2476` e
`docs/adr/0005-identidade-do-concurso.md:66`. Os outros erros nomeados do projeto, `BANCO BLOQUEADO`,
`COLISAO DE IDENTIDADE` e `COLISAO DE NOME`, usam portugues correto sem acento, que e o padrao.

Nao e defeito de comportamento: o erro sai, tem nome proprio e tem teste. E defeito de contrato escrito, e
contrato escrito errado e o tipo de coisa que ninguem conserta depois, porque o teste passa a afirmar o
erro de digitacao. O teste da linha 2476 ja faz isso.

**Destino, decidido por mim para nao gastar volta inteira num token:** se este parecer pedir outra volta por
qualquer motivo de merito, a correcao das cinco ocorrencias entra nela. Se o parecer vier limpo ou so com
ressalva, eu dobro isto no ticket do mapa de teste da ADR, ampliando o `toca` dele, em vez de abrir ticket
proprio. O revisor nao precisa reprovar por causa disto; precisa so conferir que eu contei certo as cinco
ocorrencias e que nao existe uma sexta.

**Volta 2, decidida pelo arquiteto em 02/12/2026. O parecer esta certo, e a correcao e a mais barata das
duas que ele ofereceu.** Medido hoje, nao suposto:
- `self.atualizar_concurso` nao aparece em `manager.py`: **nenhum chamador interno**.
- O unico chamador de producao e o `salvar` dentro do `bot.py`, e ele **nao abre transacao**.
- Os dois `BEGIN` internos do manager sao de schema (`_abrir_unicidade` e o vizinho) e nao chamam este metodo.
- E o texto do proprio R-98 diz que ele e **requisito de garantia, nao defeito vivo**: um escritor so por
  construcao, sem thread, async nem multiprocessing, com o `flock -n` do `run_daily.sh` barrando duas
  varreduras ao mesmo tempo.

**A decisao: o contrato fica explicito e o metodo RECUSA rodar dentro de transacao que ele nao abriu.**
Erro nomeado no log, devolve 0, nao escreve nada. A razao e a que o parecer provou: a API do `sqlite3` do
Python nao distingue transacao deferred que **ja pegou** o cadeado de escrita de uma que **nao pegou**
(`in_transaction` e `True` nas duas), e supor que a transacao de fora protege foi exatamente o que a
reproducao do revisor derrubou, perdendo um edital. Sem como saber, recusar e a unica resposta honesta.

**Nao implemente revalidacao.** Ela e a outra metade do «ou» do R-98 e seria maquinaria para um caminho que
nenhum chamador usa e que o `flock` ja exclui. Se algum dia um chamador precisar escrever dentro de
transacao propria, ele abre com `BEGIN IMMEDIATE` e o metodo passa a ver uma transacao protegida; a decisao
de como detectar isso fica para quando existir o chamador.

**E assim a Exigencia 2 do parecer se resolve por subtracao, nao por esperteza.** O teste do caso de
transacao preexistente passa a ser **deterministico e sem sincronizacao nenhuma**: abre `BEGIN` deferred,
chama, e exige devolver 0, o erro nomeado no log e **nenhuma** escrita (os dois editais originais intactos,
conferidos por `buscar_registro`). O teste fragil, que sincronizava na tentativa de pegar o cadeado em vez
da obtencao dele, **desaparece** em vez de ficar mais esperto. Prove por mutacao que a recusa tem valor:
tirar a recusa tem de matar esse teste.

**A `docs/adr/0005-identidade-do-concurso.md` entrou no `toca`** desta volta. A linha dela que diz que a
colisao que sobra «e a linha gravada por outro escritor entre a busca e a escrita» descreve a janela que
esta entrega fecha, e o revisor apontou isso como pendencia minha. Atualize-a no commit `docs:`, dizendo o
que fechou e o que o metodo passa a recusar. **Pela mesma licao do ticket anterior:** aceite que manda «X
continua valendo» ou que fecha o que X descreve pede o arquivo de X dentro do `toca`, senao a unica saida do
implementador e sair do escopo.

**O que o parecer acertou e eu confirmo, para nao gastar volta nisso:** a lista de «11 arquivos fora do
toca» que o `coletar` imprimiu **nao e desvio seu**. Ela saiu de eu ter emendado o commit base depois de a
branch nascer dele, e o merge do `main` que eu trouxe para a branch resolveu. O diff real da sua entrega tem
dois arquivos, os dois no `toca`.

**T-035 entrou no `depende_de` (arquiteto, 02/12/2026).** Nao e dependencia de conteudo: e disputa de
arquivo. O T-035 passou a escrever `src/database/manager.py` (a ordem das duas guardas de
`_relacao_de_orgao`), que e o arquivo central deste ticket. Os dois em paralelo dariam conflito no mesmo
trecho. Quando o T-035 integrar, este anda sem mais nada.


Por que M+: a regra e conhecida, mas sao varios caminhos de escrita no mesmo arquivo e o teste exige
sincronizacao determinista entre duas conexoes, que e a parte que erra facil.

Por que separado do T-020, e nao uma quinta rodada dele: o T-020 ja levou quatro rodadas, e o defeito dele
que sobra (o estado intermediario da fusao) e alcancavel com um escritor so. Este, nao. Misturar os dois
atrasaria um conserto que o Lucas precisa em producao agora por causa de um que nenhum caminho de hoje
alcanca. A medida que sustenta isso esta no Contexto e na SPEC-003 R-98, com data.

Depende do T-020 integrado, porque mexe nas mesmas funcoes e o T-020 e o dono delas.

## Histórico
- 2026-12-02 00:23 backlog → pronto · liberado: destravado pela integracao da regra do numero; o manager.py esta livre agora. Proxima peca da identidade: identidade e escrita na mesma transacao (R-98).
- 2026-12-02 00:23 pronto → fazendo · implementador · glm M+ high
- 2026-12-02 00:59 fazendo → entregue · implementador: ENTREGUE · relatório T-027-implementador-1.md · 36 min · fora do toca: 11 arquivo(s)
- 2026-12-02 00:59 entregue → revisando · revisor · codex-terra M+ high
- 2026-12-02 01:07 revisando → pronto · revisor: REPROVADO · relatório T-027-revisor-1.md · 8 min · ticket mudou depois do prompt
- 2026-12-02 01:07 pronto → fazendo · implementador · glm M+ high
- 2026-12-02 01:25 fazendo → entregue · implementador: ENTREGUE · relatório T-027-implementador-2.md · 19 min · ticket mudou depois do prompt
- 2026-12-02 01:26 entregue → revisando · revisor · codex-terra M+ high
- 2026-12-02 01:40 revisando → aprovado · revisor: APROVADO COM RESSALVAS · relatório T-027-revisor-2.md · 14 min
- 2026-12-02 01:48 aprovado → integrando · integrador · script
- 2026-12-02 01:50 integrando → integrado · integrador: INTEGRADO · relatório T-027-integrador-1.md · 2 min
