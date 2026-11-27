ENTREGUE
Esteira: implementador · glm (zai-coding-plan/glm-5.4) · nível M- · esforço padrão · 2026-11-26 21:21 → 2026-11-26 22:03 (42 min)
Resumo: Segunda volta do T-026, as duas exigências do revisor atendidas em commits novos, cada uma com seu par vermelho → verde. (1) O sinal do alerta só recebe a escrita que o próprio erro acusa como `UNIQUE constraint failed`; a linha de log do R-86 continua igual para todo `IntegrityError`, como o arquiteto fechou. (2) O alerta de colisão sai também quando a rodada morre por excecao depois da colisao, logo depois do alerta de excecao (texto e limite diário intactos), e essa chamada nao derruba a rodada. Cinco testes novos, todos vistos vermelhos antes.
Arquivos: dentro do `toca`: `src/database/manager.py`, `src/core/bot.py`, `tests/test_concurso_bot.py`, `tests/test_database_manager.py`. **Fora do `toca`: `CLAUDE.md`** (duas cláusulas, linhas 74 e 180): é o documento que descreve para os agentes a cadeia de alertas do fim de rodada e o que entra em `colisoes_de_identidade`; sem as cláusulas ele descreve o comportamento de antes desta rodada. Já declarado no `fora_do_toca` do ticket e aceito na volta 1. `README.md` e `docs/adr/0005` nao foram tocados nesta volta: as frases deles continuam verdadeiras (o README nem menciona o alerta de excecao).
Commits: `5a36133` test: so a escrita recusada por unicidade entra no alerta de colisao · `74de8e6` fix: so a escrita recusada por unicidade entra no alerta de colisao · `3aef8f4` test: a colisao de identidade avisa mesmo quando a rodada morre por excecao · `796eba0` test: o alerta de colisao que falha na rodada interrompida e lido pela tentativa no Telegram · `dfdc005` fix: a colisao de identidade avisa mesmo quando a rodada morre por excecao · `0c8b871` docs: o alerta de colisao so na recusa por unicidade e tambem na rodada interrompida, nas docstrings e no CLAUDE.md · `b2186da` docs: o comentario do log nomeado diz que ele cobre todo erro de integridade
Testes: `"C:/Users/Lucas/Documents/automation/monitor_concursos/.venv/Scripts/python.exe" -m pytest -q -rs` → base 643 passed / 0 failed (0 skipped, `7bb68ac`) · ponta 648 passed / 0 failed (0 skipped, `b2186da`)
Testes que nascem verdes: nenhum. Os cinco novos nasceram vermelhos por asserção (detalhe abaixo). Um deles foi corrigido depois de o código existir: ver «Desvios» item 1.
Desvios e riscos: teste corrigido depois do código (item 1); dois commits `docs:` (item 2); o log do R-86 nomeia como colisao um erro que pode nao ser (item 3, de propósito); critério por texto de mensagem (item 4); ordem dos alertas na rodada interrompida é escolha minha (item 5). O mesmo formato da exigência 2 existe em outros sinais da rodada e ficou sem mexer: pergunta ao arquiteto em «Pendências».
Pendências: decisão sobre os sinais da LLM, degradado e fonte doente em rodada interrompida; decisão sobre reword do log do R-86; frase defasada da SPEC-003 (do dono da spec); T-023, T-024 e T-028 nos tickets próprios.

---

## Exigências do revisor

### 1. Causa errada — todo `IntegrityError` virava colisao

**O que fiz.** Em `src/database/manager.py`, o `except sqlite3.IntegrityError` (`:629`) continua igual no rollback, no log e no `return 0`. Só a entrada na lista ficou seletiva (`:644`):

```python
if str(e).startswith(_MENSAGEM_DE_UNICIDADE):
    self.colisoes_de_identidade.append(...)
```

com `_MENSAGEM_DE_UNICIDADE = "UNIQUE constraint failed"` (`:101`). O `except` nao foi estreitado e a linha de log nao mudou um byte.

**Por que a mensagem, e nao `sqlite_errorcode`.** O arquiteto pediu a evidência que o próprio erro carrega. Havia duas; medi as duas (Python 3.12.9, SQLite 3.45.3 do `.venv`):

