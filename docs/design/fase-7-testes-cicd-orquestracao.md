# Documento de Desenho Técnico — Fase 7: Testes, CI/CD e orquestração

| | |
|---|---|
| **Projeto** | Olist Lakehouse |
| **Fase** | 7 — Engenharia: testes, CI/CD e orquestração |
| **Responsável técnico** | João Guilherme Araujo |
| **Data** | 2026-11-28 |
| **Status** | Aprovado em 2026-11-28, todas as decisões (T1 a T8) na opção recomendada. Registrado nos ADRs [0022](../adr/0022-pacote-python-e-testes-com-pyspark-local.md) (T1, T2), [0023](../adr/0023-ambientes-dev-e-prod-por-prefixo-e-bind.md) (T3), [0024](../adr/0024-orquestracao-por-jobs-e-registro-de-execucao.md) (T4, T7, T8) e [0025](../adr/0025-ci-no-github-actions-e-qualidade-local.md) (T5, T6) |
| **Documentos relacionados** | [Desenho da Fase 5 (streaming)](fase-5-streaming.md) · [Desenho da Fase 6 (governança)](fase-6-governanca-lgpd.md) · [ADR 0016](../adr/0016-perfis-grupos-e-grants-por-camada.md) · [ADR 0021](../adr/0021-trilha-de-auditoria-e-validacao-consolidada.md) |

---

## 1. Objetivo deste documento

Registrar o desenho da engenharia de operação **antes** da implementação: onde vive o código testável, como os testes rodam, como o projeto é empacotado e implantado em dois ambientes, como os jobs se orquestram e o que a integração contínua verifica. As decisões T1 a T8 trazem as opções avaliadas e uma recomendação; a Fase 7 só implementa depois da aprovação.

## 2. Contexto e alinhamento com o negócio

Até a Fase 6 tudo foi feito pela interface do Databricks: os notebooks rodam quando o João clica, os grants se refazem à mão depois de cada atualização da gold e o ciclo do stream é um job de uso único. A plataforma depende de uma pessoa.

| Área | Dor | O que a Fase 7 entrega |
|---|---|---|
| Engenharia | mudar uma regra de qualidade ou de risco sem testar é arriscado; hoje o teste é rodar o pipeline | testes automáticos das regras críticas, sem cluster |
| Operação (time de dados) | o ciclo diário (ingestão, silver, gold, grants, validações) é manual e sem alerta | jobs com dependências, retries e aviso de falha |
| DPO e Governança | o `SELECT` da gold se perde se ninguém lembra de rodar o notebook de grants (falha achada na 6.5) | o job reaplica os grants e a validação consolidada depois de cada gold |
| Diretoria | dependência de uma pessoa e nenhum jeito de recriar o ambiente | deploy reproduzível a partir do repositório, em ambiente de teste e de produção |

**Critério de aceite do épico E7** (Escopo de Negócio): pipelines implantados por código, com testes, alertas e documentação; **deploy reproduzível em ambiente limpo a partir do repositório**.

## 3. Estado de partida (inventário em 2026-11-28)

| Fato | Valor |
|---|---|
| Repositório | 22 notebooks `.ipynb` em `src/` e `setup/`, 2 arquivos em `resources/` (dashboard e espaço do Genie) e `docs/`; **sem** `pyproject.toml`, `databricks.yml`, testes, lint nem CI |
| Código testável | já existe em funções, mas dentro de notebooks: silver (`tipar`, `corrigir_formato`, `montar_regras`, `condicao_valida`, `motivos_reprovacao`, `isolar_reprovados`: DataFrame → DataFrame puras), streaming (`clean_events`, `reduce_batch`, `with_estimated_delivery`, `risk_sql`, `with_risk`). As tabelas da gold (`fact_orders` etc.) leem `spark.table`, mais difíceis de testar isoladas |
| Valores fixos no código | o catálogo `olist` aparece em dezenas de pontos (por exemplo 23 na silver e 35 na gold); os schemas são `bronze`, `silver`, `gold`, `quality`, `ops` fixos |
| Pipelines existentes | `olist.silver` (2 notebooks) e `olist.gold` (2 notebooks), serverless, não contínuos, definidos pela interface, com caminho dos notebooks no Git folder do usuário |
| Jobs do projeto | nenhum (o ciclo do stream foi enviado como execução única); existem 3 jobs de outros estudos no workspace |
| Ferramentas locais | `uv` e CLI v1.14 instalados; **sem Java** e Python 3.14 (o PySpark local não roda); Docker Desktop aparece instalado (confirmar na 7.3); a máquina local não é um repositório git |
| CLI e bundle | `databricks bundle validate` funcionou num bundle de teste contra o workspace (serverless, ambiente v4) |
| Autenticação para CI | o workspace aceita token pessoal (já existe um de teste do Power BI) e tem principais de serviço |
| Limites do Free Edition | 5 tarefas de job simultâneas; 1 pipeline ativo por tipo; cota diária de serverless; um workspace só |

## 4. Decisões a tomar

### T1 — Onde vive o código testável

**Pergunta:** como testar as regras sem rodar notebook?

