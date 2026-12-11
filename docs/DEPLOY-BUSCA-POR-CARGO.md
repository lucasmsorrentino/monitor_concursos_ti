# Deploy: busca e aviso por cargo, nas três áreas

Roteiro para o Lucas executar sozinho, no notebook, com calma. Um comando por bloco, com **o que você
deve ver** depois dele. Se um passo não mostrar o que está escrito, pare nele: os seguintes assumem que
este deu certo.

Este roteiro é da rodada de dezembro/2026. O anterior, `docs/DEPLOY-PCI-MCP.md`, já foi executado e vale
como registro daquela rodada: não o siga de novo, porque as premissas dele (notebook na branch
`fix/ia-sem-login-e-zai`, `origin` parado em `1eb1a1f`) não existem mais.

## O retrato da produção, medido em 11/12/2026

Leitura direta do notebook, antes de escrever este roteiro:

| O quê | Como está hoje |
| :--- | :--- |
| Branch | `main`, em `88263fc` |
| Última varredura com sucesso | `20261211` (a máquina está rodando normalmente) |
| Logs de rodada | 152, de `run_20260612.log` a `run_20261211.log` |
| Linhas no banco | 2308, sendo 1339 EDUCACAO, 512 SOCIOLOGIA_ARTES e 457 TI |
| Linhas por porta | `pci` 1915, `pci_mcp` 193, `gran` 192, `pci_nacional` 8 |
| Elegibilidade | 99 `elegivel`, 99 `filtrado`, 2110 sem valor (linhas de antes da fase) |
| Coluna `cargos` | **ausente** (é a única mudança de schema desta rodada) |
| Chave `cargos_aceitos` | **ausente** do `config/loader.py` de lá |

## O que esta rodada muda

Desde `88263fc` são quatro tickets integrados, em 68 commits na medida de 11/12/2026 (o número cresce
com cada commit de documentação, e não é o que importa conferir):

- **a identidade e a escrita passam a viver na mesma transação protegida**, com o cadeado pedido antes
  da busca, e falha de bloqueio do banco ganha nome próprio no log (`BANCO BLOQUEADO`, com a linha que
  não foi gravada). Comportamento, sem config e sem schema;
- **dois textos errados corrigidos**, um ponteiro de teste e a grafia de um erro nomeado. Nada a fazer;
- **o nome do cargo sobrevive da porta até o card**: coluna `cargos` na tabela `editais`, gravada e
  lida nos três estados (ausente, lista vazia, lista com nome);
- **filtro por nome de cargo, por área**: a chave `cargos_aceitos`. Área sem a chave não tem filtro, e
  é por isso que a rodada é segura mesmo se você colar a config errada: o padrão é não filtrar nada.

Junto vai a configuração das três áreas, que é o que de fato muda o que chega no Telegram. O porquê de
cada lista está em `docs/PLANO-BUSCA-POR-CARGO.md`, seções 7 a 9, com os números que a produziram. Este
roteiro não repete o raciocínio, só executa.

## A ordem importa

A chave `cargos_aceitos` só existe no código novo. Se você colar a configuração **antes** de trazer o
código, o `pci_mcp` das duas áreas novas liga a busca larga e a chave do filtro é ignorada por um loader
que não a conhece: as áreas ficam mais ruidosas, não menos. A ordem é código, depois banco, depois
configuração.

---

## 1. Antes: o retrato da máquina

```bash
cd ~/monitor_concursos_ti
bash scripts/diagnostico_producao.sh | tee ~/diagnostico-monitor-antes-$(date +%F).txt
```

**O que você deve ver:** as seções `== Identidade ==`, `== Ultimo sucesso ==`, `== Saude por dia ==`,
`== Erros recorrentes ==`, `== Falha de credencial ==`, `== Banco ==`, `== Agendamento ==` e
`== Config efetiva ==`, terminando sem erro. O script é somente leitura e sai com 0 mesmo quando algo
está ausente. A cópia fica na sua home.

## 2. Trazer o código

O `origin` já está publicado (em `7aaeb14`), então aqui não tem passo no Windows. O notebook já está em
`main`, então também não tem troca de branch: aquilo era pendência da rodada anterior e está resolvido.

```bash
cd ~/monitor_concursos_ti
git status
```

