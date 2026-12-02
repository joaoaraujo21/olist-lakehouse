# Fase 7 — Testes, CI/CD e orquestração

- **Período:** iniciada em 2026-11-28
- **Status:** ✅ concluída em 2026-12-02 — 7.1 a 7.6 entregues; o primeiro PR da 7.6 é a prova do CI no GitHub (ver "Limites" da 7.6)

## Objetivo

Transformar o que foi feito pela interface em um projeto reproduzível: testes nas transformações críticas, lint, empacotamento por Asset Bundles, integração contínua e orquestração por jobs (Roadmap e Escopo Técnico, Fase 7).

## Pendências herdadas

- ✅ **Reaplicar os grants da gold depois do pipeline gold:** tarefa `perfis_e_grants` do `ciclo_batch`, só em `prod` (7.5).
- ✅ **Agendar o ciclo do stream e da silver/gold:** jobs `ciclo_batch` e `ciclo_stream` criados; a agenda nasce **pausada** por decisão (cota do Free Edition), ligar é uma linha no `resources/jobs.yml`.
- 🟡 **Proteger a `main`:** configuração do repositório (a branch antiga `fase-5.3/gold-orders-live` já não existe), feita pelo João depois do primeiro CI verde (roteiro da 7.6); exige os quatro jobs do CI.
- ✅ **Parametrizar `dev` e `prod`:** variáveis `catalog`, `prefixo` e `ambiente` do bundle e widgets nos notebooks (7.4 e 7.5).
- ✅ **Validação da silver e exclusão de cliente:** a validação desconta as exclusões concluídas (7.5); a da gold também.
- ➡️ **`clean_events` e ANSI:** `event_ts` fora do formato estoura no serverless; avaliar `try_to_timestamp` (Fase 8).
- ➡️ **Dashboard fora do bundle e alerta SQL:** adotar o dashboard com o arquivo exportado e criar o alerta sobre `REPROVADA > 0` ficam para a Fase 8 (ADR 0027).
- ➡️ **Teste real com usuário em `olist_gestor`/`olist_analista`** (Fase 6): continua só pelo console da conta.
- ➡️ **Docker dos testes:** `docker/test.Dockerfile` segue sem teste (o Docker Desktop da máquina não baixa imagens); o CI é a fonte da verdade.

## Etapas

Desenho completo em [docs/design/fase-7-testes-cicd-orquestracao.md](../design/fase-7-testes-cicd-orquestracao.md).

