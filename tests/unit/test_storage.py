from datetime import datetime, timedelta, timezone

from app.core.schemas import (
    BaseCommit,
    Coverage,
    DimensionScores,
    Grade,
    RepoMeta,
    Report,
    ScoreBreakdown,
)
from app.storage.memory import MemoryReportRepository

_NOW = datetime(2026, 11, 28, 12, 0, tzinfo=timezone.utc)


def _report(
    report_id: str,
    *,
    owner: str = "octocat",
    name: str = "Hello-World",
    analyzed_at: datetime = _NOW,
    total: int = 90,
    grade: Grade = Grade.A,
) -> Report:
    sha = (report_id * 40)[:40]
    return Report(
        report_id=report_id,
        analyzer_version="1.0.0",
        policy_version="1.0-linux-simple",
        repo=RepoMeta(
            owner=owner,
            name=name,
            url=f"https://github.com/{owner}/{name}",
            default_branch="main",
        ),
        base_commit=BaseCommit(
            sha=sha,
            short_sha=sha[:7],
            url=f"https://github.com/{owner}/{name}/commit/{sha}",
        ),
        analyzed_at=analyzed_at,
        coverage=Coverage(),
        checks=[],
        findings=[],
        scores=ScoreBreakdown(
            total=total,
            grade=grade,
            dimensions=DimensionScores(),
            policy_version="1.0-linux-simple",
        ),
    )


def test_save_and_get_are_defensive_copies() -> None:
    repository = MemoryReportRepository()
    report = _report("r1")
    repository.save(report)

    report.repo.name = "mutated-after-save"
    stored = repository.get("r1")
    assert stored is not None
    assert stored.repo.name == "Hello-World"

    stored.repo.name = "mutated-after-get"
    again = repository.get("r1")
    assert again is not None
    assert again.repo.name == "Hello-World"


def test_get_missing_returns_none() -> None:
    repository = MemoryReportRepository()
    assert repository.get("does-not-exist") is None


def test_delete_removes_report_and_is_idempotent() -> None:
    repository = MemoryReportRepository()
    repository.save(_report("r-delete"))

    assert repository.delete("r-delete") is True
    assert repository.get("r-delete") is None
    assert repository.delete("r-delete") is False


def test_list_by_repo_filters_sorts_limits_and_summarizes() -> None:
    repository = MemoryReportRepository()
    older = _report(
        "old",
        analyzed_at=_NOW - timedelta(hours=2),
        total=88,
        grade=Grade.A,
    )
    newest = _report(
        "new",
        analyzed_at=_NOW,
        total=72,
        grade=Grade.B,
    )
    middle = _report(
        "mid",
        analyzed_at=_NOW - timedelta(hours=1),
        total=55,
        grade=Grade.C,
    )
    other_repo = _report("other", name="Spoon-Knife")
    other_owner = _report("owner", owner="someone-else")
    for item in (older, newest, middle, other_repo, other_owner):
        repository.save(item)

    summaries = repository.list_by_repo("octocat", "Hello-World")

    assert [item["report_id"] for item in summaries] == ["new", "mid", "old"]
    assert set(summaries[0]) == {
        "report_id",
        "commit",
        "analyzed_at",
        "total",
        "grade",
        "platform",
    }
    assert summaries[0]["commit"] == newest.base_commit.short_sha
    assert summaries[0]["analyzed_at"] == newest.analyzed_at.isoformat()
    assert summaries[0]["total"] == 72
    assert summaries[0]["grade"] == "B"
    assert summaries[0]["platform"] == "linux_ci"

    assert [
        item["report_id"]
        for item in repository.list_by_repo("octocat", "Hello-World", limit=2)
    ] == ["new", "mid"]
    assert repository.list_by_repo("octocat", "Hello-World", limit=0) == []
    assert repository.list_by_repo("nobody", "nothing") == []