**O que você deve ver:** `On branch main` e `nothing to commit, working tree clean`. Se aparecer arquivo
modificado, pare e olhe o que é antes de puxar nada.

```bash
git pull
git log --oneline -3
```

**O que você deve ver:** um `Fast-forward` com dezenas de commits. Não confira pelo número nem pela
mensagem do topo, que mudam: o que importa é o `git log` **não** começar mais em `88263fc`.

## 3. Dependências: não há nenhuma nova

Medido no diff de `88263fc` até o topo: o `requirements.txt` não mudou. Para conferir que a venv está inteira:

```bash
.venv/bin/python -c "import requests, dotenv; print('ok')"
```

**O que você deve ver:** `ok`. Não instale nada.

## 4. O banco: uma coluna nova, criada sozinha

A tabela `editais` ganha a coluna `cargos` (texto). Ela é criada por `ALTER TABLE` guardado dentro do
`_ensure_schema`, que roda na subida: aditiva, idempotente, sem `DROP` e sem recriar tabela. **Você não
roda migração nenhuma.** O que você faz é conferir que ela apareceu, depois da primeira subida.

Confira **agora**, antes de subir, para ter o antes:

```bash
cd ~/monitor_concursos_ti
.venv/bin/python -c "
import sqlite3
con = sqlite3.connect('file:data/concursos.db?mode=ro', uri=True)
cols = [r[1] for r in con.execute('PRAGMA table_info(editais)')]
print(len(cols), 'colunas;', 'cargos' in cols and 'cargos PRESENTE' or 'cargos ausente')
"
```

**O que você deve ver:** `19 colunas; cargos ausente`. É o esperado: a coluna entra no passo 6.

## 5. Configuração: as três áreas

O arquivo de segredos é editado por você, no notebook. Este documento mostra **somente** o
`MONITOR_TARGETS_JSON`. `TELEGRAM_TOKEN`, `ZAI_API_KEY` e as demais chaves não aparecem aqui e não
precisam ser tocadas. Chave e token quem grava é você.

Primeiro, a cópia de segurança:

```bash
cp ~/concursos-secrets/monitor.env ~/concursos-secrets/monitor.env.bak-$(date +%F)
ls ~/concursos-secrets/
```

**O que você deve ver:** o `monitor.env` e o novo `monitor.env.bak-AAAAMMDD`.

```bash
nano ~/concursos-secrets/monitor.env
```

Os `chat_ids` abaixo são placeholder: **mantenha os valores que já estão no seu arquivo**. A linha
`MONITOR_TARGETS_JSON` continua sendo **uma única linha**, com os três objetos dentro do mesmo array. O
`python-dotenv` não aceita valor multilinha: JSON quebrado em várias linhas falha em silêncio e o bot cai
no modo legado de área única.

**TI**, que ganha uma chave só, `cargos_aceitos`:

```json
{"area": "TI", "display_name": "Tecnologia da Informacao", "url": "https://blog.grancursosonline.com.br/concursos-ti/", "chat_ids": ["SEU_CHAT_ID"], "keywords_include": ["ti", "tecnologia", "informacao", "sistemas"], "keywords_exclude": ["sociologia", "artes", "pedagogia"], "pci_mcp": true, "pci_mcp_cargos": ["analista de sistemas", "tecnologia da informacao", "desenvolvedor", "programador", "tecnico em informatica", "informatica", "analista de dados", "ciencia da computacao", "banco de dados", "redes", "suporte tecnico", "computacao", "software"], "cargos_aceitos": ["analista", "tecnologo", "nivel superior", "auditor", "perito", "oficial", "gerente", "cientista"], "filtro_salarial": "ativo", "corte_fora_sul": 10000, "ufs_sem_corte": ["PR", "SC", "RS"], "esferas_sem_corte": ["federal"], "cargos_total_inflado": 10, "resumo_filtrados": "semanal"}
```

**EDUCACAO**, que muda de ponta a ponta: sai das portas de HTML e passa a buscar o cargo da carreira
PCC-TAE:

```json
{"area": "EDUCACAO", "display_name": "Educacao", "url": "https://blog.grancursosonline.com.br/concursos-educacao/", "chat_ids": ["SEU_CHAT_ID_EDUCACAO"], "keywords_include": ["assuntos educacionais", "instituto federal", "universidade federal"], "keywords_exclude": [], "pci_mcp": true, "pci_mcp_cargos": ["assuntos educacionais", "tecnico em educacao", "especialista em educacao"], "cargos_aceitos": ["assuntos educacionais"], "filtro_salarial": "ativo", "corte_fora_sul": 10000, "ufs_sem_corte": ["PR", "SC", "RS"], "esferas_sem_corte": ["federal"], "cargos_total_inflado": 10, "resumo_filtrados": "semanal"}
```

