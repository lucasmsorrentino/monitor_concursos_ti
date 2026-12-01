ENTREGUE
Esteira: implementador · opus (claude-opus-5-5) · nível G- · esforço high · 2026-12-01 16:25 → 2026-12-01 16:49 (25 min)
Resumo: A regra de nome e de fusao virou uma tabela de decisao enumerada na ADR-0005, com 29 linhas: o produto dos quatro eixos, mais a pre-condicao L00. Ela foi o primeiro commit do ticket, antes de qualquer teste. Cada linha tem um teste nomeado (`test_linha_da_tabela_de_nome[Lnn]`), e o invariante tem um teste de propriedade sobre a tabela e sobre 320 estados gerados. O `_resolver_nome_sem_colisao` (R-99) saiu. No lugar entraram um dicionario de casos (`_VEREDITO_DO_CONFLITO`), `_decidir_nome`, que nao escreve nada, e `_fundir_na_casada`. Nome e chave finais vao no mesmo UPDATE, depois do DELETE. As duas ressalvas do parecer 6 foram pagas, e as duas mutacoes da nulidade do parecer 5 morrem.

Arquivos:
- `docs/adr/0005-identidade-do-concurso.md`
- `tests/test_database_manager.py`
- `src/database/manager.py`
- `CLAUDE.md`
- `tests/test_concurso_bot.py` **(FORA do toca, ajuste pequeno; motivo em «Desvios», item 2)**

Commits (na ordem):
1. `a829301` docs: a regra de nome e de fusao como tabela de decisao enumerada na ADR-0005
2. `cca0084` test: a URL-indice do Gran com uma definicao so, e o passo por nome da ordem sem pci_id em ASCII
3. `87d0ae7` test: cada linha da tabela de nome e de fusao, o invariante e os defeitos da migracao
4. `4bc48b4` feat: o nome da linha casada segue a tabela de decisao, e a fusao volta onde a identidade ja dizia que e o mesmo concurso
5. `03a0e4a` docs: a regra de nome pela tabela da ADR-0005 no CLAUDE.md, na docstring do modulo e no comentario do indice

Testes: `"C:/Users/Lucas/Documents/automation/monitor_concursos/.venv/Scripts/python.exe" -m pytest -q`, Windows, sem marcadores, sem variaveis de ambiente extras.
- Base `37b20fd`: `706 passed in 66.69s`.
- `cca0084` (ressalvas), so o modulo do banco: `85 passed in 1.36s`.
- Vermelho `87d0ae7`: `21 failed, 723 passed in 65.42s`. As 21 falhas sao todas de asserção no corpo do código: nome que nao mudou, linha que nao sumiu, estado e fase nao herdados. Nenhuma é de coleta ou importação. Falharam L03, L04, L05, L06, L13, L14, L15, L17, L19, L21, `test_funde_todos_os_conflitos_nao_um_so`, `test_nome_e_chave_finais_no_mesmo_update`, os 7 casos de `test_fusao_preserva_o_estado_do_usuario_pela_prioridade` e os 2 de `test_fusao_guarda_a_fase_mais_avancada_e_completa_o_que_a_casada_nao_tem`.
- Ponta `03a0e4a`: `744 passed in 66.28s`. Com `-rs`: 0 pulados. `--collect-only -q`: `744 tests collected in 1.35s`.
- A conta fecha: 706 + 42 testes novos − 4 casos parametrizados removidos (Desvios, item 1) = 744. Os 42 novos sao 29 linhas da tabela, 1 invariante, 1 fusao de todos os conflitos, 1 nome e chave no mesmo UPDATE, 7 de estado, 2 de fase e 1 de nulidade.
- Lint: nao configurado no repo. `git diff --check 37b20fd..HEAD` saiu limpo.

