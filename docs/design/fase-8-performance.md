# Documento de Desenho Técnico — Fase 8: Performance e revisão final

| | |
|---|---|
| **Projeto** | Olist Lakehouse |
| **Fase** | 8 — Performance, custo e revisão final |
| **Responsável técnico** | João Guilherme Araujo |
| **Data** | 2026-12-02 |
| **Status** | Aprovado em 2026-12-02 (decisões P1 a P8 como recomendadas) |
| **Documentos relacionados** | [Desenho da Fase 7](fase-7-testes-cicd-orquestracao.md) · [ADR 0024](../adr/0024-orquestracao-por-jobs-e-registro-de-execucao.md) · [ADR 0026](../adr/0026-parametrizacao-dos-jobs-e-escopo-da-governanca-por-ambiente.md) |

---

## 1. Objetivo deste documento

Registrar, antes de mexer em qualquer tabela ou consulta, **o que será medido, em que ordem e com que critério de sucesso**. Otimizar sem medir antes é adivinhar; esta fase faz o contrário: diagnóstico, hipótese, uma mudança por vez, medição de novo.

## 2. Contexto e alinhamento com o negócio

Na Free Edition, estourar a cota diária de compute derruba o ambiente pelo resto do dia (restrição do projeto). Hoje o ciclo completo do batch leva cerca de 18 minutos e o agendamento está **pausado justamente por falta de medida de custo**. A pergunta de negócio é: **cabe um ciclo diário na cota gratuita, e quanto sobra?**

| Área | Dor | O que a Fase 8 entrega |
|---|---|---|
| Operação | não se sabe o custo de um ciclo, então a agenda está desligada | custo medido por tarefa e uma decisão de agenda baseada em número |
| Engenharia | validações e auditoria demoram mais que o pipeline que validam | gargalos identificados e corrigidos sem mudar nenhum resultado |
| Diretoria | o projeto não tem uma visão única de arquitetura e de decisões | README final, diagrama de arquitetura e relatório antes e depois |

**Critério de aceite do épico E8** (Roadmap): documento de performance com relatório antes e depois, README final, diagrama de arquitetura e ADRs.

## 3. Estado de partida (medido em 2026-12-02, somente leitura)

**Tamanho dos dados.** O volume é pequeno: as 10 tabelas da bronze somam cerca de 41 MB (a maior, `geolocation`, tem 12 MB em 3 arquivos); `gold_orders_live` tem 4,3 MB. As tabelas da silver e da gold têm a mesma ordem de grandeza (99.291 pedidos e 112.514 itens).

**Arquivos pequenos.** Poucas tabelas fragmentadas: `bronze.sellers` (26 arquivos para 0,2 MB), `ops.simulator_chaos_log` (29 arquivos para 0,6 MB) e `bronze.order_status_events` (8 arquivos para 5 MB). Nenhuma tabela usa *liquid clustering* ou particionamento.

**Ciclo `ciclo_batch` em produção** (execução verde de 2026-12-02, 1.109 s no total):

| Tarefa | Duração | Observação |
|---|---|---|
| `bronze` | 267 s | 10 tabelas sem dado novo: custo quase só de leitura de checkpoint e arquivos |
| `auditoria_consolidada` | 289 s | consultas de lineage e auditoria |
| `validacao_silver` | 353 s | 177 s de preparo do ambiente e 175 s de execução |
| `validacao_gold` | 122 s | recalcula a base dos KPIs várias vezes |
| `silver` | 83 s | pipeline declarativo |
| `gold` | 82 s | pipeline declarativo |
| `metric_views` | 19 s | |
| `perfis_e_grants` | 27 s | |
| `run_log` | 14 s | |

**Manutenção das materialized views da gold** (log de eventos do pipeline): as dimensões e a maioria dos agregados são incrementais (`NO_OP` e `APPEND_ONLY`); `fact_orders` aparece sem técnica incremental em todas as atualizações observadas, e o scorecard usa manutenção por linha. São candidatos a análise.

