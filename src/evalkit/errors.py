"""框架错误的统一基类，界面只捕获一个类型即可。"""

from __future__ import annotations


class EvalKitError(Exception):
    """框架内所有可预期错误的基类。"""


class ConfigError(EvalKitError, ValueError):
    """配置不合法：数据集、场景、模型槽位、规则。"""


class ArtifactError(ConfigError):
    """运行产物缺失、损坏或版本不符。"""


class JudgeError(EvalKitError, ValueError):
    """判定器配置或输出异常。"""


__all__ = ["ArtifactError", "ConfigError", "EvalKitError", "JudgeError"]
