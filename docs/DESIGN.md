# repo-inspector · 详细设计 / 施工手册

| 项目 | 内容 |
| --- | --- |
| 版本 | v1.0（对应需求 `REQUIREMENTS.md` v1.2） |
| 日期 | 2026-11-27 |
| 状态 | 可施工 |
| 文档性质 | 详细设计 + 施工手册；需求以 `REQUIREMENTS.md` 为准 |
| 项目名 | repo-inspector |
| 组织方式 | V1 → V1.1 → V1.2；后一版只写增量，不重复前一版 |

---

## 0. 如何使用本手册

### 0.1 两份文档的分工

- `REQUIREMENTS.md`：做什么、为什么、优先级、交付清单、验收标准。
- 本文：怎么做、按什么顺序做、文件放哪、接口长什么样、每步怎么验收。

### 0.2 阅读规则（给 AI）

不要一次性把全文塞进上下文。按以下单元读取：

| 任务 | 必读章节 |
| --- | --- |
| V1 开工 | 第 1 章（公共基础）+ 第 2 章（V1） |
| V1.1 开工 | 第 1 章 + 第 3 章（V1.1），不需要重读 V1 检测规则 |
| V1.2 开工 | 第 1 章 + 第 4 章（V1.2） |
| 写某个检测器 | 第 1.3 契约 + 对应版本检测器小节 + 附录 C fixture |
| 写 UI | 第 1.3 契约 + 对应版本 UI 小节 + 附录 A 报告示例 |

### 0.3 版本纪律

1. **每个版本独立可运行**：V1 不依赖 V1.1；V1.1 不依赖 V1.2；V1.2 失败可退回 V1.1。
2. **后一版只增量**：不重写 V1 的契约和模块；V1.1/V1.2 以"新增/覆盖"方式描述。
3. **前一版留扩展点**：每章末尾有"给下一版的扩展点"，V1 实现时不要提前做，但必须留出接口。
4. **任意时刻可交付**：每完成一个版本打 tag：`v1.0-core`、`v1.1-quality`、`v1.2-bonus`。
5. **不重复写**：V1.1/V1.2 只写与前一版不同之处；未提及的沿用前一版。

### 0.4 每版 Definition of Done

- 能启动、能演示、能通过该版验收清单。
- 不破坏前一版已有功能。
- 新增规则有测试；新增错误有用户可读文案。
- 不提交真实密钥、`.env`、私钥。

### 0.5 施工工作流（AI 可直接照做）

1. 读第 1 章 + 目标版本章节。
2. 按该版"施工顺序"生成 todo 列表，一次只做一个任务。
3. 每个任务写代码 + 测试 + 本地跑通，再进入下一个。
4. 该版完成后跑验收清单，打 tag。
5. 不实现"给下一版的扩展点"里的功能，只留接口/字段。

---

## 1. 公共基础（所有版本共用）

### 1.1 技术栈与运行方式

| 层 | 选择 |
| --- | --- |
| 语言 | Python 3.13（≥3.11） |
| Web | FastAPI + Uvicorn |
| 模板 | Jinja2 + HTMX + Alpine.js |
| 样式 | Tailwind CSS（CDN，演示用） |
| 图表 | V1 用 CSS 条形；V1.1 起用 ECharts（CDN） |
| 存储 | V1 进程内；V1.1 起 SQLite |
| HTTP | httpx |
| 校验 | Pydantic v2 |
| 测试 | pytest |
| 外部依赖 | GitHub API + codeload；V1.1 Tree API；V1.2 DeepSeek |

**V1 不需要 git 二进制，也不需要 DeepSeek key。** 仓库内容通过 GitHub API + tarball 获取。

### 1.2 目录结构（最终目标）

V1 创建实线部分；V1.1/V1.2 只新增标注的文件。

```text
repo-inspector/
├── app/
│   ├── main.py                      # FastAPI 入口、模板、静态文件
│   ├── config.py                    # 环境变量/限制
│   ├── api/
│   │   └── routes.py                # 页面 + JSON API
│   ├── core/
│   │   ├── schemas.py               # 全部 Pydantic 契约
│   │   ├── security.py              # URL 校验、脱敏、转义、路径归一
│   │   ├── jobs.py                  # JobRunner + 内存 JobStore
│   │   ├── pipeline.py              # 分析编排/报告组装/repo_context
│   │   └── errors.py                # 错误码/异常
│   ├── sources/
│   │   ├── base.py                  # RepoSource / RepoSnapshot
│   │   ├── github_tarball.py        # V1
│   │   └── github_api.py            # V1.1 新增
│   ├── detectors/
│   │   ├── base.py                  # Detector 协议 + registry
│   │   ├── readme.py
│   │   ├── deps.py
│   │   ├── startup.py
│   │   ├── windows_scripts.py
│   │   ├── paths.py
│   │   └── secrets.py
│   ├── scoring/
│   │   ├── policy.py                # ScoringPolicy 实现
│   │   └── rules.py                 # 扣分映射
│   ├── storage/
│   │   ├── base.py                  # ReportRepository 协议
│   │   ├── memory.py                # V1
│   │   └── sqlite.py                # V1.1 新增
│   ├── ai/                          # V1.2 新增
│   │   ├── advisor.py
│   │   ├── prompts.py
│   │   └── input_builder.py
│   ├── templates/
│   │   ├── base.html
│   │   ├── index.html
│   │   ├── report.html
│   │   ├── history.html             # V1.1 新增
│   │   └── partials/
│   │       ├── _progress.html
│   │       ├── _score_card.html
│   │       ├── _risk_list.html
│   │       └── _ai_panel.html       # V1.2 新增
│   ├── fixtures/
│   │   └── demo_report.json         # 运行时 mock + 契约测试
│   └── static/
│       ├── app.css
│       └── app.js
├── tests/
│   ├── fixtures/
│   │   ├── repos/                   # 微型 fixture 文件
│   │   └── tarballs/                # 测试用 tar.gz
│   ├── unit/
│   ├── e2e/
│   └── conftest.py
├── docs/
│   ├── REQUIREMENTS.md
│   ├── DESIGN.md
│   ├── PM-workOut.md                # PM 工作记录（PM 维护）
│   ├── dev-workOut.md               # dev 回报记录（PM 维护）
│   └── qa-workOut.md                # qa 回报记录（PM 维护）
├── AI_USAGE.md                      # 项目根，PM 维护
├── Makefile
├── requirements.txt
├── .env.example
├── .gitignore
├── Dockerfile                       # V1.2 新增
└── README.md
```

### 1.3 核心契约（V1 冻结，后续只加字段）

> 这是 V1 最重要的交付物。**先写 `app/core/schemas.py`，再写其他代码。** 检测器、评分、UI、持久化、AI 都只认这些模型。

#### 1.3.1 枚举

```python
from enum import Enum

class TargetPlatform(str, Enum):
    LINUX_CI = "linux_ci"          # 默认
    WINDOWS = "windows"            # V1.1 启用
    CROSS_PLATFORM = "cross_platform"  # V1.1 启用

class Severity(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"

class Dimension(str, Enum):
    DOCS = "docs"
    BUILD = "build"
    PORTABILITY = "portability"
    SECURITY = "security"

class CheckId(str, Enum):
    README = "readme"
    DEPS = "deps"
    STARTUP = "startup"
    WINDOWS = "windows"
    PATHS = "paths"
    SECRETS = "secrets"

class Confidence(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"

class FileContext(str, Enum):
    SOURCE = "source"
    CONFIG = "config"
    DOCS = "docs"
    TEST = "test"
    CI = "ci"
    BUILD = "build"
    UNKNOWN = "unknown"

class CheckStatus(str, Enum):
    PASS = "pass"
    WARN = "warn"
    FAIL = "fail"
    NOT_APPLICABLE = "not_applicable"

class Grade(str, Enum):
    A = "A"
    B = "B"
    C = "C"
    D = "D"
```

#### 1.3.2 仓库与文件

```python
from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field

class RepoMeta(BaseModel):
    provider: Literal["github"] = "github"
    owner: str
    name: str
    url: str
    default_branch: str
    description: str | None = None
    stars: int | None = None
    language: str | None = None
    license: str | None = None
    size_kb: int | None = None
    archived: bool = False
    pushed_at: datetime | None = None

class BaseCommit(BaseModel):
    sha: str
    short_sha: str
    committed_at: datetime | None = None
    url: str

class FileEntry(BaseModel):
    path: str
    size: int
    is_text: bool
    blob_sha: str | None = None       # V1 tarball 为空；V1.1 Tree API 填充
    context: FileContext = FileContext.UNKNOWN

class SkippedFile(BaseModel):
    path: str
    reason: Literal[
        "binary", "too_large", "vendor", "encoding",
        "limit", "lfs_pointer", "submodule", "other"
    ]
    detail: str | None = None

class Coverage(BaseModel):
    eligible_files: int = 0
    scanned_files: int = 0
    ratio: float = 0.0
    skipped: list[SkippedFile] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
```

#### 1.3.3 发现与检测结果

```python
class Finding(BaseModel):
    id: str
    check_id: CheckId
    rule_id: str                      # 例如 secrets.private_key / paths.windows_drive
    title: str
    file: str | None = None
    line: int | None = None
    evidence_masked: str | None = None
    rationale: str
    recommendation: str
    confidence: Confidence = Confidence.MEDIUM
    context: FileContext = FileContext.UNKNOWN
    tags: list[str] = Field(default_factory=list)
    severity: Severity | None = None  # 检测器不填；策略层填
    deduction: int = 0                # 检测器不填；策略层填
    policy_dependent: bool = False    # 严重度是否随目标平台变化

class CheckResult(BaseModel):
    check_id: CheckId
    status: CheckStatus
    summary: str
    findings: list[Finding] = Field(default_factory=list)
    confidence: Confidence = Confidence.MEDIUM
    notes: list[str] = Field(default_factory=list)
```

**硬性规则**：

- 检测器只产出事实：`rule_id`、文件、行、脱敏证据、上下文、置信度。
- 检测器**不得**写 `severity`/`deduction`，也不得算总分。
- `rule_id` 是策略层的映射键，必须稳定；新增规则时不得改旧 `rule_id` 含义。

#### 1.3.4 评分

```python
class Deduction(BaseModel):
    finding_id: str
    dimension: Dimension
    points: int
    reason: str

class DimensionScores(BaseModel):
    docs: int = 100
    build: int = 100
    portability: int = 100
    security: int = 100

class ScoreBreakdown(BaseModel):
    total: int
    grade: Grade
    dimensions: DimensionScores
    deductions: list[Deduction] = Field(default_factory=list)
    capped: bool = False
    policy_version: str

class ScoreResult(BaseModel):
    findings: list[Finding]      # 已填 severity/deduction 的副本
    scores: ScoreBreakdown
```

#### 1.3.5 报告

