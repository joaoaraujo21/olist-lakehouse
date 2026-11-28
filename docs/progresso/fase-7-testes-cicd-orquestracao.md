# Fase 7 — Testes, CI/CD e orquestração

- **Período:** a iniciar
- **Status:** 🟡 a iniciar (desenho e etapas ainda não definidos)

## Objetivo

Transformar o que foi feito pela interface em um projeto reproduzível: testes nas transformações críticas, lint, empacotamento por Asset Bundles, integração contínua e orquestração por jobs (Roadmap e Escopo Técnico, Fase 7).

## Pendências herdadas

- **Reaplicar os grants da gold depois do pipeline gold:** o `SELECT` da gold é por objeto (ADR 0016); a tarefa deve ficar no job, depois do pipeline `olist.gold` (Fase 6).
- **Agendar o ciclo do stream** (simulador, bronze seletiva e leitura) e o pipeline da silver e da gold (Fase 5).
- **Proteger a `main`** no GitHub e apagar a branch antiga `fase-5.3/gold-orders-live` (se ainda existir).
- **Parametrizar `dev` e `prod`** por prefixo de schema (restrição do Free Edition).
- Os notebooks de governança (`src/governanca`) têm modo `simulacao` e `executar`: servem de base para tarefas de job.

## Etapas

A definir na abertura da fase.

## O que foi feito

A preencher.
