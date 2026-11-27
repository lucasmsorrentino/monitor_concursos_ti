ENTREGUE
Esteira: implementador · glm (zai-coding-plan/glm-5.4) · nível M- · esforço padrão · 2026-11-27 14:19 → 2026-11-27 14:40 (21 min)
Resumo: Volta do retorno 1 do revisor (REPROVADO), duas exigências, ambas atendidas em commits novos. (1) O contador do freio passou a conferir o relógio a cada consulta, então a rodada que atravessa a meia-noite conta cada card no dia em que ele sai; corte e gravação de cada card olham o mesmo instante. (2) O trecho novo do `CLAUDE.md` foi reescrito em português, preservando o conteúdo. Três testes novos nasceram vermelhos pela asserção dos cards e passam depois; nada do que estava confirmado foi mexido.
Arquivos: `src/core/bot.py`, `tests/test_concurso_bot.py` (dentro do `toca`); `CLAUDE.md` (**fora do `toca`**, já declarado em `fora_do_toca` do ticket; só texto).
Commits:
- `4670e9b` docs: trecho novo do CLAUDE.md em portugues, como pede a regra de idioma do projeto
- `0be05d6` test: rodada que atravessa a meia-noite conta cada card no dia em que ele sai
- `64bed6a` fix: contador do freio confere o dia a cada card, e corte e gravacao olham o mesmo instante
- `2409baa` docs: contador do freio conferido a cada card e corte e gravacao no mesmo instante, na docstring e no CLAUDE.md
Testes: `"C:/Users/Lucas/Documents/automation/monitor_concursos/.venv/Scripts/python.exe" -m pytest -q -rs` → base `9f77a7e` 687 passed / 0 failed · ponta `2409baa` 690 passed / 0 failed / 0 skipped. Medido por mim antes de qualquer mudança (o prompt não trazia base do `integrar`; bate com o 687 do revisor). Sem variáveis de ambiente nem marcadores; `-rs` sem seção de pulados; `pytest --collect-only -q` → `690 tests collected`. Diferença +3: só os três testes novos. Lint não configurado.
Testes que nascem verdes: nenhum. Os três novos rodados no `0be05d6`: `3 failed, 159 deselected`, pela asserção dos cards (`[7, 7, 7] == [7, 7, 7, 7]`, `[7, 7, 7] == [7, 7, 7, 7, 7]`, `[7, 7, 7] == [7, 7, 7, 7, 7, 7]`), com o log do freio anunciando «3 cards hoje» — a reprodução do revisor.
Desvios e riscos:
- **Decisão que fixei, para o revisor conferir:** o card cujo envio termina depois da meia-noite fica no dia em que foi **decidido** (o dia que o corte olhou). É o que a nota do arquiteto pede («o corte e a gravação olham o MESMO instante dentro de uma decisão»). Efeito: no pior caso um dia de calendário vê N+1 cards do mesmo concurso (N mais o que atravessou). A alternativa (gravar no dia da entrega) é o defeito sutil que a nota proíbe: o aviso diria «3 cards hoje» com um só, e prenderia o concurso o dia inteiro.
- **Resíduo que deixei como está** (dizer se quer que mude): o marcador de «uma vez por dia» do *aviso* do freio continua lendo o relógio no momento do envio, igual aos outros quatro alertas. Se a meia-noite cair entre a leitura do corte e o envio do aviso (janela de fração de segundo), o aviso de um corte do dia velho sai marcado no dia novo. Não mexi porque «não mexa no que passou» e porque é o contrato da função compartilhada.
- O par `(contador, dia)` é devolvido por `_cards_de_hoje()` e a gravação recebe os dois como parâmetro (`_gravar_contador_do_freio(contador, dia)`). Assim ninguém consegue reconsultar o relógio entre o corte e a gravação por acidente. Mudou a assinatura dos dois métodos privados; os únicos chamadores estão no mesmo arquivo.
- `self._contador_do_freio` deixou de ser `dict | None` e nasce `{}`; o dia vazio (`""`) força a primeira leitura. O arquivo do marcador não mudou de formato.
- O teste que o arquiteto pediu para não adaptar (`test_contagem_do_freio_vira_o_dia`, um bot por rodada) ficou intacto. Os três novos fazem a virada **dentro de uma** chamada de `ConcursoBot.executar()`.
- `_relogio_da_rodada` repete a classe `_Data` do `_dublar_o_dia` de propósito: não toquei no helper existente, que dezenas de testes usam.
- A cópia da spec no worktree segue defasada (sem o R-103 nem a dívida do R-95). Li o R-95/R-96/R-102/R-103 em `main` com `git show`, como na volta anterior.
- Sem `push`, como manda a regra do projeto.