| Escrita recusada por | mensagem | código |
|---|---|---|
| índice único `idx_editais_identidade` | `UNIQUE constraint failed: index 'idx_editais_identidade'` | `SQLITE_CONSTRAINT_UNIQUE` (2067) |
| chave primária (rowid repetido) | `UNIQUE constraint failed: pk.id` | `SQLITE_CONSTRAINT_PRIMARYKEY` (1555) |
| NOT NULL | `NOT NULL constraint failed: editais.status` | `SQLITE_CONSTRAINT_NOTNULL` (1299) |
| CHECK | `CHECK constraint failed: ...` | `SQLITE_CONSTRAINT_CHECK` (275) |
| tipo errado | `datatype mismatch` | `SQLITE_MISMATCH` (20) |
| gatilho `RAISE(ABORT, ...)` | o texto do gatilho | `SQLITE_CONSTRAINT_TRIGGER` (1811) |

- O código só existe a partir do Python 3.11 (`sqlite_errorcode`, `sqlite_errorname` e as constantes `sqlite3.SQLITE_*`). O README declara **Python 3.10+** (`README.md:3`); nao achei no repo a versao do notebook de produção. Em 3.10 o atributo levantaria `AttributeError` dentro do `except`, ou, com `getattr`, uma colisao real nunca alertaria, sem nenhum teste no `.venv` 3.12 perceber. Colisao que nao alerta é exatamente o defeito que o ticket existe para matar. Evidência: medi o atributo em erro real no 3.11.4, 3.12.9 e 3.14.7 desta máquina; a ausência no 3.10 vem da documentação do módulo («new in version 3.11»), de memória, porque nao há 3.10 instalado aqui.
- O código `..._UNIQUE` nao cobre a chave primária, que também é violação de unicidade; a mensagem cobre as duas.
- A mensagem sai da biblioteca C do SQLite, que nao a traduz. Medi a mesma mensagem no SQLite 3.42.0 (Python 3.11), 3.45.3 (`.venv`) e 3.50.4 (Python 3.14). De memória o formato é o mesmo desde as versões 3.7/3.8 (2013); isso nao conferi.

**Testes.**
- `tests/test_concurso_bot.py:1419` `test_erro_de_integridade_sem_unicidade_nao_vira_alerta_de_colisao` — pela entrada `executar`, com um gatilho real `RAISE(ABORT, 'falha de validacao')` (a reprodução do revisor). Nao sai alerta de colisao; a linha de log do R-86 sai, como em todo erro de integridade.
- `tests/test_database_manager.py:1015` `test_so_a_recusa_por_unicidade_entra_na_lista_do_alerta` — pela interface pública `atualizar_concurso`: uma escrita bate na unicidade de verdade (gatilho do outro escritor), outra falha por NOT NULL de verdade. As duas devolvem `0` e saem no log nomeado; a lista só recebe a primeira. Literal escrito à mao.

O caso real de unicidade está mantido: os seis testes de rodada da volta 1 e os dois do T-020 continuam iguais e verdes.

### 2. Colisao perdida em rodada interrompida

**O que fiz.** Em `src/core/bot.py`, o bloco `except Exception` do `executar` chama, depois do alerta de excecao, o método novo `_alertar_colisoes_da_rodada_interrompida` (`:339`, `:856`). Ele chama o mesmo `_alertar_colisoes_de_identidade` do fim normal, então sai pelo mesmo `_alerta_uma_vez_por_dia`, com a mesma chave `colisao_de_identidade`, por área.

- Alerta de excecao: mesma chamada, mesmo texto, mesma chave `"excecao"` (`:333-338`). Nada mudou nele.
- Rodada que termina normal: linhas `:320-325` intocadas, mesma ordem.
- A excecao nao é engolida: `self.falhou = True`, o log com `exc_info=True` e o alerta continuam como estavam.
- A chamada nova nunca levanta: se o envio do alerta de colisao falhar, a falha vai para o log como erro. Motivo: `MultiAreaRunner.executar` (`src/core/multi_area_runner.py:32-36`) roda as áreas em sequência sem isolar uma da outra; uma excecao dentro do `except` do bot derrubaria as áreas seguintes.

**Testes** (todos pela entrada `executar`, colisao real pelo gatilho do outro escritor, falha na fronteira seguinte, a lista nacional do PCI):
- `:1293` `test_colisao_de_identidade_avisa_mesmo_em_rodada_interrompida` — saem os dois alertas, na ordem excecao → colisao; o de colisao nomeia `• TI · Prefeitura de Gaspar - SC · pci_id 296001`; o de excecao é igual ao literal `ALERTA_DE_EXCECAO` (`:887`); `bot.falhou is True`.
- `:1322` `test_alertas_da_rodada_interrompida_saem_uma_vez_por_dia` — três rodadas interrompidas, cada uma com um concurso novo colidindo: dois alertas no dia, dois de novo no dia seguinte.
- `:1360` `test_alerta_de_colisao_que_falha_nao_derruba_o_fim_da_rodada` — o dublê do Telegram entrega o alerta de excecao e cai no de colisao: `executar` retorna, a primeira tentativa no Telegram é o alerta de excecao, e a queda do segundo vai para o log.

