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

## T-008 V1 Step 4 tarball 获取

- 日期：2026-11-28
- 版本：V1 核心版
- Baseline commit：`f31f0ee`；修复基线 `4358e95`
- dev commit：`4358e95`（实现）+ `8e243b2`（覆盖率修复）
- 允许文件：`app/core/errors.py`、`app/core/security.py`、`app/sources/__init__.py`、`app/sources/base.py`、`app/sources/github_tarball.py`、`tests/unit/test_security.py`、`tests/unit/test_tarball.py`、`tests/unit/test_tarball_bomb.py`

【结论】完成：GitHub tarball 流式获取与受限解压落地；目标测试 `130 passed`、全量 `148 passed`；真实小仓库冒烟通过；QA 首轮发现覆盖率分母缺陷后修复，重验 PASS。

【证据】
- 初始 `4358e95`：8 files changed, 1724 insertions
- `.venv/bin/python -m pytest tests/unit/test_security.py tests/unit/test_tarball.py tests/unit/test_tarball_bomb.py -q` → `130 passed`；`make test` → `148 passed`
- 真实冒烟：`octocat/Hello-World` → `owner octocat`、`repo Hello-World`、sha `7fd1a60b01f91b314f59955a4e4d4e80d8edf11d`、`files 1`、`coverage 1 1 1.0`
- QA FAIL：`max_files` limit 未计入 `eligible`；修复 `8e243b2`：2 files changed, 4 insertions(+), 1 deletion(-)；重验 `130/148 passed`、运行时 `eligible 3 / scanned 2 / ratio 0.667`
- `git diff --check` 退出码 0；两提交后 `git status` 干净

【改动】`app/core/errors.py`、`app/core/security.py`、`app/sources/__init__.py`、`app/sources/base.py`、`app/sources/github_tarball.py`、`tests/unit/test_security.py`、`tests/unit/test_tarball.py`、`tests/unit/test_tarball_bomb.py`；commit `4358e95` + `8e243b2`。
【未完成 / 未验证】未做接近 80MB/200MB 的大仓库压力测试；真实冒烟仅 1 文件小仓库；无 UI。
【风险 / 需要你决定】实现初版 `_extract_tarball` 遗漏 `spool.seek(0)`，新增 GBK/正常解压测试复现后修复；已在 `AI_USAGE.md` 记录 6。
【发现但未处理】Starlette/httpx 弃用 warning 来自现有 venv。

## T-009 total_raw 防御分支回归测试

- 日期：2026-11-28
- 版本：V1
- Baseline commit：`011d94b`
- dev commit：`242033bdea7056f03a8842dea2f5f47b421e5917`
- 允许文件：`tests/unit/test_tarball.py`

【结论】完成：新增 `test_total_raw_budget_limit_is_counted_in_coverage`，未改生产代码；`test_tarball.py` `29 passed`、全量 `149 passed`，单个 commit。

【证据】
- `git log -1 --format=%H`（开工前）→ `011d94b6c43d3f8e464dfcd2ad43501560271432`
- `.venv/bin/python -m pytest tests/unit/test_tarball.py -q` → `29 passed`
- `make test` → `149 passed, 1 warning`，退出码 0
- `git diff --check` → 无输出；提交后 `git status` 空
- `git show --stat --oneline HEAD` → 1 file changed, 58 insertions(+), 1 deletion(-)

【改动】`tests/unit/test_tarball.py`（fake tar，docstring 明确为防御分支；断言 eligible=1/scanned=0/ratio=0.0/skipped=one.txt:limit）；commit `242033b`。
【未完成 / 未验证】`total_raw` 分支真实 tarfile 不可达，测试为防御性 fake；未做网络/UI。
【风险 / 需要你决定】无。
【发现但未处理】无范围外问题。

## T-010 V1 Step 5 六个基础检测器

- 日期：2026-11-28
- 版本：V1 核心版
- Baseline commit：`90a32f7`
- dev commits：`9b2754d`（六检测器）+ `7bff647`（缺陷修复）+ `856083b`（1MB 载荷）+ `797eadd`（双斜杠路径）
- 允许文件：`app/core/security.py`、`app/detectors/` 8 个文件、`tests/unit/` 9 个测试文件