| Etapa | Entrega | Branch | Status |
|---|---|---|---|
| 7.1 | Desenho técnico e decisões T1 a T8 | `fase-7.1/desenho-engenharia` | ✅ aprovada (ADRs 0022 a 0025; aguarda commit e PR) |
| 7.2 | `pyproject.toml` (uv), `ruff`, `pre-commit` com `nbstripout` | `fase-7.2/qualidade-local` | 🟡 pronta, aguardando commit e PR |
| 7.3 | Pacote `olist_lakehouse` com as funções puras e testes `pytest` + `chispa` | `fase-7.3/pacote-e-testes` | ✅ mergeada (PR #22) |
| 7.4 | `databricks.yml`, targets `dev` e `prod`, parametrização dos pipelines e `bind` | `fase-7.4/asset-bundle` | 🟡 pronta, aguardando commit e PR (deploy e `bind` pendentes de autorização) |
| 7.5 | Jobs `ciclo_batch`, `ciclo_stream` e `exclusao_cliente`, alertas e `ops.run_log` | `fase-7.5/jobs` | ✅ mergeada (PR #24); alerta SQL não criado |
| 7.6 | GitHub Actions, README de reprodução e encerramento | `fase-7.6/ci-e-encerramento` | ✅ pronta, aguardando commit, PR e o primeiro CI (ADR 0027) |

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

### 7.5 — Jobs, parametrização e `ops.run_log` (2026-12-01)

Decisões em [ADR 0026](../adr/0026-parametrizacao-dos-jobs-e-escopo-da-governanca-por-ambiente.md).

- **Passo 0 (validação da silver):** a landing de `customers` passou a ser lida sem as chaves excluídas pela LGPD, e uma verificação nova (`exclusoes_lgpd_descontadas`) exige que essas chaves sejam iguais à soma de `qtd_customer_ids` das exclusões concluídas. Execução avulsa em produção: **74 verificações OK, 0 reprovadas** (as 6 reprovadas da 7.3 voltaram a OK; a nova verificação deu 2 esperado e 2 obtido).
- **Parametrização:** widgets `catalogo` e `prefixo` em `bronze/01_bronze_ingestao`, `simulador/01_simulador_base`, `streaming/01_gold_orders_live`, `gold/02_metric_views` e `quality/02`, `04` e `06`. A fonte `olist_source` continua compartilhada. `ruff check` limpo.
- **Notebooks novos:** `setup/01_setup_ambiente` (schemas e volumes com prefixo) e `ops/01_run_log` (tabela `ops.run_log`, `MERGE` por `run_id`, leitura da execução pelo SDK).
- **Jobs (`resources/jobs.yml`):** `ciclo_batch` (bronze → silver → gold → Metric Views → validações; grants e auditoria só em prod por uma tarefa de condição; `run_log` com `ALL_DONE`; agenda pausada) e `ciclo_stream` (simulador → bronze seletiva → `gold_orders_live` → validação → `run_log`). `exclusao_cliente` fica só no target `prod` (`databricks.yml`). E-mail de falha, `timeout`, 1 retry nos notebooks e nenhum nos pipelines e no simulador.
- **Verificado sem deploy:** `bundle validate` OK em `dev` e `prod`; `bundle plan`: `dev` com 4 recursos, `prod` com 12.
- **Pendente de autorização:** `bundle deploy -t dev`, `setup/01_setup_ambiente` e simulador em `dev` (poucos dias), execução do `ciclo_batch` e do `ciclo_stream` em `dev`, falha forçada (retry e e-mail), alerta SQL (verificar se o Free Edition permite) e `bind` + `deploy -t prod`.
- **Limites:** `dev` prova o mecanismo com poucos dias, não os KPIs oficiais; a governança só roda em prod; os parâmetros do `exclusao_cliente` ficam no histórico da execução.

### 7.5 — Execução em `dev` e `prod` (2026-12-01, autorizada)

- **`dev`:** `bundle deploy -t dev` (2 pipelines e 2 jobs), `setup/01_setup_ambiente` com `dev_`, simulador em lote até 2026-10-09 (220 pedidos) e `ciclo_batch` do zero. Três falhas reais encontradas e corrigidas em `quality/04_validacao_gold`: divisão por zero (sem pedido entregue, a função `dividir` devolve nulo), `NoneType * int` na soma de lead time e verificações que só fazem sentido em prod (dashboard e critério 6, agora puladas em `dev`). Resultado final: `ciclo_batch` em `dev` **SUCCESS** (73 verificações da silver e 92 da gold OK; governança excluída pela condição `so_prod`; `dev_ops.run_log` com a linha da execução).
- **`ciclo_stream` em `dev`:** falhou na tarefa do simulador por desenho: o modo `stream` exige os dias até 2028-08-21 gerados em lote e o `dev` só tem 34 dias. Serviu como **falha forçada**: o simulador não teve retry, as tarefas seguintes ficaram `UPSTREAM_FAILED`, o `run_log` registrou `FAILED` e a tarefa final falhou para disparar o e-mail. O caminho feliz do stream segue provado em prod (Fase 5).
- **`prod`:** `bundle deployment bind` dos pipelines `olist.silver` e `olist.gold` e `deploy -t prod` (10 recursos: 2 pipelines adotados, 3 jobs e permissões). A origem do código dos pipelines passou do Git folder para os arquivos do bundle. `ciclo_batch` em prod: a 1ª execução reprovou 10 verificações da gold por causa dos 2 `customer_id` excluídos na 6.4 (mesma causa da silver: o pedido continua sem cliente). A validação passou a descontar esses pedidos (recorte sem cadastro, recompra, SLA e `fatos_sem_dimensao` esperam o número de pedidos de cliente excluído). 2ª execução: **SUCCESS** nas 10 tarefas (inclui `perfis_e_grants` e `auditoria_consolidada`); contagens iguais às de antes (silver.orders 99.291, customers 99.289, fact_orders 99.291, fact_order_items 112.514).
- **Dashboard fora do bundle:** `bind` do dashboard existente deu plano "recriar" (o arquivo do bundle não é o dashboard publicado e o `{}` do repositório local o esvaziaria). Foi desvinculado e removido do target `prod` (`databricks.yml` atualizado em `codigo-referencia/fase-7/7.5/`); o dashboard segue gerenciado pelo workspace. **Pendência:** decidir se adota o dashboard no bundle com o JSON real exportado.
- **Alerta SQL:** não criado. A CLI (v1.14) só aceita alerta ligado a uma consulta salva e a API nova recusou o corpo; o e-mail de falha dos jobs cobre a necessidade. Reavaliar na 7.6.

### 7.6 — CI, README de reprodução e encerramento (2026-12-02)

Decisões D1 a D4 aprovadas na opção recomendada; registro no [ADR 0027](../adr/0027-ci-e-dashboard-fora-do-bundle.md).

- **CI (`.github/workflows/ci.yml`):** quatro jobs em todo PR e em push na `main`: `lint` (`ruff check` em tudo e `ruff format --check` em `src/olist_lakehouse`, `tests` e `scripts`), `notebooks-limpos`, `testes` (`pytest` com PySpark local e Java 17) e `bundle-validate` (`dev` e `prod`, só em PR do próprio repositório). Permissão mínima do `GITHUB_TOKEN`, cache do `uv` e cancelamento de execuções antigas da mesma branch.
- **Deploy manual (`.github/workflows/deploy-dev.yml`):** `workflow_dispatch`, só a partir da `main`, valida e implanta no `dev`; não executa jobs e não toca em `prod`.
- **Notebooks sem outputs:** `scripts/verificar_notebooks.py` (com 3 testes) cobre os commits feitos pela interface do Databricks, que não passam pelo `pre-commit`. O `pythonpath` do `pytest` passou a incluir `scripts`.
- **Bundle:** o dashboard saiu do target `prod` e as variáveis `warehouse` e `warehouse_id` foram removidas (ADR 0027).
- **README:** estrutura atualizada (`.github/`, `scripts/`, `src/ops/`, jobs), seção de reprodução por código, seção de integração contínua e Fase 7 marcada no roadmap.
- **Verificado localmente:** `ruff check` limpo, `ruff format --check` limpo, **25 testes** passando (22 do pacote e 3 do script), `bundle validate` OK em `dev` e `prod` com o perfil da CLI e os dois workflows lidos como YAML válido.
- **Primeira execução do CI (PR #25):** `lint`, `notebooks-limpos` e `testes` passaram; `bundle-validate` falhou na autenticação ("cannot configure default credentials"), reproduzido localmente sem credenciais, e o mesmo bundle valida OK em `dev` e `prod` quando o host e o token chegam por variável de ambiente. Causa: os *secrets* ainda não existiam ou estavam vazios. Correção: os dois workflows ganharam um passo "Conferir credenciais" que falha com mensagem clara (secret ausente ou host sem `https://`), sem imprimir valores.
- **Limites:** o CI só se prova no GitHub, no PR da 7.6; o `bundle-validate` depende dos *secrets* `DATABRICKS_HOST` e `DATABRICKS_TOKEN` (token dedicado, 30 dias, criado pelo João; roteiro local) e, sem eles, o job falha por falta de credencial. As ações usam tags de versão (`@v4`, `@v5`) e o `databricks/setup-cli@main`; fixar por *hash* é um endurecimento possível.

## Encerramento

A fase transformou o projeto feito pela interface em um projeto reproduzível (épico E7):

- **Testes e qualidade:** pacote `olist_lakehouse` com as funções puras da silver e do streaming, 25 testes `pytest` + `chispa` sem cluster, `ruff` (check e format) e `pre-commit` com `nbstripout`.
- **Implantação:** Asset Bundle com `dev` (prefixo `dev_`) e `prod`, pipelines adotados por `bind`, 3 jobs com retries, e-mail de falha e `ops.run_log`; `ciclo_batch` verde em `dev` e em `prod`, com as contagens inalteradas.
- **CI/CD:** 4 verificações em todo PR e deploy manual no `dev`.
- **Registro:** ADRs 0022 a 0027 e README de reprodução.
- **Achados que viraram correção:** a validação da silver e a da gold não descontavam a exclusão da 6.4; a da gold quebrava com poucos dados (divisão por zero e nulos); o `bind` do dashboard recriaria o dashboard.

Pendências e limites estão na seção "Pendências herdadas". A Fase 8 (performance e revisão final) herda: o `clean_events` com `try_to_timestamp`, a adoção do dashboard no bundle, o alerta SQL e o teste real dos perfis.
