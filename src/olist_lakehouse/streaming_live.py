"""Transformações puras do monitor ao vivo: limpeza dos eventos, redução do micro-lote e regra de risco.

Decisões: ADR 0010 (`MERGE` por sequência), ADR 0011 (regra de pedido em risco). Nada aqui lê ou grava tabela.
"""

from datetime import date

from pyspark.sql import DataFrame, Window
from pyspark.sql import functions as F

TS_FORMAT = "yyyy-MM-dd HH:mm:ss"

# Status que marcam o instante de cada etapa do pedido (coluna de destino em gold_orders_live).
STAGE_COLUMNS = {
    "created": "created_at",
    "approved": "approved_at",
    "shipped": "shipped_at",
    "delivered": "delivered_at",
}

# Regra de risco (ADR 0011): ajustar aqui, não no código da regra.
RISK_CONFIG_PADRAO = {
    "em_risco_dias": 2,
    "status_abertos": ["created", "approved", "invoiced", "processing", "shipped"],
}


def clean_events(df: DataFrame) -> DataFrame:
    """Descarta lixo (linha corrompida, pedido sem id, data ilegível) e tipa as colunas. Vale para stream e tabela.

    Data fora do formato não derruba o lote: a linha é descartada, como a silver faz ao mandá-la para a quarentena.
    Data ausente continua passando como nula.
    """
    event_ts = F.try_to_timestamp(F.col("event_ts"), F.lit(TS_FORMAT))
    legivel = F.col("event_ts").isNull() | event_ts.isNotNull()
    return df.where(F.col("_corrupt_record").isNull() & F.col("order_id").isNotNull() & legivel).select(
        "order_id",
        "status",
        F.col("event_sequence").cast("int").alias("event_sequence"),
        event_ts.alias("event_ts"),
        "_ingested_at",
        "_source_file_modified_at",
    )


def reduce_batch(events: DataFrame) -> DataFrame:
    """Uma linha por pedido: status do evento de maior sequência + instante de cada etapa do lote."""
    newest_first = Window.partitionBy("order_id").orderBy(F.col("event_sequence").desc(), F.col("event_ts").desc())
    latest = (
        events.withColumn("_rank", F.row_number().over(newest_first))
        .where(F.col("_rank") == 1)
        .select("order_id", "status", "event_sequence", "event_ts")
    )
    stages = events.groupBy("order_id").agg(
        *[
            F.max(F.when(F.col("status") == status, F.col("event_ts"))).alias(column)
            for status, column in STAGE_COLUMNS.items()
        ]
    )
    return latest.join(stages, on="order_id", how="inner")


def risk_sql(today: date, config: dict | None = None) -> str:
    """CASE SQL do nível de risco de um pedido, contra a data simulada `today`."""
    config = RISK_CONFIG_PADRAO if config is None else config
    opened = ", ".join(f"'{s}'" for s in config["status_abertos"])
    n = int(config["em_risco_dias"])
    return (
        f"CASE "
        f"WHEN status NOT IN ({opened}) THEN NULL "
        f"WHEN estimated_delivery_date IS NULL THEN 'normal' "
        f"WHEN to_date(estimated_delivery_date) < DATE'{today}' THEN 'atrasado' "
        f"WHEN status <> 'shipped' AND datediff(to_date(estimated_delivery_date), DATE'{today}') <= {n} THEN 'em_risco' "
        f"ELSE 'normal' END"
    )


def with_risk(df: DataFrame, today: date, config: dict | None = None) -> DataFrame:
    """Acrescenta risco_atraso (atrasado, em_risco, normal ou nulo para pedido fechado)."""
    return df.withColumn("risco_atraso", F.expr(risk_sql(today, config)))
