import logging
import time

import pytest
from fastapi.testclient import TestClient

import app.api.routes as routes
from app.core.jobs import JobRunner
from app.main import app
from app.storage.memory import MemoryReportRepository

client = TestClient(app)

_URL = "https://github.com/octocat/Hello-World"
_SECRET = "sk-live-A1b2C3d4E5f6G7h8"
_USER_PATH = "/home/alice/private"


class FakeSource:
    def __init__(self, snapshot):
        self.snapshot = snapshot
        self.urls = []

    def fetch(self, url):
        self.urls.append(url)
        return self.snapshot


class BrokenRunner:
    def __init__(self, error):
        self.error = error
        self.repo = self

    def submit(self, url, target_platform):
        return "job-broken"

    def get(self, job_id):
        raise self.error

    def get_report(self, report_id):
        raise self.error


class BrokenRepository:
    def __init__(self, error):
        self.error = error

    def get(self, report_id):
        raise self.error


class BrokenReportRunner:
    def __init__(self, error):
        self.repo = BrokenRepository(error)


def _wait_for_job(job_id: str, timeout: float = 3.0) -> dict:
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


def _run_snapshot_job(monkeypatch, snapshot):
    repository = MemoryReportRepository()
    runner = JobRunner(
        source=FakeSource(snapshot),
        repository=repository,
        max_workers=1,
        analysis_timeout=5.0,
    )
    monkeypatch.setattr(routes, "runner", runner)
    response = client.post("/api/analyze", json={"url": _URL})
    assert response.status_code == 202
    job = _wait_for_job(response.json()["job_id"])
    assert job["status"] == "succeeded"
    assert job["report_id"]
    return runner, repository, job["report_id"]


def test_api_and_html_do_not_expose_readme_secret_or_user_path(
    monkeypatch, make_snapshot
) -> None:
    snapshot = make_snapshot(
        {
            "README.md": (
                "# Demo\n\n"
                "## Setup\n\n"
                f"api_key={_SECRET}\n"
                f"path={_USER_PATH}/data\n"
            ),
            "requirements.txt": "requests==2.31.0\n",
            "app.py": "print('hello')\n",
        }
    )
    runner, repository, report_id = _run_snapshot_job(
        monkeypatch, snapshot
    )
    try:
        api_response = client.get(f"/api/reports/{report_id}")
        assert api_response.status_code == 200
        payload = api_response.json()

        assert payload["repo_context"]["readme_excerpt"] == ""
        assert payload["repo_context"]["readme_path"] == "README.md"
        assert payload["repo_context"]["readme_headings"] == []
        assert any(
            item["path"] == "requirements.txt"
            for item in payload["repo_context"]["manifests_summary"]
        )
        assert _SECRET not in api_response.text
        assert _USER_PATH not in api_response.text
        assert "alice" not in api_response.text

        html_response = client.get(f"/reports/{report_id}")
        assert html_response.status_code == 200
        assert _SECRET not in html_response.text
        assert _USER_PATH not in html_response.text
        assert "alice" not in html_response.text

        stored = repository.get(report_id)
        assert stored is not None
        assert _SECRET in stored.repo_context.readme_excerpt
        assert _USER_PATH in stored.repo_context.readme_excerpt
        assert stored.repo_context.readme_headings == ["Demo", "Setup"]
    finally:
        runner.shutdown(wait=True)


def test_api_and_html_do_not_expose_readme_headings_with_secrets(
    monkeypatch, make_snapshot
) -> None:
    snapshot = make_snapshot(
        {
            "README.md": (
                f"# {_SECRET}\n\n"
                f"## {_USER_PATH}\n\n"
                "Body\n"
            ),
            "requirements.txt": "requests==2.31.0\n",
            "app.py": "print('hello')\n",
        }
    )
    runner, repository, report_id = _run_snapshot_job(
        monkeypatch, snapshot
    )
    try:
        api_response = client.get(f"/api/reports/{report_id}")
        assert api_response.status_code == 200
        payload = api_response.json()

        assert payload["repo_context"]["readme_excerpt"] == ""
        assert payload["repo_context"]["readme_headings"] == []
        assert payload["repo_context"]["readme_path"] == "README.md"
        assert any(
            item["path"] == "requirements.txt"
            for item in payload["repo_context"]["manifests_summary"]
        )
        assert _SECRET not in api_response.text
        assert _USER_PATH not in api_response.text

        html_response = client.get(f"/reports/{report_id}")
        assert html_response.status_code == 200
        assert _SECRET not in html_response.text
        assert _USER_PATH not in html_response.text

        stored = repository.get(report_id)
        assert stored is not None
        assert stored.repo_context.readme_headings == [
            _SECRET,
            _USER_PATH,
        ]
    finally:
        runner.shutdown(wait=True)


def test_logs_do_not_contain_readme_secret_or_user_path(
    monkeypatch, caplog, make_snapshot
) -> None:
    caplog.set_level(logging.INFO)
    snapshot = make_snapshot(
        {
            "README.md": (
                "# Demo\n\n"
                f"api_key={_SECRET}\n"
                f"path={_USER_PATH}/data\n"
            ),
            "app.py": "print('hello')\n",
        }
    )
    runner, _repository, _report_id = _run_snapshot_job(
        monkeypatch, snapshot
    )
    try:
        assert "analyze repo=octocat/Hello-World" in caplog.text
        assert _SECRET not in caplog.text
        assert _USER_PATH not in caplog.text
        assert "alice" not in caplog.text
    finally:
        runner.shutdown(wait=True)


def test_route_exceptions_are_sanitized(monkeypatch) -> None:
    secret_error = RuntimeError(
        f"Traceback (most recent call last): {_SECRET} /tmp/internal"
    )
    monkeypatch.setattr(routes, "runner", BrokenRunner(secret_error))

    api_job = client.get("/api/jobs/job-broken")
    assert api_job.status_code == 500
    assert api_job.json()["error"]["code"] == "INTERNAL_ERROR"
    assert _SECRET not in api_job.text
    assert "/tmp/internal" not in api_job.text
    assert "Traceback" not in api_job.text

    html_job = client.get("/partials/jobs/job-broken")
    assert html_job.status_code == 200
    assert "INTERNAL_ERROR" in html_job.text
    assert _SECRET not in html_job.text
    assert "/tmp/internal" not in html_job.text
    assert "hx-get" not in html_job.text
    assert "hx-trigger" not in html_job.text

    monkeypatch.setattr(
        routes,
        "runner",
        BrokenReportRunner(secret_error),
    )
    api_report = client.get("/api/reports/broken")
    assert api_report.status_code == 500
    assert api_report.json()["error"]["code"] == "INTERNAL_ERROR"
    assert _SECRET not in api_report.text
    assert "/tmp/internal" not in api_report.text

    html_report = client.get("/reports/broken")
    assert html_report.status_code == 500
    assert "INTERNAL_ERROR" in html_report.text
    assert _SECRET not in html_report.text
    assert "/tmp/internal" not in html_report.text
