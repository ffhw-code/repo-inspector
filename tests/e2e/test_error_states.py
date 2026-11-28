import re
import threading
import time
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

import app.api.routes as routes
from app.core.errors import RepoError
from app.core.jobs import JobRunner
from app.main import app

client = TestClient(app)

_URL = "https://github.com/octocat/Hello-World"
_JOB_ID_RE = re.compile(r'hx-get="/partials/jobs/([0-9a-f]+)"')
_HTML_ERROR_CODES = (
    "REPO_NOT_FOUND",
    "RATE_LIMITED",
    "REPO_TOO_LARGE",
    "TARBALL_TOO_LARGE",
    "DOWNLOAD_TIMEOUT",
    "ANALYSIS_TIMEOUT",
    "EXTRACT_LIMIT",
)


class RaisingSource:
    def __init__(self, error):
        self.error = error
        self.calls = 0
        self.started = threading.Event()
        self.release = threading.Event()

    def fetch(self, url):
        self.calls += 1
        self.started.set()
        self.release.wait(1.0)
        raise self.error


class FailingSubmitRunner:
    def __init__(self, error):
        self.error = error

    def submit(self, url, target_platform):
        raise self.error


def _job_id_from_progress(response) -> str:
    match = _JOB_ID_RE.search(response.text)
    assert match is not None, response.text
    return match.group(1)


def _wait_for_failure(job_id: str, timeout: float = 3.0):
    deadline = time.monotonic() + timeout
    last = None
    while time.monotonic() < deadline:
        response = client.get(f"/partials/jobs/{job_id}")
        last = response
        if response.status_code == 200 and "hx-trigger" not in response.text:
            return response
        time.sleep(0.01)
    pytest.fail(f"job {job_id} did not fail: {last.text if last else None}")


def _wait_for_api_job(job_id: str, timeout: float = 3.0) -> dict:
    deadline = time.monotonic() + timeout
    last = None
    while time.monotonic() < deadline:
        response = client.get(f"/api/jobs/{job_id}")
        assert response.status_code == 200
        last = response.json()
        if last["status"] in ("succeeded", "failed"):
            return last
        time.sleep(0.01)
    pytest.fail(f"job {job_id} did not finish: {last}")


def _assert_no_stack(text: str) -> None:
    assert "Traceback" not in text
    assert "RuntimeError" not in text
    assert "/tmp/internal" not in text


@pytest.mark.parametrize("code", _HTML_ERROR_CODES)
def test_html_job_errors_are_terminal_cards(monkeypatch, code) -> None:
    error = RepoError(code, f"{code} 的用户提示", "重试或换仓库")
    source = RaisingSource(error)
    runner = JobRunner(
        source=source,
        max_workers=1,
        analysis_timeout=5.0,
    )
    monkeypatch.setattr(routes, "runner", runner)
    try:
        response = client.post("/analyze", data={"url": _URL})
        assert response.status_code == 200
        assert source.started.wait(1.0)
        source.release.set()
        job_id = _job_id_from_progress(response)

        error_page = _wait_for_failure(job_id)

        assert error_page.status_code == 200
        assert error_page.headers["content-type"].startswith("text/html")
        assert code in error_page.text
        assert f"{code} 的用户提示" in error_page.text
        assert "hx-get" not in error_page.text
        assert "hx-trigger" not in error_page.text
        assert "hx-swap" not in error_page.text
        assert "/api/" not in error_page.text
        _assert_no_stack(error_page.text)

        job = runner.get(job_id)
        assert job.status == "failed"
        assert job.error is not None
        assert job.error.code == code
    finally:
        source.release.set()
        runner.shutdown(wait=True)


def test_html_internal_error_is_sanitized_and_escaped(monkeypatch) -> None:
    error = RuntimeError(
        "Traceback (most recent call last): secret /tmp/internal"
    )
    source = RaisingSource(error)
    runner = JobRunner(
        source=source,
        max_workers=1,
        analysis_timeout=5.0,
    )
    monkeypatch.setattr(routes, "runner", runner)
    try:
        response = client.post("/analyze", data={"url": _URL})
        assert source.started.wait(1.0)
        source.release.set()
        job_id = _job_id_from_progress(response)
        error_page = _wait_for_failure(job_id)

        assert error_page.status_code == 200
        assert "INTERNAL_ERROR" in error_page.text
        assert "secret" not in error_page.text
        _assert_no_stack(error_page.text)
        assert "hx-trigger" not in error_page.text
    finally:
        source.release.set()
        runner.shutdown(wait=True)


