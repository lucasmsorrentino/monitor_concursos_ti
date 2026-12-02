APROVADO COM RESSALVAS
Esteira: revisor · codex-terra (gpt-6.1-terra) · nível M- · esforço medium · 2026-12-02 16:25 → 2026-12-02 16:29 (5 min)
Resumo: O mapa da N05 e as cinco ocorrências do erro nomeado foram corrigidos dentro do escopo. A suíte passou na base e na ponta; há ressalva de processo pela ordem dos commits.
Arquivos: docs/adr/0005-identidade-do-concurso.md; src/database/manager.py; tests/test_database_manager.py. Nenhum fora do toca.
Commits: 510523e fix: grafia do erro nomeado TRANSACAO JA ABERTA (era AJA); 51352b1 docs: ponteiro do teste da N05 e grafia do erro nomeado na ADR-0005.
Testes: "C:/Users/Lucas/Documents/automation/monitor_concursos/.venv/Scripts/python.exe" -m pytest -q → base 805 passed / 0 failed / 0 skipped (98,55 s); ponta 805 passed / 0 failed / 0 skipped (88,23 s). Ambiente herdado, sem marcadores ou variáveis adicionais definidos pelo revisor. Implementador afirmou 805 / 0 em ambas: confere. Testes novos: zero; conta fecha. Lint não configurado.
Testes que nascem verdes: nenhum teste novo.

Spec:
- ADR-0005:121 e :130 indicam o desconto de regiao e o teste pedido. tests/test_text_utils.py:128 afirma o par da R-105 (docs/specs/SPEC-003-identidade-do-concurso-e-cota-da-llm.md:284); src/utils/text.py:187 desconta TIPOS_ORGAO. O ponteiro anterior saiu da tabela. O diff confirma que as outras sete linhas do mapa não mudaram.
- O diff contém somente as cinco substituições da grafia e o ponteiro; a asserção existente em tests/test_database_manager.py:2476 apenas muda o literal. Dependências T-035, T-027 e T-029: git merge-base --is-ancestor para cada branch retornou 0.
- Busca git grep -c "AJA ABERTA" -- src tests docs: sem saída, exit 1. Busca git grep -c "TRANSACAO JA ABERTA" -- src tests docs:
  docs/adr/0005-identidade-do-concurso.md:1
  src/database/manager.py:3
  tests/test_database_manager.py:1

Prova:
- Para cada nome abaixo rodei git grep -c "def <nome>" -- tests/; cada linha é a saída efetiva do respectivo comando:
  test_ordinal_e_numero_cru_do_mesmo_orgao_casam → tests/test_text_utils.py:1
  test_zero_a_esquerda_nao_cria_orgao_novo → tests/test_text_utils.py:1
  test_trf_de_numeros_diferentes_nao_e_o_mesmo_orgao → tests/test_text_utils.py:1
  test_numero_de_dois_digitos_continua_discriminando → tests/test_text_utils.py:1
  test_numero_a_mais_de_um_lado_e_orgao_diferente → tests/test_text_utils.py:1
  test_numero_diferente_em_outra_grafia_continua_discriminando → tests/test_text_utils.py:1
  test_numero_num_nome_so_nao_separa_o_mesmo_orgao → tests/test_text_utils.py:1
  test_ano_no_nome_nao_separa_o_mesmo_orgao → tests/test_text_utils.py:1
  test_sigla_colada_ao_numero_e_token_inteiro → tests/test_text_utils.py:1
  test_numero_igual_com_uf_num_nome_so_continua_casando → tests/test_text_utils.py:1
- Ressalva de processo: não houve commit test: anterior ao fix:, e a alteração da asserção foi commitada junto ao código. O plano específico não prevê teste novo nem mutação; as buscas e a suíte comprovam os critérios textuais. Não se pede reescrita de histórico.

Padrões:
- Diff examinado contra as regras fornecidas, o glossário e a ADR pertinente; sem violação adicional ou cheiro identificado. REGRAS.md não está presente na raiz.

Desvios e riscos: somente a ressalva de processo registrada em Prova. A grafia antiga no histórico do kanban está fora do escopo da busca exigida.
Pendências: nenhuma para esta entrega.
