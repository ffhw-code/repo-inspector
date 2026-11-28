import re
import threading
import time

import pytest
from fastapi.testclient import TestClient

import app.api.routes as routes
from app.core.errors import RepoError
from app.core.jobs import JobRunner
from app.core.schemas import (
    BaseCommit,
    Coverage,
    FileEntry,
    RepoMeta,
)
from app.main import app
from app.sources.base import RepoSnapshot, classify_context
from app.storage.memory import MemoryReportRepository

client = TestClient(app)

_URL = "https://github.com/octocat/Hello-World"
_JOB_ID_RE = re.compile(r'hx-get="/partials/jobs/([0-9a-f]+)"')


def _snapshot() -> RepoSnapshot:
    contents = {
        "README.md": (
            "# Hello-World\n\n"
            "## Install\n\npip install hello\n\n"
            "## Usage\n\npython app.py\n"
        ),
        "requirements.txt": "requests==2.31.0\n",
        "app.py": "print('hello')\n",
        "tests/test_app.py": "def test_app(): pass\n",
    }
    files = [
        FileEntry(
            path=path,
            size=len(text.encode("utf-8")),
            is_text=True,
            context=classify_context(path),
        )
        for path, text in contents.items()
    ]
    meta = RepoMeta(
        owner="octocat",
        name="Hello-World",
        url=_URL,
        default_branch="main",
    )
    base_commit = BaseCommit(
        sha="a" * 40,
        short_sha="a" * 7,
        url=_URL + "/commit/" + "a" * 40,
    )
    return RepoSnapshot(
        meta=meta,
        base_commit=base_commit,
        files=files,
        coverage=Coverage(
            eligible_files=len(files),
            scanned_files=len(files),
            ratio=1.0,
        ),
        contents=contents,
    )


class GatedSource:
    def __init__(self, snapshot: RepoSnapshot, error: Exception | None = None):
        self.snapshot = snapshot
        self.error = error
        self.started = threading.Event()
        self.release = threading.Event()

    def fetch(self, url: str) -> RepoSnapshot:
        self.started.set()
        if not self.release.wait(2.0):
            raise TimeoutError("test gate was not released")
        if self.error is not None:
            raise self.error
        return self.snapshot


def _job_id_from_progress(response) -> str:
    match = _JOB_ID_RE.search(response.text)
    assert match is not None, response.text
    return match.group(1)


def _wait_for_redirect(job_id: str, timeout: float = 3.0) -> str:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        response = client.get(f"/partials/jobs/{job_id}")
        redirect = response.headers.get("HX-Redirect")
        if redirect is not None:
            return redirect
        if "hx-trigger" not in response.text:
            pytest.fail(f"job failed: {response.text}")
        time.sleep(0.01)
    pytest.fail(f"job {job_id} did not redirect in {timeout}s")


def _wait_for_error(job_id: str, timeout: float = 3.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        response = client.get(f"/partials/jobs/{job_id}")
        if "hx-trigger" not in response.text:
            return response
        time.sleep(0.01)
    pytest.fail(f"job {job_id} did not fail in {timeout}s")


def test_html_form_to_progress_to_report(monkeypatch) -> None:
    source = GatedSource(_snapshot())
    runner = JobRunner(
        source=source,
        repository=MemoryReportRepository(),
        max_workers=1,
        analysis_timeout=5.0,
    )
    monkeypatch.setattr(routes, "runner", runner)

    response = client.post(
        "/analyze",
        data={"url": _URL, "target_platform": "linux_ci"},
    )

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert "正在分析仓库" in response.text
    assert 'hx-trigger="every 1s"' in response.text
    assert "/api/" not in response.text
    job_id = _job_id_from_progress(response)

    assert source.started.wait(1.0)
    source.release.set()
    redirect = _wait_for_redirect(job_id)

    assert redirect.startswith("/reports/")
    report_id = redirect.rsplit("/", 1)[-1]
    assert runner.repo.get(report_id) is not None

    report_page = client.get(redirect)
    assert report_page.status_code == 200
    assert report_page.headers["content-type"].startswith("text/html")
    text = report_page.text
    assert "octocat/Hello-World" in text
    assert "主要风险" in text
    assert "检测结果" in text
    assert report_id in text
    assert "<repo-root>" not in text
    for enum_prefix in ("Grade.", "CheckId.", "Severity."):
        assert enum_prefix not in text


def test_failed_analysis_renders_terminal_error_card(monkeypatch) -> None:
    source = GatedSource(
        _snapshot(),
        error=RepoError(
            "REPO_NOT_FOUND",
            "仓库不存在或为私有",
            "确认仓库公开后重试",
        ),
    )
    runner = JobRunner(
        source=source,
        repository=MemoryReportRepository(),
        max_workers=1,
        analysis_timeout=5.0,
    )
    monkeypatch.setattr(routes, "runner", runner)

    response = client.post("/analyze", data={"url": _URL})
    assert response.status_code == 200
    job_id = _job_id_from_progress(response)

    assert source.started.wait(1.0)
    source.release.set()
    error_page = _wait_for_error(job_id)

    assert error_page.status_code == 200
    assert error_page.headers["content-type"].startswith("text/html")
    assert "REPO_NOT_FOUND" in error_page.text
    assert "仓库不存在或为私有" in error_page.text
    assert "hx-trigger" not in error_page.text
    assert "hx-get" not in error_page.text
    assert "/api/" not in error_page.text