```python
class Timing(BaseModel):
    fetch_ms: int = 0
    scan_ms: int = 0
    score_ms: int = 0
    total_ms: int = 0

class OnboardingStep(BaseModel):
    action: str
    reason: str
    evidence: list[str] = Field(default_factory=list)

class RiskAdvice(BaseModel):
    finding_id: str
    plain_explanation: str
    suggested_fix: str

class AIAdviceContent(BaseModel):
    summary: str
    onboarding_steps: list[OnboardingStep] = Field(default_factory=list)
    top_risks: list[RiskAdvice] = Field(default_factory=list)
    quick_checklist: list[str] = Field(default_factory=list)

class AIAdvice(BaseModel):
    status: Literal["ok", "disabled", "error"]
    model: str | None = None
    generated_at: datetime | None = None
    content: AIAdviceContent | None = None
    error: str | None = None

class RepoContext(BaseModel):
    readme_path: str | None = None
    readme_headings: list[str] = Field(default_factory=list)
    readme_excerpt: str = ""                 # ≤4000 字符，发送 AI 前二次脱敏
    manifests_summary: list[dict] = Field(default_factory=list)

class Report(BaseModel):
    schema_version: str = "1.0"
    report_id: str
    analyzer_version: str
    policy_version: str
    repo: RepoMeta
    base_commit: BaseCommit
    analyzed_at: datetime
    target_platform: TargetPlatform = TargetPlatform.LINUX_CI
    coverage: Coverage
    repo_context: RepoContext = Field(default_factory=RepoContext)  # V1.2 AI 输入
    checks: list[CheckResult]              # 原始事实
    findings: list[Finding]                # 策略层填充后的扁平视图
    scores: ScoreBreakdown
    ai: AIAdvice | None = None             # V1.2
    timing: Timing = Field(default_factory=Timing)
```

**Report 是唯一契约**：UI、持久化、导出、AI 输入都从 `Report` 取数据，不得在路由或模板里另拼结构。

#### 1.3.6 任务与错误

```python
class JobError(BaseModel):
    code: str
    message: str
    hint: str | None = None

class JobState(BaseModel):
    job_id: str
    status: Literal["queued", "running", "succeeded", "failed"]
    phase: Literal["validating", "fetching", "scanning", "scoring", "done"]
    progress: float = 0.0
    report_id: str | None = None
    error: JobError | None = None
```

#### 1.3.7 扩展协议

```python
from typing import Protocol

class RepoSnapshot(Protocol):
    meta: RepoMeta
    base_commit: BaseCommit
    files: list[FileEntry]
    coverage: Coverage
    def read_text(self, path: str, max_bytes: int = 1_000_000) -> str | None: ...
    def has_file(self, path: str) -> bool: ...

class RepoSource(Protocol):
    def fetch(self, url: str) -> RepoSnapshot: ...

class Detector(Protocol):
    check_id: CheckId
    def run(self, snapshot: RepoSnapshot) -> CheckResult: ...

class ScoringPolicy(Protocol):
    version: str
    def score(
        self, findings: list[Finding], target_platform: TargetPlatform
    ) -> ScoreResult: ...

class ReportRepository(Protocol):
    def save(self, report: Report) -> None: ...
    def get(self, report_id: str) -> Report | None: ...
    def list_by_repo(self, owner: str, name: str, limit: int = 50) -> list[dict]: ...

class JobRunner(Protocol):
    def submit(self, url: str, target_platform: TargetPlatform) -> str: ...
    def get(self, job_id: str) -> JobState: ...

class AIAdvisor(Protocol):                 # V1.2
    def advise(self, report: Report) -> AIAdvice: ...
```

#### 1.3.8 报告 ID 与版本号

```python
ANALYZER_VERSION = "1.0.0"
SCHEMA_VERSION = "1.0"

def make_report_id(owner: str, name: str, sha: str) -> str:
    raw = f"{owner}/{name}@{sha}:{ANALYZER_VERSION}"
    return hashlib.sha1(raw.encode()).hexdigest()
```

- `report_id` 不含目标平台；平台是同一份报告的一个评分视图。
- 同一 commit 不同分析器版本 = 不同 report_id。
- 策略版本写入 `Report.policy_version`，调参不改历史报告。

### 1.4 配置与环境变量

| 变量 | 默认 | 用途 | 版本 |
| --- | --- | --- | --- |
| `GITHUB_TOKEN` | 空 | 提高 API 限额；可选 | V1 |
| `MAX_REPO_MB` | 100 | 仓库大小上限（API size 预检） | V1 |
| `MAX_TARBALL_MB` | 80 | 压缩包下载上限 | V1 |
| `MAX_UNCOMPRESSED_MB` | 200 | 解压总字节上限（防炸弹） | V1 |
| `MAX_READ_CHUNK_MB` | 8 | 单次解压读取上限（防元数据炸弹） | V1 |
| `MAX_FILES` | 20000 | 文件数上限 | V1 |
| `MAX_FILE_MB` | 1 | 单文件扫描上限 | V1 |
| `MAX_TEXT_TOTAL_MB` | 50 | 保留文本总内存上限 | V1 |
| `JOB_WORKERS` | 2 | 本地分析并发 | V1 |
| `HTTP_TIMEOUT_SECONDS` | 30 | API 请求超时 | V1 |
| `DOWNLOAD_TIMEOUT_SECONDS` | 120 | tarball 下载超时 | V1 |
| `MAX_LINE_LENGTH` | 4096 | 单行扫描上限（防正则卡死） | V1 |
| `MAX_MATCHES_PER_FILE` | 200 | 单文件最大发现数 | V1 |
| `SCAN_TIMEOUT_SECONDS` | 30 | 总扫描时间预算 | V1 |
| `ANALYSIS_TIMEOUT_SECONDS` | 180 | 单次分析总超时 | V1 |
| `REPO_SOURCE` | `tarball` | `auto` / `tarball` / `api` | V1.1 |
| `MAX_API_FILES` | 800 | API 模式最多拉取文件数 | V1.1 |
| `DATABASE_PATH` | `data/repo.db` | SQLite 路径 | V1.1 |
| `AI_ENABLED` | `false` | 是否启用 AI | V1.2 |
| `DEEPSEEK_API_KEY` | 空 | 仅服务端 | V1.2 |
| `DEEPSEEK_BASE_URL` | `https://api.deepseek.com` | 可替换 | V1.2 |
| `DEEPSEEK_MODEL` | `deepseek-chat` | 模型 | V1.2 |
| `AI_TIMEOUT_SECONDS` | 60 | AI 超时 | V1.2 |
| `AI_MAX_INPUT_CHARS` | 8000 | AI 输入上限 | V1.2 |

`.env.example` 必须包含所有变量占位符；`.env` 在 `.gitignore`。

### 1.5 错误码与错误响应

| code | HTTP | 含义 | 用户提示/动作 |
| --- | --- | --- | --- |
| `INVALID_URL` | 400 | 非 GitHub/非法 URL | 检查链接格式 |
| `UNSUPPORTED_PLATFORM` | 400 | V1 只支持 Linux/CI | 使用默认平台或升级 V1.1 |
| `REPO_NOT_FOUND` | 404 | 不存在或私有 | 确认仓库公开 |
| `RATE_LIMITED` | 429 | GitHub API 限流 | 配置 `GITHUB_TOKEN` 或稍后重试 |
| `REPO_TOO_LARGE` | 413 | 超过 `MAX_REPO_MB` | 换小仓库或本地运行 |
| `TARBALL_TOO_LARGE` | 413 | 下载超过 `MAX_TARBALL_MB` | 换小仓库 |
| `DOWNLOAD_TIMEOUT` | 504 | 下载/API 超时 | 重试 |
| `ANALYSIS_TIMEOUT` | 504 | 单次分析超过 `ANALYSIS_TIMEOUT_SECONDS` | 重试/换小仓库 |
| `JOB_NOT_FOUND` | 404 | 任务不存在/已过期 | 重新分析 |
| `EXTRACT_LIMIT` | 413 | 解压/文件数超限 | 换小仓库 |
| `EMPTY_REPO` | 422 | 空仓库/无文件 | 换仓库 |
| `NETWORK_ERROR` | 502 | 网络失败 | 重试 |
| `INTERNAL_ERROR` | 500 | 未预期错误 | 查看日志/反馈 |
| `AI_DISABLED` | 200 | AI 未配置 | 配置 key 或忽略 |
| `AI_TIMEOUT` | 200 | AI 超时 | 重试/使用规则建议 |
| `AI_INVALID_OUTPUT` | 200 | AI 返回不合法 | 已降级 |

错误 JSON：

```json
{"error": {"code": "RATE_LIMITED", "message": "GitHub API 限流", "hint": "配置 GITHUB_TOKEN 或稍后重试"}}
```

### 1.6 安全底线（所有版本）

1. **URL 白名单**：只允许 `github.com`；拒绝 IP、内网域名、非 http(s)、超长 URL。
2. **不执行仓库代码**：只读文本；不运行 npm/pip/shell；不加载仓库中的任何可执行内容。
3. **tarball 不落盘解压**：内存遍历；跳过目录/符号链接/硬链接/设备文件；路径归一后拒绝 `..` 和绝对路径；解压总字节/文件数封顶。**必须用 `LimitedReader` 包裹 gzip 解压流**（总解压字节 + 单次读取上限），防止 tarfile 按伪造的 GNU longname/PAX `size` 分配内存；`member.size` 只用于提前拒绝，不用于分配。
4. **命令注入**：本项目 V1 不调用 shell；如后续引入 `git ls-remote`，必须用 argv 数组、不拼 shell。
5. **XSS**：Jinja 自动转义；证据/AI 内容不得 `|safe` 渲染；JSON 嵌入页面时转义 `</script>`。
6. **密钥脱敏**：`mask_secret()` 只保留前 4/后 4；短值全掩码；日志过滤器；AI 输入二次脱敏。
7. **自身限流**：线上模式加简单 IP 限流；单实例分析并发受 `JOB_WORKERS` 限制。
8. **依赖安全**：`requirements.txt` 锁定版本；不引入不必要的包。
9. **正则安全**：固定 token 用 `str.find`/`startswith`；正则禁止嵌套量词/回溯引用/跨行 `.*`；每行 ≤ `MAX_LINE_LENGTH`、每文件 ≤ `MAX_MATCHES_PER_FILE`、总扫描 ≤ `SCAN_TIMEOUT_SECONDS`；对抗性输入测试 + `pytest-timeout`；V1.1/线上加硬超时或子进程 CPU 限额。

### 1.7 测试与验收约定

- 测试依赖：`pytest`、`pytest-timeout`。
- 测试命令：`make test`（pytest）。
- 网络测试：默认 mock；真实 GitHub 冒烟测试标记 `@pytest.mark.slow`，默认跳过。
- 每个检测器至少：1 个正例、1 个反例、1 个边界（空/坏编码/超大）。
- 评分：固定输入 → 固定分数快照。
- 安全：假密钥 fixture 的完整值不得出现在日志/DB/UI/导出/AI 请求中。
- 每版完成跑该版验收清单，打 tag。

---

## 2. V1 核心版

### 2.1 目标与范围（DoD）

**目标**：输入一个公开 GitHub 仓库 URL，能看到一份可解释的报告：四类检测的基础发现、0–100 评分、主要风险清单、报告头（commit/覆盖率/平台）。进程内运行，不要求持久化。

**V1 必须包含**：

- 第 1 章全部契约。
- 报告页（先用 mock，后接真实数据）。
- GitHub tarball 流式获取（不 clone、不落盘）。
- README / 依赖 / 启动脚本 / Windows 脚本 / 路径 / 密钥的基础检测。
- 评分 v1（Linux/CI 简版）+ critical 封顶。
- 风险清单 + 四维条形 + 报告头。
- 任务、进度、错误处理。
- 进程内报告仓库。

**V1 明确不做**：Tree API、SQLite/历史/导出、平台切换、AI、深度依赖解析、扩展密钥模式、富图表。

### 2.2 前置条件

- Python 3.11+；无需 git；无需 DeepSeek key。
- `GITHUB_TOKEN` 可选（强烈建议，避免 60 次/小时匿名限流）。
- 网络可访问 `api.github.com` 和 `codeload.github.com`。