**SOCIOLOGIA_ARTES**, que perde filosofia e ganha a lista de artes e dança:

```json
{"area": "SOCIOLOGIA_ARTES", "display_name": "Sociologia e Artes", "url": "https://blog.grancursosonline.com.br/concursos-abertos/", "chat_ids": ["SEU_CHAT_ID_EDUCACAO"], "keywords_include": ["sociologia", "artes", "arte", "danca"], "keywords_exclude": [], "pci_mcp": true, "pci_mcp_cargos": ["arte", "artes", "danca", "sociologia"], "cargos_aceitos": ["sociologia", "sociologo", "sociologa", "professor arte", "professor artes", "peb arte", "peb artes", "docente arte", "docente artes", "professor danca", "peb danca", "profissional artes", "educacao artistica"], "filtro_salarial": "ativo", "corte_fora_sul": 10000, "ufs_sem_corte": ["PR", "SC", "RS"], "esferas_sem_corte": ["federal"], "cargos_total_inflado": 10, "resumo_filtrados": "semanal"}
```

Três coisas que valem reparar nos dois objetos novos. O `pci_slugs` e o `pci_nacional` **saem**, porque o
próprio loader avisa que rodar as portas de HTML junto com a do MCP duplica trabalho (ADR-0001): isso
completa a migração que a ADR decidiu e que nunca aconteceu nessas áreas. O `pci_primeira_carga` sai
junto, e sem efeito nenhum: o modo de primeira carga só governa a porta de HTML por slug, que é a que
está saindo, e de todo jeito ele só liga quando a área tem zero linha com `fonte='pci'`, o que não é o
caso de nenhuma das duas. E o `resumo_filtrados` entra `semanal` nas três, porque ele é o material para
corrigir a lista de cargos com número em vez de palpite.

Salve e valide antes de seguir:

```bash
cd ~/monitor_concursos_ti
.venv/bin/python - <<'PY'
import json, logging, os
from dotenv import dotenv_values
logging.basicConfig(level=logging.WARNING, format="AVISO: %(message)s")
vals = dotenv_values(os.path.expanduser("~/concursos-secrets/monitor.env"))
areas = json.loads(vals["MONITOR_TARGETS_JSON"])
por_area = {a["area"]: a for a in areas}
assert sorted(por_area) == ["EDUCACAO", "SOCIOLOGIA_ARTES", "TI"], sorted(por_area)
esperado = {"TI": 8, "EDUCACAO": 1, "SOCIOLOGIA_ARTES": 13}
for nome, quantos in esperado.items():
    a = por_area[nome]
    assert a["pci_mcp"] is True, nome
    assert not a.get("pci_slugs"), nome
    assert not a.get("pci_nacional"), nome
    assert len(a["cargos_aceitos"]) == quantos, (nome, len(a["cargos_aceitos"]))
    assert a["filtro_salarial"] == "ativo", nome
    assert a["resumo_filtrados"] == "semanal", nome
    assert a["chat_ids"] and all(str(c).strip() for c in a["chat_ids"]), nome
print("JSON ok:", sorted(por_area))

os.environ["MONITOR_TARGETS_JSON"] = vals["MONITOR_TARGETS_JSON"]
from config.loader import load_monitor_targets
alvos = load_monitor_targets(logging.getLogger("deploy"))
for a in alvos:
    print("%-18s cargos_aceitos=%d termos=%d" % (a["area"], len(a["cargos_aceitos"]), len(a["pci_mcp_cargos"])))
PY
```

**O que você deve ver:** `JSON ok: ['EDUCACAO', 'SOCIOLOGIA_ARTES', 'TI']`, as três linhas com as
contagens `8`, `1` e `13`, e **nenhuma linha começando com `AVISO:`**. Aviso do loader aqui significa
chave que ele recusou e devolveu ao padrão, e o padrão é não filtrar: a área ficaria sem o filtro em
silêncio. `AssertionError` ou erro de JSON significa linha quebrada ou objeto mal colado. Nos dois
casos, corrija antes de seguir.

