"""V1 core data contract for repo-inspector.

Frozen against docs/DESIGN.md 1.3. Detectors produce facts, the scoring policy
fills severity/deduction, and the UI consumes ``Report`` only.
"""

import hashlib
from datetime import datetime
from enum import Enum
from typing import Literal, Protocol

from pydantic import BaseModel, Field, field_validator

from app.config import ANALYZER_VERSION

SCHEMA_VERSION = "1.0"


# 1.3.1 Enums


class TargetPlatform(str, Enum):
    LINUX_CI = "linux_ci"
    WINDOWS = "windows"
    CROSS_PLATFORM = "cross_platform"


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


# 1.3.2 Repositories and files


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
    blob_sha: str | None = None
    context: FileContext = FileContext.UNKNOWN


class SkippedFile(BaseModel):
    path: str
    reason: Literal[
        "binary",
        "too_large",
        "vendor",
        "encoding",
        "limit",
        "lfs_pointer",
        "submodule",
        "other",
    ]
    detail: str | None = None


class Coverage(BaseModel):
    eligible_files: int = 0
    scanned_files: int = 0
    ratio: float = 0.0
    skipped: list[SkippedFile] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)

    @field_validator("ratio")
    @classmethod
    def _round_ratio(cls, value: float) -> float:
        return round(value, 3)


# 1.3.3 Findings and check results


class Finding(BaseModel):
    id: str
    check_id: CheckId
    rule_id: str
    title: str
    file: str | None = None
    line: int | None = None
    evidence_masked: str | None = None
    rationale: str
    recommendation: str
    confidence: Confidence = Confidence.MEDIUM
    context: FileContext = FileContext.UNKNOWN
    tags: list[str] = Field(default_factory=list)
    severity: Severity | None = None
    deduction: int = 0
    policy_dependent: bool = False


class CheckResult(BaseModel):
    check_id: CheckId
    status: CheckStatus
    summary: str
    findings: list[Finding] = Field(default_factory=list)
    confidence: Confidence = Confidence.MEDIUM
    notes: list[str] = Field(default_factory=list)


# 1.3.4 Scoring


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
    findings: list[Finding]
    scores: ScoreBreakdown


# 1.3.5 Report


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
    readme_excerpt: str = ""
    manifests_summary: list[dict] = Field(default_factory=list)


class Report(BaseModel):
    schema_version: str = SCHEMA_VERSION
    report_id: str
    analyzer_version: str
    policy_version: str
    repo: RepoMeta
    base_commit: BaseCommit
    analyzed_at: datetime
    target_platform: TargetPlatform = TargetPlatform.LINUX_CI
    coverage: Coverage
    repo_context: RepoContext = Field(default_factory=RepoContext)
    checks: list[CheckResult]
    findings: list[Finding]
    scores: ScoreBreakdown
    ai: AIAdvice | None = None
    timing: Timing = Field(default_factory=Timing)


# 1.3.6 Jobs and errors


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


# 1.3.7 Extension protocols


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


class AIAdvisor(Protocol):
    def advise(self, report: Report) -> AIAdvice: ...


# 1.3.8 Identifier helpers


def make_report_id(owner: str, name: str, sha: str) -> str:
    raw = f"{owner}/{name}@{sha}:{ANALYZER_VERSION}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()


def make_finding_id(
    check_id: CheckId,
    rule_id: str,
    file: str | None,
    line: int | None,
    evidence: str | None,
) -> str:
    raw = "".join(
        [
            rule_id,
            file if file is not None else "",
            str(line) if line is not None else "",
            evidence if evidence is not None else "",
        ]
    )
    digest = hashlib.sha1(raw.encode("utf-8")).hexdigest()[:8]
    return f"{check_id.value}-{digest}"