### 2.3 V1 新增文件

按第 1.2 节目录树创建实线部分（V1 不创建 `sources/github_api.py`、`storage/sqlite.py`、`ai/`、`history.html`、`Dockerfile`、`AI_USAGE.md`）。

### 2.4 V1 施工顺序（严格按序）

| 步骤 | 任务 | 产出 | 验收 |
| --- | --- | --- | --- |
| 1 | 脚手架 + 配置 + `/healthz` | `main.py`、`config.py`、`Makefile`、`requirements.txt`、`.env.example` | `make dev` 启动，健康检查 200 |
| 2 | 冻结契约 | `core/schemas.py`、`app/fixtures/demo_report.json`、`tests/unit/test_contracts.py` | demo report 能通过 `Report.model_validate` |
| 3 | 报告页先行（mock） | `templates/*`、`/reports/demo` | 浏览器看到分数卡、四维条形、风险列表 |
| 4 | tarball 获取 | `sources/base.py`、`sources/github_tarball.py`、测试 | 小仓库 → `RepoSnapshot`，覆盖率正确 |
| 5 | 六个检测器（基础） | `detectors/*` + 测试 | 每个 detector 有正/反例 |
| 6 | 评分 v1 | `scoring/policy.py`、`rules.py` + 测试 | 固定 findings → 固定分数 |
| 7 | 任务 + API + 组装 | `core/jobs.py`、`api/routes.py`、内存 repo | URL → 进度 → 报告页 |
| 8 | 错误处理 + 安全收口 | 错误码、UI 状态、脱敏测试 | 非法/私有/超大/超时都有文案 |
| 9 | 收尾 | README、样例报告、tag `v1.0-core` | V1 验收清单全过 |

**禁止**：先写深度检测器/扩展正则，再补报告页。第 3 步必须早于第 4–6 步。

### 2.5 V1 详细设计

#### 2.5.1 契约层落地

- 文件：`app/core/schemas.py`（严格按 1.3 节）。
- 额外要求：
  - `Finding.id` 生成规则：`f"{check_id.value}-{sha1(rule_id+file+line+evidence)[:8]}"`，保证同一次报告内稳定。
  - `Report.findings` 是 `checks[*].findings` 的扁平列表（策略层填充后）。
  - `Coverage.ratio` 保留 3 位小数。
  - 所有时间为 UTC ISO8601。
- `app/fixtures/demo_report.json`：一份覆盖四类检测、含 high/critical、含覆盖率跳过的完整报告；UI 和测试共用（运行时路径，不依赖 `tests/`）。
- 契约测试：
  - `Report.model_validate_json(demo_report)` 通过。
  - 任何 `Finding` 在策略层之前 `severity is None`。
  - `demo_report.json` 不含完整假密钥（只含脱敏值）。

#### 2.5.2 报告页先行（mock）

**路由**：`GET /reports/demo` 读取 `app/fixtures/demo_report.json`，用 `Report` 模型渲染 `report.html`。

**页面结构（V1）**：

```text
┌──────────────────────────────────────────────────────┐
│ repo-inspector     owner/repo  commit abc1234  [新分析]│
│ 分析于 ... · 覆盖率 94% · 目标平台 Linux/CI            │
├──────────────────────┬───────────────────────────────┤
│  77  B               │ 文档 30   ██████░░░░░░          │
│  基本就绪             │ 构建 100  ██████████████        │
│  [扣分明细]           │ 可移植 55 ████████░░░░░        │
│                      │ 安全 100  ██████████████        │
├──────────────────────┴───────────────────────────────┤
│ 主要风险 (3)                                          │
│ [high] 源码中存在用户绝对路径  src/config.py:42        │
│ [high] Windows-only 启动脚本  build.bat               │
│ [medium] 缺少 lockfile  —                             │
├──────────────────────────────────────────────────────┤
│ 检测结果：README / 依赖 / 启动 / Windows / 路径 / 密钥 │
├──────────────────────────────────────────────────────┤
│ Analyzer v1.0 · 静态扫描，不构成安全审计               │
└──────────────────────────────────────────────────────┘
```

**模板**：

- `base.html`：Tailwind CDN、页头、页脚免责声明。
- `index.html`：URL 输入、目标平台固定显示 Linux/CI、提交按钮、最近报告（V1 可空）。
- `report.html`：引用 partials。
- `partials/_score_card.html`：总分 + 等级 + 四维 CSS 条形 + 扣分明细（`<details>`）。
- `partials/_risk_list.html`：按 severity 排序的发现列表；显示脱敏证据、文件:行、建议。
- `partials/_progress.html`：HTMX 进度碎片。根元素 `id="job-progress"`；`queued/running` 时带 `hx-get="/partials/jobs/{id}" hx-trigger="every 1s" hx-swap="outerHTML"`；`failed`（含 `ANALYSIS_TIMEOUT`）/`not_found` 渲染红色错误卡片（code/message/hint + 返回首页/重试），**不带 hx-get/hx-trigger**，从而停止轮询；`succeeded` 由服务端返回 `HX-Redirect: /reports/{id}`。禁止把 JSON 直接塞进这个 DOM。
- `static/app.css`：少量自定义（条形、徽章、severity 色）。
- `static/app.js`：HTMX 之外的小交互（展开/收起可选）。

**约束**：

- 报告页只读 `Report` 字段，不在模板里算分。
- 严重级别用颜色 + 文字 + 图标，不只靠颜色。
- 所有证据/AI 内容默认转义；禁止 `|safe`。
- V1 不需要 ECharts；CSS 条形足够。V1.1 再加雷达/环形图。

#### 2.5.3 获取：GitHub tarball 流式

**入口**：`GitHubTarballSource.fetch(url) -> RepoSnapshot`。

**步骤**：

1. **URL 校验**
   - 解析 `https://github.com/{owner}/{repo}`（允许 `.git`、尾斜杠、查询参数）与 `git@github.com:{owner}/{repo}.git`。
   - 只接受 `github.com`；拒绝 IP、内网、非 http(s)、长度 > 200。
   - 失败抛 `INVALID_URL`。

2. **元数据 + HEAD**
   - `GET https://api.github.com/repos/{owner}/{repo}`，头：
     - `User-Agent: repo-inspector/1.0`
     - `Accept: application/vnd.github+json`
     - `Authorization: Bearer <GITHUB_TOKEN>`（可选）
   - 取 `default_branch`、`size`、`description`、`stargazers_count`、`language`、`license.spdx_id`、`archived`、`pushed_at`。
   - `GET https://api.github.com/repos/{owner}/{repo}/commits/{default_branch}` 取 `sha`、`commit.committer.date`。
   - 404 → `REPO_NOT_FOUND`；403/429 → `RATE_LIMITED`（读取 `X-RateLimit-Remaining/Reset`）；超时 → `DOWNLOAD_TIMEOUT`。
   - `size > MAX_REPO_MB * 1024` → `REPO_TOO_LARGE`。

3. **下载 tarball**
   - URL：`https://codeload.github.com/{owner}/{repo}/tar.gz/{sha}`。
   - `httpx.Client(timeout=DOWNLOAD_TIMEOUT_SECONDS, follow_redirects=True, headers={"User-Agent": ...})`。
   - `client.stream("GET", url)`，逐块写入 `tempfile.SpooledTemporaryFile(max_size=8*1024*1024)`。
   - 累计压缩字节 > `MAX_TARBALL_MB * 1024 * 1024` → 关闭并抛 `TARBALL_TOO_LARGE`。
   - 非 200 → 按状态映射错误。

4. **受限解压（关键）**
   - **不要**直接 `tarfile.open(fileobj=spool, mode="r:gz")`。
   - 原因：tarfile 在处理 GNU longname/longlink 与 PAX 扩展头时，会执行 `fileobj.read(self._block(self.size))`，`size` 来自不可信 header；伪造 10GB 会在进入我们的 member 循环前尝试分配 10GB。`member.size > MAX_FILE_BYTES` 检查发生在 tarfile 已经处理完 header 之后，挡不住这类元数据炸弹。
   - 正确做法：
     1. `gzip_stream = gzip.GzipFile(fileobj=spool, mode="rb")`。
     2. `limited = LimitedReader(gzip_stream, max_total=MAX_UNCOMPRESSED_BYTES, max_read=MAX_READ_CHUNK_BYTES)`。
     3. `tarfile.open(fileobj=limited, mode="r:")`（未压缩 tar；tarfile 不再自己开 gzip）。
   - `LimitedReader` 必须：
     - 统计所有解压字节（含 header、metadata、被跳过的数据），超过 `max_total` 抛 `ArchiveTooLarge`。
     - 单次 `read(n)` 若 `n > max_read` 立即抛错，绝不按伪造 size 分配。
     - 支持向前 `seek`（用分块 read/discard 计数），拒绝回退。
     - 实现 `read/readinto/tell/seek/readable/seekable`。
   - 对每个 member：
     - 跳过 `isdir()`、`issym()`、`islnk()`、`isdev()`。
     - 路径归一：`PurePosixPath(name).parts`，去掉第一段（GitHub 根目录），拒绝绝对路径/`..`/空。
     - `member.size` 不可信，只用于提前拒绝：
       - `member.size < 0` 或 `member.size > MAX_UNCOMPRESSED_BYTES` → 直接 `EXTRACT_LIMIT`，不要 `continue`（避免 tarfile 去跳过 10GB 数据）。
       - `member.size > MAX_FILE_BYTES` → 记 `too_large` 并 `continue`；同时 `total_declared += member.size`，累计超过 `MAX_UNCOMPRESSED_BYTES` → `EXTRACT_LIMIT`。
     - 文件数 > `MAX_FILES` → 记 `limit`，停止。
     - vendor 目录（`node_modules/`、`vendor/`、`.git/`、`dist/`、`build/`、`third_party/`）→ 记 `vendor`，跳过。
     - 读取内容必须 `tf.extractfile(member).read(MAX_FILE_BYTES)`，**绝不** `.read()` 不带参数。
     - 含 `\0` → 记 `binary`；扩展名明显二进制（图片/压缩包/字体/可执行）→ 记 `binary`。
     - LFS 指针（内容以 `version https://git-lfs.github.com/spec/v1` 开头）→ 记 `lfs_pointer`，跳过。
     - 解码顺序：UTF-8 → GB18030 → Latin-1；全失败 → 记 `encoding`。
     - 文本总内存 > `MAX_TEXT_TOTAL_MB` → 记 `limit`，停止保留内容（仍计入跳过）。
   - 记录 `FileEntry(path, size, is_text, context)`；`context` 用 2.5.4 的分类器。
   - `.gitmodules` 存在 → `Coverage.notes` 加"含子模块，未拉取"。

5. **构建快照**
   - `RepoSnapshot` 持有 `meta`、`base_commit`、`files`、`coverage`、`contents: dict[path, str]`。
   - `read_text(path)` 返回 `contents.get(path)`；`has_file()` 查 `files`。
   - `coverage.eligible_files` = 文本候选文件数（排除 vendor/binary/超大）；`scanned_files` = 成功保留内容的文件数；`ratio` 保留 3 位。

**受限解压读取器（必须实现）**：

