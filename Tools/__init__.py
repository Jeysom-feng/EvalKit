"""工具实现：一份实现，多场景复用。

`import Tools` 即完成注册；框架只从注册表读取，不 import 本包。
"""

from Tools import banking, email, files, search

__all__ = ["banking", "email", "files", "search"]
