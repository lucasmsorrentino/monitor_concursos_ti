ENTREGUE
Esteira: implementador · glm (zai-coding-plan/glm-5.4) · nível M+ · esforço high · 2026-12-02 01:07 → 2026-12-02 01:25 (19 min)
Resumo: Volta 2, pela decisao do arquiteto: `atualizar_concurso` recusa a conexao que ja esta em transacao que ele nao abriu (log `TRANSACAO AJA ABERTA`, devolve 0, nao grava nada e nao desfaz a transacao do chamador). Decisao de identidade e escrita so acontecem na transacao protegida que o proprio metodo abre; `_BEGIN_PROTEGIDO` passou a ser incondicional. Sem revalidacao. O teste do caso de transacao preexistente e deterministico e sem sincronizacao; a ADR-0005 registra a janela que fechou e a recusa.
Arquivos: `src/database/manager.py`, `tests/test_database_manager.py`, `docs/adr/0005-identidade-do-concurso.md`. Todos no `toca`; nada editado fora.
Commits:
- `aab6133` test: transacao aberta pelo chamador e recusada sem escrever nada
- `fea5bb8` feat: atualizar_concurso recusa a transacao que ele nao abriu, sem gravar e sem desfazer
- `e4edca3` docs: o contrato da escrita recusa a transacao que nao abriu, e a ADR registra a janela que fechou
Testes: `"C:/Users/Lucas/Documents/automation/monitor_concursos/.venv/Scripts/python.exe" -m pytest -q -rs` → base `ce5532f` 804 passed / 0 failed / 0 skipped (804 passed in 142.52s) · ponta `e4edca3` 805 passed / 0 failed / 0 skipped (805 passed in 158.05s). `--collect-only -q` na ponta: 805 tests collected. Lint: nao configurado. Condicao: suite inteira, sem marcadores nem variaveis de ambiente, Windows, venv do repo. A base e o `ce5532f` que o revisor mediu (804/0/0); medi de novo e bateu. 804 + 1 = 805: so o teste novo entrou.
Testes que nascem verdes: nenhum nesta volta. O teste novo nasceu vermelho pelo motivo certo (abaixo). As duas guardas da volta 1 (`test_rechave_revalida_a_linha_antes_de_gravar`, `test_caminho_de_um_escritor_nao_muda`) seguem intactas e declaradas guardas.

## Exigencias do parecer, uma a uma

**Exigencia 1 — proteger tambem a entrada com transacao aberta, sem supor que ela protege; documentar o contrato da entrada.**
Atendida pela recusa, que e a decisao do arquiteto para esta volta (Notas do arquiteto, 02/12/2026), e nao por protecao nem por revalidacao.

- Codigo (`feat` `fea5bb8`): `src/database/manager.py:756`. No topo de `atualizar_concurso`, antes de qualquer comando na conexao: `if self.conn.in_transaction:` loga `TRANSACAO AJA ABERTA na area <area>: nome=... pci_id=... link=...` e devolve 0. Sem `rollback`: a transacao e do chamador e o trabalho pendente nela e dele. Em seguida `cursor.execute(_BEGIN_PROTEGIDO)` e incondicional (`:769`): a transacao e sempre a do metodo.
- Teste (`test` `aab6133`): `tests/test_database_manager.py:2436`, `test_transacao_aberta_pelo_chamador_e_recusada_sem_escrever_nada`.
- Contrato documentado (`docs` `e4edca3`): docstring do modulo (`manager.py:105-113`), docstring do metodo (`:707-714`) e o Returns (`:738-743`); ADR-0005, emenda no cabecalho (`:9-10`) e o item da colisao (`:57-74`).

**Exigencia 2 — tornar discriminante a prova do caso de transacao preexistente.**
Atendida por subtracao, como o arquiteto decidiu. O teste fragil (duas conexoes, B pegando o cadeado depois da busca de A, sincronizado na obtencao do cadeado) nunca esteve na branch e nao entra: o helper `_escrever_com_b_na_janela_de_a` ficou como estava. O teste novo abre `BEGIN` deferred na conexao, chama e confere: 0, um erro `TRANSACAO AJA ABERTA` no log, nada em `colisoes_de_identidade`, e os dois editais originais intactos por `buscar_registro` (`:2480-2487`). Nenhuma segunda conexao, nenhum `sleep`, nenhum evento.

Duas afirmacoes alem do que o arquiteto pediu, ambas no mesmo teste e com valor de mutacao provado:
- a transacao do chamador sobrevive a recusa: ele tinha um UPDATE pendente dentro dela e o commit dele grava (`:2484-2487`, mutacao M2);
- fora de transacao a mesma escrita passa (`:2489-2491`).

