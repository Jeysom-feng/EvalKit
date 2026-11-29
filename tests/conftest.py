"""测试公共设置：导入扩展包，完成工具与判定器注册。"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import Tools  # noqa: E402,F401  导入即注册工具