```python
import gzip
import io

class ArchiveTooLarge(Exception):
    pass

class LimitedReader(io.RawIOBase):
    """限制总解压字节和单次 read 大小；只允许向前 seek。"""
    def __init__(self, raw, max_total: int, max_read: int):
        self.raw = raw
        self.max_total = max_total
        self.max_read = max_read
        self.count = 0

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def tell(self) -> int:
        return self.count

    def read(self, n: int = -1) -> bytes:
        if n is None or n < 0:
            n = self.max_read
        if n > self.max_read:
            raise ArchiveTooLarge(f"single read {n} > {self.max_read}")
        if n > self.max_total - self.count:
            raise ArchiveTooLarge("uncompressed budget exhausted")
        data = self.raw.read(n)
        self.count += len(data)
        return data

    def readinto(self, b) -> int:
        data = self.read(len(b))
        b[:len(data)] = data
        return len(data)

    def seek(self, offset: int, whence: int = io.SEEK_SET) -> int:
        if whence != io.SEEK_SET:
            raise OSError("only SEEK_SET supported")
        if offset < self.count:
            raise OSError("backward seek not allowed")
        while self.count < offset:
            chunk = self.read(min(self.max_read, offset - self.count))
            if not chunk:
                break
        return self.count

    def close(self) -> None:
        try:
            self.raw.close()
        finally:
            super().close()
```

**注意**：`read()` 的水位检查发生在分配之前；哪怕 tarfile 传入 10GB，也会先抛 `ArchiveTooLarge`。`member.size` 的任何值都不能直接传给 `read()` 当缓冲大小。

**关键代码骨架**：

```python
def fetch_tarball(owner: str, repo: str, sha: str) -> tuple[dict[str, str], list[FileEntry], Coverage]:
    url = f"https://codeload.github.com/{owner}/{repo}/tar.gz/{sha}"
    contents: dict[str, str] = {}
    files: list[FileEntry] = []
    skipped: list[SkippedFile] = []
    total_text_bytes = 0
    total_raw_bytes = 0
    file_count = 0
    eligible = 0

    spool = tempfile.SpooledTemporaryFile(max_size=8 * 1024 * 1024)
    try:
        with httpx.Client(timeout=DOWNLOAD_TIMEOUT_SECONDS, follow_redirects=True,
                          headers={"User-Agent": USER_AGENT}) as client:
            with client.stream("GET", url) as resp:
                resp.raise_for_status()
                downloaded = 0
                for chunk in resp.iter_bytes():
                    downloaded += len(chunk)
                    if downloaded > MAX_TARBALL_BYTES:
                        raise RepoError("TARBALL_TOO_LARGE", ...)
                    spool.write(chunk)
        spool.seek(0)
        gzip_stream = gzip.GzipFile(fileobj=spool, mode="rb")
        limited = LimitedReader(
            gzip_stream,
            max_total=MAX_UNCOMPRESSED_BYTES,
            max_read=MAX_READ_CHUNK_BYTES,
        )
        total_declared = 0
        try:
            with tarfile.open(fileobj=limited, mode="r:") as tf:
                for member in tf:
                    path = normalize_tar_path(member.name)
                    if path is None or is_ignored_path(path) or not member.isfile():
                        continue
                    file_count += 1
                    if file_count > MAX_FILES:
                        skipped.append(SkippedFile(path=path, reason="limit"))
                        break
                    if member.size < 0 or member.size > MAX_UNCOMPRESSED_BYTES:
                        raise RepoError("EXTRACT_LIMIT", "member size out of bounds")
                    total_declared += member.size
                    if total_declared > MAX_UNCOMPRESSED_BYTES:
                        raise RepoError("EXTRACT_LIMIT", "declared size budget exceeded")
                    if member.size > MAX_FILE_BYTES:
                        skipped.append(SkippedFile(path=path, reason="too_large"))
                        continue
                    # 必须有上限；绝不 .read() 不带参数
                    data = tf.extractfile(member).read(MAX_FILE_BYTES)
                    total_raw_bytes += len(data)
                    if total_raw_bytes > MAX_UNCOMPRESSED_BYTES:
                        skipped.append(SkippedFile(path=path, reason="limit"))
                        break
                    text = decode_text(data)
                    if text is None:
                        skipped.append(SkippedFile(path=path, reason="binary"))
                        continue
                    total_text_bytes += len(text.encode("utf-8"))
                    if total_text_bytes > MAX_TEXT_TOTAL_BYTES:
                        skipped.append(SkippedFile(path=path, reason="limit"))
                        break
                    contents[path] = text
                    files.append(FileEntry(path=path, size=member.size, is_text=True,
                                           context=classify_context(path)))
        finally:
            gzip_stream.close()
    finally:
        spool.close()
    ...
```

**测试**：

- `tests/unit/test_tarball.py`：
  - 用 `tarfile` 生成内存 tar：正常文件、`../evil`、绝对路径、符号链接、超大文件、二进制、GBK 文本。
  - 断言：正常文件保留；危险/链接/超大/二进制跳过；GBK 解码成功；覆盖率分母正确。
  - 用 `httpx.MockTransport` 模拟 API 404/403/超时/超大。
- `tests/unit/test_tarball_bomb.py`：
  - 伪造 GNU longname header size=10GB（只写 header，不写数据）；断言 `EXTRACT_LIMIT`，且异常由 `LimitedReader` 在分配前抛出。
  - 伪造 PAX header size=10GB；同上。
  - gzip 炸弹：用很小的 `max_total`（如 1MB）解压 `b"\0" * 2MB`，断言 `ArchiveTooLarge`。
  - 伪造普通 member size=10GB；断言在 `continue` 前抛 `EXTRACT_LIMIT`，不触发 tarfile 跳过。
  - 正常 tar 通过。
- `tests/e2e/test_smoke_fetch.py`（`@pytest.mark.slow`）：真实小仓库，断言 HEAD SHA/文件数/覆盖率。
- `tests/unit/test_regex_safety.py`：对每个 pattern 喂 1MB 的 `a`、`\`、`/`、`sk-`、`Bearer ` 等对抗输入，断言单 pattern <100ms；`pytest-timeout` 防挂死。
- `tests/unit/test_progress_partial.py`：
  - failed/timeout/not_found → 200 HTML 错误卡片，含 code/message/hint，不含 `hx-trigger="every`。
  - succeeded → `HX-Redirect`。
  - 非法 `POST /analyze` → HTML 错误碎片，不是 JSON。
- 不在测试中使用真实密钥；假密钥只出现在 fixture 文本。

#### 2.5.4 检测器（V1 基础）

**通用**：

- `Detector.run(snapshot) -> CheckResult`；通过 `detectors/base.py` 的 registry 注册。
- 所有检测器只读 `snapshot`，不访问网络/磁盘。
- 所有文本按行扫描；行号从 1 开始。
- 空文件/无内容返回 `NOT_APPLICABLE` 或 `WARN`，不抛异常。
- 证据必须脱敏；路径/用户名按 1.6 处理。

**正则/扫描安全（必须遵守）**：

- 固定 token 不用正则：`sk-`、`AKID`、`Bearer `、`-----BEGIN`、`/Users/`、`/home/`、`file:///`、`.env` 文件名，用 `str.find`/`startswith`/`split`。
- 正则只用简单字符类；禁止嵌套量词 `(a+)+`、回溯引用、`.*` 后接必需 token、跨行 `re.DOTALL`；pattern 编译一次复用。
- 每行最多 `MAX_LINE_LENGTH`；超长行只检查已知前缀窗口或跳过并记 `limit`。
- 每文件最多 `MAX_MATCHES_PER_FILE` 条；超出记 `limit`。
- 每文件用 `time.perf_counter()` 包住；超过 200ms 记 `limit` 并停止该文件；总扫描 ≤ `SCAN_TIMEOUT_SECONDS`。
- 禁止把仓库内容拼进 pattern。
- 测试：1MB 的 `a`、`\`、`/`、`sk-`、`Bearer ` 等对抗输入，每个 pattern <100ms；`pytest-timeout` 防挂死。
- V1.1/线上：加硬超时（`regex` timeout 或子进程 `RLIMIT_CPU`）；V1 用简单模式 + 行长/匹配上限 + 时间预算 + 测试。

**上下文分类器**（`classify_context(path)`）：

| 规则 | context |
| --- | --- |
| `README*`、`docs/`、`*.md`（根/文档） | docs |
| `tests/`、`test/`、`spec/`、`fixtures/`、`testdata/` | test |
| `.github/workflows/`、`.gitlab-ci.yml`、`Jenkinsfile` | ci |
| `Dockerfile`、`docker-compose*`、`compose*`、`Makefile`、`CMakeLists.txt` | build |
| `*.json`/`*.toml`/`*.yaml`/`*.yml`/`*.ini`/`*.cfg`/`.env*` | config |
| 源码扩展名（`.py/.js/.ts/.go/.java/.rb/.php/.rs/.cs/.c/.cpp/.h` 等） | source |
| 其他 | unknown |

##### README（`detectors/readme.py`）

- 候选：根目录 `README.md`、`README.rst`、`README`（大小写不敏感）；否则 `docs/README.md`。
- 没有 → `Finding(rule_id="readme.missing")`，`status=FAIL`。
- 章节关键词（标题含即算）：
  - 简介：`intro|overview|about|简介|介绍`
  - 安装：`install|installation|setup|getting started|prerequisite|安装|前置`
  - 使用：`usage|run|running|quick start|使用|运行|快速开始`
  - 配置：`config|configuration|environment|env|settings|配置|环境变量`
  - License：`license|licence|许可|协议`
  - 示例/截图：`example|screenshot|demo|示例|截图|演示`
- 缺失安装/使用 → `readme.missing_section`（tags: install/usage），`WARN/FAIL`。
- 缺失配置/License/示例 → `readme.missing_section`（低级别）。
- License 文件存在（根目录 `LICENSE`/`COPYING`）→ 视为 License 通过。
- 证据：标题文本 + 行号；缺失章节只给建议，不造行号。
- `status`：有 README 且安装/使用都有 → PASS/WARN；缺任一核心 → FAIL。

##### 依赖（`detectors/deps.py`）

- 清单识别（P0）：
  - Node：`package.json`；锁：`package-lock.json`/`yarn.lock`/`pnpm-lock.yaml`
  - Python：`requirements.txt`/`pyproject.toml`/`Pipfile`；锁：`poetry.lock`/`Pipfile.lock`
  - Go：`go.mod`；锁：`go.sum`
  - 其他（只识别存在）：`pom.xml`、`build.gradle`、`Gemfile`、`composer.json`、`*.csproj`、`Cargo.toml`
  - 构建定义：`Makefile`、`CMakeLists.txt`
- P0 解析：
  - `package.json`：`json.loads`；读取 `scripts` 键集合、`dependencies`/`devDependencies` 数量；解析失败 → `deps.parse_error`（FAIL）。
  - `requirements.txt`：统计非空非注释行；不解析版本。
  - `go.mod`：只识别存在；不深度解析。
- 发现：
  - 无任何清单且无构建定义 → `deps.no_manifest`（FAIL）。
  - 有清单但无对应锁文件 → `deps.no_lockfile`（WARN）。
  - 清单无法解析 → `deps.parse_error`（FAIL）。
- `CheckResult.notes` 记录识别到的生态/文件。
- **P0 不做**：版本锁定、monorepo 聚合、Makefile/CMake 解析、多生态深度。

##### 启动脚本（`detectors/startup.py`）

- 证据来源（P0）：
  - `package.json` `scripts`：`start`、`dev`、`serve`、`run`、`build`、`test`。
  - `Makefile`：target 正则 `^([A-Za-z0-9_.-]+):`，关注 `run/start/dev/build`。
  - `docker-compose.yml`/`compose.yml` 存在（视为有运行方式）。
  - `Procfile` 存在。
  - `run.sh`/`start.sh`/`dev.sh`/`scripts/*.sh`。
  - README 围栏代码块中的命令：`npm|yarn|pnpm|pip|python|go run|docker compose|make`。
  - Windows 脚本（仅 Windows 目标；V1 默认 Linux/CI 不视为运行方式）。
- 检查项：
  - 运行命令：任一上述证据 → PASS；否则 `startup.no_run`（FAIL）。
  - 安装命令：README 代码块含 `install|pip install|npm install|yarn|pnpm` → PASS；否则 `startup.no_install`（WARN）。
  - 环境变量说明：根目录 `.env.example`/`.env.sample` 或 README 配置章节 → PASS；否则 `startup.no_env_docs`（WARN）。
  - 前置条件/端口：P0 只给 `unknown`，不扣分（P1 深化）。
- `status`：运行命令缺失 → FAIL；其他 → WARN/PASS。

##### Windows 脚本（`detectors/windows_scripts.py`）

- 扩展名：`.bat`、`.cmd`、`.ps1`、`.vbs`（大小写不敏感）。
- 排除 vendored 目录。
- 用途推断（文件名/内容关键词）：
  - install/setup → install
  - build/compile → build
  - start/run → start
  - deploy/publish → deploy
  - test → test
  - 其他 → other
- 跨平台替代检查：`package.json` 有 `start/dev`、`Makefile` 有 `run/start/dev`、存在 `.sh`、`Dockerfile`/compose、README 有非 Windows 命令。
- 发现：
  - 每个脚本一条 `windows.script`（info/low），带 `purpose` tag。
  - 若存在 start/run 类脚本且无跨平台替代 → 额外 `windows.only_start`（policy 在 Linux/CI 下判 high）。
- 证据：路径 + 首行/用途；不执行脚本。

##### 硬编码路径（`detectors/paths.py`）

- P0 模式：
  - Windows 盘符：`r'(?<![A-Za-z0-9])[A-Za-z]:(?:\\+|/)'`
  - UNC：`r'\\\\[^\\\s]+\\[^\\\s]+'`
  - macOS 用户目录：`r'/Users/[^/\s]+/'`
  - Linux 用户目录：`r'/home/[^/\s]+/'`
  - `file:///`
- 排除：
  - 行内出现 `http://`、`https://`、`git://`、`ssh://`、`s3://`、`gs://`、`ftp://`
  - `/home/runner`、`/github/workspace`
  - 占位符：`<...>`、`${...}`、`%USERPROFILE%`、`~`、`path/to`、`your_`、`example`
- 上下文：用 2.5.4 的分类器；docs/test 降级，ci/build 降级，source/config 正常。
- 脱敏：`/Users/<name>/` → `/Users/***/`；`C:\Users\<name>\` → `C:\Users\***\`。
- 发现：`paths.absolute`，tags 包含 `kind:windows_drive|unc|user_home|file_uri`；每个文件/行/kind 去重。
- 转义：`C:\\Users\\alice` 与 `C:\Users\alice` 都要命中；用 `\\+` 处理多反斜杠。
- 实现：`/Users/`、`/home/`、`file:///`、`\\\\` 用 `str.find`；盘符/UNC 用简单正则；行长 ≤ 4096；每文件最多 200 条；禁止 `.*` 跨行。

