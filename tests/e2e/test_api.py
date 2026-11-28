import time

import pytest
from fastapi.testclient import TestClient

import app.api.routes as routes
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


def _snapshot() -> RepoSnapshot:
    contents = {
        "README.md": "# Demo\n\n## Install\n\npip install demo\n",
        "requirements.txt": "requests==2.31.0\n",
        "app.py": "print('hello')\n",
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
        sha="b" * 40,
        short_sha="b" * 7,
        url=_URL + "/commit/" + "b" * 40,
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


class FakeSource:
    def __init__(self, snapshot: RepoSnapshot):
        self.snapshot = snapshot
        self.urls: list[str] = []

    def fetch(self, url: str) -> RepoSnapshot:
        self.urls.append(url)
        time.sleep(0.03)
        return self.snapshot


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


def test_api_analyze_job_and_report(monkeypatch) -> None:
    source = FakeSource(_snapshot())
    repository = MemoryReportRepository()
    runner = JobRunner(
        source=source,
        repository=repository,
        max_workers=1,
        analysis_timeout=5.0,
    )
    monkeypatch.setattr(routes, "runner", runner)

    response = client.post("/api/analyze", json={"url": _URL})

    assert response.status_code == 202
    assert response.headers["content-type"].startswith("application/json")
    payload = response.json()
    assert set(payload) == {"job_id"}
    job_id = payload["job_id"]
    assert isinstance(job_id, str) and job_id

    job = _wait_for_job(job_id)
    assert job["status"] == "succeeded"
    assert job["phase"] == "done"
    assert job["progress"] == 100.0
    assert job["report_id"]
    assert job["error"] is None
    assert source.urls == [_URL]

    report_response = client.get(f"/api/reports/{job['report_id']}")
    assert report_response.status_code == 200
    assert report_response.headers["content-type"].startswith(
        "application/json"
    )
    report = report_response.json()
    assert report["report_id"] == job["report_id"]
    assert report["repo"]["owner"] == "octocat"
    assert report["repo"]["name"] == "Hello-World"
    assert report["base_commit"]["sha"] == "b" * 40
    assert report["target_platform"] == "linux_ci"
    assert report["scores"]["policy_version"] == "1.0-linux-simple"
    assert isinstance(report["checks"], list)
    assert isinstance(report["findings"], list)
    assert report["findings"]
    for finding in report["findings"]:
        assert finding["severity"] in {
            "critical",
            "high",
            "medium",
            "low",
            "info",
        }
    assert repository.get(job["report_id"]) is not None


def test_api_analyze_rejects_invalid_input_with_json_errors() -> None:
    invalid_url = client.post(
        "/api/analyze",
        json={"url": "https://gitlab.com/octocat/Hello-World"},
    )
    assert invalid_url.status_code == 400
    assert invalid_url.headers["content-type"].startswith(
        "application/json"
    )
    assert invalid_url.json()["error"]["code"] == "INVALID_URL"

    unsupported = client.post(
        "/api/analyze",
        json={
            "url": _URL,
            "target_platform": "windows",
        },
    )
    assert unsupported.status_code == 400
    assert unsupported.json()["error"]["code"] == "UNSUPPORTED_PLATFORM"

    missing_url = client.post("/api/analyze", json={})
    assert missing_url.status_code == 400
    assert missing_url.json()["error"]["code"] == "INVALID_URL"

    bad_json = client.post(
        "/api/analyze",
        content="not-json",
        headers={"content-type": "application/json"},
    )
    assert bad_json.status_code == 400
    assert bad_json.json()["error"]["code"] == "INVALID_URL"

    non_object = client.post("/api/analyze", json=["not", "an", "object"])
    assert non_object.status_code == 400
    assert non_object.json()["error"]["code"] == "INVALID_URL"


def test_api_not_found_errors_are_json() -> None:
    missing_job = client.get("/api/jobs/does-not-exist")
    assert missing_job.status_code == 404
    assert missing_job.headers["content-type"].startswith(
        "application/json"
    )
    assert missing_job.json()["error"]["code"] == "JOB_NOT_FOUND"

    missing_report = client.get("/api/reports/does-not-exist")
    assert missing_report.status_code == 404
    assert missing_report.headers["content-type"].startswith(
        "application/json"
    )
    assert missing_report.json()["error"]["code"] == "REPORT_NOT_FOUND"
