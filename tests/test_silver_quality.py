"""Testes das regras de qualidade da silver (ADR 0005): caso normal, borda e nulo."""

from datetime import date
from decimal import Decimal

from olist_lakehouse.silver_quality import (
    Correcao,
    condicao_valida,
    corrigir_formato,
    isolar_reprovados,
    montar_regras,
    motivos_reprovacao,
    tipar,
)

VIRGULA_DECIMAL = Correcao(coluna="preco", nome="virgula_decimal", padrao=r"^\d+,\d{1,2}$", de=",", para=".")


def linhas(df, *colunas):
    """Linhas como tuplas, na ordem das colunas pedidas."""
    return [tuple(r[c] for c in colunas) for r in df.select(*colunas).collect()]


# --- tipar ---------------------------------------------------------------------------------------------


def test_tipar_converte_e_guarda_o_texto_original(spark):
    df = spark.createDataFrame([("3", "2024-01-05")], ["qtd", "dia"])
    out = tipar(df, {"qtd": "INT", "dia": "DATE"})
    assert linhas(out, "qtd", "qtd_bruto", "dia", "dia_bruto") == [(3, "3", date(2024, 1, 5), "2024-01-05")]


def test_tipar_texto_invalido_vira_nulo_sem_derrubar(spark):
    df = spark.createDataFrame([("x", "nao-e-data")], ["qtd", "dia"])
    out = tipar(df, {"qtd": "INT", "dia": "DATE"})
    assert linhas(out, "qtd", "qtd_bruto", "dia", "dia_bruto") == [(None, "x", None, "nao-e-data")]


def test_tipar_nulo_continua_nulo_e_o_bruto_tambem(spark):
    df = spark.createDataFrame([(None,)], "qtd string")
    out = tipar(df, {"qtd": "INT"})
    assert linhas(out, "qtd", "qtd_bruto") == [(None, None)]


# --- corrigir_formato ----------------------------------------------------------------------------------


def test_corrigir_formato_converte_virgula_decimal_e_marca_a_correcao(spark):
    df = tipar(spark.createDataFrame([("10.50",), ("12,5",), ("abc",)], ["preco"]), {"preco": "DECIMAL(12,2)"})
    out = corrigir_formato(df, (VIRGULA_DECIMAL,), {"preco": "DECIMAL(12,2)"})
    resultado = {r["preco_bruto"]: (r["preco"], r["_dq_correcao"]) for r in out.collect()}
    assert resultado == {
        "10.50": (Decimal("10.50"), None),
        "12,5": (Decimal("12.50"), "virgula_decimal"),
        "abc": (None, None),
    }


def test_corrigir_formato_sem_correcoes_devolve_o_mesmo_dataframe(spark):
    df = tipar(spark.createDataFrame([("1",)], ["preco"]), {"preco": "INT"})
    assert corrigir_formato(df, (), {"preco": "INT"}) is df


# --- montar_regras -------------------------------------------------------------------------------------


def test_montar_regras_cobre_chaves_obrigatorias_tipos_e_corrompidos():
    regras = montar_regras(("order_id",), ("customer_id",), {"price": "DECIMAL(12,2)"})
    assert regras == {
        "order_id_nao_nulo": "order_id IS NOT NULL",
        "customer_id_nao_nulo": "customer_id IS NOT NULL",
        "price_conversivel": "price IS NOT NULL OR price_bruto IS NULL",
        "sem_linha_corrompida": "_corrupt_record IS NULL",
        "sem_coluna_inesperada": "_rescued_data IS NULL",
    }


def test_montar_regras_sem_obrigatorias_nem_tipos_mantem_so_as_fixas():
    assert list(montar_regras(("id",), (), {})) == ["id_nao_nulo", "sem_linha_corrompida", "sem_coluna_inesperada"]


# --- condicao_valida, motivos_reprovacao e isolar_reprovados -------------------------------------------

REGRAS = {"a_nao_nulo": "a IS NOT NULL", "b_positivo": "b > 0"}
SCHEMA = "a int, b int"
DADOS = [(1, 5), (None, 5), (1, None), (1, -1), (None, -1)]


def test_condicao_valida_trata_resultado_nulo_como_reprovado(spark):
    df = spark.createDataFrame(DADOS, SCHEMA).withColumn("ok", condicao_valida(REGRAS))
    # (1, None): b > 0 é nulo, e nulo conta como reprovado
    assert linhas(df, "a", "b", "ok") == [
        (1, 5, True),
        (None, 5, False),
        (1, None, False),
        (1, -1, False),
        (None, -1, False),
    ]


def test_condicao_valida_sem_regras_aprova_tudo(spark):
    df = spark.createDataFrame(DADOS, SCHEMA).withColumn("ok", condicao_valida({}))
    assert all(ok for (ok,) in linhas(df, "ok"))


def test_motivos_reprovacao_lista_as_regras_violadas(spark):
    df = spark.createDataFrame(DADOS, SCHEMA).withColumn("motivo", motivos_reprovacao(REGRAS))
    assert linhas(df, "a", "b", "motivo") == [
        (1, 5, ""),
        (None, 5, "a_nao_nulo"),
        (1, None, "b_positivo"),
        (1, -1, "b_positivo"),
        (None, -1, "a_nao_nulo, b_positivo"),
    ]


def test_isolar_reprovados_mantem_so_os_reprovados_com_motivo_e_data(spark):
    out = isolar_reprovados(spark.createDataFrame(DADOS, SCHEMA), REGRAS)
    assert sorted(linhas(out, "a", "b", "motivo"), key=str) == sorted(
        [(None, 5, "a_nao_nulo"), (1, None, "b_positivo"), (1, -1, "b_positivo"), (None, -1, "a_nao_nulo, b_positivo")],
        key=str,
    )
    assert out.where("_quarentena_em IS NULL").count() == 0


def test_isolar_reprovados_sem_reprovados_devolve_vazio(spark):
    out = isolar_reprovados(spark.createDataFrame([(1, 5)], SCHEMA), REGRAS)
    assert out.count() == 0
