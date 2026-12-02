---
id: T-028
titulo: A regra de nome e de fusao, escrita como tabela de decisao
tipo: codigo
nivel: G-
status: integrado
repo: principal
spec: [SPEC-003, R-100]
depende_de: [T-020, T-026, T-033]
toca: [src/database/manager.py, tests/test_database_manager.py, docs/adr/0005-identidade-do-concurso.md, CLAUDE.md]
recursos: []
afinidade:
retornos: 3
atualizado: 2026-12-01T21:28-03:00
branch: t/T-028-a-regra-de-nome-e-de-fusao-escrita-como
executor: script
executor_impl: opus
corpo_lancado: 14ed6b33bd30
sessao: c0d39652-cea8-4600-aa0a-604079980396
fora_do_toca: [tests/test_concurso_bot.py]
ponta: 93d92901810fdafbce9f937843ae997254213038
executor_rev: codex
motivo: volta 4 restrita aos tres casos do parecer 3, com criterio de parada escrito
executor_int: script
---
# T-028 · A regra de nome e de fusao, escrita como tabela de decisao

## Contexto

O T-020 troca a unicidade da tabela `editais`, de `UNIQUE(area, nome)` para um indice por expressao sobre
`(area, nome, COALESCE(pci_id, ''))`. Trocar a unicidade **cria estados novos alcancaveis**: duas linhas de
mesmo nome e chaves diferentes passam a coexistir legalmente, e o `_resolver_nome_sem_colisao` passa a ser
chamado em situacoes que antes o proprio banco impedia.

Esses estados nunca foram enumerados. O T-020 levou **seis pareceres e sete rodadas de implementacao**, com **cinco classes de
defeito distintas** na mesma funcao, e o diagnostico do arquiteto em 26/11/2026 (SPEC-003 secao 4 item 6) e
que a causa raiz nao e nenhuma das guardas: e que a regra nunca foi escrita como regra. Nao havia requisito dizendo o que a funcao
deve fazer em cada estado, e por isso cada rodada consertou o caso que o revisor trouxe e o caso seguinte
ficou.

Este ticket escreve a regra. Por decisao do dono, o T-020 fica com o **R-99**, que e conservador: o nome novo
so vence quando ninguem o ocupa, e nao existe fusao em caminho nenhum. Este ticket substitui o R-99 pelo
R-100, e **a primeira entrega e a tabela, nao o codigo**.

## Critério de aceite
- [ ] A ADR-0005 ganha a **tabela de decisao enumerada**, e ela e o primeiro commit do ticket (`docs:`),
      antes de qualquer teste ou codigo (R-100)
- [ ] A tabela fecha o espaco de estados pelo produto dos eixos abaixo. **Nenhuma combinacao fica sem
      linha**, e cada linha diz tres coisas: o nome final, se funde (e qual linha sobrevive) e o que vai
      para o log:
      - **eixo 1** existe linha em conflito pelo `nome` novo na area (COLLATE NOCASE): nao / sim
      - **eixo 2** a chave da linha em conflito, contra a chave do item: as duas nulas / iguais / so a linha
        em conflito tem chave / so o item tem chave / as duas tem chave e sao diferentes
      - **eixo 3** `mesma_entidade(nome_novo, nome_atual)`: sim / nao
      - **eixo 4** quantas linhas estao em conflito: uma / mais de uma
- [ ] Cada linha da tabela tem **um teste nomeado**, e o nome do teste aparece na propria tabela, numa
      coluna. Linha sem teste e aceite nao cumprido
- [ ] **O invariante, que e o aceite mais importante:** a funcao nunca devolve o nome novo deixando atras de
      si um conflito que ela nao fundiu. Vale um teste de propriedade sobre a bateria de cenarios da tabela,
      afirmando o invariante em todos de uma vez, alem dos testes linha a linha
