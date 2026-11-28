# AI_USAGE

> 维护人：PM。位置：项目根目录。记录真实 AI 使用、验证与纠错；dev/qa 只向 PM 汇报，不直接改本文件。
> 最后更新：2026-11-28

## 1. 使用的 AI 工具

- **Claude Code**（本会话；运行环境标注底层模型 `deepseek-flash[1m]`）：需求/设计/规则/脚手架/契约/测试辅助。
- **DeepSeek API**：产品内 AI 接入建议（V1.2 计划；尚未接入）。
- 其他工具：暂无。

## 2. 验证方法

- `make install`：成功创建 `.venv` 并安装锁定依赖。
- `make test`：V1 收尾 `405 passed`，退出码 0（契约 + tarball/炸弹 + 六检测器 + 评分 + 任务/API + HTMX + 错误/脱敏）。
- `make dev` + `curl http://127.0.0.1:8000/healthz`：HTTP 200，`{"status":"ok","version":"1.0.0"}`。
- `/reports/demo`：HTTP 200，13,534B HTML；用户已在浏览器确认分数卡、四维条、风险列表、Tailwind CDN、移动端断点正常。
- 真实 API 闭环：`POST /api/analyze` → `octocat/Hello-World` → job succeeded → report `49ceb119…`，sha `7fd1a60b…`，54/C，6 checks/9 findings；API 的 README 摘要/标题为空，报告页含“新分析/仓库主页”。
- CPython 3.13 `tarfile.py` 源码核对：`_proc_gnulong` / `_proc_pax` 的 `read(self._block(self.size))` 路径。
- 用户逐条 review 需求/设计/规则；发现的问题见下方记录。
- **未验证**：大仓库压力测试、V1.2 AI/线上部署（未实现）。

## 3. AI 纠错记录（真实发生）

> 格式：错误内容（简）/ 我指出时的对话（原文逐字）/ 改正与结果（简）。

### 记录 1：需求文档混入设计与实现

- **错误内容（简）**：把技术栈、架构、评分细则、里程碑混进需求文档，篇幅过长。
- **我指出时的对话（原文）**：
  > 需求文档内容过多，且参杂了设计等。需求文档主要记录需求、方向和强调必须做的内容，除去不属于需求文档的内容。
- **改正与结果（简）**：拆成 `REQUIREMENTS.md` + `DESIGN.md`；需求压到约 300 行，设计改为按 V1/V1.1/V1.2 组织的施工手册。

### 记录 2：未授权启动 Step 2

- **错误内容（简）**：用户只说明远程已推送，PM 误判为允许开始 Step 2，创建了 `app/core/schemas.py` 和 `app/core/__init__.py`。
- **我指出时的对话（原文）**：
  > 你刚刚做了什么，我让你进行下一步了吗？
- **改正与结果（简）**：删除这两个文件，回到 Step 1 的 `26ba5e6`；工作区干净，未提交/未推送。

### 记录 3：HTMX 轮询未处理 failed

- **错误内容（简）**：设计让 HTMX 轮询 `/api/jobs/{id}`，未定义 failed 分支，可能无限转圈或把 JSON 注入 DOM。
- **我指出时的对话（原文）**：
  > 注意：文档要求用 HTMX 轮询进度。如果后台任务失败（比如 GitHub 限流 403），HTMX 请求返回的 JobState 是 failed。如果前端没处理好，页面可能会一直转圈或者吐出原始的 JSON。
  >
  > 对策：在 _progress.html 模板中，必须显式判断 job.status == 'failed'，并渲染出一个带有红色警告样式的 HTML 碎片（包含错误码和提示），替换掉轮询的 DOM。
- **改正与结果（简）**：拆分 HTML 端点与 JSON API；`_progress.html` 显式处理 `failed`/`ANALYSIS_TIMEOUT`/`not_found`，失败碎片不带 `hx-trigger`；成功 `HX-Redirect`；补测试计划。

### 记录 4：tarfile 元数据 / 解压炸弹

- **错误内容（简）**：原设计用 `tarfile.open(mode="r:gz")` + `member.size` 检查，未防 GNU longname/PAX 在进入 member 循环前的无界 `read(size)`。
- **我指出时的对话（原文）**：
  > 注意：虽然你用了流式下载，但 tarfile.open(fileobj=spool, mode="r:gz") 在解压时，如果是遭遇“解压炸弹”（一个极小的压缩包解压出 10GB 的单个文件），Python 依然可能崩溃。
  >
  > 对策：必须确保代码严格按照文档里的 member.size > MAX_FILE_BYTES 进行前置判断。读取 tf.extractfile(member).read(MAX_FILE_BYTES) 时，绝对不能用 .read() 不传参，必须传上限截断。
  >
  > 会有这个隐患吗？
- **改正与结果（简）**：查 CPython `tarfile.py` 确认元数据/跳过路径；设计改为 `gzip.GzipFile` + `LimitedReader` + `tarfile.open(mode="r:")`，限制总解压/单次读取/单文件/文件数；补 bomb 测试计划。

### 记录 5：正则灾难性回溯

- **错误内容（简）**：设计未明确禁止复杂正则/灾难性回溯，也未给行长、匹配数、扫描时间设硬上限。
- **我指出时的对话（原文）**：
  > 注意：在 paths.py 和 secrets.py 中，AI 可能会给你写出极其复杂的正则，甚至包含灾难性回溯（Catastrophic Backtracking），这会让扫描一个 1MB 的文件卡死 10 秒钟。
  >
  > 对策：让 AI 写正则时，尽量使用最简单的字符匹配（如 str.find() 或简单的 re.search()），并加上严格的超时控制或长度限制。
- **改正与结果（简）**：设计加入 `str.find` 优先、禁止嵌套量词/回溯引用/跨行 `.*`、行长/匹配数/扫描预算、1MB 对抗输入测试；V1.1/线上再加硬超时/子进程。

### 记录 6：解压前遗漏 spool.seek(0)

- **错误内容（简）**：`_extract_tarball` 初版没有在 `gzip.GzipFile`/`tarfile` 读取前执行 `spool.seek(0)`，tarfile 读到空流，正常解压测试失败。
- **发现方式 / 我指出时的对话（原文）**：该错误不是用户直接指出，而是 dev 新增的 GBK/正常解压测试复现；dev 回报原文：“实现初版 `_extract_tarball` 遗漏解压前 `spool.seek(0)`，导致 tarfile 读到空文件；新增的 GBK/正常解压测试复现后已修复并全绿。”用户随后要求补入本记录：“新增一次任务：total_raw limit 分支已修复单独回归测试、实现初版 _extract_tarball 漏了 spool.seek(0)，新增测试读到空 tar 失败后修复，补入 AI_USAGE.md。”
- **改正与结果（简）**：在 `_extract_tarball` 读取前补 `spool.seek(0)`；正常 tar/GBK/真实小仓库冒烟均通过；T-008 最终 `130 passed`，全量 `148 passed`。

## 4. 未验证 / 待补

- 大仓库压力测试（接近 80MB tarball / 200MB 解压）。
- V1.1 持久化/平台切换/历史，V1.2 DeepSeek AI 与线上部署（未实现）。
- `total_raw` 分支为防御性测试（fake tar），真实 tarfile 不产生“超过声明大小”的行为。
- 浏览器截图/演示录屏尚未整理进仓库。
- 后续开发中新发生的 AI 纠错记录。
