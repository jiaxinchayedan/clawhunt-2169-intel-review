# 情报简报 · 核对 / 审批 / 期次 / 提醒数据层（五表模型与可逆迁移）

本仓库交付情报简报模块的发布侧数据层：核对记录、审批、期次、期次编排与提醒
五张 PostgreSQL 表，使用 Python 3.11+（实测 3.13.14）/ SQLAlchemy 2 / Alembic / PostgreSQL 16。

- 单 revision：`migrations/versions/10fd638cd309_intel_review_tables.py`
- 五表：`intel_check_items`、`intel_approvals`、`intel_briefs`、`intel_brief_items`、`intel_alerts`
- 统一字段：`id`、`org_id`、`site_id`、`created_at`、`created_by`、`updated_at`、`deleted_at`
- 六组枚举由同一 Python Enum 生成数据库 CHECK，并由 Pydantic 复用
- 唯一性为部分唯一：`(org_id, issue_no)` 与 `(brief_id, item_id)` 仅在 `deleted_at IS NULL` 的有效行内唯一，软删后释放
- 测试数据全部虚构；仓库不含客户名称、真实信息、密钥或生产连接串（`docker-compose.yml` 的 `demo/demo` 仅本地演示）

## 表关系

```mermaid
erDiagram
    INTEL_BRIEFS ||--o{ INTEL_BRIEF_ITEMS : "编排"
    INTEL_BRIEFS ||--o{ INTEL_APPROVALS : "期次审批（二选一）"
    INTEL_CHECK_ITEMS }o--|| INTEL_ITEMS : "跨工单 UUID 引用"
    INTEL_BRIEF_ITEMS }o--|| INTEL_ITEMS : "跨工单 UUID 引用"
    INTEL_ALERTS }o--|| INTEL_ITEMS : "跨工单 UUID 引用"

    INTEL_CHECK_ITEMS {
        uuid id PK
        uuid org_id
        uuid item_id "intel_items，仅 UUID"
        varchar field "六值 CHECK"
        text highlighted_text
        integer source_sentence_idx
        text source_sentence
        varchar result "pending/ok/wrong/fixed"
        uuid checked_by "S2-IAM，仅 UUID"
        timestamptz checked_at
    }
    INTEL_APPROVALS {
        uuid id PK
        uuid item_id "与 brief_id 二选一"
        uuid brief_id FK "与 item_id 二选一"
        varchar action "approve/reject"
        uuid approver_id "S2-IAM，仅 UUID"
        text comment
    }
    INTEL_BRIEFS {
        uuid id PK
        varchar issue_no "YYYY-Www，org 内唯一"
        date week_start
        varchar status "五值 CHECK"
        timestamptz compiled_at
        uuid approved_by
        timestamptz approved_at
    }
    INTEL_BRIEF_ITEMS {
        uuid id PK
        uuid brief_id FK
        uuid item_id "intel_items，仅 UUID"
        varchar section
        integer sort_order
    }
    INTEL_ALERTS {
        uuid id PK
        uuid item_id "intel_items，仅 UUID"
        uuid manager_id "S2-IAM，仅 UUID"
        varchar alert_type "same_day_high_relevance"
        varchar status "pending/delivered/read"
        timestamptz delivered_at
    }
```

图中 `INTEL_ITEMS` 的引用为逻辑引用（仅 UUID），数据库不建跨表外键。

## 字段字典

### intel_check_items

| 字段 | 类型 | 可空 | 说明 |
|---|---|---|---|
| `item_id` | UUID | 否 | 被核对条目；跨工单 `intel_items`，仅存 UUID |
| `field` | VARCHAR | 否 | `summary_number / summary_date / deadline / publisher / published_at / condition` |
| `highlighted_text` | TEXT | 否 | 被高亮的原文片段 |
| `source_sentence_idx` | INTEGER | 否 | 原句序号，`>= 0` |
| `source_sentence` | TEXT | 否 | 原句正文 |
| `result` | VARCHAR | 否 | `pending / ok / wrong / fixed`，默认 `pending` |
| `checked_by` | UUID | 是 | 核对人；S2-IAM 用户，仅存 UUID |
| `checked_at` | TIMESTAMPTZ | 是 | 核对时间 |

### intel_approvals

| 字段 | 类型 | 可空 | 说明 |
|---|---|---|---|
| `item_id` | UUID | 是 | 条目审批目标；与 `brief_id` 必须且只能填一个 |
| `brief_id` | UUID | 是 | 期次审批目标；外键指向 `intel_briefs.id` |
| `action` | VARCHAR | 否 | `approve / reject` |
| `approver_id` | UUID | 否 | 审批人；S2-IAM 用户，仅存 UUID |
| `comment` | TEXT | 是 | 审批意见 |