## Prova

Condição: `.venv` do repositório (Python 3.12.9, SQLite 3.45.3), sem variável de ambiente nem marcador; o `pytest.ini` já soma `-ra --strict-markers --tb=short`. Lint: nao configurado.

| Commit | Resultado |
|---|---|
| base `7bb68ac` | `643 passed in 65.36s` |
| `5a36133` (test, fatia 1) | `2 failed, 643 passed` — `test_concurso_bot.py:1312` (o alerta saiu para `falha de validacao`) e `test_database_manager.py:1064` (o NOT NULL entrou na lista) |
| `74de8e6` (fix, fatia 1) | `645 passed` |
| `3aef8f4` (test, fatia 2) | `3 failed, 645 passed` — `test_concurso_bot.py:1314`, `:1343`, `:1383`, por asserção |
| `796eba0` (correcao do teste) | medido com o `fix:` fora da árvore: `-k "rodada_interrompida or derruba_o_fim"` → `3 failed, 645 deselected`; `:1314`, `:1343`, `:1385` («o alerta de colisao nem chegou a ser tentado») |
| `dfdc005` (fix, fatia 2) | `648 passed` |
| `0c8b871`, `b2186da` (docs) | `648 passed` |

Ponta `b2186da`: `pytest -q -rs` → `648 passed in 158.34s`, nenhuma linha de pulado; `pytest --collect-only -q` → `648 tests collected`. 643 + 5 novos = 648. Nenhum `push`, como manda a regra do projeto.

**Mutações**, todas descartadas (árvore limpa e base verde de novo depois de cada uma).

Fatia 1, sobre `74de8e6`, seleção `tests/test_concurso_bot.py tests/test_database_manager.py -k "colisao or recusa_por_unicidade or integridade_sem_unicidade"`, base `13 passed`:

| Mutante | `git diff --numstat` | Resultado |
|---|---|---|
| A: classificador sempre falso | `1 1` | `7 failed, 6 passed` (medido antes de comitar o `fix:`, com a mutação sobre o código novo) |
| B: classificador sempre verdadeiro | `1 1` | `2 failed, 11 passed` |
| C: conserto errado, o erro sem unicidade perde o log do R-86 | `1 1` | `2 failed, 11 passed` |
| D: critério alargado para `constraint failed` | `1 1` | `7 failed, 6 passed` |

Fatia 2, sobre `dfdc005`, seleção `tests/test_concurso_bot.py -k "TestAlertaDeColisaoDeIdentidade or TestFalhaPropaga"`, base `18 passed`:

| Mutante | `git diff --numstat` | Resultado |
|---|---|---|
| E: tira a chamada do fim por excecao | `0 1` | `3 failed, 15 passed` |
| F: colisao antes do alerta de excecao | `1 1` | `3 failed, 15 passed` |
| G: limite diário nao vale na rodada interrompida | `1 2` | `1 failed, 17 passed` |
| H: sem isolamento, a excecao passa adiante | `1 9` | `1 failed, 17 passed` |
| I: excecao engolida (`falhou = False`) | `1 1` | `3 failed, 15 passed` |
| J: texto do alerta de excecao mudado | `1 1` | `3 failed, 15 passed` |

F e H precisei refazer: na primeira tentativa F tinha sido montado em dois passos com o arquivo restaurado entre eles, e H deixou um `except` órfao (deu `1 error`, que é coleta, nao teste vermelho). Os números acima são da segunda rodada, com o módulo compilando.

## O mesmo padrão no repo

### Exigência 1 — classe de erro mais larga que a causa

```
$ git grep -n -E "IntegrityError|except sqlite3\." -- "*.py"
src/database/manager.py:76:O log nomeado sai para todo `sqlite3.IntegrityError`, que o SQLite levanta
src/database/manager.py:97:# identidade das outras causas que chegam na mesma `sqlite3.IntegrityError`
src/database/manager.py:242:        except sqlite3.Error as e:
src/database/manager.py:563:                outro `sqlite3.IntegrityError` (NOT NULL, CHECK, gatilho) sai
src/database/manager.py:629:        except sqlite3.IntegrityError as e:
src/database/manager.py:642:            # O log acima cobre todo IntegrityError; o alerta so a recusa por
src/database/manager.py:649:        except sqlite3.Error as e:
src/database/manager.py:721:        except sqlite3.Error as e:
tests/test_concurso_bot.py:960:    O `RAISE(ABORT, ...)` chega ao Python como `sqlite3.IntegrityError`, a
tests/test_concurso_bot.py:1422:        """Guarda: `IntegrityError` que nao e de unicidade e outra causa.
tests/test_database_manager.py:1018:        Duas escritas falham com `sqlite3.IntegrityError`, as duas do SQLite
```

