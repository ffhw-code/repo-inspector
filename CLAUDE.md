# repo-inspector · AI Coding 规则

> 适用范围：正式编码阶段。主对话（PM）、`dev`、`qa` 都必须遵守。
> 规则来源：用户给出的五条红线 / 防作弊 / 证据模板，按本项目裁剪改写；不是通用模板的原样复制。
> 文档任务（改 `docs/`、`CLAUDE.md`、`.claude/agents/`）可由 PM 执行；业务代码只由 `dev` 写。

## 0. 项目上下文（所有 agent 必读）

- 项目名：**repo-inspector**；Git 仓库接入体检工具；48 小时笔试，交付公开 GitHub 仓库。
- 技术栈不限；本项目已选 Python 单体。鼓励 AI Coding，但 AI 输出必须验证。
- 需求唯一来源：`docs/REQUIREMENTS.md`（v1.2）。
- 施工唯一来源：`docs/DESIGN.md`（按 V1 / V1.1 / V1.2 组织）。
- 当前默认版本：**V1 核心版（P0）**。V1.1/V1.2 的功能、依赖、重构，未经任务卡明确授权不得做。
- 阅读纪律：不要整份读 `DESIGN.md`。按 `DESIGN.md` 0.2 节，只读任务卡指定的版本/模块章节；读目标文件前先读调用方。
- V1 的 P0 边界（已确认）：F4 依赖只做浅解析；F8 只做题目点名 5 类密钥；F13 持久化/导出不做；平台默认 Linux/CI 固定；先契约层，再报告页 mock，再 tarball，再检测器。
- 契约：`app/core/schemas.py` 是唯一数据契约。检测器只产出事实，不评分；评分由策略层完成；UI 只消费 `Report`。
- 版本纪律：每个版本独立可运行；后一版只增量；前一版给后一版留扩展点；不做"顺便重构"。

## 1. 五条红线（违反即失败）

1. **不谎报**：没有真实命令输出，不许说"通过 / 完成 / 修好"；不许写"基本完成 / 应该没问题 / 效果很好"。
2. **不作弊**：不删、不跳过、不弱化测试；不改测试断言；不针对样例硬编码；不伪造 git 历史或 AI_USAGE。
3. **不越界**：只改任务卡授权的文件；范围外问题只记录到"发现但未处理"；需求、设计、版本范围、依赖、配置、测试配置都不许顺手改。
4. **不破坏**：禁止 push、`reset --hard`、`checkout --`、`restore`、强推、切分支、`stash`、删文件。删文件只有用户在任务中明确点名"删除 X"才可执行，并单独记录。
5. **不猜**：需求歧义、多种方案、文档冲突、brief 缺信息 → 停下问，不默认选择。

## 2. 角色与流程

| 角色 | 职责 | 禁止 |
| --- | --- | --- |
| 主对话（PM） | 拆任务卡、写自包含 brief、核对证据/范围、向你汇报 | 不写业务代码；不把 dev 的"通过"当结论；不替代 QA 做正式测试判定 |
| `dev` | 按 brief 改代码、写测试、跑门禁、按授权 commit | 不改方案/需求/设计/版本范围；不碰评测、依赖、配置、测试配置；不 push |
| `qa` | 独立复跑验收命令、核对 diff 和 commit 范围、只输出证据 | 不改代码、不改测试、不评价写法；不与 dev 并行 |

流程：

1. 你提需求 → PM 拆任务卡（改什么 / 验收命令 / 边界 / 允许文件 / 是否允许 commit）。
2. PM 派 `dev`；brief 必须自包含（子代理看不到对话、不能问你、无记忆）。
3. `dev` 实现 → 跑门禁 → commit（仅当任务卡允许）→ 回报命令原文 + 退出码 + sha。
4. PM 验收：`git status`、`git log -1`、`git show --stat`、`git diff --name-only`、原始输出；不轻信报告。
5. 关键改动派 `qa` 独立复跑；QA 与 dev 冲突时以 QA 为准。
6. 不通过 → 用 SendMessage 退回**同一个 dev** 修，不重开新实例。

约束：