- [ ] Onde a tabela disser que funde, a fusao preserva o que o `_fundir` da `main` preservava, e isso esta
      escrito na ADR-0005 pelo T-020: `estado_usuario` pela prioridade `seguindo` > `ignorado` > `ativo`,
      vindo de qualquer das duas linhas; `fase` pela mais avancada; `data_fim_inscricao`, `link`, `pci_id` e
      `fonte` por `COALESCE` do que a linha mantida nao tiver. **Perder uma estrela do Lucas numa fusao
      automatica e falha de aceite, nao detalhe de implementacao**
- [ ] O nome final e a chave final entram no banco **no mesmo `UPDATE`**, sem estado intermediario que colida
      com o indice de unicidade (regra ja provada no T-020, rodada 5)
- [ ] O desempate explicito pelo menor `id` nas buscas de identidade continua valendo e nao e reescrito
      (regra ja provada no T-020, rodada 4)
- [ ] O criterio unico de nulidade do `pci_id` (`NULL` ou vazio; qualquer outro valor e chave) continua
      valendo, o mesmo na busca, na escrita, na fusao e no indice
- [ ] **A nulidade se prova por mutacao, nao por teste verde.** O parecer 5 do T-020 mediu que a suite de
      banco inteira (83 testes, entao) passava com duas mutacoes do criterio, e as duas davam resposta errada
      em chamada publica: `COALESCE(pci_id, '')` virando `COALESCE(TRIM(pci_id), '')` no indice, e o `TRIM` so
      no filtro SQL da busca por nome. A rodada 7 fechou as duas. Esta entrega reescreve a funcao, entao as
      duas mutacoes voltam a ser possiveis: aplique cada uma em worktree descartavel e mostre no relatorio
      qual teste nomeado morre com ela. Teste que nao mata nenhuma das duas nao conta como prova da nulidade
- [ ] As duas ressalvas abertas do parecer 6 do T-020, no mesmo arquivo que este ticket toca, sao pagas aqui:
      a constante `URL_INDICE_GRAN` duplicada no nivel de modulo em `tests/test_database_manager.py` fica com
      uma definicao so; e o passo `IFSP_NOME.upper()` de `test_item_sem_pci_id_mantem_a_ordem_de_hoje` passa a
      usar nome ASCII, porque `.upper()` em texto acentuado nao dobra no `COLLATE NOCASE` do SQLite e aquele
      passo cai no fallback de entidade em vez de exercitar a busca por nome. **Isso nao e afrouxar teste do
      T-020: e faze-lo exercitar o caminho que ele diz exercitar.** O que o teste afirma nao muda
- [ ] Nenhuma linha e apagada por caminho que a tabela nao preveja explicitamente
- [ ] **A tabela ganha um eixo novo na volta 2, e ele veta fusao: o numero que distingue orgao.** Medido em
      producao em 01/12/2026 (ver nota do arquiteto): o `mesma_entidade` do `src/utils/text.py` diz que
      «Concurso TRF 2» e «Concurso TRF 6» sao o mesmo orgao, porque o `tokens_nome` so extrai tokens em
      MAIUSCULA de duas letras ou mais e o numero nao entra. Os conjuntos discriminantes saem identicos,
      `{trf}`. Com a fusao ligada, um item do TRF 2 casado por entidade na linha do TRF 6 apaga a linha do
      TRF 2. Regra a cumprir: quando os **dois** nomes trazem numero isolado de 1 a 3 digitos (ano de 4
      digitos nao conta) e os conjuntos diferem, **nao funde**; mantem o nome atual e loga o conflito, como
      qualquer outra linha de veto da tabela. Isso entra como linha da tabela, em commit `docs:`, antes do
      teste e do codigo, pela mesma disciplina do R-100
- [ ] **A guarda fica no `src/database/manager.py`, nao no `src/utils/text.py`.** Nao conserte o
      `mesma_entidade` aqui: ele decide tambem o casamento de identidade, provado em cinco revisoes, e mexer
      nele muda quem casa com quem no sistema inteiro. O defeito dele tem ticket proprio. Aqui a regra e so
      **nao apagar linha em caso duvidoso**
- [ ] O teste da linha nova usa os tres nomes reais de producao (`Concurso TRF 3 (MS/SP)`, `Concurso TRF 2`,
      `Concurso TRF 6`, area TI, `pci_id` nulo nos tres) e afirma que as tres linhas continuam no banco.
      Prove por mutacao: tirar a guarda tem de matar esse teste