(As linhas 76, 97, 563, 642 e as de `tests/` sao minhas. No `7bb68ac` o único `except sqlite3.IntegrityError` do repo já era o `:614`, hoje `:629`.)

- **Nenhuma outra ocorrência.** Os três `except sqlite3.Error` (`:242`, `:649`, `:721`) sao genéricos: fazem rollback e logam «Erro ...», sem afirmar causa.
- Consequência do critério por mensagem: o teste do T-020 `test_colisao_na_escrita_deixa_as_duas_linhas_como_estavam` (`:976`) simula a colisao com um gatilho cujo texto começa por `UNIQUE constraint failed` (`tests/test_database_manager.py:996`). Pela mensagem ele conta como colisao, que é a intencao do teste; ele só afirma log, retorno e estado do banco, e segue verde.
- O repo já classifica excecao larga pela evidência em outro lugar, do mesmo jeito: `_e_falha_de_credencial(e)` e `_instante_de_volta_da_cota(e)` em `src/intelligence/langchain_unit.py:433-441`. Os handlers de `json.JSONDecodeError` e `subprocess.TimeoutExpired` sao a própria classe da causa.

### Exigência 2 — sinal da rodada que só chega ao alerta no fim normal

```
$ git grep -n -E "self\._(mensagem_final|alertar_colisoes_de_identidade|alertar_colisoes_da_rodada_interrompida|alertar_fontes_doentes|enviar_resumo_semanal)\(|except Exception" -- src/core/bot.py
src/core/bot.py:282:                except Exception as e:
src/core/bot.py:320:            alertou_agregado = self._mensagem_final(
src/core/bot.py:323:            self._alertar_colisoes_de_identidade()
src/core/bot.py:324:            self._alertar_fontes_doentes(diagnosticos, silenciar=alertou_agregado)
src/core/bot.py:325:            self._enviar_resumo_semanal()
src/core/bot.py:328:        except Exception as e:
src/core/bot.py:339:            self._alertar_colisoes_da_rodada_interrompida()
src/core/bot.py:870:            self._alertar_colisoes_de_identidade()
src/core/bot.py:871:        except Exception as e:
src/core/bot.py:983:        except Exception as e:
src/core/bot.py:1278:        except Exception as e:
src/core/bot.py:1332:        except Exception:

$ git grep -n -E "except (Exception|BaseException)" -- "src/*.py" main.py
main.py:183:    except Exception as e:
src/core/bot.py:282:                except Exception as e:
src/core/bot.py:328:        except Exception as e:
src/core/bot.py:871:        except Exception as e:
src/core/bot.py:983:        except Exception as e:
src/core/bot.py:1278:        except Exception as e:
src/core/bot.py:1332:        except Exception:
src/intelligence/langchain_unit.py:433:            except Exception as e:
src/notifiers/telegram.py:107:            except Exception as e:
src/notifiers/telegram.py:142:        except Exception:
src/notifiers/telegram_callbacks.py:68:        except Exception as e:
src/notifiers/telegram_callbacks.py:83:                except Exception as e:
src/notifiers/telegram_callbacks.py:121:            except Exception as e:
src/notifiers/telegram_callbacks.py:139:            except Exception as e:
src/notifiers/telegram_callbacks.py:181:        except Exception as e:
src/notifiers/telegram_callbacks.py:190:        except Exception as e:
src/scrapers/base_scraper.py:55:            except Exception as e:
src/scrapers/pci_mcp_scraper.py:87:            except Exception as e:
src/scrapers/pci_mcp_scraper.py:153:            except Exception as e:
```

(Saídas literais, colhidas na ponta `b2186da`.)

