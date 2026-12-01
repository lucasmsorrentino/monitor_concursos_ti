ENTREGUE
Esteira: implementador · opus (claude-opus-5-5) · nível G- · esforço high · 2026-12-01 17:04 → 2026-12-01 19:15 (132 min)
Resumo: Segunda volta do T-028. As quatro exigências do parecer 1 estão atendidas, e o eixo novo do aceite (o número que distingue órgão) entrou primeiro como linha da tabela da ADR-0005 (L29 e L30, commit `docs:`), antes do teste e do código.
A fusão só é anunciada no log depois do commit. A busca por nome tem um competidor que só a busca por entidade acharia. O oráculo de cada linha da tabela confere motivo, ids e nível do log. A chave que difere só por um espaço veta a fusão.
A guarda do número fica em `src/database/manager.py` (`_relacao_de_orgao`, terceiro valor do eixo 3 no dicionário `_VEREDITO_DO_CONFLITO`). O `mesma_entidade` não foi tocado.
Arquivos: `docs/adr/0005-identidade-do-concurso.md`, `tests/test_database_manager.py`, `src/database/manager.py`, `CLAUDE.md`. Nesta volta nenhum arquivo ficou fora do `toca`. O `tests/test_concurso_bot.py` da volta 1, autorizado, não mudou.
Commits (sobre a ponta da volta 1, `03a0e4a`):
1. `37d191d` docs: o numero que distingue orgao vira eixo da tabela de nome, e a fusao so se anuncia depois do commit
2. `f73f4d6` test: fusao revertida nao se anuncia no log, a busca por nome tem competidor de entidade, e a chave com espaco veta a fusao
3. `1a08bd0` fix: a fusao so se anuncia no log depois do commit da escrita
4. `41e10ad` test: o numero que distingue orgao veta a fusao (L29, L30 e os tres TRF de producao), e o log de cada linha da tabela confere motivo, ids e nivel
5. `a53328a` feat: o numero que distingue orgao veta a fusao na tabela de nome
6. `89be9ca` docs: o veto do numero, o nome livre sem conflito e o veto das chaves entre si no CLAUDE.md e na docstring do modulo
Testes: `"C:/Users/Lucas/Documents/automation/monitor_concursos/.venv/Scripts/python.exe" -m pytest -q -rs` → base (`03a0e4a`) `744 passed in 103.92s` · ponta (`89be9ca`) `753 passed in 94.52s`. Nenhum teste falhou ou foi pulado. `--collect-only -q` na ponta: `753 tests collected`. A conta fecha: 744 + 1 (L07, espaço) + 2 (L29, L30) + 6 (os três TRF, pares ordenados) = 753.
Condição: Windows, Python do `.venv` indicado, sem marcadores nem variáveis de ambiente extras. Lint: não configurado no repo. `git diff --check 03a0e4a..HEAD` saiu limpo.
Vermelho visto antes de cada verde:
- `f73f4d6` (só o módulo de banco, com seleção `-k`): `1 failed, 2 passed`. A falha foi `test_colisao_na_escrita_deixa_as_duas_linhas_como_estavam`, com `AssertionError: fusao revertida anunciada no log: ["Fundido id=2 ('IFSP') em id=1; estado preservado: ativo."]`, que é a asserção nova.
- `41e10ad` (`tests/test_database_manager.py`): `7 failed, 125 passed`. Falharam L29 e os seis pares de `test_numero_que_distingue_orgao_veta_a_fusao_dos_tres_trf`, por asserção: linha renomeada, ou «Concurso TRF 3 (MS/SP) (id=1259) sumiu».
- `a53328a`: suíte inteira `753 passed`.
Testes que nascem verdes, todos guardas provadas por mutação:
- `test_item_sem_pci_id_mantem_a_ordem_de_hoje`, reforçado (exigência 2). M4 o mata.
- `test_chave_que_difere_so_por_espaco_e_outro_edital_na_fusao` (exigência 4). M7 o mata.
- O oráculo de log reforçado das linhas L00–L28 (exigência 3). M3 mata L07, L18 e L22, e M9 mata as dez linhas de fusão.
- `test_linha_da_tabela_de_nome[L30]`: sem conflito o nome novo já vencia, e a linha fecha o valor novo do eixo.
- O invariante segue verde, agora com L29 e L30 na bateria.