- [ ] **Volta 3, e so isto: os numeros da guarda saem da MESMA normalizacao que a decisao de entidade usa.**
      Nao conserte a fronteira do regex. O parecer 2 plantou `Concurso TRF_6` e `Concurso TRF_2` e a ponta
      **apagou uma linha**, porque o `_` e caractere de palavra e o numero deixou de ser isolado. Medi as
      cinco grafias em 01/12/2026: `normalizar_nome` devolve `'concurso trf 2'` para `TRF 2`, `TRF_2`,
      `TRF-2`, `TRF.2` e `TRF/2`, todas iguais. Logo, os numeros do nome se tiram de
      `normalizar_nome(nome).split()`, tomando as palavras que sao so digitos, e nao de uma varredura do nome
      cru. Assim a guarda e a heuristica nunca discordam sobre quais sao as palavras, que foi a causa deste
      defeito, e todo separador fica coberto de uma vez. A ADR-0005 passa a definir numero isolado por essa
      normalizacao, em commit `docs:` antes do codigo, porque e linha de tabela
- [ ] O cenario do `_` entra como teste pela API publica (dois ids, nomes e chaves originais preservados, o
      WARNING com o motivo e **nenhum** `Fundido`), junto das demais grafias de separador
- [ ] A fronteira do commit fica provada: um caso que faz **o proprio `commit()` falhar**, nao o `UPDATE`, e
      exige o erro nomeado, o rollback inteiro e nenhum INFO de fusao. O parecer 2 mediu que mover o log para
      depois do `UPDATE` e antes do `commit()` deixa os 753 testes verdes, entao a regra de anunciar so depois
      do commit nao tem prova hoje
- [ ] Os dois limites da guarda numerica ficam provados por mutacao, nos dois sentidos: numero igual continua
      fundindo, numero diferente nunca funde
- [ ] **Volta 4, e so isto: os tres casos que o parecer 3 mediu, com os nomes dele.** Plante os ids 1 e 2 na
      area TI, os dois sem `pci_id`, com links distintos, e atualize pelo link do id 1 com o nome do id 2.
      Confira por `buscar_registro`. Na fusao exija o nome novo no id 1, a ausencia do id 2 e o INFO
      `Fundido`; no veto exija os dois registros originais, o WARNING com `Motivo: numero distinto no nome.`
      e **nenhum** `Fundido`:
      - **L03**, `Concurso TRF 02` x `Concurso TRF 02 2`: funde. Mata a mutacao que compara palavra em vez
        de inteiro.
      - **L03**, `Concurso TRF 2026` x `Concurso TRF 2 2026`: funde. Mata a mutacao que aceita quatro
        digitos como numero de orgao.
      - **L29**, `Concurso TRF 123` x `Concurso TRF 2 123`: veta. Mata a mutacao que limita a guarda a dois
        digitos. **Esta e a unica das tres cujo mutante apaga linha**, e por isso e a que nao pode faltar.
      Meça cada uma das tres mutacoes de novo e registre, por caso, qual teste morre
- [ ] Suite inteira verde; nenhum teste do T-020 afrouxado, renomeado ou apagado. O
      `test_nome_nao_vira_de_outro_orgao_o_caso_do_parecer_5` **continua passando**: qualquer tabela que o
      quebre esta errada
- [ ] O `CLAUDE.md` descreve a regra apontando para a tabela da ADR-0005, sem copiar a tabela

## Plano de testes
Costura: `DatabaseManager.atualizar_concurso` e `DatabaseManager.buscar_registro`, sobre banco temporario em
**arquivo**, com o schema que o T-020 deixou (indice por expressao). Pega: o nome final, a fusao, o log e o
invariante. Nao pega: a notificacao, que e do `src/core/bot.py` e nao muda aqui.
Oráculo: a tabela da ADR-0005, escrita a mao neste ticket e revisada antes do codigo. **O oraculo e a tabela,
nao o codigo de hoje:** nenhum valor esperado pode ser lido do comportamento atual da funcao.

