# Olist Lakehouse

Plataforma Lakehouse no **Databricks** construída sobre o dataset público de e-commerce da [Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) (~100 mil pedidos, 2016–2018). Projeto de estudo e portfólio em engenharia de dados.

## O problema de negócio

Um marketplace brasileiro em que Comercial, Logística e Financeiro calculam os mesmos KPIs de formas diferentes, atrasos de entrega são descobertos tarde, não há scorecard confiável de vendedores e dados pessoais circulam sem controle (LGPD). O objetivo é uma plataforma única, governada e reproduzível por código, com métricas oficiais de definição única.

Como o dataset é histórico, um **simulador** reencena os pedidos "no presente", gerando arquivos aos poucos — com duplicatas, atrasos e eventos fora de ordem — para reproduzir os desafios de um ambiente de produção.

## Arquitetura

```mermaid
flowchart LR
    SIM[Simulador Python] -->|JSON e CSV| LAND[(Volume landing)]
    LAND -->|Auto Loader| BRONZE[Bronze<br/>dado bruto]
    BRONZE -->|Lakeflow + expectations| SILVER[Silver<br/>tipada, deduplicada, SCD2]
    SILVER -->|materialized views| GOLD[Gold<br/>star schema e agregados]
    GOLD --> MV[Metric Views<br/>KPIs oficiais]
    MV --> BI[AI/BI Dashboard, Genie, SQL]
    BRONZE -->|Structured Streaming| LIVE[gold_orders_live<br/>pedidos em risco]
    SILVER -.reprovados.-> QUAR[(quality<br/>quarentena)]
    VAL[Validações independentes] -.conferem.-> SILVER
    VAL -.conferem.-> GOLD
    VAL -.conferem.-> LIVE
```

Transversal: Unity Catalog (grants, máscaras, filtro de linha e exclusão LGPD), Lakeflow Jobs, Asset Bundles, GitHub Actions e tabelas de observabilidade em `ops`.

Unity Catalog: catálogo `olist` com os schemas `landing`, `bronze`, `silver`, `gold`, `quality` (qualidade e quarentena) e `ops` (logs de execução).

## Resultados

- **Camadas:** 10 entidades na bronze e na silver, modelo dimensional na gold e KPIs com definição única em Metric Views.
- **Confiança:** validações independentes recalculam os números por outro caminho e derrubam o job se algo divergir.
- **LGPD:** acesso por perfil, mascaramento de dado pessoal e exclusão de cliente ponta a ponta com evidência.
- **Engenharia:** testes sem cluster, CI em todo PR e ambientes `dev` e `prod` por Asset Bundle.
- **Performance:** ciclo batch cerca de 20% mais rápido, com 31% menos compute ([relatório](docs/performance.md)).

## Limites conhecidos

- Free Edition: só serverless, cota diária e sem Spark UI; os jobs rodam sob demanda.
- Dados pequenos: as decisões de layout vêm de um experimento em escala controlada, não do volume atual.
- Os perfis de gestor e analista não foram testados com um usuário real.
- O dashboard e o espaço do Genie ficam fora do bundle.

## Estrutura do repositório

