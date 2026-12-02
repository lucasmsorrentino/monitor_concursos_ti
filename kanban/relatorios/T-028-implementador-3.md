ENTREGUE
Esteira: implementador · opus (claude-opus-5-5) · nível G- · esforço high · 2026-12-01 19:27 → 2026-12-01 19:40 (14 min)
Resumo: Volta 3, restrita às três exigências do parecer 2. (1) Os números da guarda saem agora de `normalizar_nome(nome).split()`: são as palavras feitas só de dígitos, com 1 a 3 dígitos. O regex sobre o nome cru saiu, e com ele o defeito do `_`. A ADR-0005 passou a definir número isolado por essa normalização, num commit `docs:` antes do teste e do código. (2) A fronteira do commit está provada por um caso em que o próprio `commit()` falha depois de o `UPDATE` final passar. (3) Os dois limites da guarda numérica estão provados por mutação nos dois sentidos. A busca pelo mesmo padrão achou mais duas células da linha «número distinto» sem prova (`iguais` e `só C`) e uma que só se provava pelo motivo (`diferentes`). As três estão cobertas agora.
Arquivos: `docs/adr/0005-identidade-do-concurso.md`, `tests/test_database_manager.py`, `src/database/manager.py`, `CLAUDE.md`. Todos estão no «toca». Nesta volta não toquei nenhum arquivo fora dele.
Commits (sobre a ponta da volta 2, `89be9ca`):
1. `93f2ac4` docs: numero isolado se define pela mesma normalizacao da decisao de entidade, e a falha do proprio commit entra na regra do anuncio da fusao
2. `e743200` docs: o numero igual pelo valor continua fundindo, como prova da L03
3. `7c7eddf` test: o numero em qualquer separador veta a fusao, os dois limites da guarda numerica e a falha do proprio commit sem anuncio de fusao
4. `1bcf4fe` fix: os numeros da guarda saem da mesma normalizacao da decisao de entidade, e o sublinhado deixa de esconder o numero
5. `c92c0f9` docs: o numero isolado pela normalizacao da entidade e a falha do proprio commit no CLAUDE.md e na docstring do modulo
6. `bbaa59b` docs: a L29 se prova em cada relacao de chaves, nao so na chave do item
7. `f1e9d0d` test: o numero distinto veta a fusao em cada relacao de chaves do eixo 2
Testes: `"C:/Users/Lucas/Documents/automation/monitor_concursos/.venv/Scripts/python.exe" -m pytest -q -p no:cacheprovider` → base `89be9ca`: `753 passed in 97.03s` · ponta `f1e9d0d`: `769 passed in 78.90s` (com `-rs`: nenhum pulado). Coleta na ponta: `769 tests collected in 1.29s`. A conta fecha em 753 + 16 = 769: 5 separadores, 1 de chave só no item, 5 relações de chave, 2 de número num nome só, 2 de número igual e 1 de commit que falha. Medi no Windows, com a venv indicada, sem variáveis de ambiente extras e sem marcadores. Lint: não configurado. `git diff --check 89be9ca..HEAD` saiu limpo.

Vermelho do commit `7c7eddf`, medido antes do `fix:` com `pytest -q tests/test_database_manager.py -k "qualquer_separador or chave_so_no_item or um_nome_so or igual_pelo_valor or commit_que_falha"`: `1 failed, 10 passed`. Falhou `test_numero_em_qualquer_separador_veta_a_fusao[_]` com `AssertionError: 'Concurso TRF_2' sumiu` e com `Fundido id=2 ('Concurso TRF_2') em id=1` no log. É o defeito do parecer 2, reproduzido pela API pública.

Testes que nascem verdes (são guardas, cada uma provada por uma mutação que a mata, na tabela abaixo):
- `test_numero_em_qualquer_separador_veta_a_fusao[ , -, ., /]`: o regex antigo já reconhecia esses separadores. Só o `_` falhava.
- `test_numero_distinto_veta_a_fusao_com_chave_so_no_item` e `test_numero_distinto_veta_a_fusao_com_qualquer_chave[*]`: provam as células da linha «número distinto», que o código já tinha certas.
- `test_numero_em_um_nome_so_continua_fundindo[*]` e `test_numero_igual_pelo_valor_continua_fundindo[*]`: os limites de fusão que o código já respeitava.
- `test_commit_que_falha_nao_anuncia_a_fusao`: o log já saía depois do `commit()`, mas nenhum teste provava isso.