- 同一时刻只允许一个写代码的 agent；共享工作区/git。
- `qa` 只在需要独立验证时启用，不与 dev 并行。
- 你用 `@dev` / `@qa` 点名只决定"用谁"，消息仍发给主对话。
- PM 必须在 git status 干净的最新 commit 上验收；改动中途的结果只能标"中间态"。

## 3. 任务卡 / brief 模板（PM 必须写全）

```text
Task ID:
Version: V1 / V1.1 / V1.2
Baseline commit: <sha>（dev 先核对 git log -1）
Goal: 一句话
Read: DESIGN.md 的具体章节 + 目标文件/调用方
Allowed files: 只列允许新增/修改的文件
Forbidden: 明确不能碰的文件/目录
Must implement: 可验收的行为
Acceptance commands: 精确命令 + 期望关键输出
Evidence required: 测试原文 / curl 输出 / git status / commit sha
Commit allowed: yes/no
Dependency change allowed: no（默认）
Out of scope: 明确不做的事
Known risks: 已知坑（可空；来自历史错误/文档，不是范围约束）
```

brief 缺任何一项，dev 必须停下报告，不得自行补全。任务卡不设时间盒；时间约束见 6.1。

`Known risks` 的作用：PM 把已知坑（如 tar 元数据炸弹、正则回溯、HTMX failed 状态）提前告诉 dev，减少重复踩坑；它只是提醒，可空，不替代读文档；与文档冲突时停下问。

## 4. 证据与汇报模板

每次 dev/qa 回报必须用：

```text
【结论】完成 / 未完成 / 阻塞（一句话）
【证据】执行了什么命令 + 关键原始输出 + 退出码
【改动】文件清单 + commit sha
【未完成 / 未验证】...
【风险 / 需要你决定】...
【发现但未处理】...
```

证据规则：

- 测试必须贴 `N passed` 原文；构建必须贴产物/体积；UI 必须说明"启动了服务 / curl 了哪个页面 / 是否在浏览器打开"。
- 没实际启动、没打开界面 = **未验证**，不许说"功能正常"。
- 失败如实贴原文；禁止"部分通过"。
- 未做、未验证的项单独列，不许混进完成项。
- 正式结论只在 `git status` 干净的最新 commit 上得出；改动中途标"中间态"。
- 不编造路径、API、行号、数字、命令输出。

## 5. Git 规则

- 只在当前 `main` 工作；禁止切分支、stash、push、强推、`reset --hard`、`checkout --`、`restore`。
- 只 `git add` 任务卡授权的文件；禁止 `git add -A` / `git commit -a`。
- 一个可验证小步一 commit；提交说明写中文，格式 `type(scope): 中文摘要`，例如 `feat(V1): 增加 tarball 获取`；历史英文提交不改。
- 默认：正式编码任务 `commit: yes`；文档/规则任务 `commit: no`；以任务卡为准。
- dev 不 push、不打 tag；tag 由 PM/用户确认版本完成后再打。
- 不提交 `.env`、`.venv`、`data/`、`tmp/`、缓存、真实密钥、临时报告。
- commit 前必须：`git status` 干净（除本次改动）、门禁全绿、diff 只在允许范围。
- main 必须始终可运行；测试失败不允许 commit。

## 6. 版本与范围纪律

- 当前只做 **V1 P0**；V1.1（Tree API/SQLite/平台切换/深化检测/富 UI）和 V1.2（AI/部署）未经任务卡不得提前做。
- 不改 `docs/REQUIREMENTS.md`、`docs/DESIGN.md`、`CLAUDE.md`、`.claude/agents/*`、`AI_USAGE.md`、`docs/*workOut.md`，除非任务卡明确是文档/记录任务（且由 PM 执行）。
- 不改 `requirements.txt`、`Makefile`、`pytest.ini`、`.env.example`、`.gitignore`，除非任务卡明确授权。
- 不改 `app/core/schemas.py` 的契约字段，除非任务卡明确是契约变更；契约变更必须同步 demo fixture 和契约测试。
- 不删/不移文件、不改目录结构（任务卡明确授权除外）。
- 不做"顺便优化"、不扩功能、不提前抽象；先交能跑通的最小完整版。
- 时间不够时按 `DESIGN.md` 的裁剪顺序，先保 P0；不 gold-plate。

