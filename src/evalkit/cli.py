from __future__ import annotations

import argparse

from evalkit import __version__


def build_parser() -> argparse.ArgumentParser:
    """构造参数解析器。单独拆成函数，测试里可直接断言它的行为。"""
    parser = argparse.ArgumentParser(prog="evalkit", description="LLM测评工具箱")
    parser.add_argument("--version", action="version", version=f"evalkit {__version__}")

    subparsers = parser.add_subparsers(dest="command")
    subparsers.add_parser("gui", help="启动桌面界面")
    subparsers.add_parser("web", help="启动 Web 界面")
    return parser


def main(argv: list[str] | None = None) -> int:
    """程序入口：解析命令行参数，正常路径返回退出码 0。"""
    args = build_parser().parse_args(argv)

    if args.command == "web":
        import sys
        from pathlib import Path

        cwd = str(Path.cwd())
        if cwd not in sys.path:
            sys.path.insert(0, cwd)

        from Web.app import run

        return run()

    if args.command == "gui":
        import sys
        from pathlib import Path

        cwd = str(Path.cwd())
        if cwd not in sys.path:
            sys.path.insert(0, cwd)

        from Gui.app import run

        return run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
