# Olist Lakehouse

Plataforma Lakehouse no **Databricks** construída sobre o dataset público de e-commerce da [Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) (~100 mil pedidos, 2016–2018). Projeto de estudo e portfólio em engenharia de dados.

## O problema de negócio

Um marketplace brasileiro em que Comercial, Logística e Financeiro calculam os mesmos KPIs de formas diferentes, atrasos de entrega são descobertos tarde, não há scorecard confiável de vendedores e dados pessoais circulam sem controle (LGPD). O objetivo é uma plataforma única, governada e reproduzível por código, com métricas oficiais de definição única.

Como o dataset é histórico, um **simulador** reencena os pedidos "no presente", gerando arquivos aos poucos — com duplicatas, atrasos e eventos fora de ordem — para reproduzir os desafios de um ambiente de produção.

## Arquitetura

```
Simulador Python ──► Volume landing ──► BRONZE ──► SILVER ──► GOLD ──► Dashboard / Genie / SQL
                        Auto Loader      Lakeflow Declarative     Star schema +
                                         Pipelines + expectations  Metric Views
Transversal: Unity Catalog (governança/LGPD) · Lakeflow Jobs · Asset Bundles + GitHub Actions
```

Unity Catalog: catálogo `olist` com os schemas `landing`, `bronze`, `silver`, `gold`, `quality` (qualidade e quarentena) e `ops` (logs de execução).

## Estrutura do repositório

| Pasta | Conteúdo |
|---|---|
| `setup/` | Criação da estrutura e carga do dataset original (`00_setup_olist`); reset da simulação (`99_reset_simulacao`) |
| `src/simulador/` | Simulador que reencena os pedidos e injeta falhas controladas, com gabarito em `ops.simulator_chaos_log`; modo `batch` (dias inteiros) e modo `stream` (fatias de horas) |
| `src/bronze/` | Ingestão incremental com Auto Loader (10 tabelas, bruto + metadados); caminho rápido com só as entidades do monitor |
| `src/silver/` | Pipeline declarativo da silver: tipagem, deduplicação, AUTO CDC (SCD1) e quarentena, e histórico de cadastro (SCD2) |
| `src/gold/` | Modelo dimensional (materialized views), agregados e Metric Views dos KPIs oficiais |
| `src/streaming/` | Monitor ao vivo: `gold_orders_live` (Structured Streaming, `foreachBatch` + `MERGE` idempotente) e a lista de pedidos em risco de atraso |
| `src/quality/` | Resultados de qualidade, validação independente da silver, da gold e do monitor ao vivo, e documentação (comentários e tags) |
| `src/governanca/` | Governança e LGPD (Fase 6): grupos e grants por camada, classificação e máscaras de coluna, filtro de linha regional, exclusão de cliente ponta a ponta e auditoria com validação consolidada; todos com modo `simulacao` e `executar` |
| `src/olist_lakehouse/` | Pacote Python com as funções puras (DataFrame → DataFrame) da silver (`silver_quality`) e do monitor ao vivo (`streaming_live`), importado pelos notebooks e testado sem cluster |
| `tests/` | Testes `pytest` + `chispa` do pacote, sobre PySpark local |
| `databricks.yml` e `resources/*.yml` | Asset Bundle: pipelines da silver e da gold e o dashboard como código, com os ambientes `dev` e `prod` (o dashboard só em `prod`) |
| `docker/` | Imagem para rodar os testes sem instalar Java |
| `resources/` | Definições versionadas do AI/BI Dashboard (`.lvdash.json`) e do espaço do Genie (`.geniespace.json`) |
| `docs/adr/` | Registros de decisões de arquitetura (ADRs) |
| `docs/design/` | Desenho técnico de cada fase |
| `docs/progresso/` | Diário de bordo: o que foi feito, decisões e pendências por fase |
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

Os hooks só atuam em commits feitos num clone local; commits pela interface do Databricks não passam por eles (a integração contínua da etapa 7.6 cobre isso).

## Implantação (Asset Bundle)

O `databricks.yml` define dois ambientes sobre o mesmo catálogo ([ADR 0023](docs/adr/0023-ambientes-dev-e-prod-por-prefixo-e-bind.md)): `dev` (schemas com o prefixo `dev_`) e `prod` (os nomes atuais). O endereço do workspace não fica no arquivo: vem do perfil da CLI ou das variáveis `DATABRICKS_HOST` e `DATABRICKS_TOKEN`.

```
databricks bundle validate -t dev --profile <perfil>
databricks bundle plan -t dev --profile <perfil>
databricks bundle deploy -t dev --profile <perfil>
```

Os notebooks dos pipelines leem o catálogo e o prefixo da configuração do pipeline (`olist.catalogo` e `olist.prefixo`). Os demais notebooks ainda usam os nomes fixos; eles são parametrizados junto com os jobs (etapa 7.5). O `prod` adota os pipelines existentes com `databricks bundle deployment bind` (só com autorização).

## Roadmap

- [x] Fase 0 — Fundação: catálogo, schemas, landing, métricas oficiais v0
- [x] Fase 1 — Simulador e ingestão bronze (Auto Loader)
- [x] Fase 2 — Silver e qualidade de dados
- [x] Fase 3 — CDC e SCD2
- [x] Fase 4 — Gold, métricas e dashboard
- [x] Fase 5 — Streaming e monitor de atrasos
- [x] Fase 6 — Governança e LGPD
- [ ] Fase 7 — Testes, CI/CD e orquestração
- [ ] Fase 8 — Performance

## Dados e licença

Dataset [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), licença CC BY-NC-SA 4.0. Uso exclusivamente educacional, com atribuição à Olist.