Exigências do parecer 2:
1. **O sublinhado como separador de número.** Não mexi na fronteira do regex, como a volta 3 pede. `_numeros_isolados` (`src/database/manager.py:179`) passou a ler `normalizar_nome(nome).split()` e fica com as palavras `isdigit()` de até 3 dígitos. O `import re`, que ficou sem uso, saiu. A ADR-0005 (eixo 3) define número isolado por essa normalização e lista as grafias `TRF 2`, `TRF_2`, `TRF-2`, `TRF.2`, `TRF/2` e `01/2026` (trazem número) e `TRF2`, `2a`, `2ª` e `2026` (não trazem). O teste `test_numero_em_qualquer_separador_veta_a_fusao` cobre os cinco separadores pela API pública. Ele exige os dois ids, os nomes e as chaves originais, um único WARNING `COLISAO DE NOME` com `Motivo: numero distinto no nome.` e `mantendo <nome atual> em id=1`, e nenhum `Fundido`. Também corrigi a explicação da causa, como pedia a seção Padrões do parecer: na ADR (L29), no comentário do eixo 3 e no CLAUDE.md, a causa é o `tokens_nome` descartar palavras com menos de dois caracteres, e não «só tokens de letras».
2. **A fronteira do commit.** `test_commit_que_falha_nao_anuncia_a_fusao` monta o cenário da L03: a grafia «IFSP» funde na linha casada. O teste liga `PRAGMA foreign_keys` na conexão e cria uma tabela com FK `DEFERRABLE INITIALLY DEFERRED`, mais um gatilho `AFTER UPDATE` que grava uma referência inválida. O `UPDATE` final passa e quem recusa é o próprio `commit()`. O teste exige o retorno `0`, um único ERROR `COLISAO DE IDENTIDADE` contendo `FOREIGN KEY constraint failed`, nenhum `Fundido` e as duas linhas como estavam (ids, nomes e status). Quando o anúncio vai para antes do `commit()` (mutação `log_antes_do_commit`), esse teste morre.
3. **Os dois limites da guarda.** Para o número num nome só, `test_numero_em_um_nome_so_continua_fundindo` cobre `Concurso TRF` contra `Concurso TRF 2` nos dois sentidos. Ele exige a linha casada com o nome novo, a ocupante fundida e o INFO `Fundido id=2 (...) em id=1; estado preservado: ativo.`. Para números distintos com chave só no item, `test_numero_distinto_veta_a_fusao_com_chave_so_no_item` exige o veto, os dois ids, o nome original, a chave `296538` na linha casada, a chave nula na ocupante e o WARNING com o motivo numérico. Acrescentei `test_numero_igual_pelo_valor_continua_fundindo` (`TRF 2` contra `Concurso TRF 2`, e `Concurso TRF_2` contra `Concurso TRF 2`) para provar o limite «número igual continua fundindo», que está no aceite da volta 3.

Busca do mesmo padrão no repo (comandos e saída):
- `grep -rnE '\(\?<!\\w\)|\(\?!\\w\)|\[0-9\]\{1,3\}' --include=*.py src config main.py scripts tests` → nenhuma linha. Não sobrou outro regex de número sobre nome cru.
- `grep -rn "Fundido" --include=*.py src` → `src/database/manager.py:80` (docstring) e `:732`, o único anúncio, que fica depois do `commit()`.
- `grep -rn "_numeros_isolados\|_NUMERO_NO_NOME" --include=*.py src` → `:217`–`:221`, as cinco células da linha «número distinto». Mutei cada célula para `None` na ponta `c92c0f9`. Com `iguais` e `só C`, deu `143 passed`: o mesmo buraco que o revisor achou em `só k`. Com `diferentes` também deu `143 passed`: o veto continuava saindo pela regra das chaves distintas, mas com outro motivo. Para fechar isso, `test_numero_distinto_veta_a_fusao_com_qualquer_chave` cobre as cinco relações (o nome entrou primeiro na tabela, em `bbaa59b`). Na ponta, cada uma das cinco mutações mata pelo menos um teste nomeado (tabela abaixo).

Prova por mutação. Rodei cada mutação num worktree descartável destacado da ponta, depois removido. O comando foi `pytest -q -p no:cacheprovider --tb=no -rf tests/test_database_manager.py`. As oito primeiras rodaram sobre `1bcf4fe`/`c92c0f9` (143 testes no módulo) e as cinco de célula sobre `f1e9d0d` (148).

