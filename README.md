# repo-inspector

**在把别人的仓库接进自己的环境之前，先做一次 60 秒的体检。**

repo-inspector 是一个 GitHub 公开仓库接入体检工具：输入仓库地址，自动检查 README、依赖清单、启动脚本、Windows 专用脚本、硬编码路径与密钥风险，给出 0–100 接入就绪度评分、四维分、主要风险清单和可定位证据。

> 静态扫描，不执行仓库代码，不构成完整安全审计。

---

## 1. 快速开始

环境要求：Python 3.11+（本项目在 Python 3.13 上开发），无需 git 二进制，现代浏览器。

```bash
make install
make dev
```

打开 <http://127.0.0.1:8000/>：

1. 粘贴公开 GitHub 仓库地址，例如 `https://github.com/octocat/Hello-World`。
2. 目标平台 V1 固定为 Linux/CI。
3. 点击“开始体检”，等待进度完成，自动跳转报告页。
4. 报告页点击“新分析”返回首页，可继续分析其他仓库，服务无需重启。

示例报告（内置 mock，不访问网络）：<http://127.0.0.1:8000/reports/demo>

可选：在 `.env` 中配置 `GITHUB_TOKEN` 提高 GitHub API 限额；参考 `.env.example`。不要提交 `.env`。

### API

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/analyze` | HTML 表单：提交分析，返回进度碎片 |
| GET | `/partials/jobs/{job_id}` | HTMX 进度碎片 |
| POST | `/api/analyze` | JSON：`{url, target_platform?}` → 202 `{job_id}` |
| GET | `/api/jobs/{job_id}` | JSON `JobState` |
| GET | `/api/reports/{report_id}` | JSON `Report`（不输出 README 原文摘要/标题） |
| GET | `/reports/{report_id}` | HTML 报告页 |
| GET | `/reports/demo` | mock 示例报告 |
| GET | `/healthz` | 健康检查 |

---

## 2. 检测与评分

### 六项检测

| 检测 | 内容 |
| --- | --- |
| README 完整度 | 识别根目录/`docs/` README，检查简介、安装、使用、配置、License、示例章节 |
| 依赖清单 | 识别 Node/Python/Go 等主清单与 lockfile，解析 `package.json` scripts；V1 只做浅解析 |
| 启动脚本 | 从 manifest scripts、Makefile、compose、Procfile、shell、README 代码块提取运行/安装/环境变量证据 |
| Windows 脚本 | 枚举 `.bat/.cmd/.ps1/.vbs`，推断用途，检查跨平台替代；不执行脚本 |
| 硬编码路径 | Windows 盘符、UNC、`/Users/`、`/home/`、`file:///`；排除 URL、CI 白名单与占位符 |
| 密钥与敏感信息 | `sk-`、腾讯云 `AKID`、Bearer、PEM 头、`.env` 入库；证据脱敏，`.env.example` 不做 committed 误报 |

### 评分

| 维度 | 权重 |
| --- | --- |
| 文档就绪 | 20 |
| 可构建可运行 | 30 |
| 可移植性 | 20 |
| 安全合规 | 30 |

- 维度分 = `max(0, 100 - min(100, 该维度扣分总和))`。
- 总分 = `round(0.20*docs + 0.30*build + 0.20*portability + 0.30*security)`。
- 等级：85–100 A，70–84 B，50–69 C，0–49 D。
- 任一 critical 安全发现（真实 `.env` 入库、P0 密钥模式等）总分封顶 49。
- **`.env.example` / `.env.sample` / `.env.template` 中的 `secrets.pattern` 只降级为 medium（扣 10），不触发 critical 封顶**；真实 `.env`/`.env.local`/`.env.production` 仍按 critical 处理。
- 每条扣分写入 `ScoreBreakdown.deductions`；同一输入同一版本结果稳定。

### 报告

报告包含：分数/等级、四维条形、主要风险 Top 5、全部发现、六项检测结果、覆盖率与跳过原因、commit/分支/分析时间/目标平台/分析器与策略版本。所有证据脱敏；报告页不展示 README 原文摘要，API 也不输出原文摘要/标题。

---

## 3. 安全与限制

- **SSRF**：只允许 `github.com`；拒绝 IP、内网、非 http(s)、userinfo/非默认端口；非法 URL 不发起请求。
- **tarball**：GitHub codeload 流式下载，不 clone、不落盘解压；`gzip.GzipFile` + `LimitedReader` + `tarfile.open(mode="r:")`；压缩/解压/单文件/文件数/文本总量/单次读取均有上限；跳过目录、符号链接、硬链接、设备文件与危险路径；GNU longname/PAX/gzip 炸弹在分配前失败。
- **不执行仓库代码**；不拼 shell；只读文本。
- **密钥**：检测证据只显示脱敏值（前 4/后 4）；`.env` 只列键名；日志/JSON/UI 不输出完整密钥；README 摘要/标题不通过 API/HTML 输出。
- **XSS**：Jinja 自动转义；模板不使用 `|safe`；HTMX 不消费 JSON。
- **HTMX**：只调 HTML 端点；失败/超时/不存在停止轮询并显示错误卡片；成功 `HX-Redirect`；网络错误由 `app.js` 兜底。

V1 限制：

- 只分析公开 GitHub 仓库；不支持私有仓库/登录/多租户。
- 默认目标平台 Linux/CI；平台切换属 V1.1。
- 报告保存在进程内，服务重启即丢失；无历史/导出；持久化属 V1.1。
- 依赖只做 P0 浅解析；Tree API、AI 建议、历史扫描、线上部署不在 V1。
- 不构成完整安全审计；未发现风险不等于安全。