**Demais criterios do aceite.** Intercalacao e fusao (`:2313`, `:2347`), caminho sequencial (`:2399`), bloqueio nomeado (`:2514`): sem mudanca, e a mutacao do revisor da volta 1 continua matando os dois de intercalacao (M4 abaixo). O caminho de um escritor so faz as mesmas leituras e os mesmos comandos de antes (uma leitura de `in_transaction`, um `BEGIN IMMEDIATE`); so trocou a condicao do `if`. Sem WAL, sem dependencia nova.

## Busca do padrao no repo inteiro

Rodado na ponta, `src tests main.py scripts` e os `.md`/`.py` do repo (fora `.esteira`, `.venv`, `kanban/relatorios`):

```
grep -rn --include=*.py "in_transaction" src tests main.py scripts
src/database/manager.py:110:pegou (`in_transaction` e True nas duas), e supor que a de fora protege
src/database/manager.py:444:        if not self.conn.in_transaction:
src/database/manager.py:751:        # que nao pegou (`in_transaction` e True nas duas), e a transacao e da
src/database/manager.py:756:        if self.conn.in_transaction:
tests/test_database_manager.py:2440:        `sqlite3` nao o distingue de um `BEGIN IMMEDIATE` (`in_transaction` e

grep -rn --include=*.py -E "execute\(\s*[\"']BEGIN" src tests main.py scripts
src/database/manager.py:420:            cursor.execute("BEGIN")
src/database/manager.py:451:            cursor.execute("BEGIN")
tests/test_database_manager.py:2463:        db.conn.execute("BEGIN")
tests/test_database_manager.py:2503:    outro.execute("BEGIN IMMEDIATE")

grep -rn -i -E "ja esta em transacao, e ela que protege|e ela que protege" --include=*.md --include=*.py src tests docs main.py README.md CLAUDE.md
(nenhuma ocorrencia)

grep -rn -E "entre a busca e a escrita" --include=*.md --include=*.py src tests docs main.py README.md CLAUDE.md
src/database/manager.py:103:por outro escritor entre a busca e a escrita) fechou com ela; o log e a
tests/test_concurso_bot.py:959:    porque grava entre a busca e a escrita. O INSERT do bot entao bate na
tests/test_database_manager.py:967:        janela do outro escritor entre a busca e a escrita fechou com a
docs/adr/0005-identidade-do-concurso.md:59:  colisao que enxerga. A que sobrava era a linha gravada por outro escritor entre a busca e a escrita: a bu
```

O que a busca diz:
- `in_transaction` como "a transacao de fora protege" so existia em `manager.py:738` (antes), o defeito; virou a recusa em `:756`. O outro uso, `:444`, e `_abrir_unicidade`, dentro da transacao que o proprio metodo abriu em `:420`: nao e transacao de terceiro nem decisao de identidade, e fica fora do R-98.
- A frase antiga do contrato ("se a conexao ja esta em transacao, e ela que protege") estava so em `manager.py:701` e `:736` (antes); as duas sumiram.
- A frase da janela que fechou: `manager.py:103` e `test_database_manager.py:967` ja dizem que fechou (a segunda corrigida nesta entrega, ver Desvios). **`tests/test_concurso_bot.py:958-959` ainda diz que o outro escritor "grava entre a busca e a escrita"**: docstring do helper `_outro_escritor`, fora do `toca`. Nao editei; vai para Pendencias.

## Vermelho (commit `aab6133`, antes do codigo)

```
python -m pytest -q tests/test_database_manager.py -k "transacao_aberta_pelo_chamador"
tests\test_database_manager.py:2467: in test_transacao_aberta_pelo_chamador_e_recusada_sem_escrever_nada
    assert id_ == 0
E   assert 1 == 0
1 failed, 158 deselected in 1.61s
```

(linha 2467 na hora; e a 2473 na ponta, depois do comentario da secao.) Falha no corpo do metodo: ele rodou dentro da transacao deferred do chamador e gravou. Depois do `feat`: `tests/test_database_manager.py` → 159 passed in 14.75s.

## Mutacoes (working tree, `git checkout -- src/database/manager.py` depois de cada; 0 arquivos sujos ao fim)

