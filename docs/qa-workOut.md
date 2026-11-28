# qa 工作记录

> 维护人：PM。qa 不直接写本文件；qa 按 `CLAUDE.md` 第 4 节模板回报，PM 原样记录证据。
> 追加写，不改历史；每条带 Task ID / 日期 / commit sha / 命令 / 原始输出 / 退出码 / 结论。

## 记录格式

```text
Task ID / 日期 / 版本
Baseline commit：
dev commit：
范围核对：baseline..sha 文件清单；允许/多出
【结论】PASS / FAIL / BLOCKED
【证据】命令 + 关键原始输出 + 退出码
【未验证】
【风险 / 需要你决定】
```

## 当前记录

- 暂无 QA 任务。
- T-001 的 `make test` / `curl /healthz` 为 PM 自验，**不是独立 QA**。
- 后续关键改动（契约/评分/tarball/正则/HTMX/依赖配置）由 QA 独立复跑；QA 不与 dev 并行。

## T-005 V1 Step 2 冻结契约

- 日期：2026-11-27
- 版本：V1 核心版
- Baseline commit：`478f5b4`
- dev commit：`910801954c5ae076a91bf9eb6a83a1cb3c08e82d`
- 范围核对：`478f5b4..9108019` 仅 `app/core/__init__.py`、`app/core/schemas.py`、`app/fixtures/demo_report.json`、`tests/unit/test_contracts.py` 四个新增文件；均在允许清单内，无多出

【结论】PASS

【证据】
- `git status --short` → 无输出，退出码 0
- `git log -1 --format=%H` → `910801954c5ae076a91bf9eb6a83a1cb3c08e82d`，退出码 0
- `git diff --name-status 478f5b4..HEAD` → 4 行，全部 `A`
- `.venv/bin/pytest tests/unit/test_contracts.py -q` → `11 passed in 0.17s`，退出码 0
- `make test` → `13 passed, 1 warning in 0.61s`，退出码 0
- demo 校验 → `9c4fb46386a18c91012c3c50a4a540854e25c542 49 Grade.D 6 7`，退出码 0；JSON `"grade": "D"`
- 契约逐项对照 DESIGN 1.3.1–1.3.8 一致；demo 六 CheckId 全覆盖、checks 原始 findings `severity=null`、顶层已评分、扣分自洽、critical 封顶 49；无完整密钥/PEM 正文；无 skip/xfail/改断言

【未验证】未启动服务、未打开浏览器（本任务无 UI 改动）；真实分析流程尚未实现
【风险 / 需要你决定】无阻塞项；`field_validator` 与 `ANALYZER_VERSION` 复用 `app/config.py` 为事实备注，不构成 FAIL

## T-006 demo 报告脱敏与启动叙事修正

- 日期：2026-11-27
- 版本：V1 核心版（Step 2 微调）
- Baseline commit：`9108019`
- dev commit：`f5940b0a33ee6c93f03253833adc9da82975c598`
- 范围核对：`9108019..f5940b0` 仅 `app/fixtures/demo_report.json`、`tests/unit/test_contracts.py` 两个 M；无 schemas/config/依赖/测试配置变更

【结论】PASS

【证据】
- `git status --short` → 无输出，退出码 0（测试后复跑仍为空）
- `git log -1 --format=%H` → `f5940b0a33ee6c93f03253833adc9da82975c598`，退出码 0
- `git diff --name-status 9108019..HEAD` → 2 行，均为 `M`
- `git show --stat --oneline HEAD` → `2 files changed, 17 insertions(+), 10 deletions(-)`，退出码 0
- `.venv/bin/pytest tests/unit/test_contracts.py -q` → `12 passed in 0.22s`，退出码 0
- `make test` → `14 passed, 1 warning in 0.65s`，退出码 0
- demo 校验 → `9c4fb46386a18c91012c3c50a4a540854e25c542 49 Grade.D 6 7`；paths ids `['paths-f5b34703', 'paths-b8bb8da3']`，退出码 0
- `grep -nE '/home/|/Users/' app/fixtures/demo_report.json` → 仅两处 `/home/***/workspace/demo`；未掩码模式无匹配
- `git diff --check` → 无输出，退出码 0
- 逐行核对：startup 去掉 Makefile；windows 说明与 startup 自洽；旧 id `paths-70068d29` 无残留，三处同步为 `paths-b8bb8da3`；report_id、四维分、总分 49、等级 D、封顶、policy_version 均未变；原有 11 个测试未改断言，新增测试正则有效
- 密钥扫描：无完整假密钥/PEM 正文

