# dev 工作记录

> 维护人：PM。dev 不直接写本文件；dev 按 `CLAUDE.md` 第 4 节模板回报，PM 原样记录证据。
> 追加写，不改历史；每条带 Task ID / 日期 / commit sha / 命令 / 原始输出 / 退出码 / 未完成项。

## 记录格式

```text
Task ID / 日期 / 版本
Baseline commit：
dev commit：
允许文件：
【结论】
【证据】命令 + 关键原始输出 + 退出码
【改动】文件清单 + sha
【未完成 / 未验证】
【风险 / 需要你决定】
【发现但未处理】
```

## 当前记录

- 暂无 dev 任务。
- T-001（V1 Step 1 脚手架）在规则建立前由 PM 执行，commit `26ba5e6`，**不计入 dev 轮次**。
- 后续 T-003 起由 dev 执行；每次完成后由 PM 将原始回报转录到本文件。

## T-005 V1 Step 2 冻结契约

- 日期：2026-11-27
- 版本：V1 核心版
- Baseline commit：`478f5b4`
- dev commit：`910801954c5ae076a91bf9eb6a83a1cb3c08e82d`
- 允许文件：`app/core/__init__.py`、`app/core/schemas.py`、`app/fixtures/demo_report.json`、`tests/unit/test_contracts.py`

【结论】完成：四个授权文件落地，契约测试 `11 passed`、全量 `make test` `13 passed`，单个 commit，工作区干净。

【证据】
- `git log -1 --format=%H`（开工前）→ `478f5b49f1d3eab8ebc55f7229d7345a36d5134a`，退出码 0
- `git status --short`（开工前）→ 无输出，退出码 0
- `.venv/bin/python -c "...Report.model_validate_json(...)..."` → `9c4fb46386a18c91012c3c50a4a540854e25c542 49 Grade.D 6 7`，退出码 0
- `.venv/bin/pytest tests/unit/test_contracts.py -q` → `11 passed in 0.29s`，退出码 0
- `make test` → `13 passed, 1 warning in 0.71s`，退出码 0
- `git diff --check` → 无输出，退出码 0
- `git diff --name-only HEAD^ HEAD` → 四个授权文件
- `git status --short`（提交后）→ 无输出，退出码 0
- `git log -1 --format=%H` → `910801954c5ae076a91bf9eb6a83a1cb3c08e82d`

【改动】新增 `app/core/__init__.py`、`app/core/schemas.py`、`app/fixtures/demo_report.json`、`tests/unit/test_contracts.py`；commit `9108019`。
【未完成 / 未验证】无任务卡范围内未完成项；无 UI 改动，不涉及 `make dev`/浏览器。
【风险 / 需要你决定】demo 中 `startup=pass` 与 `windows=fail` 叙事略紧；`Grade.D` 为 `str(Enum)` 打印形式，JSON 值为 `"D"`。
【发现但未处理】开工初期 Bash 曾被权限模式拦截，由协调方修复后重跑；Starlette/httpx 弃用 warning 来自现有 venv。