| Opção | Como | Ganha | Perde |
|---|---|---|---|
| **A. Pacote Python** `src/olist_lakehouse/` | extrair as funções puras já existentes dos notebooks; notebooks e pipelines importam | testes rápidos, lint, reuso, `import` explícito | mexe em notebooks que funcionam; precisa provar que o pipeline declarativo enxerga o pacote |
| B. Testar nos notebooks, em job | job no workspace roda células de teste | nenhuma refatoração | lento, gasta cota, sem CI barato |
| C. Copiar as funções para o teste | teste com cópia | simples | a cópia diverge do código real |

**Recomendação: A, só com as funções puras que já existem (cerca de 15), sem reescrever a lógica.** A 7.3 começa por um spike: o pipeline silver importando o pacote. Plano B se o pipeline não enxergar o pacote: o notebook acrescenta a pasta do pacote ao caminho de importação a partir do Git folder, e o registro fica em ADR.

### T2 — Como os testes rodam

| Opção | Ganha | Perde |
|---|---|---|
| **A. PySpark local + chispa, no GitHub Actions** (Ubuntu, Java) e, local, por Docker | grátis, sem cota do Databricks, roda em todo PR | exige Docker para rodar na máquina (não há Java) |
| B. Databricks Connect (serverless) | usa Spark real | gasta cota e exige credencial em todo teste |
| C. Só no workspace | nenhum | sem CI |

**Recomendação: A.** Os 5 notebooks de validação (`quality.validacao_*`) continuam como teste de integração, dentro do job (T4).

### T3 — Ambientes `dev` e `prod`

O Free Edition tem um workspace e um catálogo `olist`.

| Opção | Como |
|---|---|
| **A. Prefixo de schema** | `dev` usa `dev_bronze`, `dev_silver`, `dev_gold`, `dev_quality`, `dev_ops` no mesmo catálogo; `prod` usa os nomes atuais |
| B. Catálogo separado (`olist_dev`) | isolamento maior; depende de poder criar catálogo com armazenamento próprio |

**Recomendação: A**, como o Escopo Técnico já previa. Para isso o código precisa receber o catálogo e o prefixo como parâmetro (variável do bundle → configuração do pipeline e parâmetro de job) em vez de `olist` fixo: **esta é a maior parte do trabalho da 7.4**. O `prod` **adota os recursos existentes** (`bundle deployment bind` nos pipelines `olist.silver` e `olist.gold`), sem recriar, para não perder checkpoints nem histórico. Limitação: só um pipeline de cada tipo fica ativo por vez, então `dev` e `prod` não rodam ao mesmo tempo.

### T4 — Orquestração (Lakeflow Jobs)

| Job | Tarefas | Gatilho |
|---|---|---|
| `ciclo_batch` | bronze (ingestão) → pipeline silver → pipeline gold → `01_perfis_e_grants` → validações da silver, da gold e `05_auditoria_e_validacao_consolidada` | manual; agendamento criado **pausado** |
| `ciclo_stream` | simulador (fatia) → bronze seletiva → `gold_orders_live` | manual, com parâmetro de fatias |
| `exclusao_cliente` | `04_exclusao_de_cliente` com `customer_unique_id` e confirmação | só sob demanda, nunca agendado |

Retries com intervalo, `timeout` por tarefa, notificação por e-mail em falha e dependências explícitas. As tarefas de pipeline rodam em série (1 pipeline ativo por vez; a lição da 6.4 foi que uma retentativa da silver bloqueia a gold).

**Recomendação:** os três jobs acima, com o agendamento pausado por causa da cota. A tarefa de grants dentro do `ciclo_batch` resolve a pendência da 6.5.

### T5 — Integração contínua (GitHub Actions)

| Etapa do workflow | Quando |
|---|---|
| lint (`ruff check`) e formato do pacote e dos testes | todo PR |
| `pytest` (PySpark local + chispa) | todo PR |
| `databricks bundle validate` | todo PR, com token em *secret* do repositório |
| `databricks bundle deploy -t dev` | **manual** (`workflow_dispatch`), nunca automático |

**Recomendação:** lint, testes e `validate` em todo PR; deploy só manual, no `dev`. O repositório é **público**: o endereço do workspace e o token entram por *secrets* (`DATABRICKS_HOST` e `DATABRICKS_TOKEN`), e o `databricks.yml` **não** traz o endereço. O token de CI é dedicado, com validade curta. PR vindo de fork não recebe *secrets*; o `validate` só roda em PR do próprio repositório.

### T6 — Qualidade de código local

**Recomendação:** `pyproject.toml` com `uv`; `ruff` com um conjunto pequeno de regras (erros, imports, variáveis não usadas); `pre-commit` com `ruff`, `nbstripout` (força a regra de notebooks sem *outputs*, hoje manual) e verificação de fim de linha e de chave privada. **`ruff check` vale para tudo, inclusive os notebooks; `ruff format` só para o pacote e os testes**: formatar os notebooks existentes geraria um diff enorme sem ganho.

### T7 — Alertas e observabilidade

