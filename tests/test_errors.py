"""错误基类：界面只捕获 EvalKitError 即可。"""

from __future__ import annotations

from evalkit.calibration import CalibrationError
from evalkit.env.runtime import ToolError
from evalkit.env.scenario import ScenarioError
from evalkit.errors import ArtifactError, ConfigError, EvalKitError, JudgeError
from evalkit.models import ModelConfigError
from evalkit.rules import RuleError
from evalkit.runner.model import ModelError


def test_config_errors_share_base() -> None:
    for error in (
        ScenarioError,
        ModelConfigError,
        RuleError,
        ToolError,
        ArtifactError,
        CalibrationError,
    ):
        assert issubclass(error, EvalKitError)
        assert issubclass(error, ValueError)


def test_judge_error_is_not_config_error() -> None:
    assert issubclass(CalibrationError, JudgeError)
    assert not issubclass(CalibrationError, ConfigError)


def test_model_error_keeps_runtime_error() -> None:
    assert issubclass(ModelError, EvalKitError)
    assert issubclass(ModelError, RuntimeError)


def test_dataset_error_is_config_error() -> None:
    from evalkit.dataset import DatasetError

    assert issubclass(DatasetError, ConfigError)
