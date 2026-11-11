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