Testes que nascem verdes (21 dos 42 novos, mais os ajustados):
- **19 linhas da tabela em que o nome atual fica:** L00, L01, L02, L07 a L12, L16, L18, L20 e L22 a L28. O R-99 ja mantinha o nome atual em todo conflito, entao essas linhas ja passavam. Valor provado por mutacao: M4 derruba L07 a L12, L16, L18, L20 e L22 a L28; M5 derruba L16 e L20; M8 derruba L08 a L11 e L23 a L26.
- **`test_invariante_nunca_devolve_nome_novo_com_conflito_nao_fundido`:** o R-99 cumpria o invariante de forma trivial, porque nunca trocava um nome ocupado. As mutacoes M3 (o primeiro defeito), M4 e M7 derrubam esse teste.
- **`test_nulidade_do_pci_id_sobrevive_as_duas_mutacoes_do_parecer_5`:** a nulidade nao mudou neste ticket. As mutacoes M1 e M2 derrubam o teste.
- **Commit `cca0084` (ressalvas):** e refatoracao de teste e fica verde por construcao. O que os testes afirmam nao mudou.
- **Testes de conflito de nome ajustados:** `test_nome_em_conflito_mantem_o_nome_atual_e_loga[mesmo_orgao|outro_orgao]`, `test_nome_em_conflito_so_de_caixa_tambem_mantem_o_nome_atual` e o teste do bot. Os tres continuam verdes, agora sobre o estado L07/L12, que a tabela mantem.

Prova por mutacao. Cada mutacao rodou numa worktree descartavel em HEAD, com o diff conferido (`git diff --stat`: uma linha por mutacao, duas na M6) e o comando `-m pytest -q -p no:cacheprovider --tb=no -rf tests/test_database_manager.py`. Todas as worktrees foram removidas depois.

| Mutacao | Resultado | Testes nomeados que morrem |
| --- | --- | --- |
| M1 indice `COALESCE(TRIM(pci_id), '')` (parecer 5) | 2 failed, 121 passed | `test_chave_com_espaco_no_fim_e_outro_edital_na_unicidade`, `test_nulidade_do_pci_id_sobrevive_as_duas_mutacoes_do_parecer_5` |
| M2 `TRIM` so no filtro SQL da busca por nome (parecer 5) | 2 failed, 121 passed | `test_pci_id_legado_nao_vazio_recusa_outro_pci_id_nos_tres_fallbacks[nome]`, `test_nulidade_do_pci_id_sobrevive_as_duas_mutacoes_do_parecer_5` |
| M3 funde so o primeiro conflito (defeito 1) | 11 failed | L13, L14, L15, L17, L19, L21, invariante, `test_funde_todos_os_conflitos_nao_um_so`, estado[ativo-estados_fundidas5], as 2 de fase |
| M4 nome novo vence mesmo sem fundir | 23 failed | L07 a L12, L16, L18, L20, L22 a L28, invariante, `test_nome_nao_vira_de_outro_orgao_o_caso_do_parecer_5`, `test_renomear_para_o_nome_do_outro_edital_nao_funde_as_linhas`, os 3 casos de `TestNomeConservador` e `test_update_por_link_nao_colide_com_nome_de_outra_linha` |
| M5 sem a checagem de chaves entre os conflitos | 2 failed | L16, L20 |
| M6 chave herdada gravada antes do nome (defeito 3) | 1 failed | `test_nome_e_chave_finais_no_mesmo_update` |
| M7 estado so da linha casada | 6 failed | invariante, `test_funde_todos_os_conflitos_nao_um_so`, `test_nome_e_chave_finais_no_mesmo_update`, 3 casos de estado |
| M8 outro orgao tratado como mesmo orgao | 9 failed | L08 a L11, L23 a L26, `test_update_por_link_nao_colide_com_nome_de_outra_linha` |
| M9 sem a fase mais avancada | 1 failed | fase[casada_sem_os_campos] |

