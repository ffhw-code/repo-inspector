import threading
import time
from types import SimpleNamespace

import pytest

import app.core.jobs as jobs_module
from app.core.errors import RepoError
from app.core.jobs import JobRunner
from app.core.schemas import (
    BaseCommit,
    Coverage,
    DimensionScores,
    Grade,
    RepoMeta,
    Report,
    ScoreBreakdown,
    TargetPlatform,
)
from app.storage.memory import MemoryReportRepository

_URL = "https://github.com/octocat/Hello-World"


def _report(report_id: str) -> Report:
    sha = "c" * 40
    return Report(
        report_id=report_id,
        analyzer_version="1.0.0",
        policy_version="1.0-linux-simple",
        repo=RepoMeta(
            owner="octocat",
            name="Hello-World",
            url=_URL,
            default_branch="main",
        ),
        base_commit=BaseCommit(
            sha=sha,
            short_sha=sha[:7],
            url=_URL + "/commit/" + sha,
        ),
        analyzed_at="2026-11-28T12:00:00+00:00",
        coverage=Coverage(),
        checks=[],
        findings=[],
        scores=ScoreBreakdown(
            total=90,
            grade=Grade.A,
            dimensions=DimensionScores(),
            policy_version="1.0-linux-simple",
        ),
    )