- **Achado, mesmo formato, nao mexido.** Tudo o que a rodada acumula antes do `except` é lido só dentro do `try`, depois das fontes:
  - `self.ai.falha_autenticacao` e `self.ai.cota_volta_em` (nascem em `src/intelligence/langchain_unit.py:435,441`), lidos só em `_mensagem_final` (`:320`). **Reproduzido**, com um teste descartável pela entrada `executar` (apagado em seguida, fora de qualquer commit; `4 passed`): a LLM recusa a credencial na fase do Gran e a lista nacional derruba a rodada depois → uma mensagem só, o «Falha na varredura» genérico, com `bot.falhou is True`; o alerta «IA sem acesso» nao sai. No controle, mesma rodada sem a queda da lista, sai uma mensagem e é a que nomeia a causa. Igual com a cota: «Cota da IA esgotada» some quando a rodada morre depois. Se a causa da excecao for persistente, o alerta que nomeia a causa nunca vem.
  - `diagnosticos` (fonte doente, `:324`) e `erros_extracao` (degradado, `:320`): mesmo formato, por leitura do código; esses dois nao reproduzi.
  - `_enviar_resumo_semanal` (`:325`) nao se perde: o marcador só é gravado depois da entrega.
  - Os demais `except Exception` do repo (li todos os da lista acima) sao por chamada: envio e retry do Telegram, processamento de um clique, leitura e gravação do offset, requisição HTTP, cada termo do MCP, cada chamada da LLM. Nenhum acumula sinal de rodada para relatar no fim.
- Por que nao consertei: muda o fluxo de outros alertas, fora do aceite deste ticket, e a decisao do arquiteto limitou a exigência 2 ao alerta de colisao. Decisao de escopo, nao minha.

## Desvios e riscos (o que o revisor deve olhar)

1. **Teste corrigido depois do código.** A primeira versao do teste de isolamento (`3aef8f4`) afirmava que só o alerta de excecao aparecia entre as chamadas ao Telegram. Com `side_effect` que levanta, o `MagicMock` ainda registra a chamada em `call_args_list`; com o `fix:` no lugar a suíte deu `1 failed, 647 passed`. Corrigi em `796eba0` (ordem das tentativas na fronteira mais o log), medi o vermelho de novo sem o `fix:` e só então comitei o `fix:`. O comportamento exigido já estava coberto desde `3aef8f4`; o que mudou foi como o teste lê o dublê. Vai para a retro.
2. **Dois commits `docs:`.** O segundo (`b2186da`) é só comentário: o texto antigo logo acima da linha de log dizia que toda escrita que chega ali «bateu na unicidade», e com a fronteira decidida isso deixou de ser exato.
3. **O log do R-86 diz `COLISAO DE IDENTIDADE` para erro que pode nao ser colisao** (NOT NULL, CHECK, gatilho). Está como o arquiteto fechou, de propósito, e os dois testes novos fixam isso. Se abrir ticket para rewordar aquele log, as asserções a atualizar sao `tests/test_concurso_bot.py:1419` e `tests/test_database_manager.py:1015`. Registro porque o arquiteto pediu que fosse escrito aqui.
4. **Critério por texto de mensagem.** Depende do SQLite manter `UNIQUE constraint failed` em inglês. Dois limites conhecidos: um gatilho cujo `RAISE(ABORT, ...)` comece com esse prefixo contaria como colisao (nao há gatilho no schema de produção); um segundo índice único em `editais`, se algum dia existir, também entraria como colisao de identidade (hoje a única outra unicidade é a chave primária, inalcançável por `atualizar_concurso`).
5. **Ordem na rodada interrompida é escolha minha** (excecao primeiro, colisao depois); o arquiteto nao fixou. Motivo: o alerta de excecao é o que já existia e nao pode se perder, então vai primeiro; e é a manchete, a colisao é o detalhe. Está preso por `:1293` e `:1322`; se o arquiteto preferir invertido, é um commit.
6. Contagem por tentativa de escrita segue como estava, conforme a decisao do arquiteto. O card com id 0 depois de escrita falhada segue fora do ticket, como o revisor já anotou.
7. Nao há discordância entre spec e ticket que impeça o aceite. Uma observacao, sem edicao: a ADR-0005 (`:52-54`) diz que a escrita que «bate na unicidade» é logada com nome próprio; na prática o log cobre mais do que isso. O arquiteto sabe.

## Pendências

- **Ao arquiteto:** os sinais da LLM (credencial e cota, reproduzidos), degradado e fonte doente (por leitura) em rodada interrompida — achado acima — viram ticket, ou ficam como estão? Opções: (a) ticket próprio, mesmo molde desta exigência, um sinal por fatia; (b) aceitar, porque o alerta genérico de excecao já avisa que a rodada morreu e a causa nomeada chega na primeira rodada que termine normal. Recomendo (a) para credencial e cota: sao os dois alertas que trazem instrucao de conserto, e o caso em que nunca chegam é justamente o de causa persistente.
- **Ao arquiteto:** rewordar o log do R-86 para erro de integridade sem unicidade, ou manter (item 3).
- A frase histórica da SPEC-003 (`:160-161`) fica defasada depois da integração; é de quem cuida da spec. Nao toquei na spec.
- T-023 (reparar as linhas já colididas), T-024 (freio de renotificação) e T-028 (regra de nome) nos tickets próprios.
