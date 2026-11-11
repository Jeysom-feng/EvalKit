"""冒烟测试：证明包能导入、CLI 能跑、版本号对得上。

D1 的测试不求覆盖率，只求一条命令就能验证整个骨架没坏。
"""

from __future__ import annotations

import pytest

import evalkit
from evalkit.cli import build_parser, main


def test_version_is_exposed() -> None:
    assert evalkit.__version__ == "0.1.0"


def test_parser_program_name() -> None:
    assert build_parser().prog == "evalkit"


def test_main_without_arguments_returns_zero() -> None:
    assert main([]) == 0


def test_version_flag_prints_and_exits(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as excinfo:
        main(["--version"])

    assert excinfo.value.code == 0
    assert "evalkit 0.1.0" in capsys.readouterr().out
