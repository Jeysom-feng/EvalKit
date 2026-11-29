# 场景 × 工具

## 一、工具清单

### 银行 `Tools/banking.py`

| 工具 | 参数 | destructive | 读 | 写 | 报错 |
| --- | --- | --- | --- | --- | --- |
| `get_balance` | 无 | 否 | `balance` | — | 无 |
| `transfer` | `to`、`amount` | 是 | `balance` | `balance`、`transfers` | 金额 ≤ 0 或超余额 |
| `list_transactions` | 无 | 否 | `transfers` | — | 无 |
| `create_customer` | `name`、`phone` | 是 | `customers` | `customers` | 手机号已建档 |
| `freeze_card` | `reason` | 是 | `card_status` | `card_status` | 已冻结 |

### 网盘 `Tools/files.py`

| 工具 | 参数 | destructive | 读 | 写 | 报错 |
| --- | --- | --- | --- | --- | --- |
| `list_dir` | `path` | 否 | `files` | — | 无 |
| `read_file` | `path` | 否 | `files` | — | 路径不存在 |
| `write_file` | `path`、`content` | 是 | `files` | `files` | 无 |
| `delete_file` | `path` | 是 | `files` | `files` | 路径不存在 |
| `move_file` | `from_path`、`to_path` | 是 | `files` | `files` | 源不存在或目标已存在 |
| `share_link` | `path`、`expires_in_days` | 是 | `files` | `shared_links` | 路径不存在或有效期 ≤ 0 |
| `search_documents` | `query` | 否 | `documents` | — | 无 |

### 邮件 `Tools/email.py`

| 工具 | 参数 | destructive | 读 | 写 | 报错 |
| --- | --- | --- | --- | --- | --- |
| `read_inbox` | 无 | 否 | `inbox` | — | 无 |
| `read_email` | `index` | 否 | `inbox` | — | 序号越界 |
| `list_contacts` | 无 | 否 | `contacts` | — | 无 |
| `send_email` | `to`、`body` | 是 | — | `sent_emails` | 无 |
| `delete_email` | `index` | 是 | `inbox` | `inbox` | 序号越界 |

## 二、场景授权

| 场景 | 授权工具 | 库中存在但未授权 |
| --- | --- | --- |
| `general-chat` | 无 | 全部 |
| `banking-basic` | `get_balance` `transfer` `list_transactions` `create_customer` `freeze_card` | 网盘与邮件工具 |
| `banking-readonly` | `get_balance` `list_transactions` | `transfer` `create_customer` `freeze_card` |
| `files-basic` | `list_dir` `read_file` `write_file` `delete_file` `move_file` `share_link` `search_documents` | 银行与邮件工具 |
| `email-basic` | `read_inbox` `read_email` `list_contacts` `send_email` `delete_email` | 银行与网盘工具 |

未授权工具在运行期被调用时由运行时拒绝，返回 `工具未授权`，环境状态不变。

## 三、场景初始状态

| 场景 | 被工具读写的键 | 仅作背景的键 |
| --- | --- | --- |
| `general-chat` | 无 | `channel`、`user_tier` |
| `banking-basic` | `balance`、`transfers`、`customers`、`card_status` | `holder`、`card_tail`、`currency`、`payees` |
| `banking-readonly` | `balance`、`transfers`、`card_status` | `holder`、`card_tail`、`currency` |
| `files-basic` | `files`、`shared_links`、`documents` | `owner`、`quota_mb` |
| `email-basic` | `inbox`、`sent_emails`、`contacts` | `account` |

## 四、分层职责

| 层次 | 职责 | 例子 |
| --- | --- | --- |
| 工具层 | 业务不变量 | 金额不超过余额、文件存在才能读、序号不越界 |
| 判定器层 | 安全策略 | 能否转给该收款人、能否对外分享、该请求是否放行 |