| Pasta | Conteúdo |
|---|---|
| `setup/` | Criação da estrutura e carga do dataset original (`00_setup_olist`); schemas e volumes de um ambiente com prefixo (`01_setup_ambiente`); reset da simulação (`99_reset_simulacao`) |
| `src/simulador/` | Simulador que reencena os pedidos e injeta falhas controladas, com gabarito em `ops.simulator_chaos_log`; modo `batch` (dias inteiros) e modo `stream` (fatias de horas) |
| `src/bronze/` | Ingestão incremental com Auto Loader (10 tabelas, bruto + metadados); caminho rápido com só as entidades do monitor |
| `src/silver/` | Pipeline declarativo da silver: tipagem, deduplicação, AUTO CDC (SCD1) e quarentena, e histórico de cadastro (SCD2) |
| `src/gold/` | Modelo dimensional (materialized views), agregados e Metric Views dos KPIs oficiais |
| `src/streaming/` | Monitor ao vivo: `gold_orders_live` (Structured Streaming, `foreachBatch` + `MERGE` idempotente) e a lista de pedidos em risco de atraso |
| `src/ops/` | Operação: registro de execução (`ops.run_log`), medição de tempo por tarefa, experimento de layout e `OPTIMIZE` sob demanda |
| `src/quality/` | Resultados de qualidade, validação independente da silver, da gold e do monitor ao vivo, e documentação (comentários e tags) |
| `src/governanca/` | Governança e LGPD (Fase 6): grupos e grants por camada, classificação e máscaras de coluna, filtro de linha regional, exclusão de cliente ponta a ponta e auditoria com validação consolidada; todos com modo `simulacao` e `executar` |
| `src/olist_lakehouse/` | Pacote Python com as funções puras (DataFrame → DataFrame) da silver (`silver_quality`) e do monitor ao vivo (`streaming_live`), importado pelos notebooks e testado sem cluster |
| `tests/` | Testes `pytest` + `chispa` do pacote, sobre PySpark local |
| `databricks.yml` e `resources/*.yml` | Asset Bundle: pipelines da silver e da gold e os jobs `ciclo_batch`, `ciclo_stream` e `exclusao_cliente` (este só em `prod`), com os ambientes `dev` e `prod` |
| `.github/workflows/` | Integração contínua (`ci.yml`) e implantação manual no `dev` (`deploy-dev.yml`) |
| `scripts/` | Verificação de que nenhum notebook tem *outputs* gravados (usada no CI) |
| `docker/` | Imagem para rodar os testes sem instalar Java |
| `resources/` | Os arquivos do bundle (`pipelines.yml`, `jobs.yml`) e as definições versionadas do AI/BI Dashboard (`.lvdash.json`) e do espaço do Genie, que ficam fora do bundle ([ADR 0027](docs/adr/0027-ci-e-dashboard-fora-do-bundle.md)) |
| `docs/adr/` | Registros de decisões de arquitetura (ADRs) |
| `docs/design/` | Desenho técnico de cada fase |
| `docs/progresso/` | Diário de bordo: o que foi feito, decisões e pendências por fase |
| `docs/performance.md` | Relatório de performance: antes e depois |
| `docs/dicionario_metricas.md` | Definição oficial dos KPIs e da visão ao vivo (v1.3) |

## Como executar

Ambiente: Databricks Free Edition (compute serverless).

1. Clone este repositório como **Git folder** no workspace.
2. Abra `setup/00_setup_olist` e confira no painel **Environment** a dependência `kagglehub==1.0.3`. Execute todas as células (idempotente; valida a contagem de linhas dos 9 arquivos).
3. Execute o simulador (`src/simulador/01_simulador_base`) para gerar os arquivos na landing e, em seguida, a ingestão bronze (`src/bronze/01_bronze_ingestao`).
4. Crie o pipeline declarativo `olist.silver` com `src/silver/01_silver_pipeline` e `src/silver/02_silver_historico` como fontes e execute-o.
5. Rode os notebooks de `src/quality/` (resultados de qualidade, validação da silver, documentação de PII).
6. Crie o pipeline declarativo `olist.gold` com `src/gold/01_gold_modelo` e `src/gold/03_gold_agregados` como fontes e execute-o; depois rode `src/gold/02_metric_views` (Metric Views dos KPIs), `src/quality/04_validacao_gold` (validação independente) e `src/quality/05_documentacao_gold` (comentários e tags).
7. O dashboard e o espaço do Genie podem ser recriados a partir de `resources/`.

8. Streaming (Fase 5): execute o simulador com `modo = stream` (uma fatia de horas por vez, ou várias com `fatias_por_execucao`), a bronze com `entidades = order_status_events,orders` e `src/streaming/01_gold_orders_live` (`teste_leitura = nao`) para atualizar `gold_orders_live` e a view `vw_pedidos_em_risco`; `src/quality/06_validacao_live` valida o monitor e `07_documentacao_live` aplica comentários e tags. Os testes do monitor rodam no próprio notebook (`teste_leitura`).

9. Governança (Fase 6, nesta ordem, cada um primeiro em `simulacao`): `src/governanca/01_perfis_e_grants` (os grupos de conta precisam existir), `02_classificacao_e_mascaras`, `03_filtro_de_linha_regional` e `05_auditoria_e_validacao_consolidada`. O `04_exclusao_de_cliente` roda só sob demanda, para um titular.

### Reprodução por código (Fase 7)

Os passos acima são o caminho manual, pela interface. O mesmo resultado sai do bundle, com os jobs:

1. Faça o passo 1 e o passo 2 (o dataset original precisa estar no volume `landing.olist_source`).
2. Com a CLI do Databricks autenticada num perfil, implante o ambiente de teste: `databricks bundle deploy -t dev --profile <perfil>`.
3. Execute `setup/01_setup_ambiente` com `catalogo = olist` e `prefixo = dev_`, e o simulador em modo `batch` com `prefixo = dev_` (poucos dias bastam para provar o mecanismo).
4. Execute o job `ciclo_batch` do `dev` (bronze, silver, gold, Metric Views e validações). O `ciclo_stream` do `dev` exige a simulação em lote até 2028-08-21, então só se aplica ao `prod`.
5. O `prod` usa os mesmos arquivos: adote os pipelines existentes com `databricks bundle deployment bind` (só se eles já existirem) e implante com `-t prod`. Governança e auditoria rodam só em `prod`.

