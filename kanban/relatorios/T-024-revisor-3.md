APROVADO COM RESSALVAS
Esteira: revisor · codex-terra (gpt-6.1-terra) · nível M+ · esforço high · 2026-11-27 14:40 → 2026-11-27 14:44 (4 min)
Resumo: A correção da virada de dia atende ao retorno: cada decisão usa o contador do dia corrente e preserva o mesmo dia para corte e gravação. Os três testes novos exercitam uma única chamada de executar(), inclusive virada durante o envio. A revisão anterior dos demais requisitos foi preservada, conforme a decisão do arquiteto.
Arquivos: src/core/bot.py e tests/test_concurso_bot.py (no toca); .env.example, CLAUDE.md e README.md (fora do toca, declarados no ticket: documentação da configuração e do comportamento; a última volta corrigiu idioma e descrição no CLAUDE.md).
Commits, em ordem:
- 1be243d test: card de concurso cuja escrita nao gravou no banco nao sai
- 2b4de7b test: rodada que reteve um card nao manda o heartbeat de nada relevante
- f99f3f8 fix: card de concurso cuja escrita nao gravou no banco fica retido
- 3f9f814 test: concurso para de ser notificado depois do limite de cards por dia
- 0a13127 test: so o card que o telegram aceitou conta no freio
- 86846ab test: cada edital da primeira carga individual tem id proprio no duble do banco
- ff6ddb3 feat: freio de renotificacao por concurso e por dia, com um aviso e o limite na config
- 4c36da5 docs: freio de renotificacao e card de linha nao gravada nas docstrings, no README, no CLAUDE.md e no .env.example
- 950a5a0 test: alerta que o telegram recusou e tentado de novo na rodada seguinte do mesmo dia
- 4763322 fix: marcador de alerta do dia so e gravado depois de o telegram aceitar o envio
- 5a412ff docs: o marcador do alerta do dia so e gravado depois da entrega, na docstring, no CLAUDE.md e no README
- 9f77a7e test: telegram sem token ou sem chat nao manda nada e nao grava o marcador do dia
- 4670e9b docs: trecho novo do CLAUDE.md em portugues, como pede a regra de idioma do projeto
- 0be05d6 test: rodada que atravessa a meia-noite conta cada card no dia em que ele sai
- 64bed6a fix: contador do freio confere o dia a cada card, e corte e gravacao olham o mesmo instante
- 2409baa docs: contador do freio conferido a cada card e corte e gravacao no mesmo instante, na docstring e no CLAUDE.md

## Spec
A revisão desta volta foi concentrada na exigência de virada, conforme nota de 14:40. Em src/core/bot.py:1364 o par contador/dia é adquirido uma vez por decisão e usado na gravação; em src/core/bot.py:1429 a data é conferida a cada consulta; src/core/bot.py:1475 grava o par recebido. Os testes em tests/test_concurso_bot.py:3147, :3172 e :3214 cobrem respectivamente a virada entre cards, a persistência e o aviso com a contagem correta, e a virada durante o envio. A atribuição ao dia da decisão é o critério explicitado na nota do arquiteto; um envio iniciado antes da meia-noite pode terminar depois, com até N+1 entregas físicas no novo dia. O marcador do aviso consulta o relógio separadamente: uma virada entre o corte e o aviso pode marcá-lo no dia seguinte; risco residual relatado pelo implementador, não reproduzido nesta revisão.
A comparação 9f77a7e..HEAD confirma que as alterações funcionais da última volta se restringem ao contador e à sua gravação; os demais requisitos e guardas anteriormente confirmados não foram reexaminados do zero. A SPEC-003 foi lida em main, pois a cópia da base está defasada: R-95 em main:docs/specs/SPEC-003-identidade-do-concurso-e-cota-da-llm.md:220 registra a dívida do loader; R-96 na linha 230, R-103 na 232 e R-102 na 241. A ADR-0004 mantém datas de marcadores em hora local. Dependências T-021 e T-026 são ancestrais da ponta.

## Prova
Comando próprio, sem variáveis de ambiente ou marcadores adicionais: C:/Users/Lucas/Documents/automation/monitor_concursos/.venv/Scripts/python.exe -m pytest -q -rs. Base real c4c339d: 648 passed, 0 failed, 0 skipped; ponta 2409baa: 690 passed, 0 failed, 0 skipped. Não houve seção de pulados. Coleta com -m pytest --collect-only -q: 648 na base, 687 em 9f77a7e e 690 na ponta; a conta fecha: +42 desde a base, +3 nesta volta. O implementador alegou 687 passed em 9f77a7e e 690 na ponta; confirmei a coleta de 687, não executei a suíte inteira naquela ponta intermediária, e medi 690 passed na ponta atual. Lint não configurado; git diff --check sem achados.
O primeiro test: 1be243d, em worktree destacado, com pytest tests/test_concurso_bot.py -q -k card_de_linha_que_nao_gravou, produziu 1 failed, 121 deselected: a asserção detectou card com id 0. Em 0be05d6, pytest tests/test_concurso_bot.py -q -k meia_noite produziu 3 failed, 159 deselected, por contagem de cards, como alegado. Mutação independente em worktree destacado: reconsultar contador e dia após o envio, antes da gravação; diff conferido e mesmo comando produziu 1 failed, 2 passed, 159 deselected, detectado pelo teste da virada durante o envio. Os worktrees temporários foram removidos.
Testes que nascem verdes: o teste do Telegram não configurado é guarda identificado no ticket; não medi sua cor no commit anterior. Os três testes desta volta nasceram vermelhos, medidos acima. Ressalva de processo: o guarda 9f77a7e foi acrescentado depois do fix, e docs 4670e9b antecedeu o par da última volta; não se exige reescrever histórico.

## Padrões
Nenhuma violação nova de regra identificada na correção examinada. A tradução no CLAUDE.md foi declarada pelo arquiteto e restaura o idioma da parte acrescentada. A ordem de commits acima registra a ressalva de processo; não há exigência de código decorrente dela.
Desvios e riscos: além da janela do aviso descrita em Spec, a configuração do limite permanece fixa em 3 em produção até o loader repassar a chave, dívida expressamente aceita na SPEC. A entrega parcial para múltiplos chats e o resumo por UF são névoas conhecidas aceitas pelo arquiteto.
Pendências: T-031 (repasse de configuração) e T-032 (dead-man). Sugestão ao arquiteto, sem abrir ticket automaticamente: avaliar «Evitar marcar no dia seguinte aviso de freio decidido antes da meia-noite», nível P+, toca src/core/bot.py e tests/test_concurso_bot.py; primeiro decidir a semântica do dia do aviso e testar a virada entre corte e envio. Os números históricos do README permanecem para a retro.