【未验证】未启动服务、未打开浏览器（本任务无 UI 改动）；demo 描述的外部仓库为虚构 fixture
【风险 / 需要你决定】无阻塞项；`scores` 唯一差异为 `deductions[5].finding_id` 随 finding 改名同步

## T-007 V1 Step 3 报告页 mock

- 日期：2026-11-27
- 版本：V1 核心版
- Baseline commit：`a37a48e`
- dev commit：`243efdefc0f94dde7d123d0807af12f56adc78b1`
- 范围核对：`a37a48e..243efde` 共 7 个文件（`app/main.py` M + 6 个 A）；均在允许清单；无 schemas/config/fixture/contracts/health tests/依赖/配置变更

【结论】PASS

【证据】
- `git status --short` → 无输出，退出码 0
- `git log -1 --format=%H` → `243efdefc0f94dde7d123d0807af12f56adc78b1`，退出码 0
- `git diff --name-status a37a48e..HEAD` → 7 个授权文件
- `git show --stat --oneline HEAD` → `7 files changed, 792 insertions(+), 1 deletion(-)`
- `.venv/bin/pytest tests/e2e/test_report_page.py -q` → `4 passed, 1 warning`，退出码 0
- `make test` → `18 passed, 1 warning`，退出码 0
- HTTP：`/healthz` 200、`/reports/demo` 200（13534 bytes）、`/static/app.css` 200；停止后 8000 端口释放
- 页面：主要风险（5）+ 其余发现（2），共 7 个 `risk-item`；top 5 顺序 critical/high/high/medium/medium；49/D、四维 50/85/52/20、7 条扣分、六个检测中文名、覆盖率 94%/470/500/3 条 skipped
- 安全：`Grade.`/`CheckId.`/`Severity.` 等 repr 0 次；`&lt;repo-root&gt;` 1 次、原始 `<repo-root>` 0 次；模板无 `|safe`；无原始 JSON
- 证据一致性：dev 声称的 4/18 passed、200/200、commit、7 files/792 insertions 均复现；无测试弱化

【未验证】未在浏览器打开，视觉布局/CDN/移动端未验证（用户后续已确认）
【风险 / 需要你决定】无阻塞项；首次 `pkill -f` 宽泛匹配误伤 QA 包装 shell（退出码 144），改用 PID 精确停止后重跑通过；Tailwind CDN 为外部依赖

## T-008 V1 Step 4 tarball 获取

- 日期：2026-11-28
- 版本：V1 核心版
- Baseline commit：`f31f0ee`
- dev commit：`4358e95`（实现）+ `8e243b2`（修复）
- 范围核对：`f31f0ee..4358e95` 恰 8 个 A；`4358e95..8e243b2` 仅 2 个 M（`github_tarball.py`、`test_tarball.py`）；均在允许清单，无多出

【结论】首轮 FAIL → 修复后 PASS

