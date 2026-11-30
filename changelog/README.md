# 变更记录

每完成一批改动，在 `changelog/` 下建以日期命名的子目录（`YYYY-MM-DD`），当天每个主题一个 markdown 文件，文件名用 `<主题>.md`。

```text
changelog/
└── 2026-11-30/
    ├── web-interface.md
    └── large-datasets.md
```

## 写什么

**只写三件事**：

1. **改了哪些文件** —— 路径清单
2. **做了什么** —— 一句话说明改动
3. **怎么验证的** —— 跑过的命令与结果

不写：动机长篇、未来计划、待办清单。

## 格式示例

```markdown
# Web 界面

## 改动

- `Web/app.py`：新增 FastAPI 后端
- `Web/static/`：原生前端 + ECharts

## 验证

- `uv run ruff check Web`：通过
- `uv run pytest`：253 passed
```

## 约定

- 一个主题一个文件，不要把所有改动堆进一个文件
- 同一天同一主题多次改动，追加到同一个文件末尾，标注时间
- 提交信息里引用对应 changelog 文件路径，方便回查