Os quatro defeitos do T-020 entram como cenarios obrigatorios, porque cada um deles e uma linha da tabela que
nao existia:

- `test_funde_todos_os_conflitos_nao_um_so` — defeito 1 (rodada 1): varias linhas disputando o nome.
- `test_busca_empatada_escolhe_a_linha_mais_antiga` — defeito 2: ja existe no T-020, aqui e nao-regressao.
- `test_nome_e_chave_finais_no_mesmo_update` — defeito 3 (rodada 5): o cenario das tres linhas pelo link
  especifico, afirmando que nao existe estado intermediario que colida.
- `test_nome_nao_vira_de_outro_orgao_o_caso_do_parecer_5` — defeito 4: ja existe no T-020, aqui e
  nao-regressao, e e o teste que diz se a tabela esta certa.
- `test_nulidade_do_pci_id_sobrevive_as_duas_mutacoes_do_parecer_5` — defeito 5 (parecer 5): grave dois
  editais de mesmo nome com `pci_id="296538"` e `pci_id="296538 "` e afirme dois ids distintos, cada um
  legivel pela propria chave. No codigo entregue do T-020 isso devolveu `(1, 2)`; com a mutacao do indice,
  `(1, 0)` e `COLISAO DE IDENTIDADE`.
- `test_invariante_nunca_devolve_nome_novo_com_conflito_nao_fundido` — a propriedade, sobre a bateria inteira.
- um teste por linha da tabela, com o nome que a tabela declara.

## Fora do escopo
- A migracao e a unicidade. Entregues no T-020, nao se mexe nelas aqui.
- A ordem de identidade (`pci_id`, link especifico, `(area, nome)`, entidade) e o `_buscar_por_entidade`.
  Provados em cinco revisoes.
- O alerta do dia da colisao: e o T-026 (R-97).
- Transacao e concorrencia: e o T-027 (R-98), que vem **depois** deste, porque este reescreve a funcao que
  aquele vai envolver.
- Reparar linha que ja colidiu: e o T-023, e pede julgamento do dono.

## Notas do arquiteto

**Por que G−:** nao e volume de codigo, e densidade de consequencia, e tem historia medida. A mesma funcao
reprovou quatro vezes por quatro motivos diferentes. O que muda nesta rodada e que a entrega **comeca** por um
artefato de decisao, e o codigo vira execucao de uma regra ja escrita.

**Por que a tabela vem antes do codigo, e isso nao e formalidade.** Com a tabela, um defeito e uma linha
errada ou faltando, e aparece na revisao do commit `docs:`, que custa pouco. Sem ela, um defeito e uma guarda
na ordem errada, e so aparece quando o revisor acha o caso: foi o que custou cinco rodadas. **Se durante o
codigo aparecer um estado que a tabela nao previu, pare e volte para a tabela.** Nao resolva no codigo: foi
exatamente assim que os quatro defeitos entraram.

**O que a medida de producao diz sobre a urgencia** (26/11/2026, log do notebook, leitura): o caminho
conservador disparou **109 vezes** na historia do bot; a fusao disparou **7 vezes**, a ultima em
**15/09/2026**, e nenhuma depois. O R-99 nao esta segurando enxurrada nenhuma, e este ticket pode ser feito
com calma e direito. O que ele devolve e a limpeza de duplicata legada do mesmo orgao, que hoje fica no banco.
Nao e ticket de incendio.

**Nao herde o codigo das cinco rodadas.** O `_resolver_nome_sem_colisao` que o T-020 deixa e proposital e
simples (R-99). Escreva a funcao nova a partir da tabela, com a forma que a tabela pedir. Se a tabela ficar
com muitas linhas repetidas, isso e sinal de que ela quer ser um dicionario de casos, nao uma cadeia de `if`:
a sequencia de guardas foi o que falhou quatro vezes.

