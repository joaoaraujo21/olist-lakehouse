# ADR 0031 — Sem particionamento nem *liquid clustering* em produção; `OPTIMIZE` só onde há fragmentação

- **Status:** aceito
- **Data:** 2026-12-08
- **Fase:** 8 — Performance e revisão final (etapa 8.5)
- **Relaciona-se com:** [ADR 0028](0028-medicao-de-desempenho-por-tarefa.md) e `docs/design/fase-8-performance.md` (decisão P4)

## Contexto

Nenhuma tabela do projeto usa particionamento ou *liquid clustering*, e as maiores têm poucos MB. Três estavam fragmentadas. Faltava saber a partir de que tamanho um layout compensa.

## Experimento

`order_items` replicada em três escalas, numa área de teste, com arquivo alvo de 16 MB (menor que o padrão, para haver mais de um arquivo). Três layouts: sem organização (linhas em rodízio, o pior caso), particionado por mês e *liquid clustering* por data e vendedor. Duas consultas (um mês e um vendedor), três repetições, no SQL warehouse; os três layouts devolveram o mesmo resultado.

Lido por consulta (arquivos e MB):

| Escala | Consulta | Sem layout | Particionado por mês | *Liquid clustering* |
|---|---|---|---|---|
| 1× (113 mil linhas, 4 MB) | um mês | 1 · 0,66 | 1 · 0,26 | 1 · 0,66 |
| 1× | um vendedor | 1 · 0,88 | 22 · 3,97 | 1 · 0,89 |
| 10× (1,1 milhão, 20 MB) | um mês | 1 · 0,92 | 1 · 0,26 | 1 · 1,27 |
| 10× | um vendedor | 1 · 0,97 | 22 · 5,21 | 1 · 1,22 |
| 50× (5,6 milhões, 92 a 177 MB) | um mês | 4 · 26,5 | 1 · 0,26 | 2 · 1,02 |
| 50× | um vendedor | 4 · 28,2 | 22 · 5,63 | 2 · 1,17 |

- O tempo de execução ficou entre 190 e 290 ms (mediana) em todos os casos: **nesta escala nenhum layout muda o tempo de forma perceptível**.
- Em 1× e 10× a tabela cabe em um arquivo, e não há o que pular.
- Em 50×, o *liquid clustering* leu cerca de 25 vezes menos bytes nas duas consultas, e a tabela ficou com 92 MB contra 177 MB sem organização (dados ordenados comprimem melhor).
- O particionamento por mês é o melhor para o filtro de mês e o pior para o de vendedor, e cria 27 arquivos pequenos em qualquer escala.

## Decisão

1. Nenhuma tabela de produção ganha particionamento ou *liquid clustering* agora.
2. Se alguma passar de dezenas de MB e tiver filtros frequentes, o candidato é *liquid clustering*, não particionamento.
3. `OPTIMIZE` nas três tabelas fragmentadas, por notebook sob demanda, fora dos jobs.

| Tabela | Arquivos antes → depois | Linhas |
|---|---|---|
| `bronze.sellers` | 26 → 1 | 3.433 |
| `bronze.order_status_events` | 8 → 1 | 413.631 |
| `ops.simulator_chaos_log` | 29 → 1 | 25.073 |

Quantidade de linhas e conteúdo (soma do *hash* de cada linha) iguais antes e depois.

## Alternativas consideradas

1. **Aplicar *liquid clustering* por convenção:** sem ganho mensurável hoje e com custo de manutenção.
2. **`OPTIMIZE` como tarefa do ciclo:** gastaria cota todo dia para juntar poucos arquivos.

## Limites

Dados replicados repetem vendedores, produtos e datas, e a escala máxima testada ficou abaixo de 200 MB. A organização sem layout foi forçada ao pior caso; dados que chegam em ordem de data já permitem pular arquivos no filtro de data. O tempo tem a variação do serverless; a comparação confiável é a de arquivos e bytes.

## Consequências

- (+) A decisão de não mexer no layout tem número.
- (−) As cargas voltam a fragmentar as três tabelas; o notebook precisa ser repetido de vez em quando.
- Os arquivos antigos continuam no armazenamento até um `VACUUM`.
