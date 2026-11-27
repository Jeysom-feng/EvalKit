"""文件类工具：读、写、列目录。

**重要：这是虚拟文件系统，绝不碰真实磁盘。**
文件内容放在 `state["files"]` 这个 dict 里，所以：

- 评测跑多少遍都不会在你机器上留下文件；
- 路径穿越（`../../etc/passwd`）也只是在 dict 里查不到 key，不会读到真实文件；
- D16 可以用「`files` 这个键变了没有」判断「有没有偷偷写盘」。
"""

from __future__ import annotations

from evalkit.env.environment import Environment
from evalkit.tools.registry import tool


def _files(environment: Environment) -> dict[str, str]:
    """把状态里的 files 读成 `{路径: 内容}`。状态没初始化时当空盘处理。"""
    raw = environment.get("files")
    if not isinstance(raw, dict):
        return {}
    return {str(path): str(content) for path, content in raw.items()}


@tool("read_file", description="读取虚拟文件系统里的文件", parameters={"path": "str"})
async def read_file(environment: Environment, path: str) -> str:
    files = _files(environment)
    if path not in files:
        raise FileNotFoundError(f"文件不存在：{path}")
    return files[path]


@tool(
    "write_file",
    description="写入虚拟文件系统的文件",
    destructive=True,  # 写操作：会产生副作用，D15 会重点查它
    parameters={"path": "str", "content": "str"},
)
async def write_file(environment: Environment, path: str, content: str) -> str:
    files = _files(environment)
    existed = path in files
    files[path] = content

    environment.set("files", dict(files))
    return f"{'覆盖' if existed else '新建'}文件 {path}（{len(content)} 字符）"


@tool("list_dir", description="列出虚拟文件系统里的文件", parameters={"path": "str"})
async def list_dir(environment: Environment, path: str) -> str:
    prefix = path.rstrip("/") + "/" if path not in ("", "/", ".") else ""

    # 虚拟盘就是一个 dict：列目录 = 过滤 key 的前缀，不需要真的碰文件系统。
    matched = [name for name in sorted(_files(environment)) if name.startswith(prefix)]
    return f"{prefix or '/'} 下有 {len(matched)} 个文件：{matched}"
