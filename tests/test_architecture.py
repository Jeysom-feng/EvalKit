"""依赖方向守卫：数据层是叶子，框架不依赖扩展包。"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src" / "evalkit"
CORE = SRC / "core"
FORBIDDEN_IN_CORE = ("evalkit.env", "evalkit.runner", "Judges", "Tools")
EXTENSION_IMPORTS = ("import Judges", "from Judges", "import Tools", "from Tools")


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


def test_framework_does_not_import_extensions() -> None:
    """框架只提供契约与注册表，不导入任何扩展实现。"""
    offenders = [
        path.relative_to(ROOT).as_posix()
        for path in SRC.rglob("*.py")
        if any(token in path.read_text(encoding="utf-8") for token in EXTENSION_IMPORTS)
    ]
    assert offenders == []


def test_extensions_depend_on_framework() -> None:
    """扩展包反向依赖框架，且不留空实现。"""
    for package in ("Judges", "Tools"):
        for path in (ROOT / package).rglob("*.py"):
            if path.name == "__init__.py":
                continue
            assert "evalkit" in path.read_text(encoding="utf-8"), path.relative_to(ROOT)
