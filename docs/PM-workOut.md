# PM 工作记录

> 维护人：PM（主对话）。追加写，不改历史；每次任务卡、验收、决策、纠错后记录。
> 作用：任务卡、决策、证据、commit、未验证项全程可查；不替代代码/测试/README。
> 关联：`AI_USAGE.md`、`docs/dev-workOut.md`、`docs/qa-workOut.md`。

## 记录格式

```text
Task ID / 日期 / 版本
目标：
允许文件：
验收命令：
状态：待办 / 进行中 / 已验收 / 阻塞 / 回退
结果与证据：
commit：
决策 / 用户指令：
关联 dev/qa 记录：
```

## T-000 需求与施工手册

- 日期：2026-11-27
- 版本：需求 v1.2 / 设计 v1.0
- 目标：产出纯需求文档 + 按版本组织的施工手册 + 规则
- 状态：已验收（文档）
- 关键决策：平台方案 B；P0 浅做（F4/F8/F13 拆分）；tarball 流式不 clone；V1 契约层 → 报告页 mock → tarball → 检测器；HTMX 失败兜底；tar/正则安全
- 关键纠错：需求文档混入设计、未授权启动 Step 2、HTMX/ tarfile/正则隐患；详见 `AI_USAGE.md`
- commit：文档随 `26ba5e6` 首次提交

## T-001 V1 Step 1 脚手架

- 日期：2026-11-27
- 版本：V1 核心版
- 目标：可启动空壳 + `/healthz`
- 允许文件：`requirements.txt`、`Makefile`、`.env.example`、`app/__init__.py`、`app/main.py`、`app/config.py`、`pytest.ini`、`tests/test_health.py`
- 验收命令：`make install`；`make test`；`make dev` + `curl /healthz`
- 状态：已验收
- 结果与证据：
  - `make install` 成功，依赖已锁定
  - `make test` → `2 passed`，退出码 0
  - `make dev` 启动；`curl /healthz` → 200 `{"status":"ok","version":"1.0.0"}`
- commit：`26ba5e6 chore: scaffold RepoReady V1 with health check`
- 远程：`git@github.com:ffhw-code/repo-inspector.git`；用户自行 push，`origin/main` 与本地一致
- 备注：规则建立前由 PM 执行，不计入 dev 轮次

## T-002 AI Coding 规则与工作记录

- 日期：2026-11-27
- 版本：流程
- 目标：`CLAUDE.md` + `.claude/agents/dev.md` + `.claude/agents/qa.md` + `AI_USAGE.md` + 三份 workOut
- 状态：已完成
- commit：c3bb99b
- 备注：PM 执行；不涉及业务代码；任务卡不设时间项，时间约束见 `CLAUDE.md` 6.1

## T-003 工作记录与中文提交规则

- 日期：2026-11-27
- 版本：流程
- 目标：补充"任务完成后单独提交工作记录"和"提交说明中文"规则
- 状态：已完成
- commit：53dc2ae
- 结果：`CLAUDE.md`、`.claude/agents/dev.md`、`.claude/agents/qa.md` 更新
- 备注：本工作记录由单独日志 commit 提交；日志 commit 自身不再自我引用

## T-004 项目名统一为 repo-inspector

- 日期：2026-11-27
- 版本：V1（命名）
- 目标：统一项目名为 `repo-inspector`；历史 commit message 保留原文
- 状态：已完成
- commit：b754dff
- 结果：更新 `CLAUDE.md`、`.claude/agents`、`app`、`tests`、`REQUIREMENTS.md`、`DESIGN.md`；`make test` → `2 passed`
- 备注：本次只有 PM 参与，dev/qa 日志不补写

## T-005 V1 Step 2 冻结契约

- 日期：2026-11-27
- 版本：V1 核心版
- 目标：落地 `app/core/schemas.py`、`app/fixtures/demo_report.json`、`tests/unit/test_contracts.py`，demo 能通过 `Report.model_validate_json`
- 允许文件：`app/core/__init__.py`、`app/core/schemas.py`、`app/fixtures/demo_report.json`、`tests/unit/test_contracts.py`
- 验收命令：`.venv/bin/pytest tests/unit/test_contracts.py -q`；`make test`；demo `Report.model_validate_json`；`git diff --check`
- 状态：已验收（用户 2026-11-27 确认；同日追加 T-006 微调 demo）
- 结果与证据：
  - `make test` → `13 passed, 1 warning`，退出码 0
  - `pytest tests/unit/test_contracts.py -q` → `11 passed`，退出码 0
  - demo 校验 → `9c4fb46386a18c91012c3c50a4a540854e25c542 49 Grade.D 6 7`，退出码 0；JSON 中 `grade` 为 `"D"`
  - QA 独立复核 PASS：范围仅 4 个新增文件；契约逐项对照 DESIGN 1.3.1–1.3.8 一致；demo 自洽；无完整密钥；无 skip/xfail/改断言
