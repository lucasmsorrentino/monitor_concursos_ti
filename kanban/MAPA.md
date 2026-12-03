# Mapa de trabalho — monitor-concursos

> Gerado por `esteira.py mapa` em 2026-12-03 16:10. Não edite à mão: mude os tickets e gere de novo.

## Resumo

- 38 tickets: 3 backlog, 1 pronto, 1 revisando, 33 integrado
- Caminho crítico restante (peso 12): T-037 → T-038 → T-019 → T-030
- Ondas: 11; paralelismo máximo: 18 tickets numa onda
- Validação: 0 erro(s), 0 aviso(s)

## Ondas — o que vem antes e o que roda junto

Tudo numa onda pode rodar em paralelo; uma onda só começa quando as dependências dela estão integradas. ★ = caminho crítico (atraso aqui atrasa o fim).

### Onda 0 — começa já (18 em paralelo)

| Ticket | Nível | Executor | Repo | Status | Título |
|---|---|---|---|---|---|
| T-001 | P+ | glm-flash (high) | principal | integrado | Teto do concurso a partir do texto do PCI |
| T-002 | M+ | glm (high) | principal | integrado | Esfera do orgao pelo nome |
| T-003 | G- | opus (high) | principal | integrado | Elegibilidade: a decisao de silencio, pura |
| T-004 | M+ | glm (high) | principal | integrado | Porta do PCI pelo servidor MCP |
| T-005 | M+ | glm (high) | principal | integrado | Schema v6 e listar_filtrados no banco |
| T-006 | M- | glm | principal | integrado | Config por area: as oito chaves novas |
| T-007 | M- | glm | principal | integrado | Texto do resumo semanal de filtrados |
| T-008 | P+ | glm-flash (high) | principal | integrado | Script de diagnostico da producao |
| T-013 | M- | glm | principal | integrado | Matar as nove mutacoes que sobreviveram na decisao de elegibilidade |
| T-014 | M- | glm | principal | integrado | Matar as mutacoes sobreviventes na esfera e na porta do MCP |
| T-015 | M- | glm | principal | integrado | Estreitar as assercoes frouxas do loader, do bot e do resumo |
| T-016 | P- | glm-flash | principal | integrado | A porta do MCP e o filtro no retrato do diagnostico |
| T-017 | M- | glm | principal | integrado | Conferir que a rechave de fonte nao perdeu concurso |
| T-018 | P- | glm-flash | principal | integrado | ADR do fuso: banco em UTC, log em hora local |
| T-020 | G- | opus (high) | principal | integrado | Identidade do concurso: o pci_id que discorda vence o nome |
| T-021 | M- | glm | principal | integrado | Cota da LLM com hora de reset nao e falha generica |
| T-025 | P- | glm-flash | principal | integrado | Secao 8 do DIAGNOSTICO.md defasada desde a porta do MCP |
| T-037 ★ | M+ | glm (high) | principal | revisando | O cargo sobrevive da porta ate o card |

### Onda 1 — depois de T-004, T-006, T-020, T-021, T-037 (5 em paralelo)

| Ticket | Nível | Executor | Repo | Status | Título |
|---|---|---|---|---|---|
| T-009 | M+ | glm (high) | principal | integrado | Porta do MCP ligada na rodada do bot |
| T-022 | P+ | glm-flash (high) | principal | integrado | O catch-up horario nao roda antes do reset conhecido |
| T-023 | M- | glm | principal | backlog | Reparar as cinco linhas de identidade colidida |
| T-026 | M- | glm | principal | integrado | Colisao de identidade tambem chega ao alerta do dia |
| T-038 ★ | M+ | glm (high) | principal | pronto | Filtro por nome de cargo, por area |

### Onda 2 — depois de T-001, T-002, T-003, T-005, T-007, T-009, T-021, T-026 (2 em paralelo)

| Ticket | Nível | Executor | Repo | Status | Título |
|---|---|---|---|---|---|
| T-010 | G- | opus (high) | principal | integrado | Filtro ativo na matriz de decisao e resumo semanal |
| T-024 | M- | glm | principal | integrado | Freio de renotificacao por concurso e por dia |

### Onda 3 — depois de T-010, T-015, T-024, T-037, T-038 (4 em paralelo)

