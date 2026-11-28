# ADR 0025 — CI no GitHub Actions e qualidade de código local

- **Status:** aceito (implementação nas etapas 7.2 e 7.6)
- **Data:** 2026-11-28
- **Fase:** 7 — Testes, CI/CD e orquestração
- **Desenho:** [T5 e T6](../design/fase-7-testes-cicd-orquestracao.md)

## Contexto

Não há lint, testes nem CI. O repositório é **público**: o endereço do workspace e qualquer credencial não podem entrar no código.

## Decisão

1. Workflow em todo PR: **`ruff check`**, **`pytest`** (PySpark local + chispa) e **`databricks bundle validate`**. O `validate` usa `DATABRICKS_HOST` e `DATABRICKS_TOKEN` em *secrets* do repositório; o token é dedicado, de validade curta.
2. **Deploy só manual** (`workflow_dispatch`), no `dev`; nunca automático.
3. PR vindo de fork não recebe *secrets*; o `validate` só roda em PR do próprio repositório.
4. Localmente: `pyproject.toml` com `uv`; `ruff` com poucas regras (erros, imports, variáveis não usadas); `pre-commit` com `ruff`, **`nbstripout`** (força a regra de notebooks sem *outputs*) e verificação de fim de linha e de chave privada.
5. `ruff check` vale para tudo, inclusive notebooks; **`ruff format` só para o pacote e os testes**, para não gerar um diff enorme nos notebooks existentes.

## Alternativas consideradas

1. **CI só com lint e testes, sem credencial:** mais seguro, mas o `bundle validate` ficaria só local e uma falha de configuração só apareceria no deploy.
2. **Deploy automático no merge:** consome cota e arrisca o ambiente.
3. **Formatar todos os notebooks:** padroniza, mas reescreve centenas de linhas sem ganho funcional.

## Consequências

- (+) Todo PR é verificado antes do merge; os notebooks passam a sair sem *outputs* por construção.
- (−) O token de CI é uma credencial real: dedicado, com prazo, revogado se não for mais usado.
