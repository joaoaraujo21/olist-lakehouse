# ADR 0026 — Parametrização dos notebooks dos jobs e governança só em prod

- **Status:** aceito (implementação na etapa 7.5)
- **Data:** 2026-12-01
- **Fase:** 7 — Testes, CI/CD e orquestração
- **Complementa:** [ADR 0023](0023-ambientes-dev-e-prod-por-prefixo-e-bind.md) e [ADR 0024](0024-orquestracao-por-jobs-e-registro-de-execucao.md)

## Contexto

A 7.4 parametrizou os 4 notebooks dos pipelines. Os jobs da 7.5 executam mais notebooks (bronze, simulador, Metric Views, validações, streaming, governança) e todos tinham o catálogo e os schemas fixos. Além disso, a validação da silver reprovava 6 verificações de `customers` por diferença de 2 `customer_id`: os dois da exclusão de cliente da 6.4, que a landing ainda guarda (ADR 0020) e a bronze, a silver e a gold não.

## Decisão

1. **Padrão único de parametrização.** Cada notebook cria os widgets `catalogo` (padrão `olist`) e `prefixo` (padrão vazio), lê `CATALOG` e `PREFIXO` e monta os nomes como `{CATALOG}.{PREFIXO}<schema>` e `/Volumes/{CATALOG}/{PREFIXO}<schema>/...`. Os parâmetros do job têm o mesmo nome e chegam como widgets. Com os padrões, os nomes são os de hoje.
2. **A fonte do simulador é compartilhada.** O volume `olist.landing.olist_source` (CSVs originais, somente leitura) não ganha prefixo: o simulador de `dev` lê dele e grava em `dev_landing.raw_data`. Evita copiar o dataset para cada ambiente.
3. **Notebook `setup/01_setup_ambiente`** cria os schemas e os volumes (`raw_data`, `checkpoints`) com o prefixo, de forma idempotente. Em `prod` não muda nada.
4. **Governança só em `prod`.** `01_perfis_e_grants`, `05_auditoria_e_validacao_consolidada` e `04_exclusao_de_cliente` operam sobre o catálogo inteiro (grupos de conta, tags, máscaras, filtros, lineage, auditoria de sistema) e comparam nomes de schema como dado. Parametrizá-los exigiria reescrever dezenas de comparações sem ganho: um `dev` com grants e auditoria próprios não prova nada que o `prod` já não prove. No `ciclo_batch`, uma tarefa de condição (`so_prod`, parâmetro `ambiente = prod`) decide se elas rodam; em `dev` ficam dispensadas (estado `EXCLUDED`). O job `exclusao_cliente` existe só no target `prod`.
5. **A validação da silver desconta as exclusões concluídas.** `ler_landing` remove da landing de `customers` as chaves que sumiram da bronze, e uma verificação nova (`exclusoes_lgpd_descontadas`) exige que a quantidade dessas chaves seja igual à soma de `qtd_customer_ids` das exclusões `concluida` em `ops.exclusoes_lgpd`. Chave que sumisse por outro motivo faria essa verificação reprovar, em vez de ficar escondida.
6. **`ops.run_log` e `run_if: ALL_DONE`.** A última tarefa de cada job roda mesmo quando uma anterior falha, lê a execução pelo SDK (`jobs.get_run`) e conta as verificações gravadas desde o início da execução (janela de tempo, sem precisar do `validacao_id`). `MERGE` por `run_id` mantém a tabela idempotente. Tabela de validação que não existe no ambiente (governança em `dev`) é registrada como ausente.
7. **Pipelines sem retry, notebooks com um retry** (exceto o simulador): uma retentativa da silver bloqueia a gold (lição da 6.4) e uma segunda tentativa do simulador duplicaria a fatia. Todo agendamento nasce `PAUSED`.

## Alternativas consideradas

1. **Parametrizar também os três notebooks de governança:** custo alto e risco de regressão numa área já validada, sem benefício de teste.
2. **Copiar a landing de origem para cada ambiente:** gasta armazenamento e cota para um dado que nunca muda.
3. **Descontar as exclusões por contagem fixa na validação:** esconderia uma perda real de dados; o desconto conferido pelas chaves é mais estrito.
4. **Passar o `validacao_id` ao `run_log`:** acopla cada notebook de validação ao job; a janela de tempo dispensa isso.

## Consequências

- (+) Um único padrão em todos os notebooks dos jobs; `dev` nasce do repositório com `setup/01_setup_ambiente` e o simulador.
- (+) A validação da silver volta a ficar 100% OK sem esconder falhas reais.
- (−) `dev` não exercita a governança: ela continua provada só em `prod` (validação `6.5-consolidada`).
- (−) Os parâmetros de uma execução de `exclusao_cliente` ficam no histórico do job; o `customer_unique_id` é dado pessoal. A exclusão manual pelo notebook também deixa o valor no histórico do notebook. Quem executar deve saber disso; a evidência em `ops.exclusoes_lgpd` continua guardando só o hash.
- (−) A janela de tempo do `run_log` mistura linhas de outras validações rodadas ao mesmo tempo; como os jobs rodam um por vez (`max_concurrent_runs: 1`), o risco é pequeno.