| Ticket | Nível | Executor | Repo | Status | Título |
|---|---|---|---|---|---|
| T-011 | P+ | glm-flash (high) | principal | integrado | Docs: README, CLAUDE.md e roteiro de deploy |
| T-019 ★ | M- | glm | principal | backlog | O concurso filtrado pelo MCP que o Gran acha depois |
| T-031 | P+ | glm-flash (high) | principal | integrado | As chaves por area que o loader descarta: o limite do freio e os dias de fonte parada |
| T-032 | P+ | glm-flash (high) | principal | integrado | O dead-man do run_daily.sh marca o dia mesmo quando o aviso nao chega |

### Onda 4 — depois de T-011, T-019, T-032 (3 em paralelo)

| Ticket | Nível | Executor | Repo | Status | Título |
|---|---|---|---|---|---|
| T-012 | P- | glm-flash | principal | integrado | Deploy no notebook de producao |
| T-030 ★ | M- | glm | principal | backlog | O alerta de credencial e de cota tambem sai na rodada interrompida |
| T-034 | M- | glm | principal | integrado | A regressao versionada do dead-man, no molde de teste de shell que o repo ja tem |

### Onda 5 — depois de T-031, T-034 (1 em paralelo)

| Ticket | Nível | Executor | Repo | Status | Título |
|---|---|---|---|---|---|
| T-033 | P- | glm-flash | principal | integrado | Os documentos que envelheceram sozinhos: a chave que o loader ja repassa e a contagem de testes escrita a mao |

### Onda 6 — depois de T-020, T-026, T-033 (1 em paralelo)

| Ticket | Nível | Executor | Repo | Status | Título |
|---|---|---|---|---|---|
| T-028 | G- | opus (high) | principal | integrado | A regra de nome e de fusao, escrita como tabela de decisao |

### Onda 7 — depois de T-028 (1 em paralelo)

| Ticket | Nível | Executor | Repo | Status | Título |
|---|---|---|---|---|---|
| T-035 | M+ | glm (high) | principal | integrado | O numero que distingue o orgao, invisivel para a heuristica de identidade |

### Onda 8 — depois de T-020, T-026, T-028, T-035 (1 em paralelo)

| Ticket | Nível | Executor | Repo | Status | Título |
|---|---|---|---|---|---|
| T-027 | M+ | glm (high) | principal | integrado | Identidade e escrita na mesma transacao protegida |

### Onda 9 — depois de T-020, T-026, T-027, T-028 (1 em paralelo)

| Ticket | Nível | Executor | Repo | Status | Título |
|---|---|---|---|---|---|
| T-029 | P+ | glm-flash (high) | principal | integrado | Constante duplicada e caso acentuado no teste da ordem sem pci_id |

### Onda 10 — depois de T-027, T-029, T-035 (1 em paralelo)

| Ticket | Nível | Executor | Repo | Status | Título |
|---|---|---|---|---|---|
| T-036 | P- | glm-flash | principal | integrado | Dois textos errados: o mapa de teste da N05 e a grafia do erro nomeado |

## Conflitos de arquivo

Nenhum: tickets paralelos não tocam os mesmos arquivos.

## Recursos

- **notebook** (do dono): T-023 — só sai com a linha «Recurso notebook: feito» no ticket

## Gargalos (quem mais destrava)

- T-020: 5 ticket(s) dependem dele diretamente
- T-026: 4 ticket(s) dependem dele diretamente
- T-024: 3 ticket(s) dependem dele diretamente
- T-028: 3 ticket(s) dependem dele diretamente
- T-037: 2 ticket(s) dependem dele diretamente

## Grafo