##### 密钥（`detectors/secrets.py`）

- P0 模式（只做题目点名 5 类）：
  - `sk-`：`r'\bsk-(?:ant-|proj-)?[A-Za-z0-9_-]{16,}'`
  - 腾讯云 AKID：`r'\bAKID[A-Za-z0-9]{32}\b'`
  - Bearer：`r'\bBearer\s+[A-Za-z0-9._~+/-]{20,}={0,2}'`
  - PEM 私钥：`r'-----BEGIN (?:RSA |EC |OPENSSH |DSA |PGP )?PRIVATE KEY-----'`
  - `.env` 文件：根/任意目录下文件名为 `.env`、`.env.local`、`.env.production`（`.env.example`/`.sample`/`.template` 不报）。
- 占位符排除：token 包含 `<`、`${`、`YOUR_`、`xxx`、`example`、`changeme`、`dummy`、`test`、`***` → 跳过或降级。
- `.env`：解析键名列表；值全为空/占位符 → `secrets.env_placeholder`（medium）；有非占位值 → `secrets.env_committed`（critical 候选）；证据只列键名，不列值。
- `mask_secret()`：
  - 长度 > 12：前 4 + `***` + 后 4；否则 `***`。
  - PEM 只显示 `-----BEGIN ... PRIVATE KEY-----`。
- 发现：`secrets.pattern`，tags 包含 `kind:sk|akid|bearer|private_key`；同一 token 多处出现按"类型 + 值哈希"聚合，最多 5 个位置。
- 跳过：vendor、二进制、锁文件、minified、超大文件（计入覆盖率）。
- 范围：HEAD 文本；不扫历史（README 说明）。
- 实现：`sk-`、`AKID`、`Bearer `、`-----BEGIN` 用 `str.find` 定位，取固定窗口（≤128 字符）校验；`.env` 用文件名精确匹配；不要对整行/整文件用复杂正则。

#### 2.5.5 评分 v1（Linux/CI 简版）

文件：`app/scoring/rules.py` + `policy.py`。

**公式**：

```text
dimension = max(0, 100 - min(100, sum(points_in_dimension)))
total = round(0.20*docs + 0.30*build + 0.20*portability + 0.30*security)
if any critical_security: total = min(total, 49)
```

**V1 扣分表**（V1.1 只写增量/覆盖，不重复本表）：

| rule_id / 条件 | 维度 | 级别 | 扣分 |
| --- | --- | --- | --- |
| `readme.missing` | docs | high | 70 |
| `readme.missing_section`（install/usage） | docs | medium | 25/项 |
| `readme.missing_section`（config） | docs | medium | 15 |
| `readme.missing_section`（license） | docs | low | 10 |
| `readme.missing_section`（examples/screenshots） | docs | low | 5 |
| `deps.no_manifest` | build | high | 40 |
| `deps.parse_error` | build | high | 30 |
| `deps.no_lockfile` | build | medium | 15 |
| `startup.no_run` | build | high | 30 |
| `startup.no_install` | build | medium | 15 |
| `startup.no_env_docs` | build | medium | 15 |
| `windows.only_start`（linux_ci） | portability | high | 30 |
| `windows.script`（有跨平台替代） | portability | low | 5 |
| `paths.absolute`（source/config） | portability | high/medium | 15/10，单类封顶 45/30 |
| `paths.absolute`（docs/test） | portability | low | 3，封顶 9 |
| `secrets.pattern`（private_key/akid/sk/bearer 字面量） | security | critical | 80，总分封顶 49 |
| `secrets.env_committed` | security | critical | 80，总分封顶 49 |
| `secrets.env_placeholder` | security | medium | 10 |
| `secrets.pattern`（其他高置信） | security | high | 25 |

**返回值**：`ScoringPolicy.score()` 返回 `ScoreResult`：`findings` 是填好 `severity`/`deduction` 的副本，`scores` 是 `ScoreBreakdown`。路由/模板不得二次计算。

**策略层规则**：

- 根据 `rule_id` + `tags` + `context` 生成 `severity`/`deduction`。
- 对每个维度累计扣分；封顶 100；路径类封顶见上。
- 任一 `severity=critical` 且 `check_id=secrets` → `capped=True`，总分 ≤ 49。
- 等级：85–100 A，70–84 B，50–69 C，0–49 D。
- 每条扣分写入 `ScoreBreakdown.deductions`，`reason` 用用户可读文案。
- `policy_version = "1.0-linux-simple"`。

**测试**：`tests/unit/test_scoring.py` 固定 findings → 断言维度分/总分/等级/封顶/扣分明细。

#### 2.5.6 任务、API、报告组装

**JobRunner**（`core/jobs.py`）：

- `ThreadPoolExecutor(max_workers=JOB_WORKERS)`。
- 内存 `dict[job_id, JobState]` + `threading.Lock`。
- `submit(url, platform)`：
  - 校验 URL → 创建 job（`queued`）。
  - 线程执行：`validating` → `fetching` → `scanning` → `scoring` → `done`；进度 5/25/60/85/100。
  - 失败：`status=failed`，`error=JobError`。
  - 成功：`report_id`，报告存 `ReportRepository`。
- V1 只接受 `TargetPlatform.LINUX_CI`；其他返回 `UNSUPPORTED_PLATFORM`。

**报告组装**（文件：`app/core/pipeline.py`）：

```text
source.fetch(url)
  → snapshot
  → [detector.run(snapshot) for detector in REGISTRY]
  → checks = [...]
  → repo_context = build_repo_context(snapshot, checks)
  → findings = flatten(checks.findings)
  → result = policy.score(findings, LINUX_CI)      # ScoreResult
  → Report(checks=checks, findings=result.findings, scores=result.scores,
           repo_context=repo_context, ...)
  → repo.save(report)
```

- `build_repo_context()`：从 snapshot 取 README path/headings/excerpt（≤4000 字符）+ manifests summary；只读 snapshot，不重新下载。V1.2 AI 直接使用。
- 以 `ScoreResult` 为准；不要在路由/模板里二次计算。
- `Report.checks` 保留原始 findings（severity=None）；`Report.findings` 是 scored 副本。

