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

## T-006 demo 报告脱敏与启动叙事修正

- 日期：2026-11-27
- 版本：V1 核心版（Step 2 微调）
- Baseline commit：`9108019`
- dev commit：`f5940b0a33ee6c93f03253833adc9da82975c598`
- 允许文件：`app/fixtures/demo_report.json`、`tests/unit/test_contracts.py`

【结论】完成：两项 demo 修正落地，12 个契约测试与全量 14 个测试全绿，单个 commit，工作区干净。

【证据】
- `git log -1 --format=%H`（开工前）→ `910801954c5ae076a91bf9eb6a83a1cb3c08e82d`，退出码 0
- `git status --short`（开工前）→ 无输出，退出码 0
- `.venv/bin/pytest tests/unit/test_contracts.py -q` → `12 passed in 0.23s`，退出码 0
- `make test` → `14 passed, 1 warning in 0.60s`，退出码 0
- demo 校验 → `9c4fb46386a18c91012c3c50a4a540854e25c542 49 Grade.D 6 7`；paths ids `['paths-f5b34703', 'paths-b8bb8da3']`，退出码 0
- `grep -nE '/home/|/Users/' app/fixtures/demo_report.json` → 两处均为 `/home/***/workspace/demo`
- `git diff --check` → 无输出，退出码 0
- `git diff --name-only HEAD`（提交前）→ 两个授权文件
- `git status --short`（提交后）→ 无输出，退出码 0
- `git log -1 --format=%H` → `f5940b0a33ee6c93f03253833adc9da82975c598`

【改动】`app/fixtures/demo_report.json`（startup/windows 叙事、`/home/***/`、paths finding id 三处同步）；`tests/unit/test_contracts.py`（新增脱敏回归测试）；commit `f5940b0`。
【未完成 / 未验证】无范围内未完成项；无 UI，不涉及浏览器。
【风险 / 需要你决定】无；`paths-70068d29` → `paths-b8bb8da3` 为预期 id 变化。
【发现但未处理】Starlette/httpx 弃用 warning 来自现有 venv。

## T-007 V1 Step 3 报告页 mock

- 日期：2026-11-27
- 版本：V1 核心版
- Baseline commit：`a37a48e`
- dev commit：`243efdefc0f94dde7d123d0807af12f56adc78b1`
- 允许文件：`app/main.py`、`app/templates/base.html`、`app/templates/report.html`、`app/templates/partials/_score_card.html`、`app/templates/partials/_risk_list.html`、`app/static/app.css`、`tests/e2e/test_report_page.py`

【结论】完成：`GET /reports/demo` 已按 mock 渲染完整报告页，e2e `4 passed`、全量 `make test` `18 passed`，HTTP 200/200，端口已释放，单个 commit，工作区干净。

【证据】
- `git log -1 --format=%H`（开工前）→ `a37a48ec73c22ef50763291b17382614a8cdd99b`，退出码 0
- `git status --short`（开工前/提交后）→ 无输出，退出码 0
- `.venv/bin/pytest tests/e2e/test_report_page.py -q` → `4 passed, 1 warning in 0.92s`，退出码 0
- `make test` → `18 passed, 1 warning in 0.73s`，退出码 0
- `make dev` + curl → `/healthz` 200、`/reports/demo` 200；页面含“主要风险”、四维、49、严重/高风险、六个检测中文名、覆盖率 94%、二进制/超过大小
- `git diff --check` → 无输出，退出码 0
- `git show --stat --oneline HEAD` → 7 files changed, 792 insertions(+), 1 deletion(-)
- `git log -1 --format=%H` → `243efdefc0f94dde7d123d0807af12f56adc78b1`

【改动】`app/main.py`（模板/静态挂载、`/reports/demo`、排序、首页 demo 链接）；新增 `base.html`、`report.html`、`_score_card.html`、`_risk_list.html`、`app.css`、`tests/e2e/test_report_page.py`；commit `243efde`。
【未完成 / 未验证】未在真实浏览器打开；视觉效果、Tailwind CDN、移动端断点未验证（用户后续已确认）。
【风险 / 需要你决定】Tailwind CDN 离线时依赖本地 CSS 回退；后续新增 `/reports/{report_id}` 需保持 demo 路由先注册。
【发现但未处理】Starlette/httpx 弃用 warning 来自现有 venv；停止服务时 `pkill` 首次导致短暂残留，复查后端口释放。
