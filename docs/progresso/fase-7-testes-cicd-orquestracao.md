# Fase 7 — Testes, CI/CD e orquestração

- **Período:** iniciada em 2026-11-28
- **Status:** 🟡 em andamento — 7.1 (desenho) aprovada em 2026-11-28; próxima: 7.2 (qualidade local)

## Objetivo

Transformar o que foi feito pela interface em um projeto reproduzível: testes nas transformações críticas, lint, empacotamento por Asset Bundles, integração contínua e orquestração por jobs (Roadmap e Escopo Técnico, Fase 7).

## Pendências herdadas

- **Reaplicar os grants da gold depois do pipeline gold:** o `SELECT` da gold é por objeto (ADR 0016); a tarefa deve ficar no job, depois do pipeline `olist.gold` (Fase 6).
- **Agendar o ciclo do stream** (simulador, bronze seletiva e leitura) e o pipeline da silver e da gold (Fase 5).
- **Proteger a `main`** no GitHub e apagar a branch antiga `fase-5.3/gold-orders-live` (se ainda existir).
- **Parametrizar `dev` e `prod`** por prefixo de schema (restrição do Free Edition).
- Os notebooks de governança (`src/governanca`) têm modo `simulacao` e `executar`: servem de base para tarefas de job.

## Etapas

Desenho completo em [docs/design/fase-7-testes-cicd-orquestracao.md](../design/fase-7-testes-cicd-orquestracao.md).

| Etapa | Entrega | Branch | Status |
|---|---|---|---|
| 7.1 | Desenho técnico e decisões T1 a T8 | `fase-7.1/desenho-engenharia` | ✅ aprovada (ADRs 0022 a 0025; aguarda commit e PR) |
| 7.2 | `pyproject.toml` (uv), `ruff`, `pre-commit` com `nbstripout` | `fase-7.2/qualidade-local` | 🟡 pronta, aguardando commit e PR |
| 7.3 | Pacote `olist_lakehouse` com as funções puras e testes `pytest` + `chispa` | `fase-7.3/pacote-e-testes` | a iniciar |
| 7.4 | `databricks.yml`, targets `dev` e `prod`, parametrização e `bind` dos pipelines | `fase-7.4/asset-bundle` | a iniciar |
| 7.5 | Jobs `ciclo_batch`, `ciclo_stream` e `exclusao_cliente`, alertas e `ops.run_log` | `fase-7.5/jobs` | a iniciar |
| 7.6 | GitHub Actions, README de reprodução e encerramento | `fase-7.6/ci-e-encerramento` | a iniciar |

## O que foi feito

### 7.1 — Desenho (2026-11-28)

Levantamento somente de leitura do ambiente:

- O repositório tem 22 notebooks e nenhum `pyproject.toml`, `databricks.yml`, teste, lint ou CI.
- As funções puras já existem, dentro de notebooks: na silver (`tipar`, `corrigir_formato`, `montar_regras`, `condicao_valida`, `motivos_reprovacao`, `isolar_reprovados`) e no streaming (`clean_events`, `reduce_batch`, `risk_sql`, `with_risk`). A gold lê `spark.table` e é mais difícil de isolar.
- O catálogo `olist` e os schemas estão fixos no código (dezenas de ocorrências por notebook): parametrizar é a maior parte do trabalho.
- Os pipelines `olist.silver` e `olist.gold` são serverless e foram criados pela interface, apontando para notebooks do Git folder.
- Não há jobs do projeto: o ciclo do stream foi uma execução única.
- `databricks bundle validate` funcionou num bundle de teste contra o workspace; o workspace aceita token pessoal e tem principais de serviço.
- Sem Java local e com Python 3.14: o PySpark não roda local; os testes rodam no GitHub Actions e, local, por Docker.

Resultado: documento de desenho com 8 decisões. Todas as decisões (T1 a T8) aprovadas pelo João na opção recomendada em 2026-11-28. Registro nos ADRs 0022 a 0025.

### 7.2 — Qualidade local (2026-11-28)

Medido antes de configurar, rodando o `ruff` nos 22 notebooks da `main`:

- Sem configuração, 1.056 avisos: 406 de linha longa, 367 de nome indefinido (`spark`, `dbutils`, `display`), 235 de sintaxe inválida (as células `%sql` de `setup/00_setup_olist`) e cerca de 48 reais.
- Com a configuração do projeto (variáveis do Databricks conhecidas, linha longa ignorada, `setup/00_setup_olist` fora do lint, `E741` ignorada em `src/governanca`) sobraram **10 avisos reais em 7 notebooks**, todos corrigidos com edição mínima do texto (imports fora de ordem, um import não usado, um f-string sem variável, um `.format` com argumento sobrando, um `import` no meio da célula e um nome de variável de exceção confuso). Nenhuma lógica mudou.
- Os notebooks da `main` já estão sem *outputs*. 12 deles têm `execution_count` 0 (gravado pelo Databricks): o `nbstripout` sem opção reescreveria os 12; com `--keep-count` nada muda.
- `pre-commit run --all-files` testado num clone de teste: `ruff`, `nbstripout`, fim de linha, arquivos grandes e chave privada passam sem alterar nenhum notebook.

Arquivos novos na raiz: `pyproject.toml` (projeto `olist-lakehouse`, grupo `dev` com `ruff`, `pre-commit` e `nbstripout`, e a configuração do `ruff`), `uv.lock`, `.pre-commit-config.yaml`, `.gitignore` e `.gitattributes`. O README ganhou a seção "Desenvolvimento local", a linha de `src/governanca/` e o dicionário v1.3.

Limite: o `pre-commit` só atua em clone local; commits pela interface do Databricks não passam por ele. A 7.6 acrescenta a verificação no CI (ADR 0025).
