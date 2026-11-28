# ADR 0021 — Trilha de auditoria e validação consolidada

- **Status:** aceito (implementação na etapa 6.5)
- **Data:** 2026-11-28
- **Fase:** 6 — Governança e LGPD
- **Complementa:** [ADR 0016](0016-perfis-grupos-e-grants-por-camada.md), [ADR 0017](0017-classificacao-de-pii-e-mascaras-de-coluna.md) e [ADR 0019](0019-exclusao-de-cliente-e-evidencia.md)

## Contexto

As etapas 6.2 a 6.4 provaram cada uma o seu pedaço (grants, máscaras, filtros, exclusão). Faltava uma prova do conjunto e uma trilha que o DPO consiga ler sem depender de quem rodou os notebooks. Ao preparar a 6.5, a leitura do catálogo mostrou que `olist_analista` e `olist_gestor` não tinham `SELECT` em nenhum objeto da gold, embora a verificação da 6.2 estivesse `OK`: ela comparava o catálogo com uma lista esperada que, naquela execução, saiu sem os objetos da gold. Uma verificação que gera a própria expectativa pode passar vazia.

## Decisão

1. **Validação consolidada independente.** A etapa `6.5-consolidada` lê o catálogo (tags, máscaras, filtros, privilégios) e compara com expectativas **escritas no código a partir dos ADRs**, e não com o que os notebooks anteriores geraram: máscaras esperadas (4), filtros esperados (2), exceções declaradas (UF do cliente em claro, vendedor sem máscara, tabela transitória de alvos) e a lista de objetos da gold lida do catálogo, com a regra de que cada consumidor leia **todos** eles.
2. **Falha se a lista esperada vier vazia.** O notebook de grants interrompe se não achar objetos na gold.
3. **Lineage e auditoria gravados como fotografia** em `ops.auditoria_lineage_pii`, `ops.auditoria_governanca` e `ops.auditoria_consultas_pii`, lidos de `system.access.table_lineage`, `system.access.audit` e `system.query.history`. As tabelas ficam em `ops`, que só o DPO e a engenharia leem.
4. **Quem agiu vira hash com salt** (o mesmo salt de `ops.governanca_config`): o e-mail não é gravado. Hash é dado **pseudonimizado**, não anônimo; as colunas `principal_hash` e `titular_hash` recebem `pii = true` e `pii_categoria = identificador_pseudonimizado`.
5. **Resumo para o DPO** na view `ops.vw_relatorio_dpo`, sem dado pessoal em claro.

## Alternativas consideradas

1. **Consultar `system.access.audit` direto, sem fotografia.** Evita tabelas novas, mas a retenção é da plataforma, a consulta é pesada e o DPO precisaria de acesso ao schema `system`.
2. **Gravar o e-mail em claro na trilha.** Mais legível, mas põe dado pessoal numa tabela de controle; o hash basta para distinguir quem agiu e o DPO resolve a identidade pelo log da plataforma.
3. **Recalcular a expectativa dos grants a partir do catálogo na própria verificação.** É o que gerou o falso `OK` da 6.2.

## Consequências

- (+) Uma tabela única (`quality.validacao_governanca`) conta a história completa: grants, máscaras, filtros, exclusão e consolidado.
- (+) O DPO lê trilha, lineage e exclusões em `ops`, sem dado pessoal em claro.
- (−) `system.query.history` conta consultas pelo texto: é aproximação, e leituras de pipeline aparecem só no lineage.
- (−) O log de auditoria registra permissão, função e tag, mas máscara e filtro aplicados aparecem como `updateTables` genérico; o estado vigente se prova pelo `information_schema`.
- (−) Grants na gold são por objeto: objeto novo exige rodar o notebook `01_perfis_e_grants` de novo (na Fase 7, tarefa do job depois do pipeline gold).