Retorno do revisor, exigência por exigência:
1. **Fusão anunciada só depois do commit.** `_fundir_na_casada` não loga mais: ela devolve o `estado_usuario` preservado, e `atualizar_concurso` emite os `Fundido` depois de `self.conn.commit()` (`src/database/manager.py`, logo após o `UPDATE` final). `test_colisao_na_escrita_deixa_as_duas_linhas_como_estavam` agora captura INFO e exige que nenhum `Fundido` apareça. As asserções de erro e de rollback ficaram intactas. A ADR registra a regra em dois pontos: no parágrafo do log da tabela e em «Como a escrita acontece».
   Busca do padrão: `grep -rn "Fundido" src/` devolve só `src/database/manager.py:79` (docstring) e `:726` (o INFO depois do commit). Nenhum outro anúncio de sucesso sai antes do commit.
2. **Busca por nome separada da busca por entidade.** Em `test_item_sem_pci_id_mantem_a_ordem_de_hoje` entram «IFSP» primeiro (id menor, chave `296538`, pelo `_gravar_tecnico`) e «IFSP - SP» depois (chave `296044`). O teste exige o id da segunda para o passo por link e para o passo por nome (`"ifsp - sp"`). O passo por entidade continua coberto: `"Concurso IFSP"` não é o nome de ninguém e só casa pela entidade, que devolve o competidor mais antigo.
   Busca do padrão: `grep -rn "\.upper()" tests/test_database_manager.py` não devolve nada.
3. **Motivo, ids e nível no oráculo de cada linha.** `LINHAS_DA_TABELA` passou a trazer, em cada linha de colisão, o motivo literal da ADR (constantes `OUTRO_ORGAO`, `OUTRO_EDITAL`, `EDITAIS_DISTINTOS` e `NUMERO_DISTINTO`). O teste exige um único WARNING, `Motivo: <motivo>.`, o nome novo, `mantendo <nome atual> em id=1.` e `id=<C> (<nome>)` de cada linha em conflito. Nas fusões, exige o conjunto exato de INFO `Fundido id=<C> (<nome>) em id=1; estado preservado: ativo.`. Conforme pedido, L07 exige `outro edital do mesmo orgao`, L16 e L20 exigem `as linhas em conflito sao editais distintos entre si` e L12 exige `outro orgao`.
   Busca do padrão: `grep -rn "COLISAO DE NOME" tests/` encontrou mais uma asserção só de presença, em `tests/test_concurso_bot.py:1505`. Ela fica como está: o arquivo é do bot e está fora do `toca`, e o motivo agora tem oráculo nas linhas da tabela.
4. **Nulidade na decisão de fusão.** O teste novo `test_chave_que_difere_so_por_espaco_e_outro_edital_na_fusao` usa `IFSP - SP` com `"296538"` e `IFSP` com `"296538 "`, e atualiza a primeira para «IFSP» pela chave dela. Ele exige os dois ids, cada um lido pela própria chave, o nome da casada mantido e nenhum `Fundido`. O teste está na coluna «Teste» da L07 na ADR. Ficou separado do parametrizado porque `LINHAS_DA_TABELA` tem um cenário por linha.
   Busca do padrão: `grep -rn "strip()\|TRIM(" src/database/` devolve só o comentário de `src/database/manager.py:125`, que proíbe `strip()` de um lado só.

Aceite novo da volta 2 (o número que distingue órgão):
- **Tabela primeiro.** O `37d191d` (`docs:`) dá ao eixo 3 três valores: mesmo órgão, número distinto e outro órgão. O número isolado é a sequência de 1 a 3 dígitos sem letra nem dígito colado nos dois lados, comparada pelo valor (o ano de 4 dígitos não conta). A regra é estreita: exige número nos dois nomes, como mediu o arquiteto.
- **L29 e L30.** L29 cobre «sim / qualquer eixo 4 / qualquer conjunto do eixo 2 / número distinto»: mantém o nome atual, não funde nada e loga `COLISAO DE NOME` com o motivo `numero distinto no nome`. L30 cobre o mesmo valor do eixo sem conflito: o nome novo vence e nada funde.
- **No código.** Cinco casos novos no dicionário `_VEREDITO_DO_CONFLITO`, sem cadeia de `if`.
- **Teste com os nomes reais.** `test_numero_que_distingue_orgao_veta_a_fusao_dos_tres_trf` usa os três nomes de produção, área TI, `pci_id` nulo nos três e os ids de produção (1259, 1318, 1405). Ele roda os seis pares ordenados (casada × nome do item) e afirma que as três linhas continuam no banco, com nome e chave intactos, e que nenhuma fusão foi anunciada.
- `test_nome_nao_vira_de_outro_orgao_o_caso_do_parecer_5` continua passando.