```mermaid
graph LR
  subgraph O0["Onda 0"]
    T001["T-001 · P+ · Teto do concurso a partir do texto do PC"]
    T002["T-002 · M+ · Esfera do orgao pelo nome"]
    T003["T-003 · G- · Elegibilidade: a decisao de silencio, pu"]
    T004["T-004 · M+ · Porta do PCI pelo servidor MCP"]
    T005["T-005 · M+ · Schema v6 e listar_filtrados no banco"]
    T006["T-006 · M- · Config por area: as oito chaves novas"]
    T007["T-007 · M- · Texto do resumo semanal de filtrados"]
    T008["T-008 · P+ · Script de diagnostico da producao"]
    T013["T-013 · M- · Matar as nove mutacoes que sobreviveram "]
    T014["T-014 · M- · Matar as mutacoes sobreviventes na esfer"]
    T015["T-015 · M- · Estreitar as assercoes frouxas do loader"]
    T016["T-016 · P- · A porta do MCP e o filtro no retrato do "]
    T017["T-017 · M- · Conferir que a rechave de fonte nao perd"]
    T018["T-018 · P- · ADR do fuso: banco em UTC, log em hora l"]
    T020["T-020 · G- · Identidade do concurso: o pci_id que dis"]
    T021["T-021 · M- · Cota da LLM com hora de reset nao e falh"]
    T025["T-025 · P- · Secao 8 do DIAGNOSTICO.md defasada desde"]
    T037["T-037 · M+ · O cargo sobrevive da porta ate o card"]
  end
  subgraph O1["Onda 1"]
    T009["T-009 · M+ · Porta do MCP ligada na rodada do bot"]
    T022["T-022 · P+ · O catch-up horario nao roda antes do res"]
    T023["T-023 · M- · Reparar as cinco linhas de identidade co"]
    T026["T-026 · M- · Colisao de identidade tambem chega ao al"]
    T038["T-038 · M+ · Filtro por nome de cargo, por area"]
  end
  subgraph O2["Onda 2"]
    T010["T-010 · G- · Filtro ativo na matriz de decisao e resu"]
    T024["T-024 · M- · Freio de renotificacao por concurso e po"]
  end
  subgraph O3["Onda 3"]
    T011["T-011 · P+ · Docs: README, CLAUDE.md e roteiro de dep"]
    T019["T-019 · M- · O concurso filtrado pelo MCP que o Gran "]
    T031["T-031 · P+ · As chaves por area que o loader descarta"]
    T032["T-032 · P+ · O dead-man do run_daily.sh marca o dia m"]
  end
  subgraph O4["Onda 4"]
    T012["T-012 · P- · Deploy no notebook de producao"]
    T030["T-030 · M- · O alerta de credencial e de cota tambem "]
    T034["T-034 · M- · A regressao versionada do dead-man, no m"]
  end
  subgraph O5["Onda 5"]
    T033["T-033 · P- · Os documentos que envelheceram sozinhos:"]
  end
  subgraph O6["Onda 6"]
    T028["T-028 · G- · A regra de nome e de fusao, escrita como"]
  end
  subgraph O7["Onda 7"]
    T035["T-035 · M+ · O numero que distingue o orgao, invisive"]
  end
  subgraph O8["Onda 8"]
    T027["T-027 · M+ · Identidade e escrita na mesma transacao "]
  end
  subgraph O9["Onda 9"]
    T029["T-029 · P+ · Constante duplicada e caso acentuado no "]
  end
  subgraph O10["Onda 10"]
    T036["T-036 · P- · Dois textos errados: o mapa de teste da "]
  end
  T004 --> T009
  T006 --> T009
  T001 --> T010
  T002 --> T010
  T003 --> T010
  T005 --> T010
  T007 --> T010
  T009 --> T010
  T010 --> T011
  T011 --> T012
  T015 --> T019
  T024 --> T019
  T037 --> T019
  T038 --> T019
  T021 --> T022
  T020 --> T023
  T021 --> T024
  T026 --> T024
  T020 --> T026
  T020 --> T027
  T026 --> T027
  T028 --> T027
  T035 --> T027
  T020 --> T028
  T026 --> T028
  T033 --> T028
  T020 --> T029
  T026 --> T029
  T028 --> T029
  T027 --> T029
  T019 --> T030
  T024 --> T031
  T024 --> T032
  T031 --> T033
  T034 --> T033
  T032 --> T034
  T028 --> T035
  T035 --> T036
  T027 --> T036
  T029 --> T036
  T037 --> T038
  classDef integrado fill:#d1fae5,stroke:#059669
  class T001,T002,T003,T004,T005,T006,T007,T008,T009,T010,T011,T012,T013,T014,T015,T016,T017,T018,T020,T021,T022,T024,T025,T026,T027,T028,T029,T031,T032,T033,T034,T035,T036 integrado
  classDef revisando fill:#ede9fe,stroke:#7c3aed
  class T037 revisando
  classDef critico stroke-width:3px
  class T037,T038,T019,T030 critico
```