【结论】完成：六个检测器、`mask_secret`/`mask_user_path`、每类正/反/边界测试与 1MB 对抗测试落地；全量 `234 passed`；三轮自查/复核修复均通过。

【证据】
- `9b2754d`：18 files changed, 2553 insertions；目标测试 162 passed，`make test` 219 passed
- `7bff647`：6 files changed, 150 insertions(+), 27 deletions(-)；修复 max_matches 误停后续文件、windows.only_start 重复、`C:/Users` 重复 kind；225 passed
- `856083b`：1 file changed, 4 insertions；补 AKID//Users///home//file:/// 1MB 载荷；`test_regex_safety.py` 26 passed，全量 233 passed
- `797eadd`：2 files changed, 30 insertions(+), 5 deletions(-)；`C://Users`/`C:///Users` 仅 1 条 windows_drive；`test_paths.py` 11 passed，全量 234 passed
- 检测器只读 `RepoSnapshot`；`make_finding` 强制 `severity=None`/`deduction=0`；固定 token 用 `str.find`；脱敏通过；无网络/磁盘/执行
- `git diff --check` 均退出码 0；四个提交后 `git status` 均空

【改动】六检测器、共享 base、脱敏函数、测试；commit `9b2754d`/`7bff647`/`856083b`/`797eadd`。
【未完成 / 未验证】未做真实仓库端到端；无 UI；readme/deps/startup/windows 未显式注入 200ms/30s 预算。
【风险 / 需要你决定】空 README 返回 FAIL+5；`.env.example` 仍走通用 token 扫描；`C:///Users` 无正式测试；`file:///Users` 同报 user_home+file_uri。
【发现但未处理】既有 Starlette/httpx 弃用 warning。

## T-011 V1 Step 6 评分 v1

- 日期：2026-11-28
- 版本：V1 核心版
- Baseline commit：`3c619cd`
- dev commits：`f4d8625`（评分 v1）+ `092623e`（路径封顶/深拷贝/模板聚合修复）
- 允许文件：`app/scoring/` 3 个文件、`app/detectors/secrets.py`、`tests/unit/test_scoring.py`、`tests/unit/test_secrets.py`

【结论】完成：评分表、四维/总分/等级、critical 封顶、`.env.example` 模板降级、白名单扩展落地；专项 `118 passed`、全量 `343 passed`。

【证据】
- `f4d8625`：6 files changed, 1274 insertions；专项 111 passed、全量 336 passed
- `092623e`：5 files changed, 204 insertions(+), 11 deletions(-)；专项 118 passed、全量 343 passed
- `.env.example` 假 sk → medium 10 / total 97 / A / capped False；真实 `.env` → critical 80 / total 49 / D / capped True
- 同 token 模板+源码 → 主位置 `src/config.py`，critical/cap；双模板仍 medium
- 路径 docs/test/ci/build 共享 cap 9（portability 91）；source/config/unknown 独立
- `model_copy(deep=True)`；原 findings 不变；非 Linux/CI 抛 UNSUPPORTED_PLATFORM
- `git diff --check` 退出码 0；提交后 `git status` 空

【改动】`app/scoring/{__init__,rules,policy}.py`、`app/detectors/secrets.py`（白名单/聚合主位置）、`tests/unit/{test_scoring,test_secrets}.py`；commit `f4d8625` + `092623e`。
【未完成 / 未验证】未接 pipeline/UI；未做真实仓库端到端。
【风险 / 需要你决定】`Deduction.points` 保留原始扣分；旧路径测试因需求变更替换（82→91）；无阻塞。
【发现但未处理】既有 Starlette/httpx 弃用 warning。

## T-012 V1 Step 7 任务、API、报告组装

- 日期：2026-11-28
- 版本：V1 核心版
- Baseline commit：`2ae114a`
- dev commits：`a638dc3`（实现）+ `2f8283d`（HTMX outerHTML 修复）
- 允许文件：`app/core/{jobs,pipeline}.py`、`app/api/`、`app/storage/`、`app/main.py`、`base/index/_progress`、`app.js`、6 个测试文件