| Mutação | Saída | Teste nomeado que morre |
| --- | --- | --- |
| Volta ao regex do nome cru `(?<!\w)[0-9]{1,3}(?!\w)` | `1 failed, 142 passed` | `test_numero_em_qualquer_separador_veta_a_fusao[_]` |
| Guarda retirada (`if False`) | `13 failed, 130 passed` | L29, os seis pares dos TRF, os cinco separadores e a chave só no item |
| Veta com número num lado só (`numeros_novo != numeros_atual`) | `2 failed, 141 passed` | `test_numero_em_um_nome_so_continua_fundindo[ambos]` |
| Veta com número igual (`numeros_novo and numeros_atual`) | `2 failed, 141 passed` | `test_numero_igual_pelo_valor_continua_fundindo[ambos]` |
| `Fundido` antes do `commit()` | `1 failed, 142 passed` | `test_commit_que_falha_nao_anuncia_a_fusao` |
| Índice `COALESCE(TRIM(pci_id), '')` | `2 failed, 141 passed` | `test_nulidade_do_pci_id_sobrevive_as_duas_mutacoes_do_parecer_5`, `test_chave_com_espaco_no_fim_e_outro_edital_na_unicidade` |
| `TRIM` só no filtro da busca por nome | `2 failed, 141 passed` | `test_nulidade_do_pci_id_sobrevive_as_duas_mutacoes_do_parecer_5`, `test_pci_id_legado_nao_vazio_recusa_outro_pci_id_nos_tres_fallbacks[nome]` |
| Célula `(nulas, número distinto)` → funde | `13 failed, 135 passed` | L29, os TRF, os separadores, `..._com_qualquer_chave[nulas]` |
| Célula `(iguais, número distinto)` → funde | `1 failed, 147 passed` | `test_numero_distinto_veta_a_fusao_com_qualquer_chave[iguais]` |
| Célula `(só C, número distinto)` → funde | `1 failed, 147 passed` | `test_numero_distinto_veta_a_fusao_com_qualquer_chave[so_conflito]` |
| Célula `(só k, número distinto)` → funde | `2 failed, 146 passed` | `test_numero_distinto_veta_a_fusao_com_chave_so_no_item`, `..._com_qualquer_chave[so_item]` |
| Célula `(diferentes, número distinto)` → funde | `1 failed, 147 passed` | `test_numero_distinto_veta_a_fusao_com_qualquer_chave[diferentes]` |

Desvios e riscos:
- **O exemplo «`02` e `2` são o mesmo número» não se alcança por fusão.** Escrevi um caso `Concurso TRF 02` contra `Concurso TRF 2` como prova de «número igual pelo valor». Ele falhou antes do `fix:`, mas não pela guarda: `mesma_entidade` devolve `False`, porque o token `02` tem dois caracteres e entra nos tokens, enquanto o `2` some. O caso cai em «outro órgão» (L08). Pela tabela, o esperado do teste estava errado, então troquei o par por `TRF 2` contra `Concurso TRF 2` antes de comitar o `test:`. A comparação pelo valor continua na definição da ADR e no código, mas hoje nenhum par que `mesma_entidade` chama de mesmo órgão a exercita. É inócua, e cabe ao T-035 (conserto da heurística) revisitá-la.
- **Commits `docs:` e `test:` depois do `fix:`.** O par `bbaa59b`/`f1e9d0d` (as cinco relações de chave) veio da busca do mesmo padrão, depois do `fix:`. É uma fatia só de guarda: o teste nasce verde, sem `feat:`, e o nome dele entrou na tabela antes do teste.
- O teste do commit que falha liga `PRAGMA foreign_keys` e cria uma tabela auxiliar no banco temporário, pela conexão do manager. O banco é a fronteira, e nada do projeto fica dublado.
- A docstring do módulo (`src/database/manager.py`) mudou num commit `docs:` (`c92c0f9`). O comentário do eixo 3 mudou junto com o código, no `fix:`, porque explica a função reescrita.

Pendências: o T-035 conserta a heurística `mesma_entidade`, inclusive o filtro de menos de dois caracteres e a consequência sobre o `02`. O T-023 repara as linhas que já colidiram e o T-027 cuida da concorrência. Para integrar, o ticket de letra G ainda precisa da autorização escrita do dono.
