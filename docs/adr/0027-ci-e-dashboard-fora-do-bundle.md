# ADR 0027 — Integração contínua em quatro verificações e dashboard fora do bundle

- **Status:** aceito (implementação na etapa 7.6)
- **Data:** 2026-12-02
- **Fase:** 7 — Testes, CI/CD e orquestração
- **Complementa:** [ADR 0023](0023-ambientes-dev-e-prod-por-prefixo-e-bind.md) (item 6) e [ADR 0025](0025-ci-no-github-actions-e-qualidade-local.md)

## Contexto

O ADR 0025 definiu o CI de forma geral. Na implementação e na execução em `prod` da 7.5 apareceram dois pontos: como cobrir os commits que não passam pelo `pre-commit` e o que fazer com o dashboard, que o ADR 0023 previa como recurso do bundle só em `prod`.

Ao adotar o dashboard existente com `bundle deployment bind`, o plano do bundle marcou **recriar**: o dashboard do workspace não é o arquivo do bundle (está despublicado e mora fora da pasta do bundle), e a recriação apagaria o atual.

## Decisão

1. **O CI tem quatro jobs independentes:** `lint` (`ruff check` em tudo e `ruff format --check` no pacote, nos testes e nos scripts), `notebooks-limpos` (nenhum notebook com *outputs*, script `scripts/verificar_notebooks.py` com testes), `testes` (`pytest` com PySpark local e Java 17) e `bundle-validate` (`dev` e `prod`).
2. **Credenciais só no `bundle-validate`:** `DATABRICKS_HOST` e `DATABRICKS_TOKEN` em *secrets* do repositório, com token pessoal dedicado e de validade curta. O job não roda em PR de fork. As demais verificações não usam credencial. O `GITHUB_TOKEN` tem só leitura.
3. **Deploy manual no `dev`:** workflow `workflow_dispatch`, só a partir da `main`, que valida e implanta; não executa jobs. Nada é implantado em `prod` pelo CI.
4. **Proteção da `main`:** exigir os quatro jobs antes do merge (configuração do repositório, não de código).
5. **O dashboard de métricas sai do bundle:** a definição fica em `resources/olist_metricas.lvdash.json` como documentação versionada, mas o `databricks.yml` não a implanta. O dashboard segue gerenciado pelo workspace. Com isso, as variáveis `warehouse` e `warehouse_id` saíram do bundle.

## Alternativas consideradas

1. **Manter o dashboard no bundle e aceitar a recriação:** perderia o id e a publicação do dashboard atual, sem ganho.
2. **Exportar o dashboard publicado e adotá-lo:** possível, mas exige alinhar `parent_path` e publicação; adiado (Fase 8).
3. **CI sem credencial:** mais simples, mas o `bundle validate` só rodaria local (alternativa 1 do ADR 0025).
4. **Principal de serviço em vez de token pessoal:** mais correto, mais trabalho no Free Edition; o token dedicado com prazo curto cobre o risco aqui.

## Consequências

- (+) Todo PR é verificado, inclusive os feitos pela interface do Databricks; o bundle não ameaça mais o dashboard.
- (−) O dashboard e o espaço do Genie não são reproduzíveis só pelo bundle: são recriados a partir de `resources/`.
- (−) O token de CI é uma credencial real: renovar a cada 30 dias ou revogar ao fim do uso.
- (−) O CI só prova que funciona quando o GitHub executa; na primeira execução, a falta dos *secrets* fez o `bundle-validate` falhar, o que motivou o passo "Conferir credenciais" (mensagem clara quando um secret falta).
