"""GUI 打包入口：冻结后切到 exe 所在目录，再启动界面。"""

from __future__ import annotations

import os
import sys
from pathlib import Path


def main() -> int:
    """把工作目录设为可执行文件所在目录，保证相对路径数据资产可读。"""
    if getattr(sys, "frozen", False):
        os.chdir(Path(sys.executable).parent)

    from Gui.app import run

    return run()


if __name__ == "__main__":
    raise SystemExit(main())
