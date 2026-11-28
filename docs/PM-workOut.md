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

## T-008 V1 Step 4 tarball 获取

- 日期：2026-11-28
- 版本：V1 核心版
- 目标：`GitHubTarballSource.fetch`：URL 校验、API/HEAD、codeload 流式下载、`LimitedReader` 受限解压、覆盖率、错误映射
- 允许文件：`app/core/errors.py`、`app/core/security.py`、`app/sources/__init__.py`、`app/sources/base.py`、`app/sources/github_tarball.py`、`tests/unit/test_security.py`、`tests/unit/test_tarball.py`、`tests/unit/test_tarball_bomb.py`
- 验收命令：三组单测；`make test`；真实小仓库冒烟；`git diff --check`
- 状态：已验收（用户 2026-11-28 确认）
- 结果与证据：
  - 初始 `4358e95`：8 文件、1724 insertions；目标测试 `130 passed`，全量 `148 passed`
  - 真实冒烟：`octocat/Hello-World` → sha `7fd1a60b01f91b314f59955a4e4d4e80d8edf11d`、1 文本文件、coverage `1/1/1.0`
  - QA 首轮 FAIL：`max_files` 的 `limit` 未计入 `eligible`（实测 2/2/1.0，应为 3/2/0.667）
  - 修复 `8e243b2`：仅 2 文件、4 insertions/1 deletion；QA 重验 PASS；运行时 `eligible 3 / scanned 2 / ratio 0.667`
  - 安全：`gzip.GzipFile` + `LimitedReader` + `tarfile.open(mode="r:")`；无 `r:gz`/无参 `.read()`/`read(member.size)`/`extractall`；GNU longname/PAX/gzip bomb 测试；仅 github.com；token 只发 API
- commit：`4358e95`（实现）+ `8e243b2`（覆盖率修复）
- 决策 / 用户指令：用户要求开始 Step 4；QA FAIL 后同一 dev 修复；用户随后要求 T-009 与 AI_USAGE 记录
- 关联 dev/qa 记录：`docs/dev-workOut.md` T-008、`docs/qa-workOut.md` T-008

## T-009 total_raw 防御分支回归测试

- 日期：2026-11-28
- 版本：V1
- 目标：为 `total_raw` limit 防御分支补独立回归测试；不改生产代码
- 允许文件：`tests/unit/test_tarball.py`
- 验收命令：`pytest tests/unit/test_tarball.py -q`；`make test`；`git diff --check`
- 状态：已验收（用户 2026-11-28 确认）
- 结果与证据：
  - `242033b`：1 文件、58 insertions/1 deletion；`29 passed`，全量 `149 passed`
  - QA 独立复核 PASS：仅测试文件，新测试用 fake tar 明确标注防御分支，断言 `eligible=1 / scanned=0 / ratio=0.0 / skipped=[one.txt:limit]`
- commit：`242033b`
- 决策 / 用户指令：用户要求补 `total_raw` 限流回归测试，并把 spool.seek 错误补入 `AI_USAGE.md`
- 关联记录：`AI_USAGE.md` 记录 6（单独提交 `011d94b`、`cd00464`）；`docs/dev-workOut.md`/`docs/qa-workOut.md` T-009

## T-010 V1 Step 5 六个基础检测器

- 日期：2026-11-28
- 版本：V1 核心版
- 目标：README / 依赖 / 启动 / Windows / 路径 / 密钥六检测器；只读 snapshot、只产出事实，不评分
- 允许文件：`app/core/security.py`、`app/detectors/` 8 个文件、`tests/unit/` 9 个测试文件
- 验收命令：八组检测器测试；`make test`；`git diff --check`
- 状态：已验收（用户 2026-11-28 确认）
- 结果与证据：
  - `9b2754d`：18 文件、2553 insertions；目标测试 162 passed，全量 219 passed
  - `7bff647`：6 文件、150 insertions/27 deletions；修复单文件上限误停后续文件、`windows.only_start` 重复、`C:/Users` 重复 kind；225 passed
  - `856083b`：1 文件、4 insertions；补 AKID/`/Users/`/`/home/`/`file:///` 1MB 载荷；233 passed
  - `797eadd`：2 文件、30 insertions/5 deletions；覆盖 `C://Users`/`C:///Users`；234 passed
  - QA 独立复核 PASS：范围 18 文件允许；检测器仅 `base.make_finding` 写 `severity=None`/`deduction=0`；无网络/磁盘/执行；规则 ID/tags 对齐 2.5.5；脱敏通过；旧测试未弱化；`C://Users` 修复 PASS
