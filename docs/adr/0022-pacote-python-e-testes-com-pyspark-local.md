# ADR 0022 — Pacote Python para o código testável e testes com PySpark local

- **Status:** aceito (implementação nas etapas 7.2 e 7.3)
- **Data:** 2026-11-28
- **Fase:** 7 — Testes, CI/CD e orquestração
- **Desenho:** [T1 e T2](../design/fase-7-testes-cicd-orquestracao.md)

## Contexto

As regras críticas (qualidade da silver, redução de eventos, risco de atraso) já são funções puras de DataFrame, mas vivem dentro de notebooks: só rodam quando o pipeline roda. Não há Java na máquina local e o Python local (3.14) não roda PySpark.

## Decisão

1. As funções puras **que já existem** (10 funções e uma classe, da silver e do streaming; a estimativa inicial era de cerca de 15) são extraídas, sem mudar a lógica, para o pacote `src/olist_lakehouse/`, importado pelos notebooks e pelos pipelines.
2. Os testes usam `pytest` e `chispa` sobre PySpark local e rodam no GitHub Actions (Ubuntu, com Java); localmente, por Docker.
3. A 7.3 começou por um spike (pipeline descartável, já apagado). **Resultado:** o pipeline declarativo **não** importa o pacote sozinho (`ModuleNotFoundError`); acrescentar a pasta `src` ao `sys.path` funciona. O diretório de trabalho do notebook (`os.getcwd()`) é a própria pasta do notebook, então `sys.path.append(os.path.dirname(os.getcwd()))` aponta para `src/` sem caminho fixo, sem configuração do pipeline e sem depender do nome do usuário; vale também para notebook rodando como job. Os notebooks fazem isso na primeira célula de código.
4. Os notebooks de validação (`quality.validacao_*`) continuam como teste de integração, dentro do job (ADR 0024).

## Alternativas consideradas

1. **Testar nos notebooks, em job:** sem refatoração, mas lento, gasta cota e não dá CI barato.
2. **Copiar as funções para o teste:** a cópia diverge do código real.
3. **Databricks Connect serverless nos testes:** Spark real, mas gasta cota e exige credencial a cada teste.

## Consequências

- (+) Regras testadas em todo PR, sem cota do Databricks.
- (+) Lint e importação explícita.
- (−) Os notebooks mudam (importam em vez de definir) e precisam ser reexecutados com as mesmas contagens.
- (−) Rodar os testes localmente exige Java ou Docker.
- (−) Cada notebook que importa o pacote precisa da linha de `sys.path`; o `bundle` da 7.4 mantém o mesmo layout (`src/olist_lakehouse` ao lado das pastas dos notebooks), então a regra continua valendo.
- Extraídas 10 funções e uma classe: `tipar`, `corrigir_formato`, `montar_regras`, `condicao_valida`, `motivos_reprovacao` e `isolar_reprovados` (silver, mais a classe `Correcao`); `clean_events`, `reduce_batch`, `risk_sql` e `with_risk` (streaming). O que lê `spark.table` (por exemplo `with_estimated_delivery` e as tabelas da gold) ficou nos notebooks.
