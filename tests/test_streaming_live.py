"""Testes do monitor ao vivo: limpeza dos eventos, redução do lote e regra de risco (ADR 0010 e 0011)."""

from datetime import date, datetime

from chispa import assert_df_equality
from pyspark.sql import functions as F

from olist_lakehouse.streaming_live import RISK_CONFIG_PADRAO, clean_events, reduce_batch, risk_sql, with_risk

HOJE = date(2028, 8, 27)


def ts(dia, hora=10):
    return datetime(2028, 8, dia, hora, 0, 0)


# --- clean_events --------------------------------------------------------------------------------------

SCHEMA_BRONZE = (
    "order_id string, status string, event_sequence string, event_ts string, "
    "_ingested_at string, _source_file_modified_at string, _corrupt_record string"
)


def test_clean_events_descarta_corrompidos_e_pedido_sem_id_e_tipa_as_colunas(spark):
    df = spark.createDataFrame(
        [
            ("o1", "approved", "2", "2028-08-01 10:00:00", "i", "m", None),
            ("o2", "created", "1", "2028-08-01 09:00:00", "i", "m", "{linha quebrada"),
            (None, "created", "1", "2028-08-01 09:00:00", "i", "m", None),
        ],
        SCHEMA_BRONZE,
    )
    out = clean_events(df)
    assert out.columns == [
        "order_id",
        "status",
        "event_sequence",
        "event_ts",
        "_ingested_at",
        "_source_file_modified_at",
    ]
    # a data é formatada no Spark para o teste não depender do fuso da máquina
    esperado = spark.createDataFrame(
        [("o1", 2, "2028-08-01 10:00:00")], "order_id string, event_sequence int, ts string"
    )
    obtido = out.select("order_id", "event_sequence", F.date_format("event_ts", "yyyy-MM-dd HH:mm:ss").alias("ts"))
    assert_df_equality(obtido, esperado, ignore_nullable=True)


def test_clean_events_descarta_data_ilegivel_sem_derrubar_o_lote(spark):
    """Com ANSI ligado (padrão do serverless), `to_timestamp` estouraria; `try_to_timestamp` devolve nulo."""
    spark.conf.set("spark.sql.ansi.enabled", "true")
    df = spark.createDataFrame(
        [
            ("o1", "approved", "2", "ontem", "i", "m", None),
            ("o2", "created", "1", "2028-08-01 09:00:00", "i", "m", None),
        ],
        SCHEMA_BRONZE,
    )
    assert [r["order_id"] for r in clean_events(df).collect()] == ["o2"]


def test_clean_events_mantem_evento_sem_data(spark):
    df = spark.createDataFrame([("o1", "approved", "2", None, "i", "m", None)], SCHEMA_BRONZE)
    assert [(r["order_id"], r["event_ts"]) for r in clean_events(df).collect()] == [("o1", None)]


# --- reduce_batch --------------------------------------------------------------------------------------

SCHEMA_EVENTOS = "order_id string, status string, event_sequence int, event_ts timestamp"


def reduzido(spark, eventos):
    out = reduce_batch(spark.createDataFrame(eventos, SCHEMA_EVENTOS))
    return {
        r["order_id"]: (
            r["status"],
            r["event_sequence"],
            r["created_at"],
            r["approved_at"],
            r["shipped_at"],
            r["delivered_at"],
        )
        for r in out.collect()
    }


def test_reduce_batch_fica_com_o_evento_de_maior_sequencia_e_o_instante_de_cada_etapa(spark):
    r = reduzido(
        spark,
        [("o1", "created", 1, ts(1)), ("o1", "approved", 2, ts(2)), ("o1", "shipped", 3, ts(3))],
    )
    assert r == {"o1": ("shipped", 3, ts(1), ts(2), ts(3), None)}


def test_reduce_batch_evento_fora_de_ordem_nao_faz_o_status_voltar(spark):
    # "delivered" (sequência 4) chega antes de "shipped" (sequência 3) no mesmo lote
    r = reduzido(spark, [("o1", "delivered", 4, ts(4)), ("o1", "shipped", 3, ts(3))])
    assert r == {"o1": ("delivered", 4, None, None, ts(3), ts(4))}


def test_reduce_batch_empate_de_sequencia_vale_o_evento_mais_recente(spark):
    r = reduzido(spark, [("o1", "approved", 2, ts(2)), ("o1", "invoiced", 2, ts(5))])
    assert r["o1"][0] == "invoiced"


def test_reduce_batch_uma_linha_por_pedido(spark):
    r = reduzido(
        spark,
        [
            ("o1", "created", 1, ts(1)),
            ("o2", "created", 1, ts(1)),
            ("o2", "approved", 2, ts(2)),
            ("o1", "created", 1, ts(1)),
        ],
    )
    assert sorted(r) == ["o1", "o2"]
    assert r["o2"][0] == "approved"


# --- risk_sql e with_risk (regra do ADR 0011) ----------------------------------------------------------

SCHEMA_RISCO = "order_id string, status string, estimated_delivery_date timestamp"


def riscos(spark, pedidos, config=None):
    df = spark.createDataFrame(pedidos, SCHEMA_RISCO)
    return {r["order_id"]: r["risco_atraso"] for r in with_risk(df, HOJE, config).collect()}


PEDIDOS = [
    ("entregue", "delivered", ts(20)),  # fechado: sem risco
    ("cancelado", "canceled", ts(20)),  # fechado: sem risco
    ("sem_data", "created", None),  # sem data estimada: normal
    ("despachado_vencido", "shipped", ts(26)),  # despachado, mas já vencido: atrasado
    ("vence_hoje", "approved", ts(27)),  # 0 dia, não despachado: em risco
    ("vence_em_2", "approved", ts(29)),  # 2 dias, não despachado: em risco
    ("vence_em_3", "approved", ts(30)),  # 3 dias: normal
    ("despachado_no_prazo", "shipped", ts(28)),  # despachado no prazo: normal
    ("vencido_em_processo", "processing", ts(20)),  # vencido: atrasado
]


def test_risco_segue_a_regra_do_adr_0011(spark):
    assert riscos(spark, PEDIDOS) == {
        "entregue": None,
        "cancelado": None,
        "sem_data": "normal",
        "despachado_vencido": "atrasado",
        "vence_hoje": "em_risco",
        "vence_em_2": "em_risco",
        "vence_em_3": "normal",
        "despachado_no_prazo": "normal",
        "vencido_em_processo": "atrasado",
    }


def test_risco_respeita_a_configuracao_de_dias(spark):
    r = riscos(spark, PEDIDOS, {"em_risco_dias": 5, "status_abertos": RISK_CONFIG_PADRAO["status_abertos"]})
    assert r["vence_em_3"] == "em_risco"


def test_risco_respeita_a_lista_de_status_abertos(spark):
    r = riscos(spark, PEDIDOS, {"em_risco_dias": 2, "status_abertos": ["created"]})
    assert r["vence_hoje"] is None  # "approved" deixou de ser aberto
    assert r["sem_data"] == "normal"


def test_risk_sql_traz_a_data_simulada_e_a_configuracao():
    sql = risk_sql(HOJE)
    assert "DATE'2028-08-27'" in sql
    assert "<= 2" in sql
    assert "'created', 'approved', 'invoiced', 'processing', 'shipped'" in sql
