---
id: T-035
titulo: O numero que distingue o orgao, invisivel para a heuristica de identidade
tipo: bug
nivel: M+
status: backlog
repo: principal
spec: [SPEC-003, R-105]
depende_de: [T-028]
toca: [src/utils/text.py, tests/test_text_utils.py, docs/adr/0005-identidade-do-concurso.md, CLAUDE.md]
recursos: []
afinidade:
retornos: 0
---
# T-035 · O numero que distingue o orgao, invisivel para a heuristica de identidade

## Contexto

O `mesma_entidade` do `src/utils/text.py` e o quarto e ultimo passo da ordem de identidade, e o unico que
cruza fontes: o Gran e o PCI escrevem o nome do mesmo orgao de formas diferentes. Ele compara so os tokens
**discriminantes**, descontando os tipos genericos de orgao, e recusa o casamento quando os dois nomes trazem
UF conhecida e as UFs diferem.

O defeito: **o numero que nomeia o orgao nao e token**. O `tokens_nome` extrai so tokens em MAIUSCULA de duas
letras ou mais, entao digito nenhum entra. "Concurso TRF 2" e "Concurso TRF 6" tem o mesmo conjunto
discriminante, `{trf}`, e o `mesma_entidade` responde `True`. O guarda da UF nao salva o caso, porque exige
UF conhecida nos **dois** nomes, e "Concurso TRF 2" nao tem nenhuma.

Sintoma, reproduzido em 01/12/2026:

```
mesma_entidade("Concurso TRF 2",         "Concurso TRF 6")         -> True   (esperado False)
mesma_entidade("Concurso TRF 3 (MS/SP)", "Concurso TRF 2")         -> True   (esperado False)
mesma_entidade("Concurso TRF 3 (MS/SP)", "Concurso TRF 6")         -> True   (esperado False)
```

O que isso causa hoje, em silencio: um item do TRF 2 que chegue sem `pci_id` e sem link ja conhecido cai no
quarto passo da busca e **casa com a linha do TRF 6**. A escrita vai para a linha errada, com o prazo e a fase
do outro tribunal, e nada no log diz que isso aconteceu, porque do ponto de vista do codigo foi um casamento
normal. Nao e caso hipotetico: as tres linhas existem em producao, na area TI, com `pci_id` nulo nas tres (ids
1259, 1318 e 1405, medidos em leitura sobre as 1945 linhas de `editais`).

A regra esta na SPEC-003 como **R-105**. A familia e grande: TRF, TRT, TRE, regioes, varas, zonas.

## Critério de aceite
- [ ] `mesma_entidade` devolve `False` para os tres pares do Contexto, e os tres entram como teste com os
      nomes literais de producao
- [ ] O numero passa a discriminar nos dois sentidos: nome com numero nao casa com nome de numero diferente,
      **e** continua casando quando o numero e o mesmo em grafias diferentes (`"TRF 2"` com
      `"Concurso TRF 2 - 2a Regiao"`, se os demais tokens permitirem)
- [ ] **Ano nao e discriminante.** Numero de 4 digitos entre 1900 e 2100 e ano de edital, nao nome de orgao:
      `"Concurso Prefeitura de Patis (MG)"` e `"Prefeitura de Patis - MG 2026"` continuam casando
- [ ] **O veredito de antes e depois, par por par, sobre a lista real de nomes de producao.** O relatorio
      traz a tabela dos pares que mudaram de veredito, e **nenhum par muda sem uma linha escrita que diga
      por que a mudanca esta certa**. Este e o aceite mais importante: a funcao decide quem casa com quem no
      sistema inteiro, e um par que deixa de casar sem motivo vira duplicata nova no banco
- [ ] Nenhum teste de identidade do ticket da migracao afrouxado, renomeado ou apagado. Os nomes de
      `"Prefeitura de Ponta Grossa"` x `"Prefeitura de Ponta Pora"` e de `"Camara de Tres Coracoes - MG"` x
      `"Camara de Tres Lagoas - MS"` continuam nao casando, pelos mesmos motivos de hoje
- [ ] Suite inteira verde
- [ ] A ADR-0005 e o `CLAUDE.md` descrevem o numero como token discriminante, no mesmo lugar em que hoje
      descrevem o desconto dos tipos genericos e o veto por UF

## Plano de testes
Costura: `mesma_entidade` e `tokens_nome` do `src/utils/text.py`, direto, que e onde a regra mora; mais um
teste pela costura publica `DatabaseManager.buscar_registro`, que prova que o item do TRF 2 nao casa mais com
a linha do TRF 6. Pega: o veredito de identidade e o casamento. Nao pega: a fusao, que e do `manager.py` e
tem guarda propria.
Oráculo: os nomes reais de producao e o veredito escrito a mao, par por par. **Nao leia o esperado da funcao
de hoje:** e justamente ela que esta errada.

Vermelhos no commit `test:`:
- `test_trf_de_numeros_diferentes_nao_e_o_mesmo_orgao` — os tres pares do Contexto.
- `test_item_de_trf_2_nao_casa_com_a_linha_de_trf_6` — pela costura publica, com as tres linhas plantadas
  como estao em producao.
- `test_numero_igual_em_grafias_diferentes_continua_casando` — a outra direcao, para a correcao nao virar
  uma recusa geral.
- `test_ano_de_quatro_digitos_nao_distingue_orgao` — o ano nao entra na conta.

## Fora do escopo
- A fusao e a tabela de decisao do nome: entregues no ticket do R-100, que tem guarda propria para este
  mesmo caso. Aqui a correcao e no casamento, nao na fusao.
- A ordem de identidade (`pci_id`, link especifico, `(area, nome)`, entidade) e o desempate por menor `id`.
  Provados em seis pareceres; nao se reescrevem.
- Reparar as linhas que ja foram gravadas na linha errada. Pede julgamento do dono e e outro ticket.
- O indice de unicidade e a migracao.

## Notas do arquiteto

**Por que M+ e nao G−:** a regra e curta e o oraculo e medivel par por par, que e o que faltava no ticket da
migracao e custou seis pareceres. Nao ha contrato novo, nem concorrencia, nem estado a enumerar. O que exige
o sinal `+` e a consequencia: a funcao decide quem casa com quem em todo o sistema, e por isso o aceite do
veredito antes-e-depois vale mais que todos os outros juntos. **Condicao de subir para G−:** se o
antes-e-depois mostrar mais de uns poucos pares mudando, a regra nao e curta como esta nota supoe, e o ticket
volta para o arquiteto em vez de seguir no chute.

**A medida de producao, feita em 01/12/2026, em leitura, sem escrever nada:** 1945 linhas em `editais`, 60
grupos de mesma entidade na mesma area, 47 deles com chaves que discordam. Pares fundiveis com numero nos
dois lados e diferente: 3, todos TRF. Com numero em um lado so: nenhum. O script da medida foi descartavel;
quem cumprir este ticket escreve o proprio, e **sobre a lista inteira de nomes, nao so sobre os grupos**,
porque a pergunta aqui e sobre casamento, nao sobre fusao.

**Nao versione a lista de nomes de producao.** O banco nao entra no repo. Rode a medida contra um caminho de
banco passado por argumento, e leve para o repo so os nomes dos casos que viraram teste.

**O que nao resolve:** mexer no `extrair_uf`. O par TRF 2 x TRF 6 nao tem UF em nenhum dos dois lados, e o
guarda de UF exige as duas. A correcao e no que conta como token discriminante.