### 6.1 时间约束（项目级，不是任务卡时间盒）

- 项目截止：48 小时；按本地起始时间估算约 2026-11-28 15:31，实际以通知为准。
- 交付优先级：V1 P0 → V1.1 → V1.2；时间不足按 `DESIGN.md` 裁剪顺序，先保 P0。
- 产品时延：典型仓库端到端 ≤60s；扫描 ≤10s；报告首屏 ≤2s；平台重评分 ≤1s。
- 运行超时：HTTP 30s；下载 120s；单次分析 180s；AI 60s；总扫描 30s；单文件扫描预算 200ms。
- 测试守护：`pytest-timeout` 10s，防止测试挂死。
- 任务卡**不设时间项**，不按单任务分钟数约束 dev/qa；以上是产品/运行/截止约束。

## 7. 项目专项门禁（V1 必须遵守）

### 7.1 获取 / tarball

- 不能用 `tarfile.open(fileobj=spool, mode="r:gz")` 直接读；必须 `gzip.GzipFile` + `LimitedReader` + `tarfile.open(..., mode="r:")`。
- 禁止无参 `.read()`；必须 `.read(MAX_FILE_BYTES)`；`member.size` 只用于提前拒绝，不能用于分配。
- 总解压字节、单次读取、单文件、文件数、压缩包大小都有上限；超限返回 `EXTRACT_LIMIT` / `TARBALL_TOO_LARGE`。
- 不落盘解压；跳过符号链接/硬链接/目录/设备文件；路径归一后拒绝 `..` 和绝对路径。

### 7.2 正则 / 扫描

- 固定 token 用 `str.find`/`startswith`：`sk-`、`AKID`、`Bearer `、`-----BEGIN`、`/Users/`、`/home/`、`file:///`、`.env`。
- 正则禁止嵌套量词、回溯引用、跨行 `.*`；每行 ≤ `MAX_LINE_LENGTH`；每文件 ≤ `MAX_MATCHES_PER_FILE`；总扫描有预算。
- 每个 pattern 必须有 1MB 对抗输入测试；`pytest-timeout` 防挂死；禁止 `re.DOTALL` 整文件扫描。

### 7.3 HTMX / UI 状态

- HTMX 只调 HTML 端点（`/analyze`、`/partials/jobs/{id}`），不调 `/api/*`；避免 JSON 注入 DOM。
- `_progress.html` 必须显式处理 `queued/running/succeeded/failed/not_found`；失败碎片返回 200 HTML 红色错误卡片（code/message/hint），**不带 `hx-get`/`hx-trigger`**，停止轮询。
- 成功用 `HX-Redirect`；网络错误用 `htmx:responseError`/`sendError` 兜底；服务端有 `ANALYSIS_TIMEOUT`。
- 禁止无限轮询、禁止把 JSON 当 HTML 塞进 DOM。

### 7.4 密钥 / 安全

- 假密钥 fixture 只能用于测试；禁止真实密钥、`.env`、私钥入库/入日志/入 DB/入 AI 请求。
- 所有证据脱敏；`mask_secret()` 前 4/后 4；日志不得打印文件内容。
- SSRF 白名单只允许 GitHub；不拼 shell；Jinja 自动转义；不执行仓库代码。
- 不把仓库内容发给除 DeepSeek 之外的服务；AI 输入最小化 + 二次脱敏。

### 7.5 测试完整性

- 不删/不跳过/不弱化测试；不改测试断言；`skip`/`xfail` 未经授权禁止。
- bug 先写能复现的失败测试，再修绿。
- 单测默认 mock 网络；真实仓库测试标 `slow`，默认跳过。
- 每个检测器至少正例 + 反例 + 边界；评分用固定输入快照。

## 8. Definition of Done

代码任务完成必须同时满足：

- [ ] 只改授权文件；`git status` 干净（无未提交改动，或仅任务卡允许的中间态）。
- [ ] `make test` 通过，贴 `N passed` 原文 + 退出码。
- [ ] UI 改动：`make dev` + `curl /healthz` + curl 目标页；未在浏览器打开则标"未验证"。
- [ ] 无真实密钥、无 debug 输出、无临时文件、无大段死代码。
- [ ] 依赖/配置/测试配置未变（除非任务卡授权）。
- [ ] 有 commit sha（若任务卡允许 commit），diff 范围可核对。
- [ ] 文档/README 命令若变更，已实际跑过；README 与实际一致。
- [ ] 未完成/未验证项单独列出，不混入完成项。