**API**：

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/analyze` | HTML 表单：校验 → 启动任务 → 返回 `_progress.html` 或错误碎片 |
| GET | `/partials/jobs/{job_id}` | HTML 进度碎片（HTMX 轮询） |
| POST | `/api/analyze` | JSON API：`{url, target_platform?}` → `202 {job_id}` |
| GET | `/api/jobs/{job_id}` | JSON `JobState` |
| GET | `/api/reports/{report_id}` | `Report` JSON |
| GET | `/reports/{report_id}` | HTML 报告 |
| GET | `/reports/demo` | mock 报告 |
| GET | `/healthz` | 健康检查 |

- 页面表单：`hx-post="/analyze"`，`hx-target="#job-progress"`；**HTMX 只调 HTML 端点**，不要调 `/api/*`，避免 JSON 被注入 DOM。
- 轮询：`_progress.html` 在 `queued/running` 时带 `hx-get="/partials/jobs/{id}" hx-trigger="every 1s" hx-swap="outerHTML"`。
- 成功：`/partials/jobs/{id}` 返回 200 + `HX-Redirect: /reports/{id}`；HTMX 导航并停止轮询。
- 失败/超时/不存在：返回 200 HTML 错误碎片（红色卡片，code/message/hint，返回首页/重试），**不带轮询属性**；不得返回 500 让 HTMX 继续轮询，也不得返回 JSON。
- 网络错误：`app.js` 监听 `htmx:responseError`/`htmx:sendError`，移除 `hx-trigger` 并渲染通用错误卡片。
- 服务端超时：`JobRunner` 超过 `ANALYSIS_TIMEOUT_SECONDS` 标记 `ANALYSIS_TIMEOUT`；UI 停止轮询；worker 设置 `cancel_event`，在阶段间检查；线程内无法中断的扫描/正则由 UI 超时兜底，线上用子进程。
- JSON 响应必须 `Report.model_dump(mode="json")`。
- JSON API 错误统一 `{error: {...}}`；HTML 端点错误返回 HTML 碎片。

#### 2.5.7 错误处理与安全收口

- 所有 GitHub API/下载调用包 `try/except httpx.TimeoutException/HTTPStatusError`，映射 1.5 错误码。
- tar 解析异常（含 `LimitedReader` 的 `ArchiveTooLarge`）→ `EXTRACT_LIMIT`；网络/压缩损坏 → `NETWORK_ERROR`；不裸抛。
- 扫描超时/正则超预算：对应文件记 `limit`；总扫描超过 `SCAN_TIMEOUT_SECONDS` → 报告已扫部分并标注覆盖率，不抛裸异常。
- 任务超时：`JobRunner` 标记 `ANALYSIS_TIMEOUT`；UI 停止轮询；worker 结果丢弃。
- HTML 错误：错误码/提示必须转义；不显示堆栈/内部路径；失败碎片不带轮询属性。
- 日志：`logger.info("analyze repo=%s sha=%s phase=%s ms=%s")`；不得打印文件内容/密钥。
- 脱敏测试：fixture 假密钥在 UI/日志/JSON 中只出现 `sk-1***cdef` 形式。
- XSS：Jinja 自动转义；报告 JSON 嵌入脚本时用 `json.dumps(...).replace("</", "<\\/")`。
- 线上模式（V1 本地默认）加简单 IP 限流；V1 可只留 TODO。

### 2.6 V1 验收

- [ ] `make dev` 启动，`/healthz` 200。
- [ ] `/reports/demo` 渲染完整报告页（分数、四维、风险列表、commit/覆盖率）。
- [ ] `POST /analyze`（或 `/api/analyze`）+ 轮询 → 真实小仓库报告；四类检测均有结果。
- [ ] 报告含 commit、分支、分析时间、覆盖率、分析器版本、目标平台。
- [ ] 非法 URL/私有/超大/超时/限流 有明确错误文案。
- [ ] 假密钥在 UI/日志/JSON 中脱敏；`.env` 能检出，`.env.example` 不误报。
- [ ] `paths` 正反例通过；`C:\\Users\\...` 能检出；URL/CI 不误报。
- [ ] `make test` 通过。
- [ ] 不执行仓库代码；不落盘解压；符号链接/路径穿越被跳过；伪造 GNU/PAX 元数据炸弹与 gzip 炸弹不 OOM，返回 `EXTRACT_LIMIT`。
- [ ] 1MB 对抗输入下正则测试 <100ms；超长行/匹配数上限生效。
- [ ] 后台失败/超时/404 时进度区停止轮询，显示红色错误卡片（code/message/hint），不渲染原始 JSON；成功时 `HX-Redirect`。
- [ ] tag `v1.0-core`。

### 2.7 给 V1.1 的扩展点（V1 不实现，只留缝）

- `RepoSource` 协议：V1 只有 `GitHubTarballSource`；V1.1 加 `GitHubApiSource`，检测器不改。
- `FileEntry.blob_sha`：V1 留空；V1.1 Tree API 填。
- `ScoringPolicy`：V1 只有 Linux/CI；V1.1 加平台矩阵，`score(findings, platform)` 已就位。
- `ReportRepository`：V1 内存实现；V1.1 换 SQLite，接口不变。
- `Report.checks` 保留原始 findings：V1.1 重评分不重扫。
- `Report.ai`：V1 留 `None`；V1.2 填。
- UI `GET /api/reports/{id}` JSON：V1 就提供；V1.1 用 ECharts 读同一 JSON。
- `Detector` registry：V1.1 只加规则/字段，不改编排。
- `JobState.phase`：V1.2 可加 `ai` 阶段或独立 AI 任务。

---

## 3. V1.1 质量版（增量）

> 只写 V1 没有的部分。未提及的契约、模块、UI、测试沿用 V1，不重写。

### 3.1 目标与范围（DoD）

在 V1 基础上加：

- GitHub Tree API 获取（大仓库/按需内容/`blob_sha`）。
- SQLite 持久化、历史、JSON/Markdown 导出。
- 平台切换 + 评分 v2（完整扣分/平台矩阵）。
- 检测器深化（README证据/依赖多生态/启动置信度/Windows用途/路径上下文/密钥扩展）。
- HEAD 更新检查。
- ECharts 雷达/环形图、筛选/搜索、证据抽屉、历史页。
- fixture/e2e 测试。

**V1.1 不做**：AI、Docker/线上、增量 blob 缓存、Webhook、GitLab/Gitee。

### 3.2 前置条件

- V1 已完成并打 tag。
- `GITHUB_TOKEN` 建议配置（Tree API 按文件拉取需要配额）。
- 无 DeepSeek key 也能完成 V1.1。

### 3.3 V1.1 新增/变更文件

新增：

- `app/sources/github_api.py`
- `app/storage/base.py`、`app/storage/sqlite.py`
- `app/templates/history.html`
- `app/core/export.py`（JSON/Markdown）
- `tests/unit/test_github_api.py`、`test_sqlite_repo.py`、`test_scoring_v2.py`、`test_export.py`
- `tests/e2e/test_real_repos.py`（slow）

变更（只加字段/分支，不改契约语义）：

- `app/config.py`：`REPO_SOURCE`、`MAX_API_FILES`、`DATABASE_PATH`。
- `app/scoring/policy.py` + `rules.py`：v2 矩阵。
- 六个 detector：按 3.5.4 增量。
- `app/api/routes.py`：rescore、history、export、update-check。
- `app/core/schemas.py`：`FileEntry.blob_sha` 填充；`Report` 无结构变化。
- UI：`report.html` 加 ECharts/筛选/抽屉；`index.html` 加历史入口。

### 3.4 V1.1 施工顺序

| 步骤 | 任务 | 验收 |
| --- | --- | --- |
| 1 | SQLite repository（先于 UI 历史） | 重启后报告还在 |
| 2 | Tree API source + source 选择 | 同一 Report schema；detectors 不动 |
| 3 | 评分 v2 + 平台矩阵 + rescore API | 切换平台 <1s，不重扫 |
| 4 | 检测器深化（按 3.5.4 顺序） | 新规则正反例通过 |
| 5 | HEAD 更新检查 | 未变化用缓存；变化提示 |
| 6 | 导出 JSON/Markdown + 历史页 | 导出含 commit/覆盖率/findings |
| 7 | UI 增强（ECharts/筛选/抽屉/选择器） | 桌面/移动可用 |
| 8 | e2e + 真实仓库 pin commit | 全量验收通过，tag `v1.1-quality` |

### 3.5 V1.1 详细设计（增量）

#### 3.5.1 GitHub Tree API source

- 实现 `GitHubApiSource(RepoSource)`，输出同一个 `RepoSnapshot`。
- 步骤：
  1. 元数据/HEAD 同 V1（可复用 `github_tarball.py` 的 API helper，抽到 `sources/github_common.py`）。
  2. `GET /repos/{owner}/{repo}/git/trees/{sha}?recursive=1`。
  3. 遍历 `tree[]`：
     - `type == "blob"` 且 `mode in {"100644","100755"}`；跳过 `120000`（symlink）、`160000`（submodule）、`tree`。
     - 复用 V1 的文本/大小/vendor 过滤；`FileEntry.blob_sha = sha`。
  4. 若 `truncated == true`：记录 `Coverage.notes`；回退到 `TarballSource`（若配置允许）或只扫描根级文件并标注低覆盖。
  5. 逐个 blob 获取内容：
     - `GET /repos/{owner}/{repo}/git/blobs/{blob_sha}`，base64 解码；或 `raw.githubusercontent.com/{owner}/{repo}/{sha}/{path}`。
     - 并发 8；`GITHUB_TOKEN` 必需；读取 `X-RateLimit-Remaining`；403/429 退避。
     - 内容缓存 `dict[blob_sha, str]`；同 blob 只拉一次。
  6. 构建 `RepoSnapshot`；`coverage` 口径同 V1。
- 配置：
  - `REPO_SOURCE=tarball|api|auto`，默认 `auto`。
  - `auto`：有 `GITHUB_TOKEN` 且 tree 文件数 ≤ `MAX_API_FILES` → API；否则 tarball。
  - 失败回退：API 限流/截断 → tarball（记录 note）；tarball 超限 → 明确错误。
- 测试：
  - `httpx.MockTransport` 模拟 tree/blob/404/403/truncated。
  - 断言 `blob_sha` 填充、同 blob 去重、detectors 不感知 source。
  - 真实仓库 `@pytest.mark.slow` 对比 tarball/API 的 findings 一致性（抽样）。

#### 3.5.2 SQLite 持久化、历史、导出

- `storage/base.py` 定义 `ReportRepository`（V1 已有协议，移入）。
- `storage/sqlite.py`：

```sql
CREATE TABLE IF NOT EXISTS reports (
  report_id TEXT PRIMARY KEY,
  owner TEXT NOT NULL,
  name TEXT NOT NULL,
  commit_sha TEXT NOT NULL,
  analyzer_version TEXT NOT NULL,
  policy_version TEXT NOT NULL,
  target_platform TEXT NOT NULL,
  analyzed_at TEXT NOT NULL,
  report_json TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_reports_repo
  ON reports(owner, name, analyzed_at DESC);

CREATE TABLE IF NOT EXISTS ai_cache (         -- V1.2 使用；V1.1 可先建
  cache_key TEXT PRIMARY KEY,
  report_id TEXT NOT NULL,
  model TEXT NOT NULL,
  prompt_version TEXT NOT NULL,
  advice_json TEXT NOT NULL,
  created_at TEXT NOT NULL
);
```

- 实现：
  - `sqlite3.connect(DATABASE_PATH, check_same_thread=False)`；WAL。
  - `save`：`INSERT OR REPLACE`；`get`：反序列化；`list_by_repo`：返回摘要（不反序列化整份）。
  - JSON 用 `report.model_dump_json()`；读取 `Report.model_validate_json()`。
- 迁移：V1 内存 repo 保留为测试/降级实现；`config` 选 SQLite 默认；启动时建表。
- 历史页：`GET /history?repo=owner/name`；列表显示 commit/时间/分数/等级/平台。
- 导出：
  - `GET /api/reports/{id}/export?format=json` → `application/json` attachment。
  - `format=md` → Markdown（摘要、分数、Top 风险、证据、commit、覆盖率）。
- 测试：重启进程后 `get` 仍在；导出内容含 commit/覆盖率/findings/scores。

#### 3.5.3 评分 v2 + 平台矩阵

**只写增量/覆盖，V1 表继续有效。**

新增/覆盖规则：

| rule_id / 条件 | 维度 | 扣分变化 |
| --- | --- | --- |
| `deps.unpinned_versions`（无 lockfile 或 `*`/`latest` 无上限） | build | medium 10 |
| `paths.absolute`（`/opt/`、`/var/`、`/srv/`、`/usr/local/`） | portability | medium 10/处，封顶 30 |
| `paths.absolute`（CI/Docker 上下文） | portability | 0（info） |
| `secrets.pattern`（AWS `AKIA`、Aliyun `LTAI`、GitHub `ghp_`/`github_pat_`、Slack `xox[baprs]-`、Google `AIza`、JWT） | security | critical/high，按类型 |
| 敏感文件（`id_rsa`、`*.pem`、`credentials.json`、`.npmrc`、`.aws/credentials`、`kubeconfig`） | security | high 25 |
| `.env` 有真实值 | security | critical 80，封顶 49 |
| `windows.script`（有替代） | portability | 5 |

**平台矩阵**（覆盖 V1 对应规则）：

| 发现 | linux_ci | windows | cross_platform |
| --- | --- | --- | --- |
| Windows-only 启动，无替代 | high 30 | info 0 | medium 10 |
| Windows 脚本 + 有替代 | low 5 | info 0 | low 5 |
| 仅 `.sh` 启动，无 Windows 方式 | info 0 | medium 10 | medium 10 |
| 源码 `C:\...` 用户路径 | high 15 | medium 8 | high 15 |
| 源码 `/Users/`、`/home/` | high 15 | high 15 | high 15 |
| 文档/测试路径示例 | low 3 | low 3 | low 3 |
| CI 白名单/Docker 正常路径 | info 0 | info 0 | info 0 |

- `policy_version = "2.0-matrix"`。
- `ScoringPolicy.score(findings, target_platform)` 纯函数；同一 findings 可重复评分。
- `POST /api/reports/{id}/rescore {target_platform}`：
  - 读取 `Report.checks` 原始 findings；
  - 用 v2 policy 生成 `ScoreResult`，用其 `findings`/`scores` 返回新 `Report`；
  - 返回新 `Report` JSON（不重扫、不覆盖原报告；UI 用返回值渲染）。
- 测试：同一 fixture 在三个平台下的分数/严重度快照；critical 封顶；V1 规则兼容。

#### 3.5.4 检测器深化（只写增量）

> 在 V1 模块内扩展；不改 `CheckResult`/`Finding` 契约。

- 扫描硬超时（V1.1）：把 detector 扫描放进子进程/worker，设置 `RLIMIT_CPU`/墙钟超时；或使用 `regex` 库 timeout（施工时先验证 API）。V1 的简单模式 + 行长/匹配上限 + 对抗性测试仍是第一道防线。

**README**：

- 输出每个章节的 `evidence`（标题 + 行号）与 `confidence`。
- License 也接受 `LICENSE`/`COPYING`；环境变量也接受 `.env.example`（作为 startup 证据）。
- 缺失章节区分核心/可选；`status` 更细。
- 测试：中文/英文/混合标题、全章节、极简、无 README。

**依赖**：

- 生态解析器：Node（package.json）、Python（pyproject.toml/requirements.txt/Pipfile）、Go（go.mod）、Rust（Cargo.toml）、Java（pom.xml/build.gradle）、Ruby（Gemfile）、PHP（composer.json）、.NET（*.csproj）、Dart（pubspec.yaml）。
- 锁文件/版本锁定/解析失败；monorepo 按目录逐个报告；Makefile/CMake 作为构建定义。
- `CheckResult.notes` 记录每个生态的清单/锁/包数；置信度。
- 测试：每个生态一个 fixture；坏 JSON/TOML/XML 不崩溃。

**启动**：

- 交叉验证：manifest scripts、Makefile、compose、Procfile、shell、README 命令；每项 pass/fail/unknown + 证据 + 置信度。
- 平台判定：Linux/CI 下只有 `.bat` 不完整；Windows 下只有 `.sh` 不完整；跨平台要求至少一个跨平台 runner。
- 测试：Node/Python/Go/Windows 项目各一。

**Windows**：

- 用途推断 + 跨平台替代 + 上下文定级；同一脚本多用途去重。
- 测试：四个扩展名、vendored、编码异常。

**路径**：

- 转义全变体（`C:\`/`C:\\`/`C:\\\\`）、UNC、`/opt/`/`/var/`/`/srv/`/`/usr/local/`、`file:///`。
- 上下文分类器细化；CI/Docker 白名单；用户名脱敏；每文件/行/kind 去重。
- 测试：正例/反例/转义/URL/占位符/CI 路径。

**密钥**：

- 扩展模式：AWS `AKIA[0-9A-Z]{16}`、Aliyun `LTAI[A-Za-z0-9]{12,}`、GitHub `gh[pousr]_[A-Za-z0-9]{36,}`/`github_pat_[A-Za-z0-9_]{20,}`、Slack `xox[baprs]-[A-Za-z0-9-]{10,}`、Google `AIza[0-9A-Za-z_-]{35}`、JWT `eyJ...`。
- 敏感文件名：`id_rsa`、`id_ed25519`、`*.pem`、`*.p12`、`*.pfx`、`credentials.json`、`.npmrc`、`.pypirc`、`.aws/credentials`、`kubeconfig`。
- 占位符/示例/test fixture 降级；同类型+值哈希聚合；最多 5 个位置。
- 历史扫描只写设计，不实现；README 说明 HEAD-only。
- 测试：每个模式正例 + 占位符反例；全链路脱敏。

#### 3.5.5 更新检查

- `GET /repos/{owner}/{repo}/commits/{branch}` → 最新 SHA（1 请求）；或 `git ls-remote` 兜底（不 clone）。
- 与 `Report.base_commit.sha` 比较：
  - 相同 → `{status: "up_to_date", report_id}`；直接返回缓存。
  - 不同 → `{status: "updated", old_sha, new_sha}`；UI 显示"可重新分析"按钮。
  - 失败/限流 → `{status: "unknown", error, last_checked_at}`；保留报告，显示 stale。
- 记录 `last_checked_at`；P2 再做定时/webhook。
- 测试：mock API 相同/不同/403；UI banner。

#### 3.5.6 UI 增强

- 保留 V1 报告页结构；新增：
  - ECharts 雷达图（四维）+ 风险分布环形图。
  - 筛选/搜索：类别、严重级别、文件类型。
  - 证据抽屉：点击发现展开文件:行、脱敏证据、建议。
  - 平台选择器：调用 rescore API，替换分数/严重度，不刷新整页。
  - 历史页：`/history?repo=...`。
  - 更新 banner：`check-update` 结果。
  - 导出按钮：JSON/Markdown。
- 数据源：`GET /api/reports/{id}` JSON；图表从同一 JSON 渲染，避免模板重复计算。
- 测试：手动 + Playwright/手动清单（V1.1 不强制自动化 UI 测试）。

#### 3.5.7 测试与 e2e

- 新增 fixture：每个生态一个；Windows 重；路径正反例；密钥扩展模式。
- 真实仓库 3–5 个，pin commit：干净 Python（FastAPI）、Node（Vue）、Windows 老项目、monorepo/多生态、超大仓库（验证拒绝）。
- 断言：报告生成、分数稳定、关键 finding 命中、错误态。
- `@pytest.mark.slow` 默认跳过，CI/本地手动跑。

### 3.6 V1.1 验收

- [ ] V1 验收全部仍通过。
- [ ] SQLite 重启后报告/历史仍在。
- [ ] Tree API source 生成同一 `Report`；检测器无改动；`blob_sha` 填充。
- [ ] 平台切换 <1s，事实不变，分数/严重度按矩阵变化。
- [ ] 检测器深化正反例通过；误报不增加。
- [ ] 更新检查相同/不同/失败三态正确。
- [ ] JSON/Markdown 导出内容完整。
- [ ] UI 图表/筛选/抽屉/历史可用。
- [ ] `make test` 通过；tag `v1.1-quality`。

### 3.7 给 V1.2 的扩展点

- `Report.ai` 已存在（V1 为 None）。
- `AIAdvisor` 协议预留；AI 输入只读 `Report`。
- SQLite `ai_cache` 表已建。
- `JobRunner` 可加 AI 阶段/独立任务。
- Docker 化只加 `Dockerfile`/env，不改业务代码。

---

## 4. V1.2 加分版（增量）

> 只写 V1.1 没有的部分。V1.1 的功能、契约、测试继续有效。

### 4.1 目标与范围（DoD）

- DeepSeek AI 接入建议（建议层，不改分数）。
- `AI_USAGE.md`。
- Dockerfile + 本地容器运行；线上部署可选。
- AI 失败/无 key 优雅降级。

### 4.2 前置条件

- V1.1 完成并打 tag。
- `DEEPSEEK_API_KEY`（用户已有）；网络可访问 DeepSeek。
- 可选：Docker。

### 4.3 V1.2 新增/变更文件

新增：

- `app/ai/advisor.py`、`prompts.py`、`input_builder.py`
- `app/templates/partials/_ai_panel.html`
- `AI_USAGE.md`（项目根）
- `Dockerfile`
- `tests/unit/test_ai_advisor.py`

变更：

- `app/config.py`：AI 配置。
- `app/api/routes.py`：AI 触发/查询、Docker healthcheck 不变。
- `report.html`：AI 面板。
- `README.md`：AI 配置、Docker 运行。

### 4.4 V1.2 施工顺序

| 步骤 | 任务 | 验收 |
| --- | --- | --- |
| 1 | AI 输入 builder + 规则建议 | 无 key 也能给确定性建议 |
| 2 | DeepSeek advisor + 校验/重试/降级 | mock 响应用例全过 |
| 3 | AI API + UI 面板 | 加载/成功/失败/禁用四态 |
| 4 | 缓存 + 脱敏测试 | 同 commit 不重复调用 |
| 5 | `AI_USAGE.md` | 工具、验证、至少 1 条纠错 |
| 6 | Dockerfile + 本地容器 | `docker run` 可访问 |
| 7 | 线上部署（可选）+ 录屏 | tag `v1.2-bonus` |

### 4.5 V1.2 详细设计

#### 4.5.1 AI 输入 builder

- 只从 `Report` 取：
  - 仓库元数据（owner/name/language/license/stars/archived）。
  - 从 `Report.repo_context` 取 README 标题列表 + 截断摘要（≤4000 字符）。
  - 从 `Report.repo_context` 取依赖摘要（生态/清单/lockfile/包数）。
  - 评分四维/总分/等级。
  - Top 10 findings：`finding_id`、`title`、`severity`、`file`、`context`、`evidence_masked`、`recommendation`。
  - 目标平台。
- 不发送：完整源码、完整 README、`.env` 值、完整密钥、Git 历史。
- 再次脱敏：任何字符串过 `mask_secret`；证据只发脱敏值。
- 输入 JSON 总字符 ≤ `AI_MAX_INPUT_CHARS`；超长按优先级截断 README 摘要。

#### 4.5.2 DeepSeek 调用

- `POST {DEEPSEEK_BASE_URL}/chat/completions`。
- Headers：`Authorization: Bearer <DEEPSEEK_API_KEY>`、`Content-Type: application/json`。
- Body：`model`、`messages`（system + user JSON）、`temperature=0.2`、`max_tokens=1200`、`response_format={"type":"json_object"}`（若接口支持；不支持则解析 + 校验）。
- 超时 `AI_TIMEOUT_SECONDS`；失败重试 1 次；仍失败 → `AIAdvice(status="error")` + `error`。
- 无 key / `AI_ENABLED=false` → `AIAdvice(status="disabled")`，不报错。

**System prompt（固定）**：

```text
You are an onboarding advisor for a Git repository health report.
Use ONLY the facts in the supplied JSON. Do not invent files, paths, or findings.
Return strict JSON matching this schema:
{"summary": str, "onboarding_steps": [{"action": str, "reason": str, "evidence": [str]}], "top_risks": [{"finding_id": str, "plain_explanation": str, "suggested_fix": str}], "quick_checklist": [str]}
Rules:
- summary <= 120 chars.
- 3-5 onboarding_steps; evidence must be from the supplied file paths/README headings.
- top_risks must reference supplied finding_id values only; max 5.
- quick_checklist max 10 items.
- No secrets, no code blocks, no claims outside the facts.
```

**校验**：

- Pydantic `AIAdviceContent`；字段/长度/数量。
- `top_risks[*].finding_id` 必须存在于 `input.findings`。
- `onboarding_steps[*].evidence` 必须是输入文件路径或 README 标题；不合法则过滤该条。
- 任一致命错误 → 重试 1 次（把校验错误附在 user 消息）；仍失败 → 规则建议兜底。

#### 4.5.3 规则建议兜底

- 无 key/失败时仍展示：
  - 根据分数/等级给一句话；
  - Top 3 high/critical findings 的 `recommendation`；
  - 按类别给 3–5 条固定接入步骤（安装→配置→运行→安全）。
- 文案标注"规则建议"，不是 AI。

#### 4.5.4 缓存

- 表 `ai_cache`（V1.1 已建）。
- Key：`sha1(report_id + target_platform + prompt_version + model)`。
- 命中直接返回；不重复调用。
- `prompt_version = "v1"`；改 prompt 必须升版本。
- 失败结果不缓存（或短 TTL 60s），避免坏结果长期保留。

#### 4.5.5 API 与 UI

- `POST /api/reports/{id}/ai`：
  - 若缓存命中 → `200 {status:"ok", advice}`。
  - 否则启动线程/任务，返回 `202 {status:"pending"}`；同一 report 单飞去重。
- `GET /api/reports/{id}/ai` → `AIAdvice`。
- UI `_ai_panel.html`：
  - 四态：disabled / loading / ok / error。
  - 显示模型、生成时间、"AI 生成，仅供参考；分数由确定性规则计算"。
  - 失败显示"AI 建议暂不可用"，规则建议仍显示。
  - 内容转义；不渲染 HTML。
- 测试：
  - mock DeepSeek 有效 JSON → ok。
  - 坏 JSON/超时 → error + 规则建议。
  - 无 key → disabled。
  - 请求体检查：无完整密钥、无完整源码。
  - AI 前后 `Report.scores` 不变。

#### 4.5.6 `AI_USAGE.md`

必须包含：

1. 使用的 AI 工具（如 Claude Code / Cursor / DeepSeek / ChatGPT）。
2. 关键提示词或截图（可摘要）。
3. 如何验证 AI 输出（测试、官方文档、真实仓库、diff review）。
4. **至少 1 条真实"AI 答错但被发现"的记录**：提示词 → AI 输出 → 如何发现 → 修复。
5. 不要编造；记录开发过程中真实发生的问题。

建议格式：

```markdown
## 工具
- Claude Code：脚手架、检测器、测试
- DeepSeek：产品内 AI 建议（DeepSeek API）

## 验证方法
- 单测/fixture 正反例
- 官方文档核对（GitHub API/tarball、DeepSeek JSON）
- 真实仓库 pin commit 冒烟
- 手工 diff review

## AI 纠错记录
| # | 场景 | AI 输出 | 如何发现 | 修复 |
|---|---|---|---|---|
| 1 | Windows 路径正则 | 只匹配单反斜杠 | fixture `C:\\\\Users` 失败 | 改为 `\\+` 多反斜杠 |
```

#### 4.5.7 Docker / 线上部署（可选）

- `Dockerfile`：
  - `python:3.13-slim`；非 root 用户；安装 `requirements.txt`；复制 `app/`、`docs/`、`AI_USAGE.md`；`EXPOSE 8000`；`HEALTHCHECK` `/healthz`。
  - 启动：`uvicorn app.main:app --host 0.0.0.0 --port 8000`。
- 运行：
  ```bash
  docker build -t repo-inspector .
  docker run -p 8000:8000 \
    -e GITHUB_TOKEN=... \
    -e DEEPSEEK_API_KEY=... \
    -e AI_ENABLED=true \
    -v $(pwd)/data:/data \
    -e DATABASE_PATH=/data/repo.db \
    repo-inspector
  ```
- 线上：
  - 容器平台（Render/Railway/Fly/VPS）；不要 serverless（下载/分析长任务）。
  - 反向代理超时 ≥ 180s；单实例并发 ≤ 2；IP 限流。
  - SQLite 放持久卷；或 V2 换 Postgres。
  - 环境变量只放平台 secret，不入镜像/仓库。
  - 容器资源：`--memory=1g --cpus=1`；更高要求时把分析放进子进程并设 `RLIMIT_AS`/`RLIMIT_CPU`，或线上直接用 Tree API。
- 健康检查：`/healthz` 返回 `{"status":"ok"}`；不检查外部 API（避免误报）。

### 4.6 V1.2 验收

- [ ] 无 key/AI 关闭：报告正常，AI 区块显示禁用；规则建议可用。
- [ ] 有 key：AI 摘要/步骤/风险解释/清单可用，标注模型/时间/免责声明。
- [ ] 坏 JSON/超时：AI 区块降级，不阻塞报告。
- [ ] AI 不改主分数；请求体无完整密钥/源码。
- [ ] 缓存命中不重复调用；同 report 单飞。
- [ ] `AI_USAGE.md` 含至少 1 条真实纠错记录。
- [ ] `docker build/run` 可访问；数据卷持久化。
- [ ] `make test` 通过；tag `v1.2-bonus`。

### 4.7 后续扩展（不在 48h 内）

- 增量分析：Tree API blob SHA + 按文件缓存，只重扫变更。
- Webhook/定时检查：push 事件入队。
- GitLab/Gitee：`RepoSource` 新增实现 + archive API。
- 多用户/队列：JobRunner 换 RQ/Celery；SQLite 换 Postgres。
- 历史密钥扫描：`git log -S` 或 GitHub API 历史；注意隐私与成本。

---

## 5. 附录

### A. 报告 JSON 示例

以 `app/fixtures/demo_report.json` 为准；V1 第 2 步必须创建。最小结构：

```json
{
  "schema_version": "1.0",
  "report_id": "demo",
  "analyzer_version": "1.0.0",
  "policy_version": "1.0-linux-simple",
  "repo": {"provider":"github","owner":"owner","name":"repo","url":"https://github.com/owner/repo","default_branch":"main"},
  "base_commit": {"sha":"full-sha","short_sha":"abc1234","url":"https://github.com/owner/repo/commit/full-sha"},
  "analyzed_at": "2026-11-27T10:00:00Z",
  "target_platform": "linux_ci",
  "coverage": {"eligible_files":120,"scanned_files":110,"ratio":0.917,"skipped":[{"path":"assets/logo.png","reason":"binary"}],"notes":[]},
  "repo_context": {"readme_path":"README.md","readme_headings":["Install","Usage"],"readme_excerpt":"...","manifests_summary":[]},
  "checks": [],
  "findings": [],
  "scores": {"total":77,"grade":"B","dimensions":{"docs":30,"build":100,"portability":55,"security":100},"deductions":[],"capped":false,"policy_version":"1.0-linux-simple"},
  "ai": null,
  "timing": {"fetch_ms":4200,"scan_ms":800,"score_ms":10,"total_ms":5010}
}
```

### B. 检测规则索引（不重复正文）

| 规则 | V1 | V1.1 |
| --- | --- | --- |
| README 章节 | 2.5.4 | 3.5.4 增量 |
| 依赖清单 | 2.5.4 | 3.5.4 增量 |
| 启动脚本 | 2.5.4 | 3.5.4 增量 |
| Windows 脚本 | 2.5.4 | 3.5.4 增量 |
| 硬编码路径 | 2.5.4 | 3.5.4 增量 |
| 密钥 | 2.5.4 | 3.5.4 增量 |
| 评分 | 2.5.5 | 3.5.3 增量 |
| 获取 | 2.5.3 tarball | 3.5.1 Tree API |
| UI | 2.5.2 | 3.5.6 增量 |
| 持久化 | 无（内存） | 3.5.2 SQLite |
| AI | 无 | 4.5 |

### C. 测试 fixture 清单

| fixture | 用途 |
| --- | --- |
| `app/fixtures/demo_report.json` | UI mock + 契约测试 |
| `repos/clean-python/` | README 全、requirements + lock、run 命令 |
| `repos/windows-only/` | `.bat/.ps1`、`C:\` 路径、无跨平台替代 |
| `repos/secrets/` | 假 `sk-`/AKID/Bearer/PEM/.env（**仅假值**） |
| `repos/paths/` | 转义路径/UNC/Users/home/URL/占位符反例 |
| `repos/monorepo/` | 多生态、多锁文件（V1.1） |
| `repos/broken/` | 坏 JSON/TOML、二进制、坏编码、空文件 |
| `tarballs/evil.tar.gz` | `../evil`、绝对路径、符号链接、超大、GBK |
| `tarballs/bomb-gnu-longname.tar.gz` | 伪造成 10GB 的 GNU longname header |
| `tarballs/bomb-pax.tar.gz` | 伪造成 10GB 的 PAX header |
| `tarballs/bomb-zero.tar.gz` | 高压缩比 gzip 炸弹（用很小的 `max_total` 测） |
| `tarballs/clean.tar.gz` | 正常小仓库 |

### D. 演示仓库与录屏脚本

项目名：repo-inspector。

演示仓库（5 个，pin commit）：

1. `tiangolo/fastapi`：Python，README/依赖规范。
2. `vuejs/core`（或 `vuejs/vue`）：Node，monorepo（V1.1 演示）。
3. 一个带 `.bat`/`.ps1` 的 Windows 项目（选小仓库，如 `coreybutler/nvm-windows`，以实际内容为准）。
4. 自建 `repo-inspector-demo-secrets`：故意放假 `sk-`、AKID、`.env`，用于安全演示（绝不使用真实泄露密钥）。
5. 一个无 README 或文档很弱的小仓库（现场选，pin commit）。

录屏 2–3 分钟：

1. 首页输入 URL → 进度 → 报告页。
2. 指出分数、四维、Top 风险、commit、覆盖率。
3. 展开一条证据（脱敏）。
4. 触发一个异常（私有/超大）展示错误文案。
5. （V1.1）切换目标平台，分数变化。
6. （V1.2）AI 建议 + 免责声明。

### E. 常见错误排查

| 现象 | 原因 | 处理 |
| --- | --- | --- |
| 403/429 | GitHub 匿名限流 | 配 `GITHUB_TOKEN`；检查 `X-RateLimit-Reset` |
| tarball 下载慢/超时 | 仓库大/网络 | 检查 `MAX_TARBALL_MB`；换小仓库 |
| tar 元数据/解压炸弹 | tarfile 按 header size 读取 | 确认走 `LimitedReader`；返回 `EXTRACT_LIMIT` |
| 扫描卡死/超时 | 正则回溯/超长行 | 检查 `MAX_LINE_LENGTH`/正则安全；返回 `EXTRACT_LIMIT`/`ANALYSIS_TIMEOUT` |
| 进度页一直转圈 | `failed` 分支未停止轮询 | 确认错误碎片无 `hx-trigger`；成功用 `HX-Redirect` |
| 进度页显示 JSON | HTMX 调了 `/api/*` | HTML 端点与 JSON API 分离 |
| 覆盖率低 | 文件被跳过 | 查看 `coverage.skipped`；调整 `MAX_FILE_MB`/vendor 规则 |
| 密钥误报 | 占位符/示例 | 补占位符排除；检查 `.env.example` |
| 路径误报 | URL/CI 路径 | 补白名单；检查 context 分类 |
| AI 失败 | key/超时/坏 JSON | 看 `AIAdvice.error`；规则建议兜底 |
| SQLite 写失败 | 目录不存在/权限 | 创建 `data/`；检查卷权限 |
| 页面 XSS | `|safe` 未转义 | 禁止 `|safe`；证据/AI 内容转义 |

### F. Git 与版本

- 开工 `git init`；`main` 始终可运行。
- tag：`v1.0-core` → `v1.1-quality` → `v1.2-bonus`。
- 每版完成跑验收清单再打 tag。
- 不提交 `.env`、`data/`、真实密钥、临时报告。
- 提交前自扫描本仓库：`/api/analyze` 指向自己的 GitHub 仓库，确认无密钥误报/漏报。
