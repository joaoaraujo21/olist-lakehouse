# ADR 0023 — Ambientes dev e prod por prefixo de schema e adoção dos pipelines existentes

- **Status:** aceito (implementação na etapa 7.4)
- **Data:** 2026-11-28
- **Fase:** 7 — Testes, CI/CD e orquestração
- **Desenho:** [T3](../design/fase-7-testes-cicd-orquestracao.md)

## Contexto

O Free Edition tem um workspace e um catálogo `olist`. O catálogo e os schemas estão fixos no código dos notebooks. Os pipelines `olist.silver` e `olist.gold` foram criados pela interface e guardam checkpoints e histórico.

## Decisão

1. **`dev` usa prefixo de schema** (`dev_bronze`, `dev_silver`, `dev_gold`, `dev_quality`, `dev_ops`) no mesmo catálogo; **`prod` usa os nomes atuais**.
2. O catálogo e o prefixo passam a ser **parâmetros** (variáveis do bundle `catalog` e `prefixo` → configuração do pipeline `olist.catalogo` e `olist.prefixo`, e parâmetro de job). A parametrização é feita aos poucos: na 7.4, os 4 notebooks dos pipelines (silver e gold, 18 nomes qualificados); na 7.5, os notebooks usados pelos jobs, junto com a criação dos jobs. O valor padrão (prefixo vazio) mantém os nomes de hoje.
3. O `prod` **adota os pipelines existentes** com `bundle deployment bind`, sem recriá-los; o `dev` é criado do zero.
4. `dev` e `prod` **não rodam ao mesmo tempo**: o Free Edition mantém um pipeline ativo por tipo.
5. O `databricks.yml` **não traz o endereço do workspace**: o repositório é público; o endereço vem do perfil local ou de *secret* do CI. Conferido na 7.4: `bundle validate` passa nos dois ambientes só com o perfil.
6. **Dashboard só em `prod` (substituído pelo [ADR 0027](0027-ci-e-dashboard-fora-do-bundle.md): o dashboard saiu do bundle):** as consultas do dashboard usam nomes qualificados (`olist.gold.<tabela>`) e o arquivo `.lvdash.json` aparece no Git folder como o próprio objeto de dashboard; trocar os nomes por nomes sem catálogo quebraria o dashboard atual. Por isso o recurso fica só no target `prod`, com o arquivo como está, e `dev` não tem dashboard. Um dashboard isolado em `dev` (com `dataset_catalog` e `dataset_schema`) fica como evolução, junto com a troca controlada das consultas.
7. **Escopo do `sync`:** o deploy envia só o código (`docs/`, `tests/`, `docker/` e `uv.lock` ficam de fora). O pacote `src/olist_lakehouse` vai junto, com o mesmo layout, então o `sys.path` do ADR 0022 continua valendo.

## Alternativas consideradas

1. **Catálogo separado (`olist_dev`):** isolamento maior, mas depende de poder criar catálogo com armazenamento próprio e também exige parametrizar o código.
2. **Recriar os pipelines pelo bundle em `prod`:** perde checkpoints e histórico.

## Consequências

- (+) Reprodutibilidade: o `dev` nasce do repositório; o `prod` não é tocado.
- (−) Mudança grande nos notebooks (catálogo e schemas deixam de ser fixos), feita em duas etapas.
- (−) No modo `development`, o bundle acrescenta `[dev <usuário>]` ao nome dos recursos (só no workspace, não no repositório).
- (−) Adotar os pipelines de `prod` com `bind` **muda a origem do código**: depois do primeiro deploy, eles passam a ler os notebooks sincronizados pelo bundle (`.bundle/olist_lakehouse/prod/files/src/...`) e não mais o Git folder. É uma mudança em produção e só acontece com autorização.
- (−) Um ambiente de cada vez; o job tem *timeout* para não segurar a vaga de pipeline.