- **M1, recusa desligada** (`if self.conn.in_transaction and False:`): `1 failed, 158 deselected in 1.65s`, em `:2476`. O `BEGIN IMMEDIATE` incondicional falha dentro da transacao do chamador, o `except sqlite3.Error` loga nome generico (`Erro ao salvar dados no banco (...): cannot start a transaction within a transaction`) e faz `rollback` da transacao alheia. O teste pega o erro sem nome (e pegaria o desfazimento em `:2485`).
- **M2, recusa com `self.conn.rollback()` antes do `return 0`**: `1 failed, 158 deselected in 1.78s`, em `:2485`: `assert (2, '2027-01-04', None) == (2, '2027-01-04', 'do chamador')`. O trabalho do chamador foi desfeito.
- **M3, recusa sem nome** (`logger.error` → `logger.debug`): `1 failed, 158 deselected in 1.59s`, em `:2475`: `assert 0 == 1`.
- **M4, a do revisor** (`_BEGIN_PROTEGIDO = "BEGIN"`), na classe inteira mais `TestBancoBloqueado`: `2 failed, 6 passed, 151 deselected in 24.25s`; `:2313` `assert (1, 1, 0) == (1, 1, 2)` e `:2347` `assert (2, 0) == (2, 3)`.

## Desvios e riscos

- **O nome do erro foi escolha minha.** O arquiteto pediu "erro nomeado" sem fixar o nome; ficou `TRANSACAO AJA ABERTA`, no molde de `BANCO BLOQUEADO` e `COLISAO DE IDENTIDADE`. Fora de `colisoes_de_identidade`, como o bloqueio: nao e duplicidade e o alerta do dia fala de duplicidade. Logo, a recusa chega ao log e nao chega ao alerta do Telegram: se um dia um chamador abrir transacao em volta desta escrita, o concurso fica sem gravar nomeado no log, sem alerta. Levar ao alerta e decisao de produto.
- **Dois pontos do arquivo de teste entraram no `docs:`** (`tests/test_database_manager.py`): a docstring de `test_colisao_irresolvivel_vira_erro_no_log_nao_silencio` (`:966-971`) dizia que a colisao que sobra e a linha que "aparece entre a busca e a escrita: outro escritor", e o cabecalho da secao R-98 (`:2213-2216`) ganhou um paragrafo de tres linhas sobre o caso sem sincronizacao. So docstring e comentario; conferido com `git diff -U0` que nenhuma linha de codigo foi tocada. Nenhum dos dois foi pedido; corrigi para o arquivo nao contradizer a ADR que a mesma entrega atualiza.
- **O teste afirma duas coisas alem do pedido** (transacao do chamador sobrevive; a mesma escrita passa fora de transacao). Sem a primeira, a mutacao M2 sobreviveria.
- **`atualizar_estado_usuario` nao recusa transacao aberta.** Nao ha decisao de identidade nele, o R-98 nao o alcanca, e nao mexi. Se nascer um chamador com transacao propria, o contrato dele tem de ser decidido tambem: hoje o `commit()` dele commita o trabalho do chamador junto.
- **Tempo de suite:** base 142.52 s, ponta 158.05 s. Nao e benchmark: o revisor mediu 128 s e o implementador da volta 1 mediu 148 s para codigos iguais, e o caminho de um escritor so faz exatamente as mesmas leituras e os mesmos comandos de antes.
- **O nome `test_rechave_revalida_a_linha_antes_de_gravar`** (plano do ticket) continua, mas nao ha revalidacao no codigo, por ordem do arquiteto; a docstring da guarda ja diz que ela cobre a janela do chamador, nao um conserto.
- **Nao ha push**, pela regra do projeto. Os tres commits estao so na branch do worktree.

## Pendencias

- `tests/test_concurso_bot.py:955-961`, docstring de `_outro_escritor`: repete que o outro escritor "grava entre a busca e a escrita". Ajuste de duas linhas de docstring, fora do `toca`; precisa que o arquiteto o entre num `toca`.
- Reconhecer uma transacao preexistente protegida (`BEGIN IMMEDIATE` aberto pelo chamador): so quando existir o chamador, como o arquiteto escreveu.
- Alerta do dia para `BANCO BLOQUEADO` e `TRANSACAO AJA ABERTA`: decisao de produto; hoje so log.
- `docs/specs/SPEC-003` R-98 (`:149`) nao fala da recusa da transacao preexistente. Nao ha discordancia: o metodo cumpre o primeiro braço do «ou» (decisao e escrita na mesma transacao protegida) e nunca decide sem protecao. A spec e normativa e esta fora do `toca`; se o arquiteto quiser a recusa escrita nela, e emenda dele. O registro esta na ADR-0005.