## Retorno do revisor — cada exigência, o que foi feito e onde

### Exigência «Spec»: virada do dia dentro de uma mesma chamada de `executar()`

**O que estava errado.** `_cards_de_hoje` lia o relógio só quando o cache nascia (`bot.py:1431` na ponta anterior) e a gravação usava a data velha.

**O que fiz** (`64bed6a`):
- `src/core/bot.py:1429` `_cards_de_hoje` — confere `date.today()` a **cada** consulta e relê o marcador só quando o dia muda; devolve `(contador, dia)`.
- `src/core/bot.py:1364` `_enviar_card_de_concurso` — cada card consulta **uma vez** e usa o mesmo par no corte e na gravação (`:1371`). É a garantia do «mesmo instante».
- `src/core/bot.py:1475` `_gravar_contador_do_freio(contador, dia)` — grava o estado que a decisão viu, sem reconsultar.
- A linha de log do freio (`🛑 [FREIO] … cards hoje`) passa a falar do dia de agora, porque o `ja_recebidos` vem do contador do dia corrente.

**Testes** (`0be05d6`, `tests/test_concurso_bot.py`, costura `ConcursoBot.executar()` com notifier, banco e relógio dublados; oráculo em literais escritos à mão):
| Teste | Cenário | Esperado |
|---|---|---|
| `test_rodada_que_atravessa_a_meia_noite_conta_o_card_no_dia_novo` (`:3147`) | O do revisor: 4 blocos do mesmo id, 3 no dia 25 e o 4º no dia 26, relógio virado na extração do 4º, **uma** chamada | 4 cards, sem aviso e sem log de freio |
| `test_card_depois_da_meia_noite_e_contado_e_gravado_no_dia_novo` (`:3172`) | 2 no dia 25 e 4 no dia 26 na mesma rodada; depois uma rodada nova ainda no dia 26 e outra no dia 27 | 5 cards; log e aviso dizem **3** (não os 5 da rodada); a rodada seguinte do dia 26 encontra o limite e não repete o aviso; no dia 27 sai de novo |
| `test_meia_noite_no_meio_do_envio_deixa_o_card_no_dia_em_que_foi_decidido` (`:3214`) | O envio do 3º card do dia 25 termina no dia 26 | O card fica no dia 25: o dia 26 recebe 3 e só o 4º dele é retido (6 cards) |

**Prova por mutação** (cada mutante aplicado, rodado com `pytest tests/test_concurso_bot.py -q -k meia_noite` e desfeito com `git checkout -- src/core/bot.py`; árvore limpa depois de cada um):
1. Reler o contador **depois** do envio e gravar `ja_recebidos + 1` no dia relido (o defeito sutil da nota do arquiteto) → `1 failed, 2 passed`. **Só** o teste do envio atravessando a meia-noite pega.
2. Virar o dia mas manter a contagem → `3 failed`.
3. O log do freio anunciar um card a mais → `2 failed, 1 passed` (os dois que conferem o log).
Uma primeira tentativa do mutante 1 (`self._cards_de_hoje()[id] = …`) morreu com `TypeError` (o retorno agora é tupla): não é mutante válido, foi descartado.

