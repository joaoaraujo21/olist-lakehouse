"""Funções puras (DataFrame -> DataFrame) do Lakehouse da Olist, testáveis sem cluster.

Extraídas dos notebooks sem mudar a lógica (ADR 0022):

- `silver_quality`: tipagem, correção de formato e regras de qualidade da silver (ADR 0005).
- `streaming_live`: limpeza e redução dos eventos de status e regra de risco de atraso (ADR 0010 e 0011).
"""

__version__ = "0.1.0"
