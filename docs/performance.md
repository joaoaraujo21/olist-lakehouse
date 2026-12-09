# Relatório de performance

Fase 8 do projeto. Método: medir, mudar uma coisa, medir de novo, e nenhuma mudança pode alterar um resultado oficial ([desenho](design/fase-8-performance.md), [ADR 0028](adr/0028-medicao-de-desempenho-por-tarefa.md)).

## Resultado do ciclo (`ciclo_batch` em produção, sem dado novo)

| | Linha de base | Depois (1ª) | Depois (2ª) |
|---|---|---|---|
| Ciclo (relógio) | 1.109 s | 887 s | 882 s |
| Compute (preparo + execução das tarefas) | 1.249 s | 862 s | 853 s |

Cerca de **20% menos tempo** e **31% menos compute**.

| Tarefa (preparo + execução, s) | Linha de base | Depois (1ª) | Depois (2ª) |
|---|---|---|---|
| `bronze` | 267 | 110 | 117 |
| `silver` | 82 | 103 | 101 |
| `gold` | 81 | 82 | 91 |
| `metric_views` | 18 | 31 | 31 |
| `perfis_e_grants` | 26 | 39 | 37 |
| `validacao_silver` | 352 | 266 | 243 |
| `validacao_gold` | 122 | 154 | 155 |
| `auditoria_consolidada` | 288 | 62 | 63 |
| `run_log` | 13 | 15 | 15 |

## O que foi tentado

| Hipótese | Mudança | Resultado | Decisão |
|---|---|---|---|
| A auditoria relê o histórico uma vez por tabela | Uma leitura só, com *join* | 286 s → 60 s | Mantida ([ADR 0029](adr/0029-auditoria-com-uma-leitura-e-validacao-sem-materializacao.md)) |
| A validação da silver relê a landing | Materializar a landing em Parquet | Sem ganho demonstrado | Revertida (ADR 0029) |
| A bronze gasta tempo fora da ingestão | Células de estudo e teste só sob demanda | 256 s → 98 s | Mantida ([ADR 0030](adr/0030-bronze-sem-conferencias-no-job-e-validacoes-em-serie.md)) |
| Tarefas paralelas esperam compute | Validações em série | Preparo somado de 197 s → 16 a 25 s | Mantida (ADR 0030) |
| Os pipelines recalculam demais | Análise do log de eventos | A maior parte é inicialização | Sem mudança (ADR 0030) |
| Particionar ou clusterizar ajuda | Experimento em três escalas | Em 5,6 milhões de linhas, ~25 vezes menos bytes lidos; tempo igual | Sem mudança em produção ([ADR 0031](adr/0031-layout-das-tabelas-sem-clustering-em-prod.md)) |
| Há arquivos pequenos demais | `OPTIMIZE` em três tabelas | 26, 8 e 29 arquivos → 1; conteúdo igual | Aplicado (ADR 0031) |

## Garantia de que nada mudou

No ciclo final, depois de todas as mudanças: validação da silver com 96 verificações e 0 reprovadas, validação da gold com 121 e 0 reprovadas, e governança com 17 verificações OK e 1 registro informativo.

## Limites

- O Free Edition não mostra consumo de cota nem a Spark UI; a medida de custo é o tempo das tarefas.
- O tempo de execução varia com o compute recebido: várias tarefas sem mudança de código ficaram mais lentas depois. Só a comparação em condições equivalentes é confiável.
- São poucas amostras (uma de linha de base válida e duas depois).
- Os dados são pequenos; o custo é dominado por inicialização e consultas repetidas, não por volume.

## Como repetir

`src/ops/02_perf_medicoes` grava o tempo por tarefa em `ops.perf_medicoes`; `src/ops/03_experimento_layout` grava o experimento em `ops.perf_layout`.