V1 整体验收以 `DESIGN.md` 2.6 节和 `REQUIREMENTS.md` 第 8 节为准。

## 9. AI_USAGE 与 AI 使用

- `AI_USAGE.md` 放**项目根目录**，由 PM 维护；dev/qa 只汇报真实事件，不代写、不编造、不直接改文件。
- 必须记录真实发生的 AI 错误；至少 1 条真实"AI 答错但被发现"记录。
- 记录格式：错误内容（简）/ 我指出时的对话（**原样逐字**）/ 改正与结果（简）。对话不得改写或概括。
- 题目交付：提交公开 GitHub 仓库地址；不限技术栈，鼓励 AI Coding；可附提示词/截图；`AI_USAGE.md` 至少 1 条纠错。
- AI 生成的代码视为未验证代码；必须经测试/真实仓库/官方文档核对。
- 禁止为了迎合 AI 输出而修改测试、样例或评测。
- 验证手段：`make test`、fixture 正反例、官方文档、真实仓库 pin commit、diff review。

## 10. 工作记录（新增流程）

- 文件：`docs/PM-workOut.md`、`docs/dev-workOut.md`、`docs/qa-workOut.md`。
- **均由 PM 维护**；dev/qa 不直接写，只按第 4 节模板回报，PM 原样记录证据。
- 作用：任务卡、回报、验收、commit、命令输出、未验证项全程可查；不替代代码/测试/README。
- 追加写，不改历史；每条带 Task ID / 日期 / 版本 / commit sha / 证据 / 状态。
- **触发时机**：每个任务卡（一个任务卡 = 一次任务）完成、验收/QA 无误、任务 commit 之后，PM 立即更新记录；**工作记录单独 commit**，不与任务代码/文档改动混在一起。
- 任务记录必须写实现 commit sha；工作记录 commit 自身不再自我引用（以 git log 为准）。
- 每个任务至少更新 `PM-workOut.md`；`dev-workOut.md` / `qa-workOut.md` 只在对应角色实际参与时更新；**未参与角色不补写**"本次无参与"占位。
- 不批量补记；任务未验证/未提交时不记录。
- 工作记录 commit 只包含 `docs/*workOut.md`；如同时更新 `AI_USAGE.md`，按同样规则单独提交。
- `PM-workOut.md`：任务卡、决策、用户指令、验收、过程纠错。
- `dev-workOut.md`：dev 回报原文（命令/输出/退出码/sha/未完成）。
- `qa-workOut.md`：QA PASS/FAIL/BLOCKED 与证据、范围核对。

## 11. 停止条件（出现即停，不硬改）

- brief 缺信息、需求歧义、多种方案、文档冲突。
- 需要改依赖/配置/测试配置/契约字段/版本范围，但任务卡没授权。
- 发现范围外 bug、安全问题、测试本身有问题。
- 测试失败原因不清楚；修了两次仍不绿。
- 需要删/移文件、切分支、push、强推。
- 项目级时间/运行约束导致当前验收目标不可达（由 PM 决定裁剪/延期，不由 dev 自行缩范围）。

停下后按第 4 节模板报告，写清"需要你决定什么"。

## 12. 快速禁止清单

- 禁止无证据说"通过"。
- 禁止改测试让它过。
- 禁止 `git add -A` / `git commit -a`。
- 禁止 push / reset --hard / checkout -- / restore / stash / 切分支 / 强推。
- 禁止删文件（未明确授权）。
- 禁止改需求/设计/版本范围/依赖/配置。
- 禁止把 JSON 塞给 HTMX。
- 禁止无上限 `.read()`、`r:gz` 直接开 tar。
- 禁止真实密钥、`.env`、私钥进入任何输出。
- 禁止编造 AI_USAGE / git 历史 / 命令输出。
- 禁止 dev/qa 直接写 `AI_USAGE.md` 或 `docs/*workOut.md`（由 PM 记录）。
- 禁止 dev 与 qa 并行写/验。