def test_api_job_errors_are_json_without_stack(monkeypatch) -> None:
    error = RepoError("REPO_NOT_FOUND", "仓库不存在或为私有", "确认仓库公开")
    source = RaisingSource(error)
    runner = JobRunner(
        source=source,
        max_workers=1,
        analysis_timeout=5.0,
    )
    monkeypatch.setattr(routes, "runner", runner)
    try:
        response = client.post("/api/analyze", json={"url": _URL})
        assert response.status_code == 202
        assert source.started.wait(1.0)
        source.release.set()
        job = _wait_for_api_job(response.json()["job_id"])

        assert job["status"] == "failed"
        assert job["error"]["code"] == "REPO_NOT_FOUND"
        assert job["error"]["message"] == "仓库不存在或为私有"
        _assert_no_stack(str(job))
    finally:
        source.release.set()
        runner.shutdown(wait=True)


@pytest.mark.parametrize(
    ("code", "status_code"),
    [
        ("REPO_NOT_FOUND", 404),
        ("RATE_LIMITED", 429),
        ("REPO_TOO_LARGE", 413),
        ("TARBALL_TOO_LARGE", 413),
        ("DOWNLOAD_TIMEOUT", 504),
        ("ANALYSIS_TIMEOUT", 504),
        ("EXTRACT_LIMIT", 413),
        ("EMPTY_REPO", 422),
        ("NETWORK_ERROR", 502),
        ("INTERNAL_ERROR", 500),
    ],
)
def test_api_submit_errors_use_design_status_codes(
    monkeypatch, code, status_code
) -> None:
    error = RepoError(
        code,
        f"{code} 的 JSON 提示",
        "请稍后重试",
    )
    monkeypatch.setattr(routes, "runner", FailingSubmitRunner(error))

    response = client.post("/api/analyze", json={"url": _URL})

    assert response.status_code == status_code
    assert response.headers["content-type"].startswith("application/json")
    assert response.json()["error"]["code"] == code
    assert response.json()["error"]["message"] == f"{code} 的 JSON 提示"
    _assert_no_stack(response.text)


def test_html_submit_error_escapes_and_api_json_keeps_message(monkeypatch) -> None:
    message = "<script>alert(1)</script>"
    error = RepoError("REPO_NOT_FOUND", message, "重试")
    monkeypatch.setattr(routes, "runner", FailingSubmitRunner(error))

    html_response = client.post("/analyze", data={"url": _URL})
    assert html_response.status_code == 200
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html_response.text
    assert message not in html_response.text
    assert "hx-get" not in html_response.text
    assert "hx-trigger" not in html_response.text

    api_response = client.post("/api/analyze", json={"url": _URL})
    assert api_response.status_code == 404
    assert message in api_response.text
    _assert_no_stack(api_response.text)


def test_real_timeout_marks_job_failed_and_stops_polling(monkeypatch) -> None:
    def slow_pipeline(url, *, source=None, repository=None, on_phase=None):
        time.sleep(0.2)
        return SimpleNamespace(report_id="never-visible")

    runner = JobRunner(
        source=object(),
        max_workers=1,
        analysis_timeout=0.03,
        pipeline_fn=slow_pipeline,
    )
    monkeypatch.setattr(routes, "runner", runner)
    try:
        response = client.post("/analyze", data={"url": _URL})
        job_id = _job_id_from_progress(response)
        error_page = _wait_for_failure(job_id)

        assert "ANALYSIS_TIMEOUT" in error_page.text
        assert "hx-trigger" not in error_page.text
        job = runner.get(job_id)
        assert job.status == "failed"
        assert job.error.code == "ANALYSIS_TIMEOUT"
    finally:
        runner.shutdown(wait=True)
