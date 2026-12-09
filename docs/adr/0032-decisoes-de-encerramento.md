# ADR 0032 — Decisões de encerramento: agenda, alerta, dashboard e pendências

- **Status:** aceito
- **Data:** 2026-12-08
- **Fase:** 8 — Performance e revisão final (etapa 8.6)
- **Relaciona-se com:** [ADR 0024](0024-orquestracao-por-jobs-e-registro-de-execucao.md), [ADR 0027](0027-ci-e-dashboard-fora-do-bundle.md) e `docs/performance.md`

## Contexto

O projeto termina com pendências herdadas de várias fases. Cada uma precisa virar correção ou limite declarado.

## Decisão

| Item | Decisão | Motivo |
|---|---|---|
| Agenda dos jobs | continua pausada; execução sob demanda | o ciclo leva cerca de 15 minutos, a cota não é visível e não chega dado novo sozinho |
| `clean_events` com data ilegível | **corrigido**: `try_to_timestamp` e descarte da linha | uma linha ruim derrubava o *stream*; a silver já a trata como inválida |
| Alerta SQL de verificação reprovada | não criar | as quatro validações já falham a tarefa, e o job envia e-mail; o alerta gastaria o warehouse para repetir o aviso |
| Dashboard no bundle | continua fora (ADR 0027) | adotar o existente exige recriá-lo |
| Teste dos perfis com usuário real | limite declarado | depende de um segundo usuário nos grupos, pelo console da conta |
| Lista de pedidos em risco | mantida, com os atrasos antigos | é o comportamento documentado no dicionário; mudar exige nova versão |
| 52 dias restantes do *stream* | ficam sob demanda | o mecanismo já foi demonstrado |
| Tabela `ops.teste_5_2_lotes` | mantida | faz parte do modo de teste do monitor, junto com o *checkpoint* |

## Consequências

- (+) Nada fica em aberto sem motivo registrado.
- (−) Sem agenda, os dados e as validações só se atualizam quando alguém roda o job.
- (−) As permissões dos perfis de gestor e analista são conferidas por consulta aos *grants*, não por acesso real.
