# ADR 0022 — Pacote Python para o código testável e testes com PySpark local

- **Status:** aceito (implementação nas etapas 7.2 e 7.3)
- **Data:** 2026-11-28
- **Fase:** 7 — Testes, CI/CD e orquestração
- **Desenho:** [T1 e T2](../design/fase-7-testes-cicd-orquestracao.md)

## Contexto

As regras críticas (qualidade da silver, redução de eventos, risco de atraso) já são funções puras de DataFrame, mas vivem dentro de notebooks: só rodam quando o pipeline roda. Não há Java na máquina local e o Python local (3.14) não roda PySpark.

## Decisão

1. As funções puras **que já existem** (cerca de 15, da silver e do streaming) são extraídas, sem mudar a lógica, para o pacote `src/olist_lakehouse/`, importado pelos notebooks e pelos pipelines.
2. Os testes usam `pytest` e `chispa` sobre PySpark local e rodam no GitHub Actions (Ubuntu, com Java); localmente, por Docker.
3. A 7.3 começa por um spike: o pipeline silver importando o pacote. Se o pipeline declarativo não enxergar o pacote, o notebook acrescenta a pasta do pacote ao caminho de importação a partir do Git folder, e isso é registrado neste ADR.
4. Os notebooks de validação (`quality.validacao_*`) continuam como teste de integração, dentro do job (ADR 0024).

## Alternativas consideradas

1. **Testar nos notebooks, em job:** sem refatoração, mas lento, gasta cota e não dá CI barato.
2. **Copiar as funções para o teste:** a cópia diverge do código real.
3. **Databricks Connect serverless nos testes:** Spark real, mas gasta cota e exige credencial a cada teste.

## Consequências

- (+) Regras testadas em todo PR, sem cota do Databricks.
- (+) Lint e importação explícita.
- (−) Os notebooks mudam (importam em vez de definir) e precisam ser reexecutados com as mesmas contagens.
- (−) Rodar os testes localmente exige Docker.