### intel_briefs

| 字段 | 类型 | 可空 | 说明 |
|---|---|---|---|
| `issue_no` | VARCHAR(8) | 否 | 期号，格式 `YYYY-Www`（周 01–53）；`(org_id, issue_no)` 在有效行内唯一 |
| `week_start` | DATE | 否 | 周起始日期 |
| `status` | VARCHAR | 否 | `draft / in_review / approved / published / withdrawn`，默认 `draft` |
| `compiled_at` | TIMESTAMPTZ | 是 | 汇编完成时间 |
| `approved_by` | UUID | 是 | 审批人；S2-IAM 用户，仅存 UUID |
| `approved_at` | TIMESTAMPTZ | 是 | 审批时间 |

### intel_brief_items

| 字段 | 类型 | 可空 | 说明 |
|---|---|---|---|
| `brief_id` | UUID | 否 | `intel_briefs.id`，级联删除 |
| `item_id` | UUID | 否 | 条目；跨工单 `intel_items`，仅存 UUID |
| `section` | VARCHAR(64) | 否 | 所属栏目 |
| `sort_order` | INTEGER | 否 | 排序号；`(brief_id, item_id)` 在有效行内唯一，改排序不会放宽 |

### intel_alerts

| 字段 | 类型 | 可空 | 说明 |
|---|---|---|---|
| `item_id` | UUID | 否 | 条目；跨工单 `intel_items`，仅存 UUID |
| `manager_id` | UUID | 否 | 接收提醒的会员经理；S2-IAM 用户 |
| `alert_type` | VARCHAR | 否 | 目前仅 `same_day_high_relevance` |
| `status` | VARCHAR | 否 | `pending / delivered / read`，默认 `pending` |
| `delivered_at` | TIMESTAMPTZ | 是 | 送达时间；`delivered/read` 时必填 |

## 约束清单

| 约束名 | 类型 | 作用 |
|---|---|---|
| `ck_intel_approvals_exactly_one_target` | CHECK | `item_id` 与 `brief_id` 必须且只能填一个 |
| `ck_intel_briefs_issue_no_format` | CHECK | 期号必须匹配 `^[0-9]{4}-W(0[1-9]\|[1-4][0-9]\|5[0-3])$` |
| `uq_intel_briefs_org_issue_no_active` | 部分唯一索引 | `(org_id, issue_no) WHERE deleted_at IS NULL`；软删后释放 |
| `uq_intel_brief_items_brief_item_active` | 部分唯一索引 | `(brief_id, item_id) WHERE deleted_at IS NULL`；软删后释放，`sort_order` 不参与 |
| `ck_intel_check_items_field` | CHECK（Enum） | 六个核对字段 |
| `ck_intel_check_items_result` | CHECK（Enum） | 四种核对结果 |
| `ck_intel_approvals_action` | CHECK（Enum） | `approve / reject` |
| `ck_intel_briefs_status` | CHECK（Enum） | 五种期次状态 |
| `ck_intel_alerts_alert_type` | CHECK（Enum） | 当日高相关提醒 |
| `ck_intel_alerts_status` | CHECK（Enum） | 三种提醒状态 |
| `ck_intel_alerts_delivered_at_required` | CHECK | 已送达/已读必须有送达时间 |
| `ck_intel_check_items_sentence_idx_non_negative` | CHECK | 原句序号不得为负 |

其中 `ck_intel_alerts_delivered_at_required` 与 `ck_intel_check_items_sentence_idx_non_negative` 为本单补充的防御性约束，如与后续业务口径不符可单独移除。

期号规范化在 Pydantic 层完成（`strip().upper()`），但数据库格式 CHECK 独立生效：
绕过 schema 直接写入 `2026-w45` 仍会被拒绝。

## 跨工单对接点

| 本表字段 | 对接对象 | 处理方式 |
|---|---|---|
| `intel_check_items.item_id` | intel_items (S5-INTEL) | 仅存 UUID；`StubIntelItemGateway` 先行 |
| `intel_brief_items.item_id` | intel_items (S5-INTEL) | 仅存 UUID；不建跨表外键 |
| `intel_alerts.item_id` | intel_items (S5-INTEL) | 仅存 UUID；不建跨表外键 |
| `intel_alerts.manager_id` | S2-IAM users | 仅存 UUID；`StubUserGateway` 先行 |
| `intel_approvals.approver_id` | S2-IAM users | 仅存 UUID；不建跨表外键 |
| `intel_briefs.approved_by` | S2-IAM users | 仅存 UUID；不建跨表外键 |

