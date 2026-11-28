import time
from types import SimpleNamespace

import pytest

import app.core.jobs as jobs_module
from app.core.errors import RepoError
from app.core.jobs import JobRunner
from app.core.schemas import TargetPlatform
from app.storage.memory import MemoryReportRepository

_URL = "https://github.com/octocat/Hello-World"


def _wait_for_terminal(runner: JobRunner, job_id: str, timeout: float = 2.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        state = runner.get(job_id)
        if state is not None and state.status in ("succeeded", "failed"):
            return state
        time.sleep(0.01)
    pytest.fail(f"job {job_id} did not finish in {timeout}s")


def test_submit_runs_analyze_and_marks_success(monkeypatch) -> None:
    observed = {}
    phases: list[tuple[str, float]] = []

    def fake_analyze(url, *, source=None, repository=None, on_phase=None):
        observed["url"] = url
        observed["source"] = source
        observed["repository"] = repository
        if on_phase is not None:
            on_phase("fetching", 25.0)
            phases.append(("fetching", 25.0))
            on_phase("scanning", 60.0)
            phases.append(("scanning", 60.0))
            on_phase("scoring", 85.0)
            phases.append(("scoring", 85.0))
        return SimpleNamespace(report_id="report-1")

    monkeypatch.setattr(jobs_module, "analyze", fake_analyze)
    repository = MemoryReportRepository()
    source = object()
    runner = JobRunner(source=source, repository=repository, max_workers=1)

    job_id = runner.submit(_URL, TargetPlatform.LINUX_CI)
    state = _wait_for_terminal(runner, job_id)

    assert observed["url"] == _URL
    assert observed["source"] is source
    assert observed["repository"] is repository
    assert phases == [
        ("fetching", 25.0),
        ("scanning", 60.0),
        ("scoring", 85.0),
    ]
    assert state.status == "succeeded"
    assert state.phase == "done"
    assert state.progress == 100.0
    assert state.report_id == "report-1"
    assert state.error is None
    assert runner.repo is repository
    assert runner.repository is repository


def test_get_returns_a_copy(monkeypatch) -> None:
    def fake_analyze(url, *, source=None, repository=None, on_phase=None):
        return SimpleNamespace(report_id="report-copy")

    monkeypatch.setattr(jobs_module, "analyze", fake_analyze)
    runner = JobRunner(source=object(), max_workers=1)
    job_id = runner.submit(_URL, TargetPlatform.LINUX_CI)
    _wait_for_terminal(runner, job_id)

    returned = runner.get(job_id)
    returned.progress = 1.0
    returned.status = "failed"

    stored = runner.get(job_id)
    assert stored.progress == 100.0
    assert stored.status == "succeeded"


def test_repo_error_becomes_failed_job(monkeypatch) -> None:
    def fake_analyze(url, *, source=None, repository=None, on_phase=None):
        raise RepoError(
            "REPO_NOT_FOUND",
            "仓库不存在或为私有",
            "确认仓库公开后重试",
        )

    monkeypatch.setattr(jobs_module, "analyze", fake_analyze)
    runner = JobRunner(source=object(), max_workers=1)
    job_id = runner.submit(_URL, TargetPlatform.LINUX_CI)
    state = _wait_for_terminal(runner, job_id)

    assert state.status == "failed"
    assert state.error is not None
    assert state.error.code == "REPO_NOT_FOUND"
    assert state.error.message == "仓库不存在或为私有"
    assert state.error.hint == "确认仓库公开后重试"
    assert state.report_id is None


def test_unknown_exception_is_sanitized(monkeypatch) -> None:
    def fake_analyze(url, *, source=None, repository=None, on_phase=None):
        raise RuntimeError("secret path /tmp/internal and traceback")

    monkeypatch.setattr(jobs_module, "analyze", fake_analyze)
    runner = JobRunner(source=object(), max_workers=1)
    job_id = runner.submit(_URL, TargetPlatform.LINUX_CI)
    state = _wait_for_terminal(runner, job_id)

    assert state.status == "failed"
    assert state.error is not None
    assert state.error.code == "INTERNAL_ERROR"
    assert "secret" not in state.error.message
    assert "/tmp/internal" not in state.error.message
    assert "Traceback" not in state.error.message


def test_submit_rejects_invalid_url_and_platform() -> None:
    runner = JobRunner(source=object(), max_workers=1)

    with pytest.raises(RepoError) as invalid_url:
        runner.submit("https://gitlab.com/octocat/Hello-World", TargetPlatform.LINUX_CI)
    assert invalid_url.value.code == "INVALID_URL"

    with pytest.raises(RepoError) as unsupported:
        runner.submit(_URL, TargetPlatform.WINDOWS)
    assert unsupported.value.code == "UNSUPPORTED_PLATFORM"

    assert runner.get("missing") is None


def test_analysis_timeout_is_terminal(monkeypatch) -> None:
    def slow_analyze(url, *, source=None, repository=None, on_phase=None):
        time.sleep(0.2)
        return SimpleNamespace(report_id="late-report")

    monkeypatch.setattr(jobs_module, "analyze", slow_analyze)
    runner = JobRunner(
        source=object(),
        max_workers=1,
        analysis_timeout=0.03,
    )

    job_id = runner.submit(_URL, TargetPlatform.LINUX_CI)
    state = _wait_for_terminal(runner, job_id)

    assert state.status == "failed"
    assert state.error is not None
    assert state.error.code == "ANALYSIS_TIMEOUT"
    assert state.report_id is None

    time.sleep(0.25)
    later = runner.get(job_id)
    assert later.status == "failed"
    assert later.error is not None
    assert later.error.code == "ANALYSIS_TIMEOUT"
    assert later.report_id is None