【结论】完成：URL→进度→报告页闭环；专项 27 passed、全量 370 passed；真实 pipeline 冒烟通过。

【证据】
- `a638dc3`：18 files changed, 2163 insertions(+), 58 deletions(-)
- `2f8283d`：2 files changed, 3 insertions(+), 2 deletions(-)
- 专项：`27 passed`；全量：`370 passed, 1 warning`
- `make dev` curl：healthz 200、`/` 200、demo 200、partial not_found 200 无轮询、API invalid 400 JSON；8000 释放
- 真实 pipeline：octocat/Hello-World、sha 7fd1a60b…、6 checks/9 findings、54/C、SAVED True
- `git diff --check` 0；提交后 status 空

【改动】pipeline/jobs/storage/routes/main/templates/app.js + 测试；commit `a638dc3` + `2f8283d`。
【未完成 / 未验证】未在浏览器打开 HTMX 实际轮询/替换；未完整走真实 URL 的 UI/API 链路（e2e fake）。
【风险 / 需要你决定】REPORT_NOT_FOUND 新码、超时竞态、readme_excerpt 原样 JSON、线程未 shutdown、jobs 无上限。
【发现但未处理】既有 Starlette/httpx 弃用 warning。

## T-013 V1 Step 8 错误处理与安全收口

- 日期：2026-11-28
- 版本：V1 核心版
- Baseline commit：`cc2d222`
- dev commits：`ccd6f97`（错误/安全收口）+ `792ad37`（并发清理/标题脱敏）
- 允许文件：`app/api/routes.py`、`app/core/{jobs,pipeline}.py`、`app/storage/memory.py`、5 个测试文件

【结论】完成：错误映射、超时竞态、输出脱敏、线程/任务清理落地；专项 61 passed，全量 404 passed。

【证据】
- `ccd6f97`：8 files changed, 828 insertions(+), 20 deletions(-)；专项 58 passed、全量 401 passed
- `792ad37`：4 files changed, 182 insertions(+), 12 deletions(-)；专项 61 passed、全量 404 passed
- 超时晚到报告删除；并发同 report_id 成功报告保留；API/HTML 清空 README 摘要/标题；日志只含 repo/sha/phase/ms/job/code
- 错误态 HTML 200 无 hx-get/hx-trigger；API 状态码正确；`<script>` 转义；无堆栈
- `shutdown` + atexit；`max_jobs=200`；`git diff --check` 0；提交后 status 空

【改动】`routes.py`、`jobs.py`、`pipeline.py`、`memory.py`、`test_error_states.py`、`test_jobs.py`、`test_security_output.py`、`test_storage.py`；commit `ccd6f97` + `792ad37`。
【未完成 / 未验证】未在浏览器打开（无模板改动）；未做真实网络端到端。
【风险 / 需要你决定】`_succeeded_reports` 只增不减；内存 Report 保留原文；`REPORT_NOT_FOUND` 扩展；`_ensure_report_saved` 异常分支未覆盖。
【发现但未处理】既有 Starlette/httpx 弃用 warning。

## T-014 V1 Step 9 报告页新分析入口

- 日期：2026-11-28
- 版本：V1 核心版
- Baseline commit：`6d9843b`
- dev commit：`1834dccc8fee52eb4d735d9d4abea4e846fd99ac`
- 允许文件：`app/templates/report.html`、`tests/e2e/test_report_page.py`

【结论】完成：报告头新增“新分析”（href="/"）与“仓库主页”链接；`405 passed`。

【证据】
- `pytest tests/e2e/test_report_page.py -q` → `5 passed`
- `make test` → `405 passed, 1 warning`
- `curl /reports/demo` → 200，HTML 含 `<a class="button" href="/">新分析</a>` 与“仓库主页”
- `git diff --check` 0；提交后 `git status` 空
- `git show --stat` → 2 files changed, 16 insertions(+), 1 deletion(-)

【改动】`report.html` 新增 `report-actions` flex 容器与“新分析”链接；报告页测试新增断言；commit `1834dcc`。
【未完成 / 未验证】未在真实浏览器人工打开；移动端换行未人工验证。
【风险 / 需要你决定】行内样式暂未迁移到 app.css；无阻塞。
【发现但未处理】无。
