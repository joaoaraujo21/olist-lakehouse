# Fase 8 — Performance e revisão final

- **Período:** a iniciar
- **Status:** 🟡 a iniciar — falta o contexto de negócio e o desenho técnico (8.1)

## Objetivo

**Negócio:** a plataforma precisa caber no orçamento; aqui, na cota gratuita do Free Edition, onde estourar a cota derruba o compute pelo resto do dia.

**Técnico (Roadmap e Escopo Técnico):** diagnóstico com Spark UI e Query Profile; *skew*, *shuffle*, arquivos pequenos, *broadcast*, AQE, `OPTIMIZE`; comparação de particionamento e *liquid clustering*; relatório antes e depois. **Entrega:** documento de performance, README final, diagrama de arquitetura e ADRs.

## Pendências herdadas

- **`clean_events` e ANSI:** `event_ts` fora do formato estoura no serverless; avaliar `try_to_timestamp` (Fase 7).
- **Dashboard no bundle:** adotar o dashboard com o arquivo exportado do workspace (ADR 0027).
- **Alerta SQL** sobre `REPROVADA > 0`: a CLI exige consulta salva; reavaliar (7.5).
- **Teste real dos perfis** `olist_gestor` e `olist_analista` com usuário de verdade (Fase 6).
- **Agenda dos jobs:** hoje pausada por cota; medir o custo de cada ciclo antes de ligar.
- **Decisões em aberto do projeto:** janela da lista de pedidos em risco, emissão dos 52 dias restantes do stream e a fase opcional de ML.

## Etapas

A definir no desenho (8.1).

## O que foi feito

Nada ainda.
