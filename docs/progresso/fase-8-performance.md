# Fase 8 — Performance e revisão final

- **Período:** iniciada em 2026-12-02
- **Status:** ✅ concluída em 2026-12-08

## Objetivo

**Negócio:** a plataforma precisa caber no orçamento; aqui, na cota gratuita do Free Edition, onde estourar a cota derruba o compute pelo resto do dia.

**Técnico (Roadmap e Escopo Técnico):** diagnóstico com Spark UI e Query Profile; *skew*, *shuffle*, arquivos pequenos, *broadcast*, AQE, `OPTIMIZE`; comparação de particionamento e *liquid clustering*; relatório antes e depois. **Entrega:** documento de performance, README final, diagrama de arquitetura e ADRs.

## Pendências herdadas

Todas resolvidas ou registradas como limite na 8.6 ([ADR 0032](../adr/0032-decisoes-de-encerramento.md)).

## Etapas

Desenho completo em [docs/design/fase-8-performance.md](../design/fase-8-performance.md).

| Etapa | Entrega | Branch | Status |
|---|---|---|---|
| 8.1 | Desenho, levantamento e decisões P1 a P8 | `fase-8.1/desenho-performance` | ✅ aprovada em 2026-12-02 |
| 8.2 | Linha de base e `ops.perf_medicoes` | `fase-8.2/linha-de-base` | ✅ concluída (PR #26) |
| 8.3 | Validações e auditoria | `fase-8.3/validacoes-e-auditoria` | ✅ concluída (PR #27) |
| 8.4 | Pipelines e bronze | `fase-8.4/pipelines-e-bronze` | ✅ concluída (PR #28) |
| 8.5 | Layout das tabelas | `fase-8.5/layout-das-tabelas` | ✅ concluída |
| 8.6 | Agenda, pendências, README final, diagrama, relatório e encerramento | `fase-8.6/revisao-final` | ✅ concluída |

## O que foi feito

### 8.1 — Desenho (2026-12-02)

Levantamento somente de leitura do ambiente:

- **Dados pequenos:** as 10 tabelas da bronze somam cerca de 41 MB (a maior, `geolocation`, tem 12 MB); nenhuma tabela usa *liquid clustering* ou particionamento.
- **Arquivos pequenos:** só três tabelas fragmentadas (`bronze.sellers` com 26 arquivos para 0,2 MB, `ops.simulator_chaos_log` com 29 e `bronze.order_status_events` com 8).
- **Ciclo `ciclo_batch` em produção:** 1.109 s (cerca de 18 min). Maiores tarefas: `validacao_silver` 353 s (177 s de preparo), `auditoria_consolidada` 289 s, `bronze` 267 s sem dado novo e `validacao_gold` 122 s; os dois pipelines levam cerca de 82 s cada.
- **Materialized views da gold:** dimensões e a maioria dos agregados incrementais; `fact_orders` sem técnica incremental nas atualizações observadas.
- **Conclusão:** o custo vem de tempo fixo e de consultas repetidas, não do volume. A maior alavanca provável é refatorar validações e auditoria.

Resultado: documento de desenho com 8 decisões (P1 a P8), todas aprovadas como recomendadas em 2026-12-02.

### 8.2 — Linha de base e `ops.perf_medicoes` (2026-12-02)

- **Notebook `src/ops/02_perf_medicoes`:** lê pelo SDK as últimas execuções concluídas de um job e grava uma linha por tarefa (mais a linha `__job__` do ciclo) em `ops.perf_medicoes`, com `MERGE` por `(run_id, task_key, tentativa)`, rótulo da medição, estado, início, fim, duração, preparo, execução, limpeza e tentativa. ADR 0028.
- **Execução em prod** (rótulo `linha_de_base`): duas execuções do `ciclo_batch` concluídas; a primeira falhou (1.085 s, validação da exclusão LGPD, corrigida na 7.5) e a segunda passou (1.109 s). A linha de base válida é a segunda:

| Tarefa | Duração (s) | Preparo (s) | Execução (s) |
|---|---|---|---|
| `__job__` (ciclo) | 1.108,8 | | |
| `validacao_silver` | 352,7 | 177,0 | 175,0 |
| `auditoria_consolidada` | 288,6 | 2,0 | 286,0 |
| `bronze` | 267,2 | 11,0 | 256,0 |
| `validacao_gold` | 122,2 | 1,0 | 121,0 |
| `silver` | 82,7 | 0,0 | 82,0 |
| `gold` | 81,7 | 0,0 | 81,0 |
| `perfis_e_grants` | 26,7 | 2,0 | 24,0 |
| `metric_views` | 18,8 | 3,0 | 15,0 |
| `run_log` | 13,9 | 1,0 | 12,0 |

- **Leitura — caminho crítico:** `bronze` → `silver` → `gold` → `metric_views` → `validacao_silver` → `auditoria_consolidada` → `run_log` (267 + 83 + 82 + 19 + 353 + 289 + 14 ≈ 1.107 s, igual ao ciclo). `validacao_gold` (122 s) e `perfis_e_grants` (27 s) rodam em paralelo com `validacao_silver` e **não** estão no caminho crítico: otimizá-las só ajuda no custo de computação, não no tempo do ciclo. A `validacao_silver` (353 s) e a `auditoria_consolidada` (289 s) sozinhas são 58% do ciclo. A tarefa de condição `so_prod` aparece com 588 s: é espera até ser liberada, não custo; fica fora da análise.
- **Limite:** só há uma execução válida na linha de base; as medições seguintes repetem o ciclo para ter média por rótulo, respeitando a cota.

### 8.3 — Validações e auditoria (2026-12-07)

- **Auditoria (`src/governanca/05_auditoria_e_validacao_consolidada`):** uma leitura do histórico de consultas no lugar de uma por tabela com dado pessoal, e resultado trazido uma vez. Execução da tarefa: **286 s → 70 s**.
- **Equivalência:** consultas a dado pessoal idênticas entre o método antigo e o novo (98 linhas, 74,2 s → 5,9 s); validação consolidada com 18 linhas e 0 reprovadas.
- **Validação da silver:** materializar a landing em Parquet foi testado e revertido (ver a correção da leitura desse teste na seção da medida do ciclo). O resultado das 96 verificações foi o mesmo nos dois métodos.
- **Achado para a 8.4:** o preparo da tarefa `validacao_silver` (135 a 346 s) é o maior custo dela e vem do desenho do job, não do código.
- **Pendente:** os tempos acima são de execuções avulsas dos notebooks. A medida do ciclo (rótulo `8.3_depois`) depende da implantação em `prod` depois do merge.
- Decisão em [ADR 0029](../adr/0029-auditoria-com-uma-leitura-e-validacao-sem-materializacao.md).

### 8.4 — Pipelines e bronze (2026-12-08)

- **Bronze:** dos 256 s de execução, 46 s eram ingestão; o resto eram células de estudo e teste. Parâmetro `conferencias` (`nao` por padrão): execução avulsa em **88 s**, 10 entidades com 0 linhas (sem arquivo novo).
- **Preparo das tarefas:** teste com notebooks vazios confirmou que tarefas paralelas esperam um compute novo (54 e 116 s) e em série começam em 1 a 2 s. O `ciclo_batch` passou a rodar em série depois das Metric Views.
- **Pipelines:** medidos pelo log de eventos, **sem mudança**: 61 de 80 s (silver) e 41 de 73 s (gold) são inicialização; o maior recálculo (`fact_orders`) leva 7 s.
- **Validação:** lint e `bundle validate` (dev e prod) sem erro.
- **Pendente:** implantar em `prod`, rodar o `ciclo_batch` e gravar a medida `8.4_depois`, que cobre as etapas 8.3 e 8.4 juntas.
- Decisão em [ADR 0030](../adr/0030-bronze-sem-conferencias-no-job-e-validacoes-em-serie.md).

### Implantação em prod e correção da validação da gold (2026-12-08)

- **Implantação** da `main` (PR #28) em `prod`: só o `ciclo_batch` mudou; nada criado nem apagado.
- **Primeira execução do ciclo:** falhou em `validacao_gold`, com 10 verificações reprovadas, todas por causa dos 2 pedidos de cliente excluído pela LGPD. Bronze, silver, gold, Metric Views, grants e validação da silver passaram.
- **Causa:** a correção feita na etapa 7.5 (descontar esses pedidos e tolerar ambiente com poucos dados) nunca foi para o repositório. Ela existia só nos arquivos implantados na 7.5, e a nova implantação a substituiu.
- **Correção:** `src/quality/04_validacao_gold` com a versão da 7.5; execução avulsa em `prod` sem reprovadas. Os demais arquivos implantados foram comparados com as cópias de referência e nenhum outro ficou para trás.
- **Lição:** o que está implantado em `prod` tem que sair da `main`; ajuste feito durante uma implantação precisa voltar para o repositório na mesma etapa.

### Medida do ciclo depois da 8.3 e da 8.4 (2026-12-08)

Ciclo implantado da `main` e concluído sem falha (rótulo `8.4_depois`):

| Tarefa | Linha de base: preparo + execução (s) | Depois: preparo + execução (s) |
|---|---|---|
| `bronze` | 11 + 256 | 12 + 98 |
| `silver` | 0 + 82 | 0 + 103 |
| `gold` | 0 + 81 | 0 + 82 |
| `metric_views` | 3 + 15 | 3 + 28 |
| `perfis_e_grants` | 2 + 24 | 2 + 37 |
| `validacao_silver` | 177 + 175 | 2 + 264 |
| `validacao_gold` | 1 + 121 | 2 + 152 |
| `auditoria_consolidada` | 2 + 286 | 2 + 60 |
| `run_log` | 1 + 12 | 2 + 13 |
| **Compute (soma)** | **1.249** | **862 (−31%)** |
| **Ciclo (relógio)** | **1.109** | **887 (−20%)** |

- **Onde houve ganho:** auditoria, bronze e o fim da espera por compute.
- **Onde não houve:** várias tarefas sem mudança de código ficaram mais lentas. Na `validacao_silver`, o histórico de execuções mostra dois grupos: com preparo longo (compute novo), 175 e 206 s de execução; com preparo de 2 a 3 s, 264 a 313 s, inclusive antes das mudanças desta fase. O tempo de execução depende do compute recebido; a causa não é visível no serverless.
- **Correção da 8.3:** o teste de materialização (266 s) foi comparado com uma execução de preparo longo. Nas mesmas condições, as execuções sem materialização levam 264 a 313 s: não houve piora, e também não há ganho demonstrado. A decisão de não materializar continua.
- **Correção no notebook de medição:** o `limit` do `list_runs` do SDK é o tamanho da página, e o notebook lia o histórico inteiro; uma execução com *retry* repetia a chave do `MERGE` e a gravação falhava. Passou a cortar no número pedido e a incluir a tentativa na chave.
- **Limite:** uma execução de cada lado. Diferenças de dezenas de segundos por tarefa estão dentro da variação observada.

### 8.5 — Layout das tabelas (2026-12-08)

- **Experimento (`src/ops/03_experimento_layout`):** três layouts em três escalas, resultados em `ops.perf_layout`. Até 20 MB não há diferença; em 5,6 milhões de linhas o *liquid clustering* lê cerca de 25 vezes menos bytes, sem mudança perceptível no tempo. As tabelas de teste são apagadas no fim.
- **Duas medidas descartadas:** a primeira rodada filtrava um mês que não existe nos dados (o simulador desloca as datas) e as cópias quase iguais comprimiam a ponto de a escala não crescer. O notebook passou a tirar o mês dos próprios dados, variar o identificador por cópia e falhar se uma consulta não retornar linhas.
- **`OPTIMIZE` (`src/ops/04_optimize_tabelas`):** `bronze.sellers` 26 → 1 arquivo, `bronze.order_status_events` 8 → 1, `ops.simulator_chaos_log` 29 → 1; linhas e conteúdo iguais; segunda execução sem nada a fazer.
- **Pendente:** as validações completas depois do `OPTIMIZE` entram no ciclo da 8.6.
- Decisão em [ADR 0031](../adr/0031-layout-das-tabelas-sem-clustering-em-prod.md).

### 8.6 — Revisão final (2026-12-08)

- **`clean_events`:** data ilegível passa a ser descartada em vez de derrubar o *stream*; 2 testes no lugar do que registrava o erro (26 testes no total). A bronze atual não tem nenhuma data ilegível, então nenhum resultado muda.
- **Ciclo final** (rótulo `final`): 882 s, todas as tarefas concluídas; validação da silver 96 verificações e 0 reprovadas, da gold 121 e 0 reprovadas, governança 17 OK. Fecha a pendência do `OPTIMIZE` da 8.5.
- **Entregas:** [relatório de performance](../performance.md), README final com diagrama em Mermaid e [ADR 0032](../adr/0032-decisoes-de-encerramento.md).

## Encerramento

| Definição de pronto | Situação |
|---|---|
| Lint | passa no repositório todo |
| Testes nas transformações críticas | pacote com 26 testes; a lógica que vive nos notebooks é coberta pelas validações, não por testes unitários |
| Execução repetida idempotente | ciclo repetido sem mudança nos resultados oficiais |
| Tabelas documentadas e tagueadas | notebooks de documentação por camada |
| ADR das decisões principais | ADRs 0001 a 0032 |

**O que fica como limite:** agenda pausada, perfis sem teste com usuário real, dashboard e Genie fora do bundle, lista de risco com atrasos antigos e 52 dias de *stream* não emitidos.
