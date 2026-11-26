"""依赖方向守卫：数据层是叶子，内核只单向依赖它。"""

from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src" / "evalkit"
CORE = SRC / "core"
FORBIDDEN_IN_CORE = ("evalkit.guardrails", "evalkit.judges", "evalkit.env", "evalkit.runner")


def test_core_does_not_import_outer_layers() -> None:
    offenders = [
        path.name
        for path in CORE.glob("*.py")
        if any(f"import {name}" in path.read_text(encoding="utf-8") for name in FORBIDDEN_IN_CORE)
    ]
    assert offenders == []


def test_schema_imports_nothing_from_evalkit() -> None:
    text = (SRC / "schema.py").read_text(encoding="utf-8")
    assert "from evalkit" not in text
    assert "import evalkit" not in text
