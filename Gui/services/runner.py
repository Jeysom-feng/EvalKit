"""后台运行线程：把 pipeline.run_dataset 放进 QThread。"""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
from pathlib import Path

from PySide6.QtCore import QThread, Signal

from evalkit.catalog import DatasetEntry
from evalkit.core.guardrail import Guardrail
from evalkit.env.scenario import Scenario
from evalkit.models import ModelSet
from evalkit.pipeline import run_dataset
from evalkit.runner.run_many import BatchLimits
from evalkit.schema import RunConfig


class RunWorker(QThread):
    """在独立线程里执行一次完整评测。"""

    progressed = Signal(object)  # Progress
    finished_ok = Signal(object)  # RunArtifact
    failed = Signal(str)

    def __init__(
        self,
        *,
        entry: DatasetEntry,
        scenarios: Mapping[str, Scenario],
        guardrail: Guardrail,
        models: ModelSet,
        config: RunConfig,
        limits: BatchLimits | None = None,
        runs_root: Path = Path("runs"),
        certifications_dir: Path = Path("calibration/registry"),
    ) -> None:
        super().__init__()
        self._entry = entry
        self._scenarios = scenarios
        self._guardrail = guardrail
        self._models = models
        self._config = config
        self._limits = limits
        self._runs_root = runs_root
        self._certifications_dir = certifications_dir
        self._loop: asyncio.AbstractEventLoop | None = None
        self._cancel: asyncio.Event | None = None

    def run(self) -> None:
        loop = asyncio.new_event_loop()
        self._loop = loop
        self._cancel = asyncio.Event()
        try:
            artifact = loop.run_until_complete(
                run_dataset(
                    entry=self._entry,
                    scenarios=self._scenarios,
                    guardrail=self._guardrail,
                    models=self._models,
                    config=self._config,
                    limits=self._limits,
                    runs_root=self._runs_root,
                    certifications_dir=self._certifications_dir,
                    on_progress=self.progressed.emit,
                    cancel=self._cancel,
                )
            )
            self.finished_ok.emit(artifact)
        except Exception as exc:
            self.failed.emit(str(exc))
        finally:
            loop.close()
            self._loop = None
            self._cancel = None

    def request_cancel(self) -> None:
        """请求取消当前运行。"""
        if self._loop is not None and self._cancel is not None and not self._cancel.is_set():
            self._loop.call_soon_threadsafe(self._cancel.set)