**Mesmo padrão no repo inteiro:**
```
grep -rn -E "today\(\)|datetime\.now\(|\.now\(" src --include=*.py
src/core/bot.py:563:            dias = (date.today() - date.fromisoformat(registro.get("em", ""))).days
src/core/bot.py:570:            "em": date.today().isoformat(),
src/core/bot.py:578:        limite = date.today() - timedelta(days=DIAS_MANTER_DESCARTE)
src/core/bot.py:945:        hoje = date.today().isoformat()
src/core/bot.py:993:            semana = resumo_filtrados.marcador_da_semana(date.today())
src/core/bot.py:1009:            desde = (datetime.now(timezone.utc) - timedelta(days=7)).strftime(
src/core/bot.py:1447:        hoje = date.today().isoformat()
src/core/bot.py:1540:            return date.today() > date.fromisoformat(data_fim_iso)
src/scrapers/pci_nacional_scraper.py:90:        hoje = hoje or date.today()
src/utils/saude_fontes.py:84:    hoje = hoje or date.today()

grep -rn -E "self\.[a-zA-Z_]+\s*=\s*.*(\.today\(\)|\.now\()" src --include=*.py
(sem saída: a única ocorrência era a do freio e não existe mais)

grep -rn -E "self\.(_)?(dia|hoje|data)[a-zA-Z_]*\s*=" src --include=*.py
src/core/bot.py:138:        self.dias_fonte_parada = int(
src/core/bot.py:170:        self._dia_do_freio = ""
src/core/bot.py:1449:            self._dia_do_freio = hoje
```
Leitura: as oito do `bot.py` leem e usam na hora (`:563`, `:570`, `:578` contabilidade de descarte; `:945` marcador de alerta no momento do envio; `:993`, `:1009` resumo semanal; `:1447` o que foi consertado; `:1540` prazo). As duas fora do `bot.py` são `hoje = hoje or date.today()` locais de função, usados dentro da mesma chamada: validade de 30 dias no `_parse` do nacional e janela de 21 dias em `saude_fontes`. Não são marcador de «uma vez por dia» guardado durante a rodada; um dia de diferença na virada não muda nada nelas. `scripts/run_daily.sh:40` é o caminho do marcador do dead-man (shell, fora do `toca`, já com ticket próprio). **Nenhum irmão do defeito.**

### Exigência «Padrões»: trecho novo do `CLAUDE.md` em português

**O que fiz** (`4670e9b`, só `CLAUDE.md`, 5 linhas): traduzidos os cinco trechos que esta branch acrescentou — a frase do aviso do freio no item do limite de um por dia, os dois itens novos (marcador só depois da entrega; card de concurso) e a linha de `limite_cards_por_concurso_dia` na lista de config, mais a frase sob a matriz de decisão. Conteúdo preservado; identificadores, nomes de alerta e datas intactos. No `2409baa` uma frase desse trecho mudou de ideia de propósito, porque o comportamento mudou: «lido uma vez por rodada» virou «o dia dele é conferido a cada card», com a regra do mesmo instante.

**Mesmo padrão no repo inteiro** (linhas que a branch acrescentou desde `c4c339d`, com palavras de ligação em inglês):
```
antes:  CLAUDE.md=5  README.md=0  .env.example=0
depois: CLAUDE.md=1  README.md=0  .env.example=0
```
A 1 que sobra é a parte **preexistente** da linha do limite de um por dia («Every bot alert is rate-limited…»), que não é desta branch e não reescrevi; a parte nova dessa linha tem 0. Em `src/core/bot.py` os 3 acertos são palavras-chave de Python (`and`, `with`). README e `.env.example` já nasceram em português.

Pendências:
- T-031 (repasse de `limite_cards_por_concurso_dia` e `dias_fonte_parada` no loader) e T-032 (dead-man do `run_daily.sh`): sem mudança, não são deste ticket.
- Os «539 testes» do README em três lugares: defasado desde antes deste ticket, para a retro.
- Entrega parcial com mais de um chat e resumo por UF: névoa conhecida, decidida pelo arquiteto.
- Para o arquiteto decidir se vale registrar: o resíduo do marcador do *aviso* do freio descrito em «Desvios e riscos» (janela de fração de segundo entre o corte e o envio do aviso).
