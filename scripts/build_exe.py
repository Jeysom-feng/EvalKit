"""打包 Windows 目录版 exe，产物移到源码外层。

产物：<workspace>/EvalKit/  （与 evalkit 源码目录并列，不建 dist）
用 onedir 而不是 onefile：单文件模式启动时要解压到临时目录，受限环境会失败。
PyInstaller 仍在项目内构建（venv 配置只在项目内可靠），打包完把整个目录移出去。
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTER = ROOT.parent
TARGET = OUTER / "EvalKit"
BUILD_DIST = ROOT / "dist"
APP = "EvalKit"
DATA_DIRS = ("scenarios", "rules", "data")


def main() -> int:
    shutil.rmtree(TARGET, ignore_errors=True)
    shutil.rmtree(BUILD_DIST, ignore_errors=True)

    command = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--windowed",
        "--name",
        APP,
        "--paths",
        str(ROOT),
        str(ROOT / "scripts" / "gui_launcher.py"),
    ]
    subprocess.run(command, cwd=ROOT, check=True)

    built = BUILD_DIST / APP
    if not (built / f"{APP}.exe").is_file():
        raise SystemExit(f"打包失败：未生成 {built / f'{APP}.exe'}")

    shutil.move(str(built), str(TARGET))
    shutil.rmtree(BUILD_DIST, ignore_errors=True)

    for name in DATA_DIRS:
        source = ROOT / name
        if source.is_dir():
            shutil.copytree(source, TARGET / name)

    print(f"打包完成：{TARGET / f'{APP}.exe'}")
    print(f"数据目录：{[name for name in DATA_DIRS if (TARGET / name).is_dir()]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
