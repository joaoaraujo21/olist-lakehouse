"""Transformações puras da silver: tipagem, correção de formato e regras de qualidade (ADR 0005).

Nada aqui lê ou grava tabela: cada função recebe um DataFrame (ou uma configuração) e devolve outro.
O pipeline `olist.silver` chama estas funções em `registrar_entidade`.
"""

from dataclasses import dataclass

from pyspark.sql import Column, DataFrame
from pyspark.sql import functions as F


@dataclass(frozen=True)
class Correcao:
    """Formato conhecido que o `try_cast` rejeita e que pode ser corrigido (por exemplo, vírgula decimal)."""

    coluna: str
    nome: str
    padrao: str
    de: str
    para: str


def tipar(df: DataFrame, tipos: dict[str, str]) -> DataFrame:
    """Converte os tipos sem falhar (texto inválido vira nulo) e guarda o original em *_bruto."""
    novas = {}
    for coluna, tipo in tipos.items():
        novas[f"{coluna}_bruto"] = F.col(coluna)
        novas[coluna] = F.expr(f"try_cast({coluna} AS {tipo})")
    return df.withColumns(novas)


def corrigir_formato(df: DataFrame, correcoes: tuple, tipos: dict[str, str]) -> DataFrame:
    """Converte formatos conhecidos que o try_cast rejeitou e marca a correção em _dq_correcao."""
    if not correcoes:
        return df
    novas = {}
    marcas = []
    for c in correcoes:
        aplicar = F.col(c.coluna).isNull() & F.col(f"{c.coluna}_bruto").rlike(c.padrao)
        corrigido = F.expr(f"try_cast(regexp_replace({c.coluna}_bruto, '{c.de}', '{c.para}') AS {tipos[c.coluna]})")
        novas[c.coluna] = F.when(aplicar, corrigido).otherwise(F.col(c.coluna))
        marcas.append(F.when(aplicar, F.lit(c.nome)))
    # A marca entra no MESMO withColumns da troca: todas as expressões enxergam as colunas
    # originais. Num segundo passo, a coluna já estaria corrigida (não nula) e a marca sairia nula.
    novas["_dq_correcao"] = F.nullif(F.concat_ws(", ", *marcas), F.lit(""))
    return df.withColumns(novas)


def montar_regras(chaves: tuple[str, ...], obrigatorias: tuple[str, ...], tipos: dict[str, str]) -> dict[str, str]:
    """Regras de qualidade da entidade: {nome: condição SQL verdadeira para o registro válido}."""
    regras = {}
    for coluna in (*chaves, *obrigatorias):
        regras[f"{coluna}_nao_nulo"] = f"{coluna} IS NOT NULL"
    for coluna in tipos:
        regras[f"{coluna}_conversivel"] = f"{coluna} IS NOT NULL OR {coluna}_bruto IS NULL"
    regras["sem_linha_corrompida"] = "_corrupt_record IS NULL"
    regras["sem_coluna_inesperada"] = "_rescued_data IS NULL"
    return regras


def condicao_valida(regras: dict[str, str]) -> Column:
    """Verdadeira só quando todas as regras são verdadeiras (nulo conta como reprovado)."""
    condicao = F.lit(True)
    for expressao in regras.values():
        condicao = condicao & F.coalesce(F.expr(expressao), F.lit(False))
    return condicao


def motivos_reprovacao(regras: dict[str, str]) -> Column:
    """Nomes das regras violadas, separados por vírgula."""
    return F.concat_ws(
        ", ",
        *[F.when(~F.coalesce(F.expr(expressao), F.lit(False)), F.lit(nome)) for nome, expressao in regras.items()],
    )


def isolar_reprovados(df: DataFrame, regras: dict[str, str]) -> DataFrame:
    """Só os registros que violam alguma regra, com o motivo e o momento do isolamento."""
    return (
        df.where(~condicao_valida(regras))
        .withColumn("motivo", motivos_reprovacao(regras))
        .withColumn("_quarentena_em", F.current_timestamp())
    )