**Recomendação:** `ops.run_log` (previsto no Escopo Técnico e ainda inexistente): uma tarefa final do job grava `run_id`, ambiente, status, duração e o resultado das validações (contagem de OK e REPROVADA); e-mail de falha no job. Um alerta SQL sobre `REPROVADA > 0` entra se o Free Edition permitir (verificar na 7.5; se não, fica registrado como limite).

### T8 — O que entra no bundle

**Recomendação:** pipelines `silver` e `gold`; os 3 jobs; o dashboard (`resources/olist_metricas.lvdash.json`, só no target `prod`, ajuste da 7.4: as consultas são qualificadas e o arquivo é o objeto de dashboard do Git folder); os notebooks de `src/`. **Fora:** o espaço do Genie (API própria, sem recurso no bundle) e as Metric Views (continuam criadas por notebook, como tarefa idempotente do job).

## 5. Etapas propostas

| Etapa | Entrega | Branch sugerida |
|---|---|---|
| 7.1 | Este desenho, ADRs 0022 a 0025 e a aprovação das decisões | `fase-7.1/desenho-engenharia` |
| 7.2 | `pyproject.toml` (uv), `ruff`, `pre-commit` com `nbstripout`, `ruff check` limpo nos notebooks | `fase-7.2/qualidade-local` |
| 7.3 | Pacote `olist_lakehouse` com as funções puras, testes `pytest` + `chispa`, spike do import no pipeline | `fase-7.3/pacote-e-testes` |
| 7.4 | `databricks.yml`: variáveis de catálogo e prefixo, pipelines e dashboard como recursos, targets `dev` e `prod`, parametrização dos 4 notebooks dos pipelines, `bind` dos pipelines atuais | `fase-7.4/asset-bundle` |
| 7.5 | Jobs `ciclo_batch`, `ciclo_stream` e `exclusao_cliente`, parametrização dos demais notebooks (catálogo e prefixo), retries, e-mail de falha, `ops.run_log` | `fase-7.5/jobs` |
| 7.6 | GitHub Actions, README de reprodução, ADRs finais, dicionário (se mudar), encerramento | `fase-7.6/ci-e-encerramento` |

## 6. Como será validado

| Critério | Como se prova |
|---|---|
| Regras críticas testadas | `pytest` passa no CI e localmente (Docker); cada função extraída tem teste de caso normal, de borda e de nulo |
| Lint | `ruff check` com 0 avisos em todo o repositório |
| Pacote não muda o resultado | silver e gold reexecutadas depois da extração, com as mesmas contagens e `quality.validacao_*` sem reprovadas |
| Bundle válido | `databricks bundle validate` OK nos dois targets, local e no CI |
| Deploy reproduzível | `bundle deploy -t dev` cria o ambiente `dev_*` do zero e o `ciclo_batch` roda ponta a ponta com os mesmos KPIs oficiais |
| Orquestração | `ciclo_batch` termina com todas as tarefas OK; uma falha forçada gera retry e e-mail |
| Grants reaplicados | depois do job, `analista` e `gestor` leem os objetos da gold e a etapa `6.5-consolidada` fica sem reprovada |
| Idempotência | rodar o job duas vezes não muda contagem nem KPI |
| Limpeza | `bundle destroy -t dev` remove o que criou, sem tocar em `prod` |

## 7. Riscos e limitações do Free Edition

| Risco | Plano |
|---|---|
| Pipeline declarativo pode não importar o pacote | spike no início da 7.3; plano B: `sys.path` a partir do Git folder, registrado em ADR |
| Catálogo `olist` fixo no código | parametrizar por variável do bundle; mudança grande, feita pipeline a pipeline, conferindo as contagens a cada passo |
| Um pipeline ativo por tipo: `dev` e `prod` não rodam juntos | rodar um ambiente por vez; o job tem timeout para não segurar a vaga |
| Cota diária de serverless | agendamentos pausados; deploy e execução completa do `dev` só sob demanda, e uma vez por etapa |
| `bind` de um pipeline existente pode recriá-lo | conferir o ID do pipeline antes e depois do primeiro deploy e testar o `bind` primeiro no `dev` |
| Repositório público | nenhum endereço de workspace, token ou e-mail no código; configuração por *secrets* e perfil local |
| Sem Java local | testes locais por Docker; o CI é a fonte da verdade |
| Token de CI é credencial real | token dedicado, validade curta, revogado no fim da fase se não for mais usado |

## 8. Fora do escopo

Deploy automático em produção, Terraform, ambientes em contas separadas, monitoramento externo (Datadog e similares), testes de carga e a fase opcional de ML. A otimização do `MERGE` e de performance é da Fase 8.

## 9. Perguntas aprovadas em 2026-11-28

1. T1: extrair as funções puras para um pacote Python importado pelos notebooks (recomendado)?
2. T2: rodar os testes com PySpark local no GitHub Actions, e local por Docker (recomendado)?
3. T3: `dev` por prefixo de schema no mesmo catálogo e `prod` adotando os pipelines atuais por `bind` (recomendado)?
4. T5: CI com `bundle validate` usando token em *secret* e deploy só manual (recomendado)?
5. T4, T6, T7 e T8: aprovar as recomendações como estão? (aprovadas)