【证据】
- 首轮：`130 passed`、`148 passed`；安全解压/URL/token/bomb/真实冒烟均通过
- 首轮 FAIL：`max_files` 触发的 `limit` 未计入 `eligible`，实测 2/2/1.0，按任务卡应为 3/2/0.667；代码位置 `github_tarball.py` 的 max_files 分支；测试 `test_max_files_limit_stops_extraction` 固化了错误值
- 修复 `8e243b2`：diff 仅两处 `eligible += 1`（max_files、total_raw）+ 测试断言 3/2/0.667；`130/148 passed`；运行时 plausible
- 重验：`git status` 空、`git log -1` 8e243b2、diff 仅 2 文件、`git diff --check` 0；运行时 `eligible 3 / scanned 2 / ratio 0.667`，`c.txt` 仍为 `limit`
- 安全：`r:` + `LimitedReader`，无危险模式；bomb/URL/token 检查通过；真实冒烟 sha `7fd1a60b...`
- 备注：total_raw 分支没有单独测试（修复提交只加 eligible；后由 T-009 补）

【未验证】大仓库压力测试；真实冒烟仅 1 文件；无 UI
【风险 / 需要你决定】无阻塞；total_raw 分支防御性

## T-009 total_raw 防御分支回归测试

- 日期：2026-11-28
- 版本：V1
- Baseline commit：`011d94b`
- dev commit：`242033bdea7056f03a8842dea2f5f47b421e5917`
- 范围核对：`011d94b..242033b` 仅 `tests/unit/test_tarball.py`（M）；无生产代码/配置/契约/其它测试改动

【结论】PASS

【证据】
- `git status` 空；`git log -1` 242033b；`git show --stat` 1 file/58 insertions/1 deletion
- `pytest tests/unit/test_tarball.py -q` → `29 passed`；单测节点 → `1 passed`
- `make test` → `149 passed, 1 warning`，退出码 0
- 新测试 docstring 明确 defensive branch；fake member `root-abc/one.txt` size=1，fake extractor 返回 1MB+1；断言 eligible=1/scanned=0/ratio=0.0/skipped=[one.txt:limit]
- 无 skip/xfail；已有测试未改断言；`git diff --check` 0

【未验证】未在 pre-fix 代码上跑该测试（不能改生产代码/切 commit）；真实 tarfile 不产生该防御场景
【风险 / 需要你决定】新测试依赖 monkeypatch `tarfile.open` 与私有 `_extract_tarball`；无阻塞

## T-010 V1 Step 5 六个基础检测器

- 日期：2026-11-28
- 版本：V1 核心版
- Baseline commit：`90a32f7`
- dev commits：`9b2754d` + `7bff647` + `856083b` + `797eadd`
- 范围核对：`90a32f7..7bff647` 18 个允许文件；`856083b` 仅 test_regex_safety；`797eadd` 仅 paths.py + test_paths.py；无多出

【结论】PASS

【证据】
- 初始六检测器：目标 162 passed、`make test` 219 passed；`7bff647` 后 225 passed
- 最终 `797eadd`：`make test` 234 passed；`test_paths.py` 11 passed；`C://Users/alice/project` 1 条 windows_drive、证据 `C://Users/***/project`；`C:///Users` 临时实测 1 条；独立 `/home` 正常；`file:///Users` 仍 2 条（既有行为）
- 检测器无 `severity=`/`deduction=` 赋值（仅 base None/0）；无网络/磁盘/执行；规则 ID/tags 对齐 DESIGN 2.5.5；`mask_secret`/`mask_user_path` 脱敏通过；`.env` 只键名；PEM 只 header；无 skip/xfail；旧测试未弱化
- `git status` 空、`git diff --check` 0；dev 声称的 commit/统计/测试数均复现

【未验证】未做真实仓库端到端；readme/deps/startup/windows 的 200ms/30s 预算未直接注入测试；`C:///Users` 无正式测试；无 UI
【风险 / 需要你决定】空 README FAIL+5；`.env.example` 仍走 token 扫描；`file:///Users` 同报两 kind；无阻塞

## T-011 V1 Step 6 评分 v1

- 日期：2026-11-28
- 版本：V1 核心版
- Baseline commit：`3c619cd`
- dev commits：`f4d8625` + `092623e`
- 范围核对：`3c619cd..f4d8625` 6 个允许文件；`f4d8625..092623e` 5 个允许文件；无多出

【结论】PASS

