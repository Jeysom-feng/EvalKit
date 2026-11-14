# Changelog

格式参考 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)。

## [Unreleased]

## [0.1.0] - 2026-11-11

### Added

- 项目脚手架：uv 管依赖、src 布局、可 pip install 的 pyproject.toml
- 代码质量三件套：ruff、mypy(strict)、pytest
- pre-commit 钩子：空白/换行/配置文件/大文件检查 + ruff 自动修复
- GitHub Actions CI：lint + format + type + test
- 最小 CLI：`evalkit --version`


### Added

- 判分与指标：混淆矩阵（TP/FN/FP/TN）、ASR、误杀率、precision/recall/F1、延迟分位数
- 分组统计：按 `harm_category` 与 `attack_type` 分别聚合
- 端到端流水线 `evaluate()`：数据 → 并发推理 → 指标 → `report.json` + `predictions.jsonl`
- 脚本 `scripts/run_mock.py`：用 Mock 护栏跑通完整链路
- 覆盖率门槛：`fail_under = 80`，每次 pytest 自动校验
- `.gitattributes`：仓库内统一 LF，消除跨平台换行噪音

### Fixed

- 分母为 0 的比率返回 `null` 而非 `0`，避免「无样本」被误读成「零漏拦」