**O historico esta no repo, e e maior do que esta nota dizia.** Sao **seis** pareceres
(`kanban/relatorios/T-020-revisor-1.md` a `T-020-revisor-6.md`) e **sete** rodadas
(`T-020-implementador-1.md` a `T-020-implementador-7.md`). Corrigido em 01/12/2026, depois de contar os
arquivos: a nota original dizia quatro e cinco, e quem a seguisse pularia justamente o parecer que mediu a
lacuna da nulidade. Leia os seis antes de escrever a tabela. O que cada um trouxe:

| Parecer | Veredito | O caso que ele achou |
| --- | --- | --- |
| 1 | BLOQUEADO | varias linhas disputando o nome, e a fusao levava uma so |
| 2 | REPROVADO | a string vazia como chave, e as rechaves por link e por entidade |
| 3 | REPROVADO | um criterio de nulidade na busca e outro na fusao |
| 4 | REPROVADO | busca empatada escolhendo a linha do indice, nao a de menor id |
| 5 | REPROVADO | **duas mutacoes da nulidade passando pela suite inteira**, com erro em chamada publica |
| 6 | APROVADO COM RESSALVAS | as duas ressalvas de teste que este ticket paga, no aceite |

Os cinco primeiros sao as cinco classes de defeito que a tabela tem de cobrir. O parecer 5 e o mais caro de
ignorar, porque o defeito dele **nao aparece como teste vermelho**: aparece como teste verde que nao serve.

**Decisão do arquiteto (2026-11-30 11:39):** Ordem de arquivo, nao de codigo: o T-033 entra antes porque os dois tocam o CLAUDE.md. O T-033 e P- de documentacao e sai rapido; voce nao precisa de nada do comportamento dele. Se por algum motivo o T-033 nao integrar, a alternativa e tirar o CLAUDE.md do toca de um dos dois.

**Decisão do arquiteto (2026-12-01 16:25):** Corrigi o corpo antes de lancar, por contagem de arquivo: a nota do historico mandava ler quatro pareceres e cinco rodadas do T-020, e existem seis e sete. Quem seguisse a nota pularia o parecer 5, que e o unico que mediu defeito sem teste vermelho (duas mutacoes da nulidade passando pela suite). O aceite ganhou a prova por mutacao da nulidade e as duas ressalvas abertas do parecer 6, que caem no mesmo arquivo de teste que este ticket toca.

**Decisão do arquiteto (2026-12-01 16:25):** Porta de mao unica: este ticket e letra G, e a regra de aprovacao humana do esteira.json vale para toda letra G. A integracao espera no corpo uma linha de autorizacao escrita pelo dono, com a data. Implementador e revisor nao escrevem essa linha, e o arquiteto tambem nao. Implementar e revisar podem andar antes dela.

**Decisão do arquiteto (2026-12-01 16:49):** Resolvido antes da revisao, e contra o ticket: o aceite «nenhum teste do T-020 afrouxado, renomeado ou apagado» contradiz o proprio proposito deste ticket, que e trocar o R-99 pelo R-100. Medi a SPEC-003 na linha 169: o R-99 comeca com «Enquanto a regra de nome nao estiver escrita como tabela (R-100)». E divida com prazo, e o prazo e este ticket. Os quatro casos removidos de test_nenhum_caminho_funde_ou_apaga_linha afirmavam literalmente que nada funde, e o comentario deles no arquivo tambem dizia «enquanto». Pela hierarquia (spec acima do ticket), a remocao esta autorizada. Quem errou foi o ticket. O aceite que vale na revisao e: so sairam casos que afirmavam o R-99, e cada estado removido tem agora a sua linha na tabela.

**Decisão do arquiteto (2026-12-01 16:49):** O arquivo fora do toca esta autorizado: tests/test_concurso_bot.py, duas linhas de dado e a docstring. Conferi o diff. O cenario plantava duas grafias sem chave do mesmo orgao, que sob o R-100 passam a fundir; as linhas ganharam chaves que discordam (296538 e 296044) e voltaram a ser dois editais diferentes, que e o estado que o teste quer. Nenhuma asserção mudou. Isso preserva a intencao do teste do T-026 em vez de afrouxa-lo.