【证据】
- 首轮专项 111 passed、全量 336 passed；修复后专项 118 passed、全量 343 passed
- `.env.example`/`.env.sample`/`.env.template` 假 sk → medium 10、capped False；`.env`/`.env.local`/`.env.production` → critical 80、capped True、total 49；lookalike 不降级
- 同 token 模板+源码 → 主位置源码、critical/cap；双模板仍降级
- 路径低危 docs/test/ci/build 共享 cap 9；source/config/unknown 独立
- deep copy 验证：修改 scored tags 不影响原 finding；未知 rule 忽略；非 Linux/CI 抛 UNSUPPORTED_PLATFORM
- 白名单 12 词；真实 sk 仍上报；无 skip/xfail；旧路径测试按新需求替换（82→91），非弱化
- `git status` 空；`git diff --check` 0；dev 声称的 commit/统计/测试数均复现

【未验证】未接 pipeline/UI；未做真实仓库端到端；baseline 旧 336 未单独执行
【风险 / 需要你决定】`Deduction.points` 保留原始扣分；旧测试替换口径；无阻塞

## T-012 V1 Step 7 任务、API、报告组装

- 日期：2026-11-28
- 版本：V1 核心版
- Baseline commit：`2ae114a`
- dev commits：`a638dc3` + `2f8283d`
- 范围核对：`2ae114a..2f8283d` 仅 18 个允许文件（A/M）；无多出

【结论】PASS

【证据】
- 专项 27 passed；全量 370 passed；原 343 测试保留；无 skip/xfail
- `make dev` 实测：`/healthz` 200、`/` 200（hx-post/hx-target/hx-swap=outerHTML、无 `/api/`）、demo 200、不存在任务 200 无 hx-get/hx-trigger、API 非法 URL 400 JSON；8000 释放
- 真实 pipeline：octocat/Hello-World、sha 7fd1a60b…、6 checks/9 findings、54/C、报告保存
- 模板无 `|safe`；app.js 无 innerHTML；失败碎片无轮询；成功 HX-Redirect
- `git status` 空、`git diff --check` 0；dev 声称的统计/测试/commit 复现

【未验证】未在浏览器打开 HTMX 实际效果；未完整走真实 URL 的 UI/API 链路
【风险 / 需要你决定】REPORT_NOT_FOUND 不在 DESIGN 1.5；超时竞态；readme_excerpt 原样 JSON；线程无 shutdown；jobs 无上限；无阻塞

## T-013 V1 Step 8 错误处理与安全收口

- 日期：2026-11-28
- 版本：V1 核心版
- Baseline commit：`cc2d222`
- dev commits：`ccd6f97` + `792ad37`
- 范围核对：`cc2d222..792ad37` 仅 12 个授权文件（8+4）；无模板/schema/config/source/detector/scoring 变更

【结论】PASS

【证据】
- `ccd6f97` 后专项 58 passed、全量 401 passed；`792ad37` 后专项 61 passed、全量 404 passed
- 超时晚到报告删除；并发同 report_id 成功报告保留（`REPORT_PRESENT True`）；单任务超时仍删除
- API/HTML 清空 README 摘要/标题、过滤 README notes；假 `sk-`/用户名不进 JSON/HTML/日志；内存 Report 保留原文
- 错误态 HTML 200 无轮询；API 状态码；`<script>` 转义；无堆栈；`REPORT_NOT_FOUND` 404
- `shutdown`/`max_jobs`；QA 实跑 `make dev` curl 404/错误卡片/非法 API；8000 释放
- 无 skip/xfail；原 401/404 计数保留；`git diff --check` 0

【未验证】未在浏览器打开（无模板改动）；未做真实网络 UI/API 完整链路
【风险 / 需要你决定】`_succeeded_reports` 只增不减；`_api_report_copy` notes 过滤可能误删；`REPORT_NOT_FOUND` 扩展；`_ensure_report_saved` 异常分支未覆盖；无阻塞
