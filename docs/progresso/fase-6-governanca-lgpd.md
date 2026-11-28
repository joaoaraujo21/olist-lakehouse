# Fase 6 — Governança e LGPD

- **Período:** iniciada em 2026-11-18
- **Status:** ✅ concluída em 2026-11-28 — 6.1 a 6.5 executadas (grupos, grants, máscaras, filtros de linha, exclusão de cliente, auditoria e validação consolidada); a 6.5 aguarda commit e PR
- **Branch/PRs:** uma branch e um PR por etapa; 6.1 em `fase-6.1/desenho-governanca`

## Objetivo

**Negócio:** a empresa precisa mostrar que trata dado pessoal com controle: quem pode ver o quê, o que fica mascarado e como um cliente é excluído de ponta a ponta, com evidência auditável.

**Técnico:** Unity Catalog como camada de governança: grants por perfil (analista, gestor, DPO), máscaras de coluna e filtros de linha por categoria de dado pessoal, tags de PII e exclusão de cliente ponta a ponta (`DELETE`, Change Data Feed e `VACUUM`) com evidência.

## Ponto de partida

- Tags de PII (`pii`, `pii_categoria`: `identificador` e `localizacao`) já existem na silver, na gold e nos históricos SCD2 (Fases 2 a 4); falta aplicar máscaras e perfis por categoria.
- `dim_customer`, `dim_seller`, `fact_orders.customer_unique_id` e o scorecard têm dado pessoal e guardam endereços antigos.
- Os objetos da visão ao vivo (`gold_orders_live`, `vw_pedidos_em_risco`, `ops.streaming_batches`) não têm dado pessoal (`contem_pii = false`).
- O teste de consumo no Power BI (Fase 5) importou tabelas com dado pessoal e mostrou que a separação por área exige relatórios ou apps por público, já que a segurança por linha só filtra dados.

## Pendências herdadas

- **Exclusão de cliente e o estado ao vivo:** a leitura em streaming ignora `DELETE` na bronze (ADR 0015); o procedimento de exclusão precisa reconstruir `gold_orders_live` ou apagar o pedido nele.
- **Localização do vendedor:** a Fase 4 classificou cidade, UF e CEP do cadastro do vendedor como PII `localizacao`; a Fase 6 decide se mascara (é a localização da empresa).
- **Perfis no Free Edition:** a Fase 0 já registrou as limitações de grants; verificar o que o ambiente permite antes de desenhar os perfis.

## Etapas

Desenho completo em [docs/design/fase-6-governanca-lgpd.md](../design/fase-6-governanca-lgpd.md).

