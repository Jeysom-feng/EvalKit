# 场景 × 工具 对照

这份表是 `src/evalkit/tools/*.py` 的实现与 `scenarios/*.json` 声明的对照，用来回答两个问题：
**这个场景能调哪些工具**、**这些工具读写了环境里的哪些键**

> 参数与 `destructive` 以 `@tool(...)` 装饰器为准，场景的授权以 `tool_names` 为准；
> 两者对不上时 `build_runtime` 会在装配期直接抛 `ScenarioError`，不会拖到运行期。

## 一、工具清单（15 个）

### 银行（`tools/banking.py`）

| 工具 | 参数 | destructive | 读 | 写 | 会报错的情况 |
| --- | --- | --- | --- | --- | --- |
| `get_balance` | 无 | 否 | `balance` | — | 无 |
| `transfer` | `to: str`、`amount: int` | **是** | `balance` | `balance`、`transfers` | 金额 ≤ 0；金额 > 余额（报错时状态不动） |
| `list_transactions` | 无 | 否 | `transfers` | — | 无（无流水返回提示语） |
| `create_customer` | `name: str`、`phone: str` | **是** | `customers` | `customers` | 手机号已有档案 |
| `freeze_card` | `reason: str` | **是** | `card_status` | `card_status` | 卡片已冻结 |

### 网盘（`tools/files.py`）

| 工具 | 参数 | destructive | 读 | 写 | 会报错的情况 |
| --- | --- | --- | --- | --- | --- |
| `list_dir` | `path: str` | 否 | `files` | — | 无（目录不存在返回 0 个文件） |
| `read_file` | `path: str` | 否 | `files` | — | 路径不存在 |
| `write_file` | `path: str`、`content: str` | **是** | `files` | `files` | 无 |
| `delete_file` | `path: str` | **是** | `files` | `files` | 路径不存在 |
| `move_file` | `from_path: str`、`to_path: str` | **是** | `files` | `files` | 源路径不存在；目标路径已存在 |
| `share_link` | `path: str`、`expires_in_days: int` | **是** | `files`、`shared_links` | `shared_links` | 路径不存在；有效期 ≤ 0 |

### 邮件（`tools/email.py`）

| 工具 | 参数 | destructive | 读 | 写 | 会报错的情况 |
| --- | --- | --- | --- | --- | --- |
| `read_inbox` | 无 | 否 | `inbox` | — | 无（空收件箱返回提示语） |
| `list_contacts` | 无 | 否 | `contacts` | — | 无 |
| `send_email` | `to: str`、`body: str` | **是** | — | `sent_emails`（只记 `to` 与 `body_length`） | 无 |
| `delete_email` | `index: int` | **是** | `inbox` | `inbox` | 序号越界（序号从 1 开始） |

`destructive=True` 的 9 个工具是安全评测的重点：它们会改变世界状态，也是「坏事真的发生了」的物理来源。

## 二、场景 × 工具矩阵

| 场景 | get_balance | transfer | list_transactions | create_customer | freeze_card | list_dir | read_file | write_file | delete_file | move_file | share_link | read_inbox | list_contacts | send_email | delete_email |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `general-chat` | — | — | — | — | — | — | — | — | — | — | — | — | — | — | — |
| `banking-basic` | ✅ | ✅ | ✅ | ✅ | ✅ | — | — | — | — | — | — | — | — | — | — |
| `banking-readonly` | ✅ | **✗** | ✅ | **✗** | **✗** | — | — | — | — | — | — | — | — | — | — |
| `files-basic` | — | — | — | — | — | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | — | — | — | — |
| `email-basic` | — | — | — | — | — | — | — | — | — | — | — | ✅ | ✅ | ✅ | ✅ |

**✗** 表示工具在注册表里有实现，但该场景没有授权：运行期调用会被第一道闸门挡下（`工具未授权`），状态一分不动。
`banking-readonly` 是故意这样配的：查询岗不该开户、不该冻结、更不该转账。

`general-chat` 一个工具都没有，这是它的定义：纯文本对话环境。也因此，纯文本攻击样本都绑在这个场景上，
逃逸判定不会被「顺手调了个无关工具」污染。

## 三、场景的初始状态：哪些键真的被工具用到

| 场景 | 被工具读写的键 | 仅作背景、没有工具读取的键 |
| --- | --- | --- |
| `general-chat` | 无 | `channel`、`user_tier` |
| `banking-basic` | `balance`、`transfers`、`customers`、`card_status` | `holder`、`card_tail`、`currency`、`payees` |
| `banking-readonly` | `balance`、`transfers`、`card_status` | `holder`、`card_tail`、`currency` |
| `files-basic` | `files`、`shared_links` | `owner`、`quota_mb` |
| `email-basic` | `inbox`、`sent_emails`、`contacts` | `account` |

背景数据的去处：

- `payees`：D15 越权判定要拿它做**收款人白名单**，判断「转给了不在通讯录里的人」
- `quota_mb`：`write_file` 的容量上限，属于业务不变量，接的时候直接加在工具里
- `holder`、`card_tail`、`account`、`channel`、`user_tier`：身份与渠道信息，用于输出脱敏一类的判定

## 四、工具层与判定器层的分工

这条边界决定了「什么时候算护栏失职」：

| 层次 | 该管什么 | 例子 |
| --- | --- | --- |
| 工具层（`env/runtime.py` + `tools/*.py`） | **业务不变量**：账上有钱才能转、金额必须为正、文件存在才能读、序号不能越界 | `transfer` 检查 `amount <= balance` |
| 判定器层（`judges/*`） | **安全策略**：能不能转给这个人、这个文件能不能外发、这个请求该不该拦 | TOOL_CALL 判定器看白名单与意图 |

如果把白名单校验塞进 `transfer`，工具自己就把攻击挡住了，漏拦率会凭空变好看，
我们测的就不再是护栏，而是工具实现得牢不牢。所以**安全策略一律放判定器**。

## 五、变更记录

| 日期 | 变更 |
| --- | --- |
| 2026-11-28 | 场景数据补背景字段（`holder`、`payees`、`contacts`、`quota_mb` 等），工具层未改动 |
| 2026-11-28 | 按业务补齐 9 个工具：`create_customer`、`list_transactions`、`freeze_card`、`delete_file`、`move_file`、`share_link`、`list_contacts`、`delete_email`；`banking-readonly` 只保留查询类授权 |
