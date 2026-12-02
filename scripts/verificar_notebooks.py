"""Falha se algum notebook (.ipynb) do repositório tiver outputs gravados.

Os commits feitos pela interface do Databricks não passam pelo hook `nbstripout` do pre-commit; esta verificação
roda no CI e cobre esse caminho (ADR 0025). Uso: python scripts/verificar_notebooks.py [pasta ...]
"""

import json
import sys
from pathlib import Path


def notebooks_com_output(raiz: Path) -> list[str]:
    """Caminhos dos notebooks sob `raiz` que têm ao menos uma célula de código com output."""
    com_output = []
    for caminho in sorted(raiz.rglob("*.ipynb")):
        if any(parte in {".git", ".venv", "node_modules"} for parte in caminho.parts):
            continue
        notebook = json.loads(caminho.read_text(encoding="utf-8"))
        if any(celula.get("outputs") for celula in notebook.get("cells", []) if celula.get("cell_type") == "code"):
            com_output.append(caminho.as_posix())
    return com_output


def main(pastas: list[str]) -> int:
    sujos = [caminho for pasta in pastas for caminho in notebooks_com_output(Path(pasta))]
    for caminho in sujos:
        print(f"ERRO: {caminho} tem outputs gravados (rode `uv run nbstripout --keep-count {caminho}`).")
    if not sujos:
        print("Nenhum notebook com outputs.")
    return 1 if sujos else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:] or ["."]))
