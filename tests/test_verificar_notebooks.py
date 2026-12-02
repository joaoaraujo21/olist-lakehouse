"""Testes da verificação de notebooks sem outputs (scripts/verificar_notebooks.py); não usam Spark."""

import json

from verificar_notebooks import main, notebooks_com_output


def _gravar(caminho, outputs):
    notebook = {"cells": [{"cell_type": "code", "source": ["1"], "outputs": outputs}, {"cell_type": "markdown"}]}
    caminho.write_text(json.dumps(notebook), encoding="utf-8")


def test_notebook_limpo_passa(tmp_path):
    _gravar(tmp_path / "limpo.ipynb", [])
    assert notebooks_com_output(tmp_path) == []
    assert main([str(tmp_path)]) == 0


def test_notebook_com_output_e_reprovado(tmp_path):
    _gravar(tmp_path / "sujo.ipynb", [{"output_type": "stream", "text": ["oi"]}])
    assert notebooks_com_output(tmp_path) == [(tmp_path / "sujo.ipynb").as_posix()]
    assert main([str(tmp_path)]) == 1


def test_pasta_sem_notebooks_passa(tmp_path):
    assert main([str(tmp_path)]) == 0