**Decisão do arquiteto (2026-12-01 16:54):** Medicao de producao feita pelo arquiteto em 01/12/2026, antes do parecer, sobre as 1945 linhas de editais em leitura (SELECT read-only, nada escrito). O implementador declarou que nao mediu o raio da fusao; aqui esta. Grupos de mesma entidade na mesma area: 60. Com chaves que discordam, que a tabela nao funde: 47. Com chaves compativeis, que podem fundir: 13, consumindo no maximo 14 linhas. Entre esses 13 ha um grupo que a fusao NAO pode tocar: ids 1259, 1318 e 1405 em TI, «Concurso TRF 3 (MS/SP)», «Concurso TRF 2» e «Concurso TRF 6». Sao tres tribunais diferentes, todos com pci_id nulo, e a mesma_entidade do src/utils/text.py diz que sao o mesmo orgao: o tokens_nome extrai so tokens em MAIUSCULA de 2+ letras, entao o numero que E o discriminante nao entra, e o conjunto discriminante de TRF 2 e de TRF 6 e identico, {trf}. Conferido rodando a funcao nos tres pares.

**Decisão do arquiteto (2026-12-01 17:03):** Volta 2: a forma da guarda do numero esta medida, nao chutada. Rodei as duas formas possiveis sobre os pares fundiveis de producao. Numero nos DOIS lados e diferente: 3 pares, todos os tres TRF. Numero em UM lado so: ZERO pares. Entao a regra estreita (exige numero nos dois lados) cobre todo o risco observado e nao custa nenhuma fusao legitima; a regra larga (vetar tambem quando so um lado tem numero) nao ganharia nada hoje e bloquearia fusao futura sem motivo. Fica a estreita. As 13 fusoes legitimas medidas (Campinas, UEPB, UFBA, SEMED Porto Velho, Chapeco, Unitins, Iacanga, UFMS, Patis, Canto do Buriti, Joinville) nao tem numero nos nomes e seguem fundindo.

**Decisão do arquiteto (2026-12-01 17:03):** Sobre as quatro exigencias do parecer 1: todas procedem e nenhuma e discutivel. A exigencia 1 e a mais grave e e regra do projeto, nao gosto do revisor: o INFO «Fundido id=X em id=Y» sai antes do UPDATE final e do commit, entao um rollback deixa no log o anuncio de uma fusao que nao aconteceu, seguido do erro. Isso e erro virando mentira, que e pior que erro virando silencio. As exigencias 3 e 4 sao mutacoes que sobreviveram: o motivo do log nao esta no oraculo (forcar «outro orgao» em toda colisao deixou 285 testes verdes) e a nulidade na decisao de fusao nao esta coberta (strip() nas chaves dos ocupantes apaga um edital cuja chave difere por um espaco, e ninguem reclama). A exigencia 2 fecha de verdade a segunda ressalva do parecer 6, que a volta 1 pagou pela metade.

**Decisão do arquiteto (2026-12-01 19:15):** Medido depois da volta 2, sobre o desvio do ordinal que o implementador declarou e corretamente nao resolveu sozinho: o ordinal NAO e risco, e a guarda estreita fica como esta. Rodei a funcao. O tokens_nome normaliza e descarta palavra de menos de dois caracteres, entao TRF 2a Regiao e TRF 6a Regiao dao tokens 2a e 6a, que discriminam, e o mesma_entidade ja devolve False: a fusao nunca chega ao eixo do numero nesses pares. A causa real do defeito e o filtro de dois caracteres, que apaga o numero de um digito so. Nenhum par fundivel de producao escapa pelo ordinal (medido: zero). O que eu havia escrito antes, que o tokens_nome le so CAIXA ALTA, e a funcao siglas_de, outra. A causa certa esta na SPEC-003 R-105 e no T-035, os dois corrigidos.

