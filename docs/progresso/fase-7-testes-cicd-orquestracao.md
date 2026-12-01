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
- **Validação da silver e exclusão de cliente:** `quality/02_validacao_silver` reprova 6 verificações de `customers` (diferença de 2 `customer_id`) por causa da exclusão da 6.4. Ajustar para descontar as exclusões concluídas antes de ligar a validação ao job (7.5).
- **`clean_events` e ANSI:** `event_ts` fora do formato estoura no serverless; avaliar `try_to_timestamp` (Fase 8).

## Etapas

Desenho completo em [docs/design/fase-7-testes-cicd-orquestracao.md](../design/fase-7-testes-cicd-orquestracao.md).

| Etapa | Entrega | Branch | Status |
|---|---|---|---|
| 7.1 | Desenho técnico e decisões T1 a T8 | `fase-7.1/desenho-engenharia` | ✅ aprovada (ADRs 0022 a 0025; aguarda commit e PR) |
| 7.2 | `pyproject.toml` (uv), `ruff`, `pre-commit` com `nbstripout` | `fase-7.2/qualidade-local` | 🟡 pronta, aguardando commit e PR |
| 7.3 | Pacote `olist_lakehouse` com as funções puras e testes `pytest` + `chispa` | `fase-7.3/pacote-e-testes` | ✅ mergeada (PR #22) |
| 7.4 | `databricks.yml`, targets `dev` e `prod`, parametrização dos pipelines e `bind` | `fase-7.4/asset-bundle` | 🟡 pronta, aguardando commit e PR (deploy e `bind` pendentes de autorização) |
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

### 7.3 — Pacote e testes (2026-11-30)

**Spike (pipeline descartável, apagado no fim):** o pipeline declarativo **não** importa o pacote sozinho (`ModuleNotFoundError`). Acrescentar a pasta `src` ao `sys.path` funciona, e o `os.getcwd()` do pipeline é a pasta do notebook, então `sys.path.append(os.path.dirname(os.getcwd()))` chega em `src/` sem caminho fixo e sem configuração. Confirmado também num notebook rodando como job. O pipeline, o schema temporário e a pasta de teste foram removidos.

**Pacote `src/olist_lakehouse/`:** `silver_quality` (`Correcao`, `tipar`, `corrigir_formato`, `montar_regras`, `condicao_valida`, `motivos_reprovacao`, `isolar_reprovados`) e `streaming_live` (`clean_events`, `reduce_batch`, `risk_sql`, `with_risk`, mais `TS_FORMAT`, `STAGE_COLUMNS` e a configuração padrão de risco). Extraídas sem mudar a lógica; `risk_sql` e `with_risk` recebem a configuração por parâmetro e, no notebook, ficam dois atalhos que passam o `RISK_CONFIG` do notebook.

**Notebooks:** `01_silver_pipeline` e `01_gold_orders_live` passaram a importar do pacote (e a acrescentar `src` ao `sys.path` na primeira célula de código). O que lê `spark.table` ficou nos notebooks.

**Testes:** 22 testes `pytest` + `chispa` (caso normal, borda e nulo), todos passando em PySpark local 4.0 com Java 17: 12 da silver (tipagem, correção de formato, regras, condição válida, motivos, quarentena) e 10 do streaming (limpeza, redução do lote, risco). `ruff check` e `ruff format` limpos nos arquivos novos.

**Achado:** com ANSI ligado (padrão do serverless), `clean_events` **estoura** se o `event_ts` vier fora do formato (`CANNOT_PARSE_TIMESTAMP`), em vez de virar nulo. Hoje não acontece, porque o simulador só gera datas válidas e as linhas quebradas caem em `_corrupt_record`. Ficou registrado em teste e como risco para a Fase 8 (a troca seria `try_to_timestamp`).

**Problemas:** o Docker Desktop da máquina não baixa imagens (erro de proxy da própria instalação), então o `docker/test.Dockerfile` está escrito e **não foi testado**; os testes rodaram com um JDK portátil. No Windows o Spark procurou um `python` no PATH e achou o atalho da Microsoft Store: o `conftest.py` agora fixa o interpretador dos workers.

**Validação no Databricks:** os testes `risco`, `merge` e `robustez` do notebook de streaming (tabelas de prova, nada gravado em `gold_orders_live`) rodaram como job com o pacote importado e passaram.

**Reexecução do pipeline `olist.silver`** (update normal, autorizado pelo João, com o pacote importado): terminou `COMPLETED`, sem evento de erro ou aviso no log, e as **15 tabelas** (10 da silver, os 2 históricos e 3 quarentenas) ficaram com **exatamente as mesmas contagens** de antes.

**Validação independente da silver (`quality.validacao_resultados`):** 67 verificações OK e **6 reprovadas, todas de `customers` e `customers_historico`, todas com diferença de exatamente 2** (por exemplo, `bronze_igual_landing` com 107.639 esperado contra 107.637). São os 2 `customer_id` do titular de teste excluído na 6.4: a validação compara com os arquivos da landing, que ainda têm a pessoa (ADR 0020), e não era rodada desde 2026-11-13. **Não vem da extração** (as contagens da silver não mudaram com o update). Como o `ciclo_batch` da 7.5 inclui essa validação, a correção precisa vir antes: descontar as exclusões concluídas (`ops.exclusoes_lgpd`, soma de `qtd_customer_ids` = 2). **Reexecução do pipeline `olist.silver`** (update normal, autorizado pelo João, com o pacote importado): terminou `COMPLETED`, sem evento de erro ou aviso no log, e as **15 tabelas** (10 da silver, os 2 históricos e 3 quarentenas) ficaram com **exatamente as mesmas contagens** de antes.

**Validação independente da silver (`quality.validacao_resultados`):** 67 verificações OK e **6 reprovadas, todas de `customers` e `customers_historico`, e todas com diferença de exatamente 2** (por exemplo, `bronze_igual_landing` 107.639 esperado contra 107.637). São os 2 `customer_id` do titular de teste excluído na 6.4: a validação compara com os arquivos da landing, que ainda têm a pessoa (ADR 0020), e ela não era rodada desde 2026-11-13. **Não vem da extração** (as contagens da silver não mudaram com o update). Como o `ciclo_batch` da 7.5 inclui essa validação, a correção precisa vir antes: descontar as exclusões concluídas (`ops.exclusoes_lgpd`, soma de `qtd_customer_ids` = 2).

### 7.4 — Asset Bundle (2026-11-30)

Levantamento: os pipelines `olist.silver` e `olist.gold` são serverless, não contínuos, com o catálogo `olist` e os schemas `silver` e `gold` e sem configuração; os 4 notebooks já liam o catálogo de `olist.catalogo` (padrão `olist`) e tinham só 18 nomes qualificados com o schema fixo. A CLI (v1.14) tem `bundle plan`, `bundle generate pipeline` e `bundle deployment bind`.

Entregas:

- `databricks.yml`: variáveis `catalog`, `prefixo` e `warehouse`; targets `dev` (modo `development`, prefixo `dev_`) e `prod` (modo `production`); `sync` enxuto (sem `docs/`, `tests/`, `docker/` e `uv.lock`). **Sem o endereço do workspace.**
- `resources/pipelines.yml`: pipelines `silver` e `gold` com o catálogo, o schema e a configuração (`olist.catalogo`, `olist.prefixo`) vindos das variáveis.
- Dashboard de métricas como recurso **só do target `prod`** (em `databricks.yml`, com o `warehouse_id` procurado pelo nome). Ajuste de escopo: as consultas do JSON usam `olist.gold.<tabela>` e, no Git folder, o `.lvdash.json` é o próprio objeto de dashboard; trocar os nomes por não qualificados (para um dashboard isolado em `dev`) quebraria o dashboard atual. O arquivo não foi alterado.
- Os 4 notebooks dos pipelines leem `PREFIXO = spark.conf.get("olist.prefixo", "")` e qualificam os schemas com ele (18 trocas); com o padrão vazio, os nomes são os de hoje.

Verificado (sem deploy): `bundle validate` OK em `dev` e `prod` só com o perfil da CLI; `bundle plan -t dev` cria 2 pipelines e `-t prod` cria 2 pipelines e 1 dashboard; os valores resolvidos conferem (dev: `dev_silver`, `dev_gold`, prefixo `dev_`; prod: `silver`, `gold`, prefixo vazio); `ruff check` limpo.

Decisão de escopo: a parametrização dos **demais** notebooks (bronze, simulador, quality, governança, streaming, setup) fica para a 7.5, junto com os jobs que os executam; o ambiente `dev` completo, do zero, só existe quando os jobs existirem.

Pendente de autorização do João (mexe no workspace): `bundle deploy -t dev` (cria 2 pipelines de teste, sem executar nada) e `bundle deployment bind` + `deploy -t prod`, que **troca a origem do código dos pipelines de produção** do Git folder para os arquivos do bundle.