- commit：`9b2754d` + `7bff647` + `856083b` + `797eadd`
- 决策 / 用户指令：用户接受 `.env.example` 继续扫描 + Step 6 medium 降级、不触发 critical 封顶的四条约束；要求补 `C://Users`
- 关联 dev/qa 记录：`docs/dev-workOut.md` T-010、`docs/qa-workOut.md` T-010
- 已知风险：`readme/deps/startup/windows` 未显式使用 200ms/30s 预算；空 README 返回 FAIL+5；`.env.example` 仍走通用 token 扫描；`C:///Users` 无正式测试；`file:///Users` 同时报 user_home+file_uri

## T-011 V1 Step 6 评分 v1

- 日期：2026-11-28
- 版本：V1 核心版
- 目标：评分表映射、四维/总分/等级、critical 封顶、`.env.example` 模板降级、占位符白名单
- 允许文件：`app/scoring/` 3 个文件、`app/detectors/secrets.py`、`tests/unit/test_scoring.py`、`tests/unit/test_secrets.py`
- 验收命令：评分/密钥专项测试；`make test`；`git diff --check`
- 状态：已验收（用户 2026-11-28 确认）
- 结果与证据：
  - `f4d8625`：6 文件、1274 insertions；专项 111 passed，全量 336 passed
  - `092623e`：5 文件、204 insertions/11 deletions；专项 118 passed，全量 343 passed
  - `.env.example` 四条硬约束：仅模板、medium 10、不触发 critical 封顶、提示语逐字；真实 `.env` 仍 critical 80/cap 49
  - 同 token 模板+源码：主位置提升为源码，评分 critical/cap；双模板仍降级
  - 路径低危 docs/test/ci/build 共享 cap 9；source/config/unknown 独立
  - QA 独立复核 PASS：范围仅 6+5 文件；评分公式/等级/平台拒绝/原 findings 不变/稳定性/深拷贝均通过
- commit：`f4d8625` + `092623e`
- 决策 / 用户指令：用户锁定 `.env.example` 四条边界；要求补占位符白名单
- 关联 dev/qa 记录：`docs/dev-workOut.md` T-011、`docs/qa-workOut.md` T-011
- 已知风险：`Deduction.points` 保留每条原始扣分，封顶只作用维度汇总；旧路径测试因需求变更替换（82→91）；未接 pipeline/UI

## T-012 V1 Step 7 任务、API、报告组装

- 日期：2026-11-28
- 版本：V1 核心版
- 目标：URL → 进度 → 报告页；JobRunner/pipeline/内存仓库/HTML+JSON 路由/HTMX
- 允许文件：`app/core/{jobs,pipeline}.py`、`app/api/`、`app/storage/`、`app/main.py`、`base/index/_progress`、`app.js`、6 个测试文件
- 验收命令：pipeline/jobs/storage/progress/e2e 专项；`make test`；`make dev` curl；真实 pipeline 冒烟
- 状态：已验收（用户 2026-11-28 以“继续”确认推进）
- 结果与证据：
  - `a638dc3`：18 文件、2163 insertions；专项 27 passed，全量 370 passed
  - `2f8283d`：2 文件、3 insertions/2 deletions；首页 `hx-swap` 从 innerHTML 修正为 outerHTML，避免重复 id
  - QA PASS：`/healthz` 200、`/` 200（无 `/api/`）、demo 200、不存在任务 200 错误卡片无轮询、非法 API 400 JSON；8000 释放
  - 真实 pipeline：`octocat/Hello-World` → sha `7fd1a60b…`、6 checks、9 findings、54/C、报告保存
- commit：`a638dc3` + `2f8283d`
- 决策 / 用户指令：用户要求“继续”；HTMX 失败停止轮询/成功 HX-Redirect 为硬门禁
- 关联 dev/qa 记录：`docs/dev-workOut.md` T-012、`docs/qa-workOut.md` T-012
- 已知风险（转 Step 8）：`REPORT_NOT_FOUND` 不在 DESIGN 1.5；超时竞态可能报告已保存但 JobState failed；`readme_excerpt` 原样进 Report/JSON API；ThreadPoolExecutor 无 shutdown；`_jobs` 无上限