**Conclusão do levantamento:** com dados tão pequenos, o custo não vem do volume, e sim de **tempo fixo** (preparo do ambiente, número de tarefas, leituras repetidas e consultas recalculadas). A maior alavanca provável é refatorar as validações e a auditoria, e não o layout das tabelas. A fase vai **testar isso, não presumir**.

## 4. Decisões que precisam de aprovação

### P1 — Método e critério de sucesso

| Opção | Descrição | Prós | Contras |
|---|---|---|---|
| **A. Linha de base, uma mudança por vez, medida depois (recomendada)** | cada otimização tem hipótese, medida antes, medida depois e ADR curto | prova o ganho, dá para reverter, vira o relatório | mais lento que mexer em tudo |
| B. Otimizar tudo e medir no fim | menos passos | não se sabe o que ajudou | |

**Critério de sucesso:** nenhuma mudança pode alterar um resultado oficial. Depois de cada uma, `quality.validacao_resultados`, `validacao_gold`, `validacao_live` e `validacao_governanca` seguem 100% OK e as contagens das tabelas ficam idênticas. Se algo divergir, a mudança é revertida.

### P2 — O que é "custo"

O Free Edition não mostra a cota consumida em DBU. **Recomendação:** usar como indicador a **soma dos segundos de execução das tarefas** (compute) e o **tempo total do ciclo** (caminho crítico), lidos do histórico de execuções dos jobs e do `ops.run_log`, mais bytes lidos e linhas lidas do histórico de consultas. Alternativa: tentar ler o consumo no console da conta, se existir (a conferir; sem garantia).

### P3 — Ordem do diagnóstico (guiada pelos números do item 3)

1. validações e auditoria (`validacao_silver`, `validacao_gold`, `auditoria_consolidada`): somam cerca de 12 min dos 18;
2. `bronze` sem dado novo (267 s);
3. `silver` e `gold` (pipelines): análise do tipo de manutenção das materialized views;
4. layout das tabelas (`OPTIMIZE`, *liquid clustering*, particionamento).

**Recomendação:** seguir essa ordem. As ferramentas de diagnóstico são o **Query Profile** (histórico de consultas) e o log de eventos dos pipelines. O Spark UI clássico não existe em serverless, e isso entra no relatório como limite.

### P4 — Layout das tabelas: como comparar sem dado grande

Com tabelas de poucos MB, `OPTIMIZE` e *liquid clustering* não devem mostrar ganho. Opções:

| Opção | Descrição |
|---|---|
| **A. Experimento em escala controlada (recomendada)** | numa área de teste (`dev_perf`), replicar `order_items` até algumas centenas de MB, e comparar três layouts (sem layout, particionamento, *liquid clustering*) em duas consultas típicas; documentar o ponto a partir do qual cada um compensa. Em produção, aplicar só `OPTIMIZE` onde a fragmentação for real (`sellers`, `chaos_log`, `order_status_events`) |
| B. Aplicar *liquid clustering* nas tabelas de produção por convenção | sem ganho mensurável hoje e com custo de manutenção |
| C. Só descrever a teoria | não prova nada |

### P5 — Refatoração das validações

**Hipótese:** `validacao_gold` e `validacao_silver` recalculam a mesma base (`BASE`/`flags`) dezenas de vezes. **Recomendação:** materializar a base **uma vez** por execução (tabela temporária ou cache) e reutilizá-la, mantendo cada verificação independente do que ela valida. Medir antes e depois; o resultado das verificações tem que ser idêntico.

### P6 — Agenda e ciclo

Depois de medido o custo, decidir com número: ligar a agenda do `ciclo_batch` (e com que frequência) ou mantê-la sob demanda. Também entra aqui a **bronze sem dado novo** (267 s): avaliar se vale rodá-la só quando houver arquivo novo. **Recomendação:** a decisão sai do relatório, e a agenda só liga se o ciclo diário couber com folga na cota.

### P7 — Pendências herdadas que entram na fase