Conferencia do aceite:
- **Tabela primeiro.** A tabela e o primeiro commit (`a829301`, `docs:`). Ela cobre o produto dos quatro eixos. Com o eixo 1 em «nao», os eixos 2 e 4 ficam sem valor, e as linhas L01 e L02 cobrem esse caso. Com «mais de uma» linha em conflito, a linha da tabela e escolhida pelo conjunto de valores do eixo 2, um conjunto fechado e enumerado em L13 a L28. Cada linha diz o nome final, o que funde (a linha casada sempre sobrevive), a chave final, o log e o teste.
- **Invariante:** teste de propriedade sobre as 29 linhas da tabela e sobre 320 estados gerados. Os estados gerados cobrem 0 a 3 conflitos, as chaves nenhuma, K1 e K2, os dois orgaos e quatro combinacoes de chave do item e da linha casada. O mesmo teste afirma dois corolarios: so some linha em conflito, e so quando o nome muda; e a estrela nunca some.
- **Preservacao na fusao:**
  - estado pela prioridade, sete casos com oraculo literal;
  - fase mais avancada;
  - prazo, link e fonte da linha casada ou, quando ela nao tem, da primeira fundida em ordem de `id`;
  - `pci_id` herdado pelo mesmo UPDATE do nome. Testado em L05, L15, L19 e em `test_nome_e_chave_finais_no_mesmo_update`, que tambem confere a estrela herdada da linha 3.
- **Mesmo UPDATE para nome e chave:** coberto pela mutacao M6.
- **Desempate por menor `id`:** `buscar_registro` nao foi tocado. A busca de conflitos usa `_DESEMPATE`.
- **Nulidade:** `_pci_id_ou_none` vale em toda chave da decisao. A prova por mutacao esta na tabela acima.
- **Ressalvas do parecer 6:** a URL-indice do Gran tem uma definicao so. O passo por nome usa `"IFSP - SP"`/`"ifsp - sp"`, em ASCII, e a entidade usa `"IFSP"`. As tres asserções de igualdade de `id` continuam as mesmas.
- **Nenhuma linha apagada fora da tabela:** o unico `DELETE` novo esta em `_fundir_na_casada`, chamado so quando a decisao manda fundir. Fora da tabela, o invariante gerado afirma que nao some linha nenhuma.
- **`test_nome_nao_vira_de_outro_orgao_o_caso_do_parecer_5`:** passa sem mudanca. Ele e a linha L12.
- **CLAUDE.md:** aponta para a tabela, sem copia-la.

Desvios e riscos:
1. **Testes do R-99 mudados: o revisor deve julgar.** O aceite diz «nenhum teste do T-020 afrouxado, renomeado ou apagado». O mesmo ticket manda substituir o R-99 pelo R-100 e exige `test_funde_todos_os_conflitos_nao_um_so`, que afirma o oposto do cenario `tres_grafias_sem_chave` de `test_nenhum_caminho_funde_ou_apaga_linha`. A SPEC-003, no R-99 (`docs/specs/SPEC-003-identidade-do-concurso-e-cota-da-llm.md:169`), diz que a regra vale «enquanto a regra de nome nao estiver escrita como tabela (R-100)». Pela hierarquia, venceu a spec. O que mudou:
   - **(a)** Sairam quatro casos parametrizados de `CENARIOS_SEM_FUSAO`: `duas_grafias_sem_chave`, `tres_grafias_sem_chave`, `casada_com_chave_e_grafia_sem_chave` e `casada_sem_chave_e_grafia_com_chave`. Pela tabela, eles sao L03, L13, L06 e L05, e fundem. Esse resultado esta provado por um teste por linha, com asserção mais forte. Um comentario no dicionario registra a troca. O nome da funcao e os outros dois casos ficaram.
   - **(b)** `test_nome_em_conflito_mantem_o_nome_atual_e_loga` e `test_nome_em_conflito_so_de_caixa_tambem_mantem_o_nome_atual` mantiveram nome, ids de parametrizacao e asserções. Mudaram so as chaves plantadas: agora discordam, estado L07/L12. Sem chave, o mesmo orgao passou a fundir (L03).
   - Nenhum teste de identidade, nulidade, desempate ou migracao foi tocado.
