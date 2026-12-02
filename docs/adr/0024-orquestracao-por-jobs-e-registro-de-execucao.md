# ADR 0024 — Orquestração por jobs, alertas e registro de execução

- **Status:** aceito (implementação na etapa 7.5)
- **Data:** 2026-11-28
- **Fase:** 7 — Testes, CI/CD e orquestração
- **Desenho:** [T4, T7 e T8](../design/fase-7-testes-cicd-orquestracao.md)

## Contexto

O ciclo diário é manual, os grants da gold se perdem se ninguém rodar o notebook de grants (falha achada na 6.5) e não há registro das execuções. O ciclo do stream foi uma execução única.

## Decisão

1. Três jobs: **`ciclo_batch`** (bronze → pipeline silver → pipeline gold → `01_perfis_e_grants` → validações → `05_auditoria_e_validacao_consolidada`), **`ciclo_stream`** (simulador → bronze seletiva → `gold_orders_live`) e **`exclusao_cliente`** (só sob demanda, com `customer_unique_id` e confirmação).
2. Retries com intervalo, *timeout* por tarefa, dependências explícitas e e-mail em falha; as tarefas de pipeline rodam em série.
3. Agendamentos criados **pausados**, por causa da cota diária de serverless.
4. **`ops.run_log`:** uma tarefa final grava `run_id`, ambiente, status, duração e o resultado das validações. Alerta SQL sobre `REPROVADA > 0` se o Free Edition permitir; senão, limite registrado.
5. O bundle inclui pipelines, jobs e os notebooks (o dashboard saiu do bundle: [ADR 0027](0027-ci-e-dashboard-fora-do-bundle.md)); ficam de fora o espaço do Genie (sem recurso no bundle) e as Metric Views (criadas por notebook, como tarefa idempotente).

## Alternativas consideradas

1. **Um job único com tudo:** mistura o ciclo batch, o stream e a exclusão, que têm gatilhos e riscos diferentes.
2. **Agendar de verdade:** consome cota sem necessidade num projeto de portfólio.

## Consequências

- (+) Os grants são reaplicados e a consolidada roda depois de cada gold (resolve a pendência da 6.5).
- (+) Histórico de execuções consultável.
- (−) O ciclo completo de `dev` consome cota: roda só sob demanda.
