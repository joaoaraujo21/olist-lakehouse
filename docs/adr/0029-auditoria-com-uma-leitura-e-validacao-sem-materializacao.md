# ADR 0029 — Auditoria com uma leitura do histórico; validação da silver sem materialização

- **Status:** aceito
- **Data:** 2026-12-07
- **Fase:** 8 — Performance e revisão final (etapa 8.3)
- **Relaciona-se com:** [ADR 0021](0021-trilha-de-auditoria-e-validacao-consolidada.md), [ADR 0028](0028-medicao-de-desempenho-por-tarefa.md) e `docs/design/fase-8-performance.md` (decisão P5)

## Contexto

Na linha de base, `auditoria_consolidada` (286 s de execução) e `validacao_silver` (175 s) eram os maiores custos do caminho crítico. O desenho levantou a hipótese de releitura repetida e propôs materializar a base uma vez (P5). O serverless não tem `cache()`/`persist()`.

## Decisão

1. **Auditoria:** uma única leitura de `system.query.history`, com *join* contra a lista de padrões (uma linha por tabela com dado pessoal), no lugar de uma consulta por tabela unida com `unionByName`.
2. **Auditoria:** a trilha e as contagens de consultas, que são pequenas, são trazidas uma vez (`collect`) e viram DataFrames locais; contagens, gravação e verificações não relêem as tabelas de sistema.
3. **Validação da silver:** fica como estava. Materializar a landing em Parquet num volume temporário foi testado e **piorou** o tempo (175 s → 266 s de execução); a mudança foi revertida.

## Evidências

| Medida | Antes | Depois |
|---|---|---|
| Consultas a dado pessoal, mesmo intervalo fechado | 74,2 s | 5,9 s |
| Linhas dessa consulta (18 tabelas) | 98 | 98, sem diferença nos dois sentidos |
| `auditoria_consolidada`, execução da tarefa | 286 s | 70 s |
| Validação consolidada | 18 linhas, 0 reprovadas | 18 linhas, 0 reprovadas |

A única linha diferente na validação consolidada é o contador de eventos de permissão (163 → 219), que cresce com o uso do ambiente.

Na validação da silver, a célula das contagens foi de 88 s para 159 s: gravar a cópia custa mais do que reler o JSON, porque a maioria das entidades é lida em um só trecho.

## Alternativas consideradas

1. **Tabela temporária no lugar do Parquet:** o custo de escrita continua, e uma tabela apagada fica recuperável por alguns dias, com dado pessoal dentro.
2. **Juntar as contagens de cada entidade numa só agregação:** ganho esperado pequeno; não testado.

## Consequências

- (+) O passo mais caro da auditoria deixa de crescer com o número de tabelas com dado pessoal.
- (−) A auditoria traz o resultado para o driver; serve enquanto a trilha e as contagens forem pequenas.
- (−) A `validacao_silver` segue com o mesmo custo. O maior item dela é o **preparo da tarefa** (135 a 346 s em todas as execuções medidas), que não vem do código e será investigado no desenho do job (etapa 8.4).

## Correção (2026-12-08)

A conclusão de que a materialização **piorou** a validação da silver está errada: o teste (266 s) foi comparado com uma execução que tinha recebido um compute novo (175 s). Execuções sem materialização em condição equivalente à do teste levaram de 264 a 313 s. O correto é: sem ganho demonstrado. A decisão de não materializar continua, pela simplicidade e por não gravar cópia de dado pessoal.