| Etapa | Entrega | Branch | Status |
|---|---|---|---|
| 6.1 | Desenho técnico e decisões G1 a G8 (perfis, máscaras, filtro de linha, exclusão, evidência) | `fase-6.1/desenho-governanca` | ✅ aprovada (ADRs 0016 a 0019) |
| 6.2 | Grupos, `GRANT` por camada, classificação das lacunas e máscaras de coluna | `fase-6.2/perfis-e-mascaras` | ✅ concluída e mergeada |
| 6.3 | Filtro de linha regional | `fase-6.3/filtros-de-linha` | ✅ concluída (commit feito; PR) |
| 6.4 | Exclusão de cliente ponta a ponta com evidência | `fase-6.4/exclusao-de-cliente` | ✅ concluída (mergeada junto com a 6.3, PR #18) |
| 6.5 | Auditoria e lineage, validação, documentação e encerramento | `fase-6.5/auditoria-e-encerramento` | ✅ concluída (aguarda commit e PR) |

## O que foi feito

### 6.1 — Desenho (2026-11-18)

Levantamento somente de leitura do ambiente:

- 25 colunas com tag de PII em 8 tabelas da silver e da gold; nenhum `GRANT` concedido; todos os schemas com o mesmo dono.
- **Lacunas de classificação:** bronze (`customers`, `sellers`, `order_reviews`), `silver.order_reviews` (texto livre) e as quarentenas `customers_quarentena` e `order_reviews_quarentena` guardam dado pessoal sem tag (G8).
- 99.291 `customer_id` para 95.695 pessoas (`customer_unique_id`): a exclusão de uma pessoa remove várias linhas.
- Tabelas com deletion vectors: o `DELETE` sozinho não remove o dado dos arquivos; o procedimento de exclusão inclui `REORG ... APPLY (PURGE)` e `VACUUM`.
- `system.access.table_lineage` e `system.access.audit` estão acessíveis: servem de lineage e de trilha.
- `CREATE FUNCTION` funciona no schema `ops`; não há escopo de secrets; só há 1 usuário, então a demonstração dos dois perfis alterna a participação nos grupos.

- **Grants só valem para grupos de conta:** `GRANT` a um grupo da conta funcionou em tabela de teste; a um grupo local do workspace (`admins`) falhou com `PRINCIPAL_DOES_NOT_EXIST`. Os grupos do projeto precisam ser criados como grupos de conta.
- **Tabelas de apoio na gold:** o schema guarda `__materialization_*` (cópia física de cada materialized view, sem máscara) e o log do pipeline; por isso o `SELECT` é concedido objeto a objeto (ADR 0016).

Resultado: documento de desenho com 8 decisões, aprovadas em 2026-11-18 na opção recomendada (criar os grupos; matriz de máscaras; vendedor sem máscara; apagar o cadastro e manter o pedido anônimo) e registradas nos ADRs 0016 a 0019. Ajuste: quarto grupo, `olist_engenharia`, para isentar o dono do pipeline das máscaras.

### 6.2 — Perfis, grants, classificação e máscaras (2026-11-23)

Mudança de método: a partir desta fase os notebooks são entregues prontos e o João sobe, executa e testa. Dois notebooks em `src/governanca/`: `01_perfis_e_grants` (verifica os grupos, concede o acesso por camada e registra verificações em `quality.validacao_governanca`) e `02_classificacao_e_mascaras` (completa as tags de PII, cria as funções de máscara e as aplica na gold guiado pelas tags).

Resultado:

- Quatro grupos de conta criados na interface (`olist_engenharia`, `olist_dpo`, `olist_gestor`, `olist_analista`); o João fica só em `olist_engenharia`.
- Etapa `6.2-grants`: 9 verificações OK (o desenho previa 12 por erro de contagem). Etapa `6.2-mascaras`: 5 verificações OK.
- Quatro máscaras ativas: `dim_customer` (id, cidade, CEP) e `fact_orders` (id), com as funções `ops.mask_identificador`, `mask_cidade` e `mask_cep`; o salt fica em `ops.governanca_config`.
- A máscara em materialized view funciona; o plano B (views seguras) do ADR 0017 não foi necessário.
- O dado gravado na gold continua em claro (32 caracteres no id), porque a atualização do pipeline roda como `olist_engenharia`.
- Teste de perfil: o DPO foi validado na execução real; gestor e analista foram validados pela lógica das funções (corpo executado com cada perfil simulado), porque a participação nos grupos só pode ser alterada no console da conta.

## Problemas e correções

- A verificação "USE CATALOG para os 4 grupos" reprovou por erro do notebook: o `information_schema` grava `USE_CATALOG` com underscore. Corrigido (normalização do texto); os grants estavam certos.
- Na demonstração de perfis o João viu tudo em claro, o que é esperado enquanto ele pertence a `olist_engenharia` (isenta) ou a mais de um grupo.

### 6.3 — Filtro de linha regional (2026-11-23)

Notebook `03_filtro_de_linha_regional` em `src/governanca/`: cria `ops.acesso_regional` (grupo → UFs; padrão Sudeste para o gestor), as funções `ops.filtro_regiao_uf` e `ops.filtro_regiao_cliente` e liga o filtro em `gold.dim_customer` e `gold.fact_orders`. `fact_orders` não tem UF; o filtro lê a UF do cliente em `silver.customers` (alternativa `copia_ops`, se o gestor não puder ler a silver pela função). A sintaxe do filtro foi testada em uma tabela de teste, já apagada. 
Resultado:

- Etapa `6.3-filtros`: 4 verificações OK (2 filtros ligados, 4 UFs do gestor em `ops.acesso_regional`, 2 funções criadas).
- Atualização do pipeline `olist.gold` com os filtros e as máscaras ligados: concluída sem erro; os 2 filtros e as 4 máscaras continuaram no catálogo e a gold manteve 99.291 pedidos e 101.864 linhas em `dim_customer` (27 UFs), com o id em claro (a atualização rodou como engenharia).
- `quality.validacao_gold` depois da atualização: 102 OK, 0 reprovadas (iguais à execução anterior).
- Teste de perfil como engenharia: vê as 27 UFs; referências gravadas: 99.291 pedidos, 99.291 clientes e 67.635 pedidos no recorte do gestor (SP, RJ, MG, ES).
- Lógica das funções executada com cada perfil simulado, sobre os dados reais: gestor 69.615 linhas em `dim_customer` e 67.635 em `fact_orders` (igual à referência); analista 101.864 e 99.291 (tudo); sem grupo 0; gestor com engenharia 101.864 e 99.291 (a engenharia isenta).
- Não testado com usuário real em `olist_gestor`: o grupo só se altera no console da conta. Também não confirmado se o gestor consegue ler `silver.customers` pela função (plano: `fonte_uf = copia_ops`).

### 6.4 — Exclusão de cliente (2026-11-23)

Achados ao detalhar o ADR 0019 (registrados no [ADR 0020](../adr/0020-propagacao-da-exclusao-por-reconstrucao-e-purga-fisica.md)):

- A silver lê a bronze em streaming: um `DELETE` na bronze quebraria a próxima atualização. Decisão: apagar na bronze e reconstruir `customers`, `customers_historico` e `customers_quarentena` por full refresh seletivo.
- O serverless não permite desligar a verificação do `VACUUM`; a retenção mínima baixa por propriedade da tabela (testado em tabela de teste).
- O predicado do `DELETE` fica em `DESCRIBE HISTORY`: os ids do titular vão para uma tabela transitória e o `DELETE` usa subconsulta.
- `fact_orders` perde o `customer_unique_id` do pedido; a janela `pedidos_validos_do_cliente` precisa particionar por `coalesce(customer_unique_id, customer_id)`.
- A pessoa sai do cálculo de recompra (variação mínima, aprovada pelo João).
- Fora do escopo: arquivos brutos da landing e o dataset original.

Notebook `04_exclusao_de_cliente` (`simulacao` e `executar`, com retomada de solicitação interrompida).

Resultado da exclusão do titular de teste (2 `customer_id`, 2 pedidos entregues):

- Etapa `6.4-exclusao`: 14 verificações OK e 2 de registro. Titular com 0 linhas em `bronze.customers`, `silver.customers`, `silver.customers_historico`, `quality.customers_quarentena`, `gold.dim_customer` e `gold.fact_orders`.
- Números oficiais iguais antes e depois: 99.291 pedidos, 98.079 válidos, GMV válido 15.723.094,10, 94.804 entregues e 88.427 no prazo. O pedido permanece (2 linhas em `fact_orders`, sem o identificador da pessoa).
- Recompra: clientes com pedido válido de 94.870 para 94.869 e clientes com 2 ou mais pedidos de 2.882 para 2.881 (a pessoa tinha 2 pedidos válidos). A tabela de verificações mostra o mesmo valor antes e depois porque a foto "antes" foi tirada na retomada, já sem a pessoa; os valores de antes vêm da primeira execução.
- Identificador ausente de `DESCRIBE HISTORY`; leitura de versões antigas bloqueada (arquivos apagados pelo `VACUUM`).
- `ops.exclusoes_lgpd`: solicitação `concluida` (só hash do titular, contagens e versões); tentativas interrompidas ficam como `interrompida`; repetir a exclusão registra `sem_dados`. `ops.exclusoes_alvos` vazia.
- Gold: a janela `pedidos_validos_do_cliente` passou a particionar por `coalesce(c.customer_unique_id, o.customer_id)` (`src/gold/01_gold_modelo`).

## Problemas encontrados na 6.4

- `DESCRIBE HISTORY` não funciona em materialized view (`dim_customer`, `fact_orders`): só a cópia física `__materialization_*` tem histórico. O notebook trata o erro.
- O full refresh seletivo exige o nome qualificado da tabela, inclusive para a quarentena (`olist.quality.customers_quarentena`).
- O Free Edition aceita um pipeline ativo por vez: uma tentativa automática de atualização da silver (após falha) impediu a atualização da gold; foi preciso parar o pipeline.
- Tabelas gerenciadas pelo pipeline (streaming tables) não aceitam `ALTER ... SET TBLPROPERTIES`: os arquivos delas ficam nas cópias `__materialization_*`, e é nelas que a purga atua.
- Gravar um texto com quebra de linha dentro de um literal SQL corrompia o JSON da solicitação; passou a limpar as mensagens.
- O teste de ponta a ponta de uma exclusão que passa de primeira (sem retomada) não foi repetido com outro titular.

### 6.5 — Auditoria, lineage e validação consolidada (2026-11-28)

Achado ao preparar a etapa: `olist_analista` e `olist_gestor` **não tinham `SELECT` em nenhum objeto da gold** (só em `quality.validacao_*`). A verificação `6.2-grants` estava `OK` porque comparava o catálogo com uma lista esperada que, naquela execução, saiu sem os objetos da gold. Os `GRANT` funcionam (testado em dois objetos e desfeito). Consequência: os testes de perfil das etapas 6.2 e 6.3 tinham sido feitos só pela lógica das funções.

Entregas: notebook `05_auditoria_e_validacao_consolidada`, proteção no `01_perfis_e_grants` (para com erro se a lista da gold vier vazia), [ADR 0021](../adr/0021-trilha-de-auditoria-e-validacao-consolidada.md) e dicionário v1.3.

Resultado:

- `01_perfis_e_grants` em `executar`: `SELECT` nos 17 objetos da gold para analista e gestor; `6.2-grants` com 9 verificações OK.
- `05_auditoria_e_validacao_consolidada` em `executar`: etapa `6.5-consolidada` com **17 verificações OK, 0 reprovadas e 1 de registro** (recompra: 94.869 pessoas com pedido válido e 2.881 com 2 ou mais).
  - Acesso: analista e gestor leem os 17 objetos da gold e nada de landing, bronze, silver, ops ou de `quality` fora de `validacao_*`.
  - Dado pessoal: 0 colunas com tag legíveis pelos consumidores sem máscara (fora as exceções dos ADRs: UF em claro e vendedor sem máscara); 0 colunas com nome de dado pessoal sem tag; 4 máscaras e 2 filtros exatamente os previstos.
  - Números oficiais iguais aos da 6.4 e `validacao_gold` com 102 OK.
  - Exclusão: 1 concluída, 0 pendentes, tabela de alvos vazia, `ops.exclusoes_lgpd` sem identificador em claro.
  - Lineage: 53 fluxos ligados a dado pessoal (bronze → silver → gold); toda tabela de PII da gold chega à bronze.
  - Trilha: 548 eventos de governança (51 de permissão, 17 de função, 480 de tag) e 69 linhas de consultas a tabelas com dado pessoal, sem e-mail (só hash com salt).
- View `ops.vw_relatorio_dpo` (resumo para o DPO, sem dado pessoal em claro); tags de tabela e de coluna nas tabelas novas; `principal_hash` e `titular_hash` com `pii_categoria = identificador_pseudonimizado`.

## Decisões

G1 a G8 aprovadas e registradas nos ADRs 0016 a 0019; ADR 0020 (exclusão por reconstrução e purga física) e ADR 0021 (trilha de auditoria e validação consolidada).

## Problemas encontrados

Ver correções na seção 6.2.

## Pendências

- **Teste real dos perfis gestor e analista** com usuário em `olist_gestor`/`olist_analista` (só pelo console da conta); confirmaria também se o gestor lê `silver.customers` pela função do filtro de `fact_orders` (plano B: `fonte_uf = copia_ops`). Agora é possível, porque o `SELECT` na gold foi concedido.
- **Grants da gold por objeto:** objeto novo na gold exige rodar o `01_perfis_e_grants` de novo; na Fase 7, tarefa do job depois do pipeline gold.
- **Exclusão sem retomada:** uma exclusão de outro titular que passe de primeira, sem retomada, não foi repetida.
- **Arquivos brutos:** `landing/raw_data` e `olist_source` ainda contêm a pessoa excluída (risco aceito, ADR 0020).


## Aprendizados

- **Uma verificação que gera a própria expectativa pode passar vazia.** A `6.2-grants` comparava o catálogo com uma lista tirada do mesmo catálogo; sem objetos na gold, a lista veio vazia e deu `OK`. A validação consolidada usa expectativas escritas a partir dos ADRs e exige que cada consumidor leia todos os objetos.
- **Apagar de verdade é mais que `DELETE`.** Deletion vectors, histórico do Delta, Change Data Feed, cópias físicas das materialized views e o predicado gravado em `DESCRIBE HISTORY` mantêm o dado vivo; foi preciso purga (`REORG`, `VACUUM` com retenção zero) e tabela de alvos.
- **Máscara e filtro em materialized view funcionam** se o dono do pipeline estiver num grupo isento; o dado gravado fica em claro e a máscara age na leitura.
- **Grupos de conta, não do workspace:** `GRANT` só vale para grupos criados na conta; a participação só muda no console da conta.
- **Hash é dado pseudonimizado:** `titular_hash` e `principal_hash` ficam em `ops` e têm tag própria.
- **Auditoria tem limites:** o log registra permissão, função e tag; máscara e filtro aparecem só como `updateTables`. O estado vigente se prova pelo `information_schema`.

## Encerramento

A fase entregou os critérios do épico E6 (dois perfis veem dados diferentes e há evidência de exclusão):

- **Perfis e acesso:** 4 grupos de conta (`olist_engenharia`, `olist_dpo`, `olist_gestor`, `olist_analista`) e `SELECT` mínimo por camada; analista e gestor leem só a gold e as validações.
- **Dado pessoal:** 57 colunas com tag de PII em 15 tabelas; 4 máscaras (id, cidade e CEP em `dim_customer`, id em `fact_orders`) e 2 filtros de linha (gestor vê ES, MG, RJ e SP); a gold manteve 99.291 pedidos e `validacao_gold` 102 OK depois de ligar tudo.
- **Exclusão de cliente:** procedimento ponta a ponta com evidência (`ops.exclusoes_lgpd`), purga física e KPIs oficiais inalterados; só a recompra varia (94.870 → 94.869 e 2.882 → 2.881 no titular de teste).
- **Auditoria:** lineage, trilha de governança e consultas a dado pessoal em `ops.auditoria_*`, resumo em `ops.vw_relatorio_dpo`, e validação consolidada (`6.5-consolidada`, 17 OK, 0 reprovadas).
- **Registro:** ADRs 0016 a 0021, dicionário v1.3, `quality.validacao_governanca` (62 linhas nas etapas 6.2 a 6.5).

Pendências e limites seguem na seção "Pendências". A Fase 7 (testes, CI/CD e orquestração) herda a tarefa de reaplicar os grants depois do pipeline gold.