| Item | Origem | Proposta |
|---|---|---|
| `clean_events` com `try_to_timestamp` (data fora do formato estoura com ANSI) | 7.3 | corrigir com teste (pequeno) |
| Dashboard no bundle | 7.5, ADR 0027 | decidir com o arquivo exportado; se der trabalho, documentar como limite |
| Alerta SQL sobre verificação reprovada | 7.5 | tentar pela interface do workspace; se não for possível no Free Edition, registrar |
| Teste real dos perfis (`olist_gestor`, `olist_analista`) | Fase 6 | depende do console da conta; registrar como limite se não for possível |
| Tabelas de teste soltas (`ops.teste_5_2_lotes` etc.) | Fases 5 e 7 | inventário e limpeza |

### P8 — Revisão final do projeto

Entregas: **relatório de performance** (antes e depois, com a hipótese e o resultado de cada mudança, inclusive as que não deram ganho); **README final** (a visão do projeto como produto: problema, arquitetura, resultados, como reproduzir, limites); **diagrama de arquitetura** (Mermaid no README, que o GitHub renderiza, sem arquivo binário); **ADRs** das decisões desta fase; revisão da *definição de pronto* de cada fase (lint, testes, idempotência, documentação, ADR); e o inventário do que ficou aberto. **Recomendação:** diagrama em Mermaid, versionado como texto.

## 5. Etapas propostas

| Etapa | Entrega | Branch sugerida |
|---|---|---|
| 8.1 | Este desenho e a aprovação das decisões | `fase-8.1/desenho-performance` |
| 8.2 | Linha de base: notebook de medição, tabela `ops.perf_medicoes` e o relatório da situação inicial | `fase-8.2/linha-de-base` |
| 8.3 | Validações e auditoria: materializar a base uma vez e reduzir leituras repetidas; medição antes e depois | `fase-8.3/validacoes-e-auditoria` |
| 8.4 | Pipelines e bronze: análise das materialized views e da bronze sem dado novo; ajustes com medida | `fase-8.4/pipelines-e-bronze` |
| 8.5 | Layout das tabelas: experimento em escala controlada e `OPTIMIZE` onde há fragmentação real | `fase-8.5/layout-das-tabelas` |
| 8.6 | Decisão da agenda, pendências herdadas, README final, diagrama, relatório e encerramento | `fase-8.6/revisao-final` |

## 6. Como será validado

| Critério | Como se prova |
|---|---|
| Nenhuma regressão | as quatro validações seguem 100% OK e as contagens das tabelas são idênticas depois de cada etapa |
| Ganho real | medida antes e depois (segundos por tarefa e do ciclo), na mesma situação de dados |
| Idempotência | o ciclo repetido não muda o resultado |
| Reprodutibilidade | o notebook de medição e a tabela `ops.perf_medicoes` permitem repetir o relatório |
| Registro | ADRs e o relatório de performance |

## 7. Riscos e limites

| Risco | Tratamento |
|---|---|
| Cota do Free Edition estoura durante as medições | medir em horários e execuções espaçadas; o experimento de escala fica pequeno e fora da produção |
| Os dados são pequenos demais para mostrar ganho de layout | o experimento de escala controlada mostra onde compensa, e o relatório admite que hoje não compensa |
| Spark UI e métricas de DBU não existem em serverless | usar Query Profile, log de eventos e tempo de execução; registrar o limite |
| Otimizar muda um número oficial | gate das validações e reversão imediata |
| Medidas variam de uma execução para outra | repetir cada medição mais de uma vez e registrar a variação |

## 8. Decisões para aprovar

1. P1: método uma mudança por vez, com a regra de nenhuma regressão (recomendado)?
2. P2: custo medido por segundos de execução e tempo do ciclo (recomendado)?
3. P3: diagnóstico começando pelas validações e auditoria (recomendado)?
4. P4: experimento de layout em escala controlada na área de teste (recomendado)?
5. P5: materializar a base das validações uma vez por execução (recomendado)?
6. P6: agenda decidida pelo relatório (recomendado)?
7. P7: pendências herdadas dentro da 8.6, com o limite registrado quando não der (recomendado)?
8. P8: README final, relatório de performance e diagrama em Mermaid (recomendado)?