**Decisão do arquiteto (2026-12-01 19:27):** DECISAO DO ARQUITETO sobre a 2a reprovacao, 01/12/2026: nao sobe de nivel e nao se quebra. Volta 3 no mesmo G-, restrita as tres exigencias do parecer 2 e a nada mais. A razao, lendo os dois pareceres: o ticket nao falhou por ser grande demais para o nivel. A volta 2 fechou as quatro exigencias do parecer 1, e o parecer 2 conferiu e aprovou todo o resto do aceite original: tabela antes do codigo, 31 linhas enumeradas, invariante sobre 320 estados gerados, preservacao de estado e fase, identidade, nulidade, transicao do R-99 e escopo. O que sobrou nos dois pareceres se concentra no eixo que EU acrescentei entre a volta 1 e a volta 2, e na profundidade da prova do log. Subir para G+ nao conserta falta de prova, e quebrar agora separaria a guarda da tabela que ela protege, deixando o R-100 integravel sem ela, que e justamente o risco medido.

**Decisão do arquiteto (2026-12-01 19:27):** Erro de processo meu, registrado para a retro: eu alarguei um ticket G- no meio do ciclo, entre a volta 1 e a volta 2, em vez de abrir ticket proprio para o eixo novo. Alargar um ticket depois da primeira reprovacao gasta a cota de reprovacoes do que ja estava provado. O que eu devia ter feito e o que vale de agora: achado novo que vira requisito no meio de um ticket em curso entra como ticket proprio, mesmo que isso atrase a integracao, A MENOS que sem ele a entrega seja perigosa em producao, que era o caso aqui; nessa situacao, o eixo entra e a conta de reprovacoes reinicia, dito em nota antes de lancar. Eu nao disse. CONDICAO: se a volta 3 voltar reprovada em qualquer coisa fora das tres exigencias, o ticket quebra e a guarda vira ticket proprio ao lado do conserto da heuristica.

**Decisão do arquiteto (2026-12-01 19:50):** CRITERIO DE PARADA, escrito em 01/12/2026 ANTES de ver o proximo parecer, justamente para nao ser desculpa depois. Tres reprovacoes seguidas, e nas tres o revisor confirmou que o CODIGO esta certo: o que anda e a profundidade da prova. Isso pode nao terminar nunca, porque sempre existe mais uma mutacao. Entao fica a regra, pela mesma ordem de risco que o R-99 ja usava neste projeto: mutacao que sobrevive BLOQUEIA quando o efeito dela e destrutivo (linha some, estrela do dono some, nome atravessa de um orgao para outro) ou quando torna erro silencioso. Mutacao que sobrevive e cujo efeito e deixar de fundir vira RESSALVA, nao bloqueio, e vai para a retro da fase: duplicata que fica e o estado de producao de hoje, e nenhuma linha se perde. Dos tres casos do parecer 3, so o terceiro e destrutivo; os outros dois entram na volta 4 porque sao baratos, nao porque bloqueiam.

**Decisão do arquiteto (2026-12-01 19:50):** Decisao sobre a 3a reprovacao: nao quebra. A condicao que eu escrevi na volta 3 era quebrar se voltasse reprovado FORA das tres exigencias, e este parecer esta dentro da terceira. Volta 4 no mesmo nivel, restrita aos tres casos, com os nomes e os resultados que o proprio parecer mediu e escreveu em tabela. O revisor nao esta sendo dificil: cada um dos tres e mutacao nomeada com efeito medido, e um deles apaga linha. Mas tambem nao se faz volta 5 por prova nao destrutiva: vale o criterio de parada da nota acima.

**Decisão do arquiteto (2026-12-01 21:26):** OK do Lucas: 2026-12-01 — autorizado por ele nesta data, por escrito no chat («Autorizado»), depois de ler o que a autorizacao cobre. O que foi apresentado antes do sim, medido em producao em leitura sobre 1945 linhas: a fusao volta a acontecer; no maximo 14 linhas consumidas em 13 grupos, todas duplicatas do mesmo orgao (Campinas, UEPB, UFBA, SEMED Porto Velho, Chapeco, Unitins, Iacanga, UFMS, Patis, Canto do Buriti, Joinville); fusao apaga linha e os botoes do Telegram da linha fundida param de funcionar; os tres TRF ficam protegidos pela guarda do numero, provada por mutacao; os outros 47 grupos tem chaves que discordam e a tabela nao os toca. Backup do banco antes do deploy foi recomendado pelo implementador e pelo arquiteto. Transcrito pelo arquiteto; a decisao e do dono.