## 6. Ensaio: a rodada de mentirinha

O `--dry-run` varre tudo como produção, decide de verdade, e **não grava no banco nem manda nada ao
Telegram**. É aqui que a coluna nova aparece, porque o `_ensure_schema` roda na subida mesmo em ensaio:

```bash
cd ~/monitor_concursos_ti
MONITOR_ENV_FILE=$HOME/concursos-secrets/monitor.env .venv/bin/python main.py --dry-run > /tmp/dry-run-cargo.log 2>&1; echo "exit=$?"
```

**O que você deve ver:** `exit=0`. Demora alguns minutos, porque o Gran ainda fala com a LLM.

```bash
.venv/bin/python -c "
import sqlite3
con = sqlite3.connect('file:data/concursos.db?mode=ro', uri=True)
cols = [r[1] for r in con.execute('PRAGMA table_info(editais)')]
print(len(cols), 'colunas;', 'cargos' in cols and 'cargos PRESENTE' or 'cargos AUSENTE')
"
```

**O que você deve ver:** `20 colunas; cargos PRESENTE`. Se ainda disser ausente, o `_ensure_schema` não
rodou: pare e olhe o começo do `/tmp/dry-run-cargo.log`.

Agora as três conferências do ensaio.

```bash
grep -c "FILTRADO" /tmp/dry-run-cargo.log
```

**O que você deve ver:** um número bem maior que zero (na medida de 11/12 o crivo salarial sozinho barra
150 concursos nas três áreas somadas).

```bash
grep "FILTRADO" /tmp/dry-run-cargo.log | grep -vE "abaixo_do_corte|municipal_inflado|nenhum_cargo_aceito"
```

**O que você deve ver:** **nada**. São estes três os únicos motivos que silenciam concurso. O
`nenhum_cargo_aceito` é novo nesta rodada: ele é o do filtro de cargo, e a linha dele traz também
`(cargos recusados: ...)`, que é o rastro de qual nome foi recusado. Se aparecer um `sul`, `federal` ou
`sem_evidencia` nesta lista, o filtro está julgando mal: pare, restaure o backup do passo 5 e investigue
antes de qualquer rodada real. (Grep que não acha nada sai sem imprimir e com código 1. Aqui isso é o bom
resultado.)

```bash
grep "nenhum_cargo_aceito" /tmp/dry-run-cargo.log | head -20
```

**O que você deve ver:** nomes de cargo que você de fato não quer. Na TI, `TÉCNICO EM INFORMÁTICA`,
`AUXILIAR DE INFORMÁTICA`, `MONITOR DE INFORMÁTICA`, `PROFESSOR - INFORMÁTICA`. Na educação, concurso de
professor e de pedagogo que entrou pelos termos largos. **Esta é a conferência que mais importa do
roteiro inteiro:** se aparecer aqui um cargo que você queria receber, a lista da área está errada, e o
conserto é editar `cargos_aceitos` no passo 5, não mexer em código.

## 7. A primeira rodada real

O cron roda de hora em hora, no minuto 20. Para não esperar, rode o mesmo comando que ele roda. O `rm` é
só para a rodada não ser pulada pelo marcador do dia:

```bash
cd ~/monitor_concursos_ti
rm -f logs/.last_success_date
scripts/run_daily.sh
```

**O que você deve ver:** o terminal quieto (o script manda tudo para o log do dia) por alguns minutos até
uns 20. Depois, na ordem:

```bash
tail -2 logs/run_$(date +%Y%m%d).log
cat logs/.last_success_date
grep -c "🔑" logs/run_$(date +%Y%m%d).log
grep "FILTRADO" logs/run_$(date +%Y%m%d).log | grep -vE "abaixo_do_corte|municipal_inflado|nenhum_cargo_aceito"
```

**O que você deve ver:** `===== exit=0 AAAA-MM-DD HH:MM:SS =====`; a data de hoje em AAAAMMDD; `0`
alertas de chave; e nada na última linha. `exit=1` é falha, e o catch-up horário tenta de novo sozinho;
olhe o log antes de qualquer coisa. `🔑` diferente de zero é credencial da LLM caída, e aí a rodada de
hoje não é a culpada: o remédio está no `HANDOFF.md`.

### Quantos cards esperar, medido em 11/12/2026