---

## 4. 更新跟踪设计（V1 现状 + V1.1 计划）

### V1 已实现

- 报告记录 `base_commit.sha/short_sha/url`、`repo.default_branch`、`analyzed_at`、`analyzer_version`、`policy_version` 与 `target_platform`，报告页和 JSON 都可核对。
- 报告只保存在进程内；服务重启即丢失，无历史/导出；同一仓库需要再次分析时，用户从报告页点“新分析”回首页重新提交。
- V1 **不主动检查 HEAD**，也没有 stale 提示；分析失败/限流只返回明确错误码与提示，不出分。
- 同一输入、同一分析器版本结果稳定；`report_id` 由 `(owner, name, commit, analyzer_version)` 决定，平台不参与。

### V1.1 更新检查设计（尚未实现）

1. **怎么发现更新**
   - 调用 `GET /repos/{owner}/{repo}/commits/{default_branch}` 获取最新 SHA（1 次请求）；API 不可用时可用 `git ls-remote` 兜底，不 clone。
   - 与已保存报告的 `base_commit.sha` 比较：
     - 相同 → `up_to_date`，直接返回已缓存报告，不重新扫描。
     - 不同 → `updated`，返回 `old_sha/new_sha`，UI 显示“可重新分析”按钮；是否重扫由用户触发。
     - 检查失败/限流 → `unknown`，保留旧报告并显示 stale 标记，记录 `last_checked_at`，不把“没检查到”当成“没更新”。
   - 记录 `last_checked_at`；定时检查/Webhook 属 P2，不在 V1.1。

2. **怎么避免全量重算**
   - SQLite 按 `(repo, commit, analyzer_version)` 持久化报告；同一 commit + 同一分析器版本直接读缓存。
   - commit 变化才需要重新获取/扫描；平台切换只重评分，不重新获取/扫描。
   - 同一 commit、不同分析器版本视为不同 revision（`report_id` 已包含 `ANALYZER_VERSION`）；`policy_version` 单独记录，调参不改历史报告。
   - 不做 Git 历史/增量 AST 全量重算；增量设计仅作为 P2 文档，不在 V1/V1.1 实现。

3. **报告如何标注 commit**
   - `Report.base_commit`（sha/short_sha/url）、`analyzed_at`、`analyzer_version`、`policy_version`、`target_platform`、`coverage` 同时进入报告头与 JSON。
   - 报告按 commit 不可变保存；重新分析产生新的报告记录，不覆盖旧 commit 的历史。
   - `report_id` 不含平台：同一份报告可按平台重评分，而不是复制报告。

4. **失败/限流怎么兜底**
   - 更新检查失败返回 `unknown` + `error` + `last_checked_at`，保留旧报告并显示 stale banner，而不是清空或谎报“最新”。
   - GitHub 限流建议配置 `GITHUB_TOKEN`；错误提示包含可操作建议；检查失败不阻塞查看旧报告。
   - 分析本身失败不出分，只显示错误码/文案，避免把“没扫到”当成“没问题”。

### 计划中的检查结果形状

```json
{"status": "up_to_date", "report_id": "..."}
{"status": "updated", "old_sha": "...", "new_sha": "..."}
{"status": "unknown", "error": {"code": "RATE_LIMITED"}, "last_checked_at": "..."}
```

V1.1 测试计划：mock GitHub API 的相同/不同/403 三种结果；UI 验证 up-to-date/updated/stale banner；持久化后重启仍能 `get`。

> 上述 V1.1 更新检查/持久化/历史页/导出均**未在 V1 实现**；V1 交付以当前报告 + “新分析”重新提交为准。

---

## 5. 项目结构与开发

```text
app/
├── main.py                 # FastAPI 入口
├── api/routes.py           # HTML + JSON 路由
├── core/
│   ├── schemas.py          # 唯一数据契约
│   ├── pipeline.py         # 获取→检测→评分→Report
│   ├── jobs.py             # 内存 JobRunner
│   ├── security.py         # URL/路径/脱敏
│   └── errors.py
├── sources/                # GitHub tarball 获取与受限解压
├── detectors/              # 六个检测器
├── scoring/                # Linux/CI 评分策略
├── storage/                # 内存报告仓库
├── templates/              # Jinja2 + HTMX
├── static/                 # app.css / app.js
└── fixtures/demo_report.json
tests/
├── unit/
└── e2e/
```

常用命令：

```bash
make install   # 创建 .venv 并安装锁定依赖
make test      # pytest（默认 mock 网络）
make dev       # uvicorn --reload，http://127.0.0.1:8000
make clean     # 删除 .venv / 缓存
```

配置见 `.env.example`：仓库/压缩包/解压/文件数/单文件/文本总量/扫描预算/Job workers/HTTP 超时等；V1.1/V1.2 配置项为后续预留。

测试覆盖：契约、tarball/炸弹/路径/URL、六检测器正反例与 1MB 对抗输入、评分/`.env.example` 降级、JobRunner/存储/HTMX 状态、API 错误态与脱敏、demo/真实 pipeline 冒烟。

---

## 6. 文档与 AI 使用

- 需求：`docs/REQUIREMENTS.md`
- 设计与施工手册：`docs/DESIGN.md`
- AI 使用记录（工具、验证方法、真实纠错）：[`AI_USAGE.md`](AI_USAGE.md)
- 工作记录：`docs/PM-workOut.md`、`docs/dev-workOut.md`、`docs/qa-workOut.md`

本项目使用 Claude Code/AI 辅助开发，AI 生成代码均经测试、真实小仓库冒烟和用户 review；AI 错误记录见 `AI_USAGE.md`。