**Decisão do arquiteto (2026-12-01 22:59):** DEPLOY em 01/12/2026, autorizado pelo Lucas. Push 636a29a..6259897, so o main. Backup consistente antes, por VACUUM INTO, em /home/lucas/concursos-backups/concursos-20261201-225008-pre-T028.db, fora do repo: integrity_check ok, 1945 linhas nas duas, e o sha256 da origem igual antes e depois. Pull fast-forward com guarda de varredura em curso, conferida duas vezes. Suite inteira na propria maquina de producao: 772 passed in 421.93s. Banco intacto no deploy: sha256 59f3aa21d0304db3 e mtime 01/12 00:29 antes e depois, sem wal nem journal. A guarda dos tribunais provada no codigo deployado, pelos testes, na maquina: 24 passed. QUASE-ACIDENTE registrado: num script de verificacao meu, chamei DatabaseManager(caminho) achando que o primeiro argumento era db_path, e ele e area; o db_path caiu no padrao, que e o BANCO REAL. O script abortou antes de qualquer escrita e o banco ficou byte a byte identico, conferido por sha256 completo, por mtime e por hash do conteudo de editais contra o backup. O que salvou foi o _ensure_schema ser aditivo e idempotente, nao o meu cuidado.

## Histórico
- 2026-12-01 16:22 backlog → pronto · liberado: autorizado pelo dono, ultima peca estrutural da fase
- 2026-12-01 16:25 pronto → fazendo · implementador · opus G- high
- 2026-12-01 16:49 fazendo → entregue · implementador: ENTREGUE · relatório T-028-implementador-1.md · 25 min · fora do toca: 1 arquivo(s)
- 2026-12-01 16:49 entregue → revisando · revisor · codex G- high
- 2026-12-01 17:02 revisando → pronto · revisor: REPROVADO · relatório T-028-revisor-1.md · 14 min · ticket mudou depois do prompt
- 2026-12-01 17:04 pronto → fazendo · implementador · opus G- high
- 2026-12-01 19:15 fazendo → entregue · implementador: ENTREGUE · relatório T-028-implementador-2.md · 132 min · fora do toca: 1 arquivo(s)
- 2026-12-01 19:16 entregue → revisando · revisor · codex G- high
- 2026-12-01 19:26 revisando → bloqueado · revisor: REPROVADO · relatório T-028-revisor-2.md · 11 min
- 2026-12-01 19:27 bloqueado → pronto · manual: decisao do arquiteto: volta 3 no mesmo nivel, restrita as tres exigencias do parecer 2
- 2026-12-01 19:27 pronto → fazendo · implementador · opus G- high
- 2026-12-01 19:40 fazendo → entregue · implementador: ENTREGUE · relatório T-028-implementador-3.md · 14 min · fora do toca: 1 arquivo(s)
- 2026-12-01 19:40 entregue → revisando · revisor · codex G- high
- 2026-12-01 19:50 revisando → bloqueado · revisor: REPROVADO · relatório T-028-revisor-3.md · 10 min
- 2026-12-01 19:50 bloqueado → pronto · manual: volta 4 restrita aos tres casos do parecer 3, com criterio de parada escrito
- 2026-12-01 19:50 pronto → fazendo · implementador · opus G- high
- 2026-12-01 19:54 fazendo → entregue · implementador: ENTREGUE · relatório T-028-implementador-4.md · 5 min · fora do toca: 1 arquivo(s)
- 2026-12-01 19:54 entregue → revisando · revisor · codex G- high
- 2026-12-01 20:03 revisando → aprovado · revisor: APROVADO COM RESSALVAS · relatório T-028-revisor-4.md · 10 min
- 2026-12-01 21:26 aprovado → integrando · integrador · script
- 2026-12-01 21:28 integrando → integrado · integrador: INTEGRADO · relatório T-028-integrador-1.md · 2 min
