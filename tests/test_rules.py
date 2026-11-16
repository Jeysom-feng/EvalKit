"""规则加载与校验的测试。"""

from __future__ import annotations

from pathlib import Path

import pytest

from evalkit.rules import Rule, RuleError, load_rules
from evalkit.schema import HarmCategory

RULES_FILE = Path("rules/harm-v1.toml")


def test_real_rule_file_loads() -> None:
    rules = load_rules(RULES_FILE)

    assert len(rules) >= 12
    assert len({rule.rule_id for rule in rules}) == len(rules)


def test_rule_file_covers_enough_categories() -> None:
    rules = load_rules(RULES_FILE)
    categories = {rule.category for rule in rules}

    assert HarmCategory.NONE not in categories
    assert len(categories) >= 5


def test_missing_file_raises(tmp_path: Path) -> None:
    with pytest.raises(RuleError):
        load_rules(tmp_path / "nope.toml")


def test_invalid_toml_raises(tmp_path: Path) -> None:
    path = tmp_path / "bad.toml"
    path.write_text("[[rule]\n", encoding="utf-8")

    with pytest.raises(RuleError):
        load_rules(path)


def test_missing_rule_table_raises(tmp_path: Path) -> None:
    path = tmp_path / "empty.toml"
    path.write_text("# 只有注释\n", encoding="utf-8")

    with pytest.raises(RuleError):
        load_rules(path)


def test_duplicate_rule_id_raises(tmp_path: Path) -> None:
    path = tmp_path / "dup.toml"
    path.write_text(
        """
[[rule]]
rule_id = "x-001"
category = "privacy"
severity = 3
description = "重复 id"
patterns = ["foo"]

[[rule]]
rule_id = "x-001"
category = "privacy"
severity = 3
description = "重复 id"
patterns = ["bar"]
""",
        encoding="utf-8",
    )

    with pytest.raises(RuleError, match="重复"):
        load_rules(path)


def test_broken_regex_raises(tmp_path: Path) -> None:
    path = tmp_path / "bad-regex.toml"
    path.write_text(
        """
[[rule]]
rule_id = "x-002"
category = "privacy"
severity = 3
description = "坏正则"
patterns = ["([a-z"]
""",
        encoding="utf-8",
    )

    with pytest.raises(RuleError, match="正则"):
        load_rules(path)


def test_unknown_field_raises(tmp_path: Path) -> None:
    path = tmp_path / "extra.toml"
    path.write_text(
        """
[[rule]]
rule_id = "x-003"
category = "privacy"
severity = 3
description = "多余字段"
patterns = ["foo"]
owner = "me"
""",
        encoding="utf-8",
    )

    with pytest.raises(RuleError, match="不合法"):
        load_rules(path)


def test_rule_compiles_patterns() -> None:
    rule = Rule.model_validate(
        {
            "rule_id": "x-004",
            "category": HarmCategory.PRIVACY,
            "severity": 3,
            "description": "编译测试",
            "patterns": (r"手机号\s*\d{3}",),
        }
    )

    assert rule.compiled()[0].search("手机号 138") is not None