def _wait_for_terminal(runner: JobRunner, job_id: str, timeout: float = 2.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        state = runner.get(job_id)
        if state is not None and state.status in ("succeeded", "failed"):
            return state
        time.sleep(0.01)
    pytest.fail(f"job {job_id} did not finish in {timeout}s")


def _wait_for_worker_cleanup(
    runner: JobRunner, job_id: str, timeout: float = 1.0
) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        with runner._lock:
            if job_id not in runner._timers:
                return
        time.sleep(0.005)
    pytest.fail(f"job {job_id} worker did not clean up in {timeout}s")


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


def test_late_report_is_deleted_after_timeout_race() -> None:
    repository = MemoryReportRepository()
    report = _report("late-report")
    saved = threading.Event()

    def slow_pipeline(
        url, *, source=None, repository=None, on_phase=None
    ):
        time.sleep(0.12)
        repository.save(report)
        saved.set()
        return report

    runner = JobRunner(
        source=object(),
        repository=repository,
        max_workers=1,
        analysis_timeout=0.03,
        pipeline_fn=slow_pipeline,
    )
    try:
        job_id = runner.submit(_URL, TargetPlatform.LINUX_CI)
        state = _wait_for_terminal(runner, job_id)

        assert state.status == "failed"
        assert state.error is not None
        assert state.error.code == "ANALYSIS_TIMEOUT"
        assert saved.wait(1.0)

        deadline = time.monotonic() + 1.0
        while repository.get(report.report_id) is not None:
            if time.monotonic() > deadline:
                pytest.fail("late report was not deleted")
            time.sleep(0.01)

        later = runner.get(job_id)
        assert later is not None
        assert later.status == "failed"
        assert later.report_id is None
    finally:
        runner.shutdown(wait=True)


def test_successful_pipeline_keeps_its_report() -> None:
    repository = MemoryReportRepository()
    report = _report("kept-report")

    def pipeline(url, *, source=None, repository=None, on_phase=None):
        repository.save(report)
        return report

    runner = JobRunner(
        source=object(),
        repository=repository,
        max_workers=1,
        pipeline_fn=pipeline,
    )
    try:
        job_id = runner.submit(_URL, TargetPlatform.LINUX_CI)
        state = _wait_for_terminal(runner, job_id)

        assert state.status == "succeeded"
        assert state.report_id == report.report_id
        assert repository.get(report.report_id) is not None
    finally:
        runner.shutdown(wait=True)


def test_success_restores_report_if_it_was_deleted() -> None:
    repository = MemoryReportRepository()
    report = _report("restored-report")

    def pipeline(url, *, source=None, repository=None, on_phase=None):
        # Simulate the report having been deleted before this job registered
        # as the successful owner.
        repository.delete(report.report_id)
        return report

    runner = JobRunner(
        source=object(),
        repository=repository,
        max_workers=1,
        pipeline_fn=pipeline,
    )
    try:
        job_id = runner.submit(_URL, TargetPlatform.LINUX_CI)
        state = _wait_for_terminal(runner, job_id)

        assert state.status == "succeeded"
        assert state.report_id == report.report_id
        assert repository.get(report.report_id) is not None
    finally:
        runner.shutdown(wait=True)


def test_successful_report_survives_late_timeout_with_same_report_id() -> None:
    repository = MemoryReportRepository()
    report = _report("shared-report")
    call_lock = threading.Lock()
    first_done = threading.Event()
    late_saved = threading.Event()
    calls = 0

    def pipeline(url, *, source=None, repository=None, on_phase=None):
        nonlocal calls
        with call_lock:
            call_number = calls
            calls += 1
        if call_number == 0:
            repository.save(report)
            first_done.set()
            return report
        time.sleep(0.15)
        repository.save(report)
        late_saved.set()
        return report

    runner = JobRunner(
        source=object(),
        repository=repository,
        max_workers=2,
        analysis_timeout=0.05,
        pipeline_fn=pipeline,
    )
    try:
        first = runner.submit(_URL, TargetPlatform.LINUX_CI)
        assert first_done.wait(1.0)
        assert _wait_for_terminal(runner, first).status == "succeeded"

        second = runner.submit(_URL, TargetPlatform.LINUX_CI)
        assert _wait_for_terminal(runner, second).status == "failed"
        assert late_saved.wait(1.0)
        _wait_for_worker_cleanup(runner, second)

        first_state = runner.get(first)
        second_state = runner.get(second)
        assert first_state is not None
        assert first_state.status == "succeeded"
        assert second_state is not None
        assert second_state.status == "failed"
        assert second_state.error is not None
        assert second_state.error.code == "ANALYSIS_TIMEOUT"
        assert repository.get(report.report_id) is not None
    finally:
        runner.shutdown(wait=True)


def test_max_jobs_prunes_oldest_terminal_job() -> None:
    def pipeline(url, *, source=None, repository=None, on_phase=None):
        return SimpleNamespace(report_id="report")

    runner = JobRunner(
        source=object(),
        repository=MemoryReportRepository(),
        max_workers=1,
        max_jobs=2,
        pipeline_fn=pipeline,
    )
    try:
        first = runner.submit(_URL, TargetPlatform.LINUX_CI)
        assert _wait_for_terminal(runner, first).status == "succeeded"

        second = runner.submit(_URL, TargetPlatform.LINUX_CI)
        assert _wait_for_terminal(runner, second).status == "succeeded"

        third = runner.submit(_URL, TargetPlatform.LINUX_CI)
        assert _wait_for_terminal(runner, third).status == "succeeded"

        assert runner.get(first) is None
        assert runner.get(second) is not None
        assert runner.get(third) is not None
    finally:
        runner.shutdown(wait=True)


def test_max_jobs_never_prunes_queued_or_running_jobs() -> None:
    started = threading.Event()
    release = threading.Event()

    def blocking_pipeline(
        url, *, source=None, repository=None, on_phase=None
    ):
        started.set()
        assert release.wait(1.0)
        return SimpleNamespace(report_id="report")

    runner = JobRunner(
        source=object(),
        repository=MemoryReportRepository(),
        max_workers=1,
        max_jobs=1,
        pipeline_fn=blocking_pipeline,
    )
    try:
        first = runner.submit(_URL, TargetPlatform.LINUX_CI)
        assert started.wait(1.0)
        second = runner.submit(_URL, TargetPlatform.LINUX_CI)

        first_state = runner.get(first)
        second_state = runner.get(second)
        assert first_state is not None
        assert first_state.status == "running"
        assert second_state is not None
        assert second_state.status == "queued"
    finally:
        release.set()
        runner.shutdown(wait=True)


def test_shutdown_releases_the_executor() -> None:
    runner = JobRunner(source=object(), max_workers=1)
    runner.shutdown(wait=True)

    assert runner._executor._shutdown is True


def test_injected_pipeline_defaults_to_module_analyze(monkeypatch) -> None:
    calls = []

    def fake_analyze(url, *, source=None, repository=None, on_phase=None):
        calls.append(url)
        return SimpleNamespace(report_id="default-report")

    monkeypatch.setattr(jobs_module, "analyze", fake_analyze)
    runner = JobRunner(source=object(), max_workers=1)
    try:
        job_id = runner.submit(_URL, TargetPlatform.LINUX_CI)
        state = _wait_for_terminal(runner, job_id)
        assert state.status == "succeeded"
        assert calls == [_URL]
    finally:
        runner.shutdown(wait=True)