| área | a porta devolve | o crivo salarial barra | o filtro de cargo cala | cards | **inéditos** |
|---|---|---|---|---|---|
| TI | 123 | 62 | 40 | 21 | **0** |
| EDUCACAO | 15 | 8 | 4 | 3 | **2** |
| SOCIOLOGIA_ARTES | 146 | 80 | 8 | 58 | **4** |

**Não é enxurrada: são 6 cards novos**, porque quase tudo que passa já está no banco, e linha conhecida
segue o caminho de atualização, que só notifica com mudança de status. Os 6 são, com nome: `TÉCNICO EM
ASSUNTOS EDUCACIONAIS` no IF Sudeste MG e no IFFar; `PROFESSOR TITULAR - ARTES PLÁSTICAS` na USP;
`PROFESSOR - ARTES` em Riqueza/SC; `PROFESSOR - ARTE` em Cambará/PR; e `PROFESSOR - EDUCAÇÃO ARTÍSTICA`
em Pareci Novo/RS. Os números do dia podem ser outros, porque a porta muda todo dia. O que vale conferir
é a ordem de grandeza: unidades, não dezenas.

```bash
grep -c "🎯" logs/run_$(date +%Y%m%d).log
```

**O que você deve ver:** um número maior que zero. A linha `🎯 Cargo(s):` é nova nesta rodada e só
aparece quando a área tem filtro e o concurso trouxe cargo que passou. Card de área sem filtro sai
idêntico ao de antes, sem essa linha.

E no Telegram: a TI deve parar de trazer técnico em informática; a educação deve trazer técnico em
assuntos educacionais, que é o cargo da carreira; e sociologia e artes devem parar de trazer oficineiro,
instrutor e monitor. O resumo semanal dos filtrados (`🔁 Resumo de filtrados`) chega uma vez por semana,
na rodada que fecha a semana, e semana sem nada filtrado não manda mensagem.

## 8. Depois: o retrato de novo, e a comparação

```bash
cd ~/monitor_concursos_ti
bash scripts/diagnostico_producao.sh | tee ~/diagnostico-monitor-depois-$(date +%F).txt
```

**O que deve ter mudado** em relação ao arquivo do passo 1: o último sucesso apontando para hoje, a
porta `pci_mcp` presente na contagem por fonte das três áreas (e não só da TI), e nenhuma seção de erro
nova. As portas `pci` e `pci_nacional` param de crescer, porque saíram da config das duas áreas. As
linhas antigas delas ficam onde estão: nada é apagado.

## 9. Como voltar atrás

Não há deploy de código para desfazer e não há nada para mexer no banco.

- **Para desligar só o filtro de cargo de uma área:** apague a chave `cargos_aceitos` do objeto dela.
  Chave ausente é área sem filtro, que é o padrão seguro: volta a entrar tudo o que a porta trouxer.
  **Não ponha `[]`**, que é outra coisa: lista vazia explícita é filtro ligado que recusa todo cargo
  nomeado, e cala a área quase inteira.
- **Para uma área voltar às portas de HTML:** reponha `pci_slugs` e `pci_nacional` com os valores do
  backup `monitor.env.bak-AAAAMMDD` e ponha `pci_mcp` em `false`.
- **A coluna `cargos` fica.** Com o filtro desligado ela só guarda o que a porta trouxer, e é ignorada.
  Coluna aditiva não precisa ser desfeita.
- Concurso que já foi silenciado volta a notificar sozinho se você ampliar a lista: a linha dele está
  gravada como `filtrado` com o motivo, e a rodada seguinte reconhece que a recusa foi desfeita e manda
  o card uma vez. A rodada seguinte vem no máximo em uma hora, pelo cron.

## 10. O que o Lucas faz, e o que ninguém faz

- **Faz você:** editar o arquivo de segredos no nano, gravar e trocar credencial quando precisar, rodar
  os comandos deste roteiro, e julgar o que chega no Telegram. Em especial, julgar a lista do passo 6:
  ela é a única parte deste deploy que depende de gosto, e vai estar errada na primeira versão.
- **Não faz ninguém:** nenhum passo pede que um agente escreva, cole ou mova credencial. Segredo não
  entra no repo nem no log; o formatador de logs já limpa token da saída, e este documento mostra só
  nome de chave, nunca valor. Se um agente pedir um token, a resposta é não.