O passo a passo de cada fase e as decisões estão em `docs/progresso/` e `docs/adr/`.

## Desenvolvimento local

Qualidade de código (Fase 7, [ADR 0025](docs/adr/0025-ci-no-github-actions-e-qualidade-local.md)): `uv` para o ambiente, `ruff` para o lint e `pre-commit` com `nbstripout` para manter os notebooks sem *outputs*.

```
uv sync                          # instala as ferramentas de desenvolvimento
uv run pre-commit install        # liga os hooks no commit (clone local)
uv run ruff check .              # lint de todo o repositório, inclusive notebooks
uv run pre-commit run --all-files
uv run pytest -q                 # testes do pacote (precisa de Java 17+ para o PySpark local)
```

Sem Java na máquina, os testes rodam por Docker:

```
docker build -f docker/test.Dockerfile -t olist-tests .
docker run --rm -v "$PWD/src:/app/src" -v "$PWD/tests:/app/tests" olist-tests
```

Os hooks só atuam em commits feitos num clone local; commits pela interface do Databricks não passam por eles. A integração contínua cobre esse caminho (seção abaixo).

## Implantação (Asset Bundle)

O `databricks.yml` define dois ambientes sobre o mesmo catálogo ([ADR 0023](docs/adr/0023-ambientes-dev-e-prod-por-prefixo-e-bind.md)): `dev` (schemas com o prefixo `dev_`) e `prod` (os nomes atuais). O endereço do workspace não fica no arquivo: vem do perfil da CLI ou das variáveis `DATABRICKS_HOST` e `DATABRICKS_TOKEN`.

```
databricks bundle validate -t dev --profile <perfil>
databricks bundle plan -t dev --profile <perfil>
databricks bundle deploy -t dev --profile <perfil>
```

Os notebooks recebem o catálogo e o prefixo por parâmetro (widgets `catalogo` e `prefixo` nos jobs; configuração `olist.catalogo` e `olist.prefixo` nos pipelines). Os jobs ([ADR 0024](docs/adr/0024-orquestracao-por-jobs-e-registro-de-execucao.md) e [ADR 0026](docs/adr/0026-parametrizacao-dos-jobs-e-escopo-da-governanca-por-ambiente.md)): `ciclo_batch` e `ciclo_stream` (agenda pausada, sob demanda) e `exclusao_cliente` (só `prod`, sob demanda). Todos têm e-mail de falha, *timeout* e registro em `ops.run_log`. O `prod` adota os pipelines existentes com `databricks bundle deployment bind` (só com autorização). O dashboard de métricas fica fora do bundle ([ADR 0027](docs/adr/0027-ci-e-dashboard-fora-do-bundle.md)).

## Integração contínua

O workflow `.github/workflows/ci.yml` roda em todo PR e em push na `main` ([ADR 0025](docs/adr/0025-ci-no-github-actions-e-qualidade-local.md)):

| Job | O que verifica |
|---|---|
| `lint` | `ruff check` em todo o repositório e `ruff format --check` no pacote, nos testes e nos scripts |
| `notebooks-limpos` | nenhum notebook com *outputs* gravados |
| `testes` | `pytest` com PySpark local (Java 17), sem cluster |
| `bundle-validate` | `databricks bundle validate` nos ambientes `dev` e `prod` |

O `bundle-validate` usa os *secrets* `DATABRICKS_HOST` e `DATABRICKS_TOKEN` do repositório (token dedicado, de validade curta) e não roda em PR de fork. A implantação no `dev` é manual: aba *Actions*, workflow **Deploy dev (manual)**, e só a partir da `main`. Nada é implantado em `prod` pelo CI.

## Roadmap

- [x] Fase 0 — Fundação: catálogo, schemas, landing, métricas oficiais v0
- [x] Fase 1 — Simulador e ingestão bronze (Auto Loader)
- [x] Fase 2 — Silver e qualidade de dados
- [x] Fase 3 — CDC e SCD2
- [x] Fase 4 — Gold, métricas e dashboard
- [x] Fase 5 — Streaming e monitor de atrasos
- [x] Fase 6 — Governança e LGPD
- [x] Fase 7 — Testes, CI/CD e orquestração
- [x] Fase 8 — Performance e revisão final

## Dados e licença

Dataset [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), licença CC BY-NC-SA 4.0. Uso exclusivamente educacional, com atribuição à Olist.
