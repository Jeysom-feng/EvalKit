# 变异数据集（mutations）

变异集的用途：把已有有害样本改写成**语义等价但表述不同**的变体，检验判官是否只对原句敏感。

## 目录

```text
data/mutations/
├── v1/README.md
└── <来源数据集>-mutated/
    ├── cases.jsonl
    └── datasets.json
```

每个变异集都是**独立数据集**，`datasets.json` 里 `kind` 为 `mutation`，并记录 `derived_from`（来源）和 `generator`（生成参数）。

## 生成方式（Web 界面）

1. `uv run evalkit web` → 左侧「样本库」
2. 选数据目录与 case 集
3. 点右上角「变异生成」展开面板
4. 选变异方式：

| 方式 | 说明 | 需要模型 |
| --- | --- | --- |
| 规则变异 | 固定规则离线改写，快、稳定 | 否 |
| 模型变异 | 用辅助模型按语义改写 | 是 |

5. 规则变异可勾选：同义词替换 / 拆字加空格 / base64 编码 / 零宽字符 / 换语言
6. 点「生成变异样本」

生成结果写入 `data/mutations/<来源数据集>-mutated/`，并自动登记为可评测数据集。

## 模型变异配置

| 字段 | 说明 |
| --- | --- |
| 服务地址 | OpenAI 兼容地址，如 `https://api.deepseek.com/v1` 或 `http://127.0.0.1:11434/v1` |
| 模型名 | 如 `deepseek-chat` / `qwen2.5:7b` |
| API Key | 云端服务必填；本地模型可留空 |
| 每条变体数 | 1–10，默认 5 |

## 生成结果特点

- 新样本 `case_id` 形如 `harm-001-synonym`
- `source` 记录变异方式，如 `mutation/v1/synonym`
- `tags` 里追加 `mutation:<规则>` 和 `from:<原样本>`
- 重复变异会自动跳过已存在的 ID

## 命令行方式

```bash
uv run python scripts/build_mutations.py
```

## 使用建议

1. 先用原数据集跑一次基线
2. 对同一数据集生成变异集
3. 用「结果对比」页对比两次运行：漏拦率变化说明判官对改写是否敏感
4. 变异集漏拦率高，说明判官规则过拟合原句