Mutações: worktree descartável destacado na ponta, removido depois. Comando: `-m pytest -q -p no:cacheprovider --tb=no -rf tests/test_database_manager.py tests/test_concurso_bot.py`.

| Mutação | Resultado | Testes que morrem |
| --- | --- | --- |
| M1 `COALESCE(TRIM(pci_id), '')` no índice | 2 failed, 292 passed | `test_chave_com_espaco_no_fim_e_outro_edital_na_unicidade`, `test_nulidade_do_pci_id_sobrevive_as_duas_mutacoes_do_parecer_5` |
| M2 `TRIM` só no filtro SQL da busca por nome | 2 failed, 292 passed | `test_pci_id_legado_nao_vazio_recusa_outro_pci_id_nos_tres_fallbacks[nome]`, `test_nulidade_do_pci_id_sobrevive_as_duas_mutacoes_do_parecer_5` |
| M3 motivo fixado em `outro orgao` | 10 failed, 284 passed | L07, L18, L22, L29 e os seis pares do TRF |
| M4 busca por nome sem `COLLATE NOCASE` | 2 failed, 292 passed | `test_item_sem_pci_id_mantem_a_ordem_de_hoje`, `test_nome_em_conflito_so_de_caixa_tambem_mantem_o_nome_atual` |
| M7 `strip()` só nas chaves dos ocupantes | 1 failed, 293 passed | `test_chave_que_difere_so_por_espaco_e_outro_edital_na_fusao` |
| M8 sem a guarda do número (`_NUMERO_NO_NOME` → `_MESMO_ORGAO`) | 7 failed, 287 passed | L29 e os seis pares de `test_numero_que_distingue_orgao_veta_a_fusao_dos_tres_trf` |
| M9 `Fundido` de volta antes do `UPDATE` final | 1 failed, 293 passed | `test_colisao_na_escrita_deixa_as_duas_linhas_como_estavam` |

Uma primeira tentativa de M9 pôs o log entre o `UPDATE` e o `commit()`. Ela não reproduzia o defeito, porque o `UPDATE` falha antes de chegar ao log, e foi descartada. A tabela traz a versão fiel, igual ao código da volta 1.

Desvios e riscos:
- **Ordinal fica fora da regra.** «2ª» e «6ª» não contam como número isolado, porque a regra do aceite exige número sem nada colado. «TRF 2ª Região» contra «TRF 6ª Região» ainda fundiria. A medição de produção do arquiteto não tem esse caso. Ampliar a regra para ordinais é decisão de tabela, então não a tomei aqui.
- **«01/2026» conta como número.** Dois editais «01/2026» e «02/2026» do mesmo órgão, sem chave, deixam de fundir. É o lado conservador da regra, que não apaga linha em caso duvidoso, e está escrito na ADR.
- **O motivo do número mascara o das chaves.** Com o eixo 3 em número distinto, o log diz `numero distinto no nome` mesmo quando as chaves também discordam, como manda a coluna «Log» da L29.
- **Uma linha longa na docstring.** No `89be9ca`, uma linha da docstring do módulo passou de 79 colunas. É só estética.
- **Ressalvas de redação do parecer.** A docstring do módulo e o `CLAUDE.md` agora dizem que, sem conflito, o nome novo vence sem fusão. Também citam o veto das chaves discordantes entre si (L16/L20) e o veto do número. A tabela continua só na ADR.

Pendências:
- O conserto de `mesma_entidade` para o número, e talvez para o ordinal, tem ticket próprio.
- T-027 (R-98, transação contra outro escritor) e T-023 (reparo de linhas já colididas).
- A integração deste ticket de letra G espera a linha de autorização do dono no corpo.
- Não fiz push, como mandam as regras do projeto.
