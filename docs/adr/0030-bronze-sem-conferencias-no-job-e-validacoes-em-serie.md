# ADR 0030 — Bronze sem células de conferência no job e validações em série

- **Status:** aceito
- **Data:** 2026-12-08
- **Fase:** 8 — Performance e revisão final (etapa 8.4)
- **Relaciona-se com:** [ADR 0024](0024-orquestracao-por-jobs-e-registro-de-execucao.md) e [ADR 0028](0028-medicao-de-desempenho-por-tarefa.md)

## Contexto

Na linha de base, a `bronze` levava 256 s de execução sem nenhum arquivo novo, e a `validacao_silver` esperava de 135 a 346 s antes de começar.

- **Bronze:** o tempo por célula mostrou 46 s de ingestão e cerca de 200 s em células de estudo e teste (comparação com a landing: 148 s; reexecução: 40 s). Nenhuma delas interrompia o job.
- **Preparo:** um teste com notebooks vazios mostrou que, com três tarefas em paralelo, duas esperaram 54 s e 116 s; em série, todas começaram em 1 a 2 s.

## Decisão

1. A bronze ganha o parâmetro `conferencias` (`nao` por padrão). Com `nao`, só a ingestão e a documentação das tabelas rodam; `sim` mantém o notebook completo para estudo e diagnóstico.
2. No `ciclo_batch`, as tarefas depois das Metric Views passam a rodar em série: grants, validação da silver, validação da gold e auditoria.
3. As validações usam `run_if: AT_LEAST_ONE_SUCCESS`: uma validação reprovada não impede a seguinte, e a falha das Metric Views impede as duas.
4. Os pipelines não mudam: a maior parte do tempo deles é inicialização (61 de 80 s na silver, 41 de 73 s na gold) e o maior recálculo, o de `fact_orders`, leva 7 s.

## Evidências

| Medida | Antes | Depois |
|---|---|---|
| `bronze` sem dado novo, execução (tarefa avulsa) | 256 s | 88 s |
| Preparo de 3 tarefas (teste com notebooks vazios) | 2, 54 e 116 s | 2, 1 e 2 s |
| Total desse teste | 197 s | 139 s |

No `ciclo_batch` em `prod` (uma execução de cada lado, junto com a mudança do ADR 0029):

| Medida | Antes | Depois |
|---|---|---|
| Ciclo (relógio) | 1.109 s | 887 s |
| Compute (preparo + execução) | 1.249 s | 862 s |
| Preparo somado das tarefas | 197 s | 25 s |

A execução da `validacao_silver` subiu de 175 s para 264 s sem mudança de código: quando a tarefa reaproveita o compute, executa mais devagar do que quando espera um novo. Somando preparo e execução, ela ainda ficou menor (353 s → 266 s).

## Alternativas consideradas

1. **Apagar as células de conferência:** perderia o material de estudo e o diagnóstico manual.
2. **Rodar os 10 *streams* da bronze em paralelo:** mais complexidade para um trecho que já é o menor; fica para depois, se necessário.
3. **Manter o paralelismo:** o ganho de tempo não compensa o compute extra numa cota diária.

## Consequências

- (+) O job deixa de gastar cota com verificações que não protegiam nada.
- (−) A comparação por dia entre landing e bronze só acontece sob demanda; o total por entidade continua na `validacao_silver`.
- (−) Em série, o tempo das duas validações se soma; o ganho no ciclo vem de eliminar a espera por compute, e é menor que o da bronze.
- Se o ambiente mudar para um compute sem essa espera, vale reavaliar o paralelismo.
