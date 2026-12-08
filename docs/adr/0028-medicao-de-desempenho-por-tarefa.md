# ADR 0028 — Medição de desempenho por tarefa em `ops.perf_medicoes`

- **Status:** aceito (implementação na etapa 8.2)
- **Data:** 2026-12-02
- **Fase:** 8 — Performance e revisão final
- **Relaciona-se com:** [ADR 0024](0024-orquestracao-por-jobs-e-registro-de-execucao.md) e `docs/design/fase-8-performance.md` (decisões P1 e P2)

## Contexto

O Free Edition em serverless não expõe Spark UI nem consumo de DBU. Para provar que uma otimização ajudou, e para decidir se o ciclo diário cabe na cota, é preciso uma medida estável, repetível e consultável por SQL. O `ops.run_log` guarda uma linha por execução (estado e validações), sem o tempo de cada tarefa.

## Decisão

1. **Custo = tempo.** A medida oficial é a duração de cada tarefa (e do job inteiro), dividida em preparo, execução e limpeza, como o Jobs informa.
2. **Tabela `ops.perf_medicoes`**, uma linha por `(run_id, task_key)`, com a linha especial `__job__` para o ciclo todo, `rotulo` (`linha_de_base`, `8.3_depois`, ...) e `tentativa`.
3. **Notebook `src/ops/02_perf_medicoes`** lê as últimas execuções concluídas do job pelo SDK e grava com `MERGE` (idempotente). Roda sob demanda; a integração ao `run_log` fica para a 8.6, depois que as otimizações estabilizarem.
4. **Leitura de resultado:** compara-se por rótulo, nunca por uma execução isolada; a tarefa de condição `so_prod` aparece com a duração da espera e é ignorada na análise.

## Alternativas consideradas

1. **Tabelas de sistema (`system.*`):** não disponíveis de forma confiável no Free Edition.
2. **Medir dentro de cada notebook (cronômetro no código):** invasivo, não cobre pipelines e duplica o que o Jobs já registra.
3. **Estender o `run_log`:** mistura estado/qualidade com tempo e muda um job estável; adiado.

## Consequências

- Todas as etapas seguintes têm o mesmo "antes e depois" por consulta.
- A medida inclui o preparo do compute, que varia entre execuções; por isso comparamos médias por rótulo e mantemos mais de uma execução por rótulo quando a cota permite.
- Não mede bytes lidos nem custo em dinheiro; esses dados, quando necessários, vêm do histórico de consultas (Query Profile) e entram no relatório como evidência pontual.