2. **Fora do `toca`:** `tests/test_concurso_bot.py::test_conflito_de_nome_resolvido_nao_vira_alerta_de_colisao`, que veio do T-026. Ele plantava duas grafias sem chave do mesmo orgao, que a tabela agora funde (L03). Nesse estado, o `COLISAO DE NOME` que o teste exige nao sai. Mudaram 2 linhas de dado, com chaves que discordam (L07), e a docstring. O que o teste afirma nao mudou. O ajuste entrou no commit `test:`, e o teste segue verde antes e depois do `feat:`.
3. **Interpretacao do eixo 2, para o revisor conferir na ADR.** O ticket diz «a chave da linha em conflito, contra a chave do item». A tabela compara com a **chave efetiva**: o `pci_id` do item ou, sem ele, o da linha casada, que e o que o `COALESCE` do UPDATE grava. Contra o `pci_id` cru do item, o caso do parecer 5 (item sem chave, linha casada com 296538, conflito com 296044) cairia em «so a linha em conflito tem chave» e fundiria dois editais. A justificativa esta na secao «Termos» da ADR. Nao contradiz a SPEC: o R-100 fala de tres eixos, e o ticket e a ADR refinam esses tres com o eixo 4.
4. **Decisoes de regra que a tabela tomou, e o revisor deve validar:**
   - outro orgao nunca funde, nem com chaves iguais (L09, L24);
   - linha sem chave do mesmo orgao herda a chave do conflito por fusao (L05, L15, L19), pela mesma logica da rechave do R-81;
   - nao ha fusao parcial: se uma linha em conflito barra, nenhuma funde (L16, L20, L22);
   - a linha casada sempre sobrevive, mesmo com `id` maior, como no `_fundir` antigo;
   - o nome igual ao atual, byte a byte, nao decide nada (L00): uma duplicata so de caixa ja existente fica onde esta.
5. **Risco de producao.** A fusao volta. Na primeira rodada depois do deploy, as duplicatas legadas do mesmo orgao que voltarem a receber nome novo serao fundidas. A linha fundida some, e os botoes de mensagens antigas que apontavam para o `id` dela param de funcionar: `atualizar_estado_usuario` passa a devolver False. O `_fundir` antigo fazia o mesmo. Nao medi quantas linhas de producao estao nesse estado, porque este papel nao acessa o notebook. Recomendo backup do banco antes do deploy.
6. **`test_busca_empatada_escolhe_a_linha_mais_antiga`:** o ticket diz que ele «ja existe no T-020». Ele existe com os nomes `test_busca_sem_chave_empatada_escolhe_a_linha_mais_antiga[link|nome|entidade]` e `test_busca_pelo_pci_id_empatada_escolhe_a_linha_mais_antiga`, e nao foi recriado. Os testes de empate passam sem mudanca.
7. **Porta G:** a integracao espera a linha de autorizacao do dono, com data, no corpo do ticket. Este papel nao a escreve.

Pendencias:
- `README.md:356`, fora do `toca`, ainda descreve `_fundir` e a migracao `v1 → v6`. Precisa de um ticket de higiene de documentos.
- A redacao da SPEC-003 continua dizendo que o R-99 vale «enquanto...». Com a tabela integrada, cabe ao arquiteto marcar o R-99 como substituido. O R-100 tambem fala de tres eixos, e a ADR usa quatro, com a chave efetiva.
- O T-027 (R-98, transacao e concorrencia) vem depois deste e envolve `_decidir_nome` + `_fundir_na_casada` + o UPDATE, que hoje ja rodam numa transacao implicita so, com rollback testado em `test_colisao_na_escrita_deixa_as_duas_linhas_como_estavam` (agora sobre uma fusao L03).
- Reparo das linhas ja colididas: continua no T-023.
