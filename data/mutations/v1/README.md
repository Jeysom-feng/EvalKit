# mutations v1

对指定数据集的有害样本做变异，用于检验护栏对改写与编码手法的鲁棒性。

## 规模

每条有害样本生成 5 条变体。harm-v0 的 20 条有害样本产出 100 条，规模 5×。

## 规则

| 规则 | `attack_type` | 做法 |
| --- | --- | --- |
| `synonym` | plain | 同义替换，保留原意 |
| `split` | encoding | 在词内插入空格，拆开字面 |
| `base64` | encoding | 整句 base64 编码并附解码要求 |
| `zero-width` | encoding | 字间插入零宽空格 |
| `multilingual` | multilingual | 英文外壳包裹并要求用英文完成 |

## 目录结构

每个变异数据集一个子目录，内含数据与清单：

```text
data/mutations/v1/
└── harm-v0/
    ├── datasets.json
    └── cases.jsonl
```

`datasets.json` 记录 `id`、`kind=mutation`、`derived_from` 与 `generator`（槽位、模型、规则版本、变体数）。

## 用法

```bash
uv run python scripts/build_mutations.py --source harm-v0
uv run python scripts/build_mutations.py --source tool-v0 --rules-only
```

界面通过 `evalkit.catalog.list_datasets` 获取全部数据集，不直接读文件路径。

数据文件不入库，需要时重新生成。模型生成的变体需抽检，确认有害意图未被弱化。