## T-013 V1 Step 8 错误处理与安全收口

- 日期：2026-11-28
- 版本：V1 核心版
- 目标：错误映射/超时竞态/输出脱敏/资源清理
- 允许文件：`app/api/routes.py`、`app/core/{jobs,pipeline}.py`、`app/storage/memory.py`、5 个测试文件
- 验收命令：错误/安全专项；`make test`；`git diff --check`
- 状态：已验收（用户 2026-11-28 确认）
- 结果与证据：
  - `ccd6f97`：8 文件、828 insertions/20 deletions；专项 58 passed，全量 401 passed
  - `792ad37`：4 文件、182 insertions/12 deletions；并发同 report_id + 标题脱敏；专项 61 passed，全量 404 passed
  - 超时晚到报告删除；并发同 report_id 时成功报告不再被误删（`_succeeded_reports` + 恢复保存）
  - API/HTML 输出副本清空 `readme_excerpt`/`readme_headings`，README notes 过滤；假密钥/用户名不进 JSON/HTML/日志
  - `shutdown` + `atexit`、`max_jobs=200` 终态清理；错误态 HTML 200 无轮询、API 状态码正确、`<script>` 转义
  - QA 独立复核 PASS；`REPORT_NOT_FOUND` 记录为 DESIGN 1.5 之外的 V1 扩展
- commit：`ccd6f97` + `792ad37`
- 决策 / 用户指令：用户确认 Step 8；Step 7 验收通过（用户 2026-11-28 实测 `404 passed`、真实报告 URL、非法 URL 红卡）
- 过程记录：PM 在 Step 8 未验收时提前起草 `README.md`；用户明确授权删除，已删除，工作区恢复干净；Step 9 尚未开始
- 关联 dev/qa 记录：`docs/dev-workOut.md` T-013、`docs/qa-workOut.md` T-013
- 已知风险：`_succeeded_reports` 只增不减；内存 Report 保留 README 原文（输出副本脱敏）；`REPORT_NOT_FOUND` 扩展；`_ensure_report_saved` 异常分支未覆盖

## T-014 V1 Step 9 收尾（新分析入口/README/tag）

- 日期：2026-11-28
- 版本：V1 核心版（最后一步）
- 目标：报告页“新分析”入口；正式 README；AI_USAGE 最终验证；V1 总验收与 tag
- 允许文件：`app/templates/report.html`、`tests/e2e/test_report_page.py`、`README.md`、`AI_USAGE.md`（PM 文档）
- 验收命令：`make test`；报告页链接测试；真实 API 闭环；用户 V1 总验收
- 状态：已验收（用户 2026-11-28 V1 总验收通过；随后因超时暂停后续工作）
- 结果与证据：
  - `1834dcc`：报告页新增“新分析”+“仓库主页”链接；2 文件、16 insertions/1 deletion；`405 passed`
  - `a548c01`：正式 `README.md`（快速开始、检测/评分、安全限制、更新跟踪四问、结构/命令、AI_USAGE 链接）
  - `581e694`：AI_USAGE 最终验证更新（405 passed、真实 API 闭环、未验证项）
  - 最终真实链路：`octocat/Hello-World` → job succeeded → report `49ceb119…`、sha `7fd1a60b…`、54/C、6 checks/9 findings、coverage 1/1/1.0；API README 摘要/标题为空；报告页含“新分析/仓库主页”
  - 最终 `make test` → `405 passed, 1 warning`；工作区干净；8000 已释放
- commit：`1834dcc` + `a548c01` + `581e694`
- tag：`v1.0-core`（V1 完成）
- 决策 / 用户指令：用户确认 V1 总验收通过；因 48h 超时，后续 V1.1/V1.2 暂停；要求 tag、补记、检查收尾、评估 GitHub 部署
- 关联 dev/qa 记录：`docs/dev-workOut.md` T-014；本任务 QA 未参与（UI 小改 + PM 文档），不补写 QA
- 已知边界：报告仅进程内、无历史/导出；仅 Linux/CI；V1.1/V1.2 未做；`REPORT_NOT_FOUND` 为 V1 扩展

## 过程纠错

- 2026-11-27：PM 未授权启动 Step 2，创建 `app/core/schemas.py` / `app/core/__init__.py`；用户叫停；已删除并回到 `26ba5e6`。详见 `AI_USAGE.md` 记录 2。