- commit：`9108019 feat(V1): 冻结 Report 契约与 demo 报告`
- 决策 / 用户指令：契约冻结；用户要求 demo 成为脱敏与叙事都自洽的完美示范，追加 T-006
- 关联 dev/qa 记录：`docs/dev-workOut.md` T-005、`docs/qa-workOut.md` T-005

## T-006 demo 报告脱敏与启动叙事修正

- 日期：2026-11-27
- 版本：V1 核心版（Step 2 微调）
- 目标：demo 用户目录统一脱敏；startup 通过理由与 windows=fail 自洽；不改契约/评分/report_id
- 允许文件：`app/fixtures/demo_report.json`、`tests/unit/test_contracts.py`
- 验收命令：`pytest tests/unit/test_contracts.py -q`；`make test`；demo `Report.model_validate_json`；`grep '/home/|/Users/'`；`git diff --check`
- 状态：已验收（用户 2026-11-27 确认）
- 结果与证据：
  - `pytest tests/unit/test_contracts.py -q` → `12 passed`，退出码 0
  - `make test` → `14 passed, 1 warning`，退出码 0
  - demo 校验 → `9c4fb46386a18c91012c3c50a4a540854e25c542 49 Grade.D 6 7`；`report_id`、总分、等级、check/finding 数未变
  - `/home/demo/workspace/demo` → `/home/***/workspace/demo`；finding id `paths-70068d29` → `paths-b8bb8da3`，checks、顶层 findings、scores.deductions 三处同步
  - QA 独立复核 PASS：范围仅 2 个文件；无 schemas/config 变更；新增脱敏回归测试；原有 11 个测试未改断言
- commit：`f5940b0 fix(V1): 修正 demo 报告脱敏与启动叙事`
- 决策 / 用户指令：用户要求立即修正 demo 脱敏，并明确后续所有真实检测器必须严格调用脱敏函数
- 关联 dev/qa 记录：`docs/dev-workOut.md` T-006、`docs/qa-workOut.md` T-006

## T-007 V1 Step 3 报告页 mock

- 日期：2026-11-27（实现）/ 2026-11-28（用户验收）
- 版本：V1 核心版
- 目标：`GET /reports/demo` 读取 demo fixture，用 Jinja2 渲染最终 `Report`；分数卡、四维条、主要风险、六项检测、覆盖率
- 允许文件：`app/main.py`、`app/templates/base.html`、`app/templates/report.html`、`app/templates/partials/_score_card.html`、`app/templates/partials/_risk_list.html`、`app/static/app.css`、`tests/e2e/test_report_page.py`
- 验收命令：`make test`；`pytest tests/e2e/test_report_page.py -q`；`make dev` + curl `/healthz`、`/reports/demo`、`/static/app.css`；`git diff --check`
- 状态：已验收（用户 2026-11-28 确认视觉效果、Tailwind CDN、移动端均正常；虚构仓库链接 404 属预期）
- 结果与证据：
  - `make test` → `18 passed, 1 warning`，退出码 0
  - `pytest tests/e2e/test_report_page.py -q` → `4 passed`，退出码 0
  - HTTP → `/healthz` 200、`/reports/demo` 200（13,534B）、`/static/app.css` 200
  - HTML 含 49/D、四维 50/85/52/20、top 5 + 其余 2（共 7 条）、六个检测块、覆盖率 94%（470/500）、3 条 skipped；`Grade.` 0 次、`&lt;repo-root&gt;` 已转义
  - QA 独立复核 PASS：范围 7 个授权文件；模板只读 `Report`、排序仅在路由、无 `|safe`、无原始 JSON、check 区未强行显示 severity
- commit：`243efde feat(V1): 增加报告页 mock 渲染`
- 决策 / 用户指令：报告页先行；用户已做浏览器视觉验收；Step 4 前停止并等验收
- 关联 dev/qa 记录：`docs/dev-workOut.md` T-007、`docs/qa-workOut.md` T-007

## 过程纠错

- 2026-11-27：PM 未授权启动 Step 2，创建 `app/core/schemas.py` / `app/core/__init__.py`；用户叫停；已删除并回到 `26ba5e6`。详见 `AI_USAGE.md` 记录 2。
