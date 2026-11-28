# ADR 0023 — Ambientes dev e prod por prefixo de schema e adoção dos pipelines existentes

- **Status:** aceito (implementação na etapa 7.4)
- **Data:** 2026-11-28
- **Fase:** 7 — Testes, CI/CD e orquestração
- **Desenho:** [T3](../design/fase-7-testes-cicd-orquestracao.md)

## Contexto

O Free Edition tem um workspace e um catálogo `olist`. O catálogo e os schemas estão fixos no código dos notebooks. Os pipelines `olist.silver` e `olist.gold` foram criados pela interface e guardam checkpoints e histórico.

## Decisão

1. **`dev` usa prefixo de schema** (`dev_bronze`, `dev_silver`, `dev_gold`, `dev_quality`, `dev_ops`) no mesmo catálogo; **`prod` usa os nomes atuais**.
2. O catálogo e o prefixo passam a ser **parâmetros** (variáveis do bundle → configuração do pipeline e parâmetro de job); a parametrização é feita pipeline a pipeline, conferindo as contagens a cada passo.
3. O `prod` **adota os pipelines existentes** com `bundle deployment bind`, sem recriá-los; o `dev` é criado do zero.
4. `dev` e `prod` **não rodam ao mesmo tempo**: o Free Edition mantém um pipeline ativo por tipo.
5. O `databricks.yml` **não traz o endereço do workspace**: o repositório é público; o endereço vem do perfil local ou de *secret* do CI.

## Alternativas consideradas

1. **Catálogo separado (`olist_dev`):** isolamento maior, mas depende de poder criar catálogo com armazenamento próprio e também exige parametrizar o código.
2. **Recriar os pipelines pelo bundle em `prod`:** perde checkpoints e histórico.

## Consequências

- (+) Reprodutibilidade: o `dev` nasce do repositório; o `prod` não é tocado.
- (−) Mudança grande nos notebooks (catálogo e schemas deixam de ser fixos).
- (−) Um ambiente de cada vez; o job tem *timeout* para não segurar a vaga de pipeline.
