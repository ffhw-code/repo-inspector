from app.core.schemas import (
    CheckId,
    CheckResult,
    CheckStatus,
    DimensionScores,
    Grade,
    ScoreBreakdown,
    ScoreResult,
    Severity,
    TargetPlatform,
    make_report_id,
)
from app.core.pipeline import analyze, build_repo_context
from app.detectors.base import make_finding
from app.storage.memory import MemoryReportRepository


class FakeSource:
    def __init__(self, snapshot):
        self.snapshot = snapshot
        self.urls: list[str] = []

    def fetch(self, url: str):
        self.urls.append(url)
        return self.snapshot


class StubDetector:
    check_id = CheckId.README

    def __init__(self, finding):
        self.finding = finding
        self.snapshots = []

    def run(self, snapshot):
        self.snapshots.append(snapshot)
        return CheckResult(
            check_id=CheckId.README,
            status=CheckStatus.WARN,
            summary="stub detector ran",
            findings=[self.finding.model_copy(deep=True)],
        )


class StubPolicy:
    version = "9.9-test"

    def __init__(self):
        self.calls = []

    def score(self, findings, target_platform):
        self.calls.append((findings, target_platform))
        scored = [
            finding.model_copy(
                deep=True,
                update={
                    "severity": Severity.HIGH,
                    "deduction": 7,
                },
            )
            for finding in findings
        ]
        scores = ScoreBreakdown(
            total=82,
            grade=Grade.B,
            dimensions=DimensionScores(
                docs=90,
                build=80,
                portability=75,
                security=85,
            ),
            capped=False,
            policy_version=self.version,
        )
        return ScoreResult(findings=scored, scores=scores)


def _raw_finding():
    return make_finding(
        CheckId.README,
        "readme.missing_section",
        "README 缺少安装说明",
        rationale="新用户无法快速运行项目。",
        recommendation="补充安装与启动说明。",
        file="README.md",
        line=1,
    )


def test_analyze_assembles_report_and_saves(make_snapshot) -> None:
    snapshot = make_snapshot(
        {
            "README.md": "# Demo\n\n## Install\n\npip install demo\n",
            "requirements.txt": "requests==2.31.0\n",
            "app.py": "print('hello')\n",
        }
    )
    source = FakeSource(snapshot)
    detector = StubDetector(_raw_finding())
    policy = StubPolicy()
    repository = MemoryReportRepository()
    phases: list[tuple[str, float]] = []

    report = analyze(
        "https://github.com/octocat/Hello-World",
        source=source,
        detectors=[detector],
        policy=policy,
        repository=repository,
        on_phase=lambda phase, progress: phases.append((phase, progress)),
    )

    assert source.urls == ["https://github.com/octocat/Hello-World"]
    assert len(detector.snapshots) == 1
    assert detector.snapshots[0] is snapshot
    assert len(policy.calls) == 1
    scored_input, platform = policy.calls[0]
    assert scored_input[0].severity is None
    assert platform is TargetPlatform.LINUX_CI

    assert report.report_id == make_report_id(
        snapshot.meta.owner,
        snapshot.meta.name,
        snapshot.base_commit.sha,
    )
    assert report.analyzer_version == "1.0.0"
    assert report.policy_version == "9.9-test"
    assert report.target_platform is TargetPlatform.LINUX_CI
    assert report.ai is None
    assert report.analyzed_at.tzinfo is not None

    assert len(report.checks) == 1
    assert report.checks[0].findings[0].severity is None
    assert report.checks[0].findings[0].deduction == 0
    assert report.findings[0].severity is Severity.HIGH
    assert report.findings[0].deduction == 7
    assert report.scores.total == 82
    assert report.scores.grade is Grade.B

    assert phases == [
        ("fetching", 25.0),
        ("scanning", 60.0),
        ("scoring", 85.0),
    ]
    assert report.timing.fetch_ms >= 0
    assert report.timing.scan_ms >= 0
    assert report.timing.score_ms >= 0
    assert report.timing.total_ms >= 0
    assert repository.get(report.report_id) is not None
    assert repository.get(report.report_id).report_id == report.report_id


def test_analyze_works_without_optional_callback_or_repository(
    make_snapshot,
) -> None:
    snapshot = make_snapshot({"app.py": "print('hello')\n"})
    policy = StubPolicy()

    report = analyze(
        "https://github.com/octocat/Hello-World",
        source=FakeSource(snapshot),
        detectors=[],
        policy=policy,
    )

    assert report.findings == []
    assert report.checks == []
    assert policy.calls[0][1] is TargetPlatform.LINUX_CI


def test_build_repo_context_readme_and_manifest_summaries(
    make_snapshot,
) -> None:
    readme = "# Project\n\n## Install\n\n" + ("line\n" * 1000)
    snapshot = make_snapshot(
        {
            "README.md": readme,
            "package.json": (
                '{"dependencies": {"a": "1", "b": "2"}, '
                '"devDependencies": {"c": "3"}}'
            ),
            "requirements.txt": "# comment\nrequests==2.31.0\nflask\n",
            "pyproject.toml": (
                '[project]\ndependencies = ["pytest", "httpx"]\n'
            ),
            "go.mod": (
                "module example.com/demo\n\n"
                "require (\n"
                "\tgithub.com/a/b v1.0.0\n"
                ")\n"
            ),
            "Pipfile": '[packages]\nrequests = "*"\n',
            "Makefile": ".PHONY: test\n\ntest:\n\tpytest\n",
        }
    )

    context = build_repo_context(snapshot, [])

    assert context.readme_path == "README.md"
    assert context.readme_headings == ["Project", "Install"]
    assert len(context.readme_excerpt) == 4000
    assert context.readme_excerpt.startswith("# Project")

    by_path = {
        item["path"]: item for item in context.manifests_summary
    }
    assert by_path["package.json"]["kind"] == "npm"
    assert by_path["package.json"]["dependency_count"] == 3
    assert by_path["requirements.txt"]["kind"] == "pip"
    assert by_path["requirements.txt"]["dependency_count"] == 2
    assert by_path["pyproject.toml"]["dependency_count"] == 2
    assert by_path["go.mod"]["dependency_count"] == 1
    assert by_path["Pipfile"]["dependency_count"] == 1
    assert by_path["Makefile"]["target_count"] == 2


def test_build_repo_context_handles_missing_readme(make_snapshot) -> None:
    snapshot = make_snapshot({"app.py": "print('hello')\n"})

    context = build_repo_context(snapshot)

    assert context.readme_path is None
    assert context.readme_headings == []
    assert context.readme_excerpt == ""
    assert context.manifests_summary == []
