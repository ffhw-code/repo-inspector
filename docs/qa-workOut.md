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
