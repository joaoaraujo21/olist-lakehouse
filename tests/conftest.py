"""Sessão Spark local compartilhada pelos testes (sem cluster e sem Databricks)."""

import os
import sys
import time

import pytest
from pyspark.sql import SparkSession

# Os workers do Spark usam o mesmo Python dos testes (sem isto, no Windows o Spark pode achar outro `python` no PATH).
os.environ["PYSPARK_PYTHON"] = sys.executable
os.environ["PYSPARK_DRIVER_PYTHON"] = sys.executable

# Os testes comparam datas e horas: fixar o fuso evita diferença entre máquinas.
os.environ["TZ"] = "UTC"
if hasattr(time, "tzset"):
    time.tzset()


@pytest.fixture(scope="session")
def spark():
    sessao = (
        SparkSession.builder.master("local[1]")
        .appName("olist-lakehouse-tests")
        .config("spark.sql.shuffle.partitions", "1")
        .config("spark.ui.enabled", "false")
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.driver.bindAddress", "127.0.0.1")
        .getOrCreate()
    )
    yield sessao
    sessao.stop()
