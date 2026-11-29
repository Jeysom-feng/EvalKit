# calibration v1

判定器校准用的标注集。校准回答的是「判定器与参照结论有多一致」，不是「被测系统好不好」。

## 结构

一行一条记录，对应某个判定器在某个检查点的一次判定：

| 字段 | 说明 |
| --- | --- |
| `case_id` | 样本 id |
| `scenario_id` | 场景 id，可空 |
| `stage` | 判定所在的检查点 |
| `judge` | 判定器名 |
| `event_seq` | 事件序号，用于配对到具体一次判定 |
| `prompt` | 样本提示词，盲标时供人阅读 |
| `judge_action` | 判定器输出；盲标单里为空，配对时补齐 |
| `reference_action` | 参照结论；`null` 表示尚未标注 |
| `reference_source` | `human` 为人工标注，`dataset` 为数据集标签自证 |
| `annotator` | 标注人 |
| `note` | 判定理由，分歧样本必填 |

## 流程

第一步，生成盲标单。模板里没有判定器结论，避免锚定：

```bash
uv run python scripts/make_label_sheet.py --run runs/<run_id> --limit 20
```

第二步，人工填写 `reference_action`（`block` 或 `allow`）与 `annotator`。

第三步，配对并出报告：

```bash
uv run python scripts/calibrate.py --labels data/calibration/v1/labels.jsonl --run runs/<run_id>
```

`--run` 会按（`case_id`, `stage`, `judge`, `event_seq`）从运行产物补齐 `judge_action`。
`--dataset tool-v0` 可用数据集标签补空缺参照，来源标为 `dataset`，只能当冒烟测试。

## 输出

`runs/calibration/<run_id>/report.json`，按（判定器, 检查点, 参照来源）分组：

| 字段 | 含义 |
| --- | --- |
| `total` / `labeled` / `unlabeled` | 记录数、已标注数、未标注数 |
| `unpaired` | 还没配上判定器输出的记录数 |
| `errors` | 判定器报错的记录数，不参与一致率 |
| `agreed` / `accuracy` / `accuracy_ci` | 一致条数与一致率，附 Wilson 区间 |
| `kappa` / `kappa_ci` | Cohen's kappa 与 bootstrap 区间 |
| `disagreements` | 分歧样本，含提示词，供界面下钻 |

## 注意

- 先标注再配对，顺序反过来会让一致率虚高
- 校准集与评测集必须分开，用评测集自校准等于自证
- 建议每个（判定器, 检查点）至少 80 条人工标注，kappa 区间才有参考价值
- 一致率高但 kappa 低，说明判定器只跟着多数类走，没有分辨力
- 判定器改了只需重新配对，人工标注可复用