桩位于 `app/stubs/__init__.py`，接入真实网关时替换实现即可。
本单有两条跨表外键，均指向本单 `intel_briefs.id`：`intel_approvals.brief_id`（`ON DELETE RESTRICT`）
与 `intel_brief_items.brief_id`（`ON DELETE CASCADE`）；其余跨工单对象只存 UUID，不建外键。

## 安装与运行

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

createdb demo_intel
export DATABASE_URL="postgresql+psycopg://<user>:<password>@127.0.0.1:5432/demo_intel"

# 或使用 docker compose（postgres:16-alpine，映射 55432）
docker compose up -d
export DATABASE_URL="postgresql+psycopg://demo:demo@127.0.0.1:55432/demo_intel"

alembic upgrade head
alembic downgrade base
alembic upgrade head
alembic check
```

配置与密钥只从环境变量读取；`DATABASE_URL` 缺失时 `app/config.py` 直接报错。
`alembic.ini` 不保存连接串；`migrations/env.py` 从 `DATABASE_URL` 读取并注入迁移环境。
仓库内无生产连接串或生产密钥；`docker-compose.yml` 的 `demo/demo` 仅为本地演示凭据。

## 测试

先建两个可丢弃的测试库：

```bash
createdb demo_intel_test
createdb demo_intel_migration
```

然后设置连接串并运行：

```bash
export TEST_DATABASE_URL="postgresql+psycopg://<user>:<password>@127.0.0.1:5432/demo_intel_test"
export MIGRATION_DATABASE_URL="postgresql+psycopg://<user>:<password>@127.0.0.1:5432/demo_intel_migration"
python -m pytest -q
```

- `TEST_DATABASE_URL`：14 项约束回归，每例后清空五表。
- `MIGRATION_DATABASE_URL`：迁移往返；会重建 public schema，必须用可丢弃库。
- Pydantic Create schema 只描述业务字段；`org_id`、`site_id`、`created_by` 由调用方的租户/鉴权上下文注入。

## 真实验证记录（2026-12-03，PostgreSQL 16.14 / Python 3.13.14）

### 1. 迁移链

```text
$ alembic upgrade head
INFO  [alembic.runtime.migration] Running upgrade  -> 10fd638cd309, intel review tables
exit=0

$ alembic downgrade base
INFO  [alembic.runtime.migration] Running downgrade 10fd638cd309 -> , intel review tables
exit=0

$ alembic upgrade head
INFO  [alembic.runtime.migration] Running upgrade  -> 10fd638cd309, intel review tables
exit=0

$ alembic check
No new upgrade operations detected.
exit=0
```

### 2. 14 项约束回归与其余测试

```text
$ python -m pytest -q tests/test_constraint_suite.py tests/test_migrations.py
...............                                                          [100%]
15 passed in 7.85s
exit=0

$ python -m pytest -q
.......................                                                  [100%]
23 passed in 7.97s
exit=0
```

`test_constraint_suite.py` 恰好 14 项约束回归；`test_migrations.py` 为迁移往返与
零漂移。其余测试覆盖 Pydantic schema、配置只读环境变量、跨工单桩契约与
README 对接点一致性。

### 3. 依赖出网与虚构数据扫描

```text
$ python scripts/scan_no_send.py
outbound_calls=0
exit=0

$ python scripts/scan_fictional.py
hits=0
exit=0
```

## 14 项约束回归覆盖清单

1. 单 revision 与关键约束存在于 `pg_catalog`
2. 同 org 重复期号被拒
3. 跨 org 同号允许
4. 软删后原期号释放，可重新使用
5. 期号格式非法被拒（大小写、周 00、周 54 等）
6. 审批双目标同填被拒
7. 审批双目标同空被拒
8. 仅填 item_id 成功
9. 仅填 brief_id 成功
10. 不存在的 brief_id 命中外键而非二选一 CHECK
11. 同一期同一篇重复编排被拒
12. 改 `sort_order` 不放宽编排唯一；软删后同一期同一篇可重新编排
13. 七字段齐全且 `active()` 过滤软删行
14. 六组枚举非法值被拒，且已送达必须有 `delivered_at`

## 范围与边界

包含：五表 ORM 模型、单 revision 可逆迁移、Pydantic schema、14 项约束回归、
迁移往返测试、配置与桩契约测试、出网依赖扫描、虚构数据扫描、本 README。

不包含：简报生成与审批业务流程、REST 接口层、`intel_items` 与 S2-IAM 对象表
（仅 UUID 引用并写明对接点）、生产库变更与真实数据迁移。

## 保密

本单信息仅用于完成本单。仓库只含虚构测试数据，不含客户名称、真实企业/个人信息、
密钥、生产连接串，也未引入向境外发送数据的第三方 SDK。
