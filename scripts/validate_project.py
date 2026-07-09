from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def require_file(path: str) -> None:
    full_path = ROOT / path
    if not full_path.exists():
        raise FileNotFoundError(path)


def validate_notebook(path: str) -> None:
    notebook = json.loads((ROOT / path).read_text(encoding="utf-8"))
    if notebook.get("nbformat") != 4:
        raise ValueError(f"{path} is not a nbformat v4 notebook")
    if not notebook.get("cells"):
        raise ValueError(f"{path} has no cells")


def validate_site() -> None:
    index = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
    required = [
        "Couchbase MCP Server",
        "assets/couchbase-mcp-hero.png",
        "https://github.com/tirth1263/couchbase-mcp-server",
    ]
    for text in required:
        if text not in index:
            raise ValueError(f"docs/index.html is missing {text!r}")


def main() -> None:
    for path in [
        "README.md",
        ".env.example",
        "main.ipynb",
        "src/couchbase_mcp_server/mcp_server.py",
        "docs/index.html",
        "docs/assets/couchbase-mcp-hero.png",
    ]:
        require_file(path)
    validate_notebook("main.ipynb")
    validate_site()
    print("Project validation passed.")


if __name__ == "__main__":
    main()
