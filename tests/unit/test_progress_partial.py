from fastapi.testclient import TestClient

import app.api.routes as routes
from app.core.schemas import JobError, JobState
from app.main import app

client = TestClient(app)


class EmptyRepository:
    def get(self, report_id: str):
        return None


class StubRunner:
    def __init__(self, state: JobState | None):
        self.state = state
        self.submit_calls: list[tuple[str, str]] = []
        self.repo = EmptyRepository()

    def submit(self, url: str, target_platform: str) -> str:
        self.submit_calls.append((url, target_platform))
        return "job-1"

    def get(self, job_id: str) -> JobState | None:
        return self.state


def _state(
    status: str,
    *,
    phase: str = "validating",
    progress: float = 0.0,
    report_id: str | None = None,
    error: JobError | None = None,
) -> JobState:
    return JobState(
        job_id="job-1",
        status=status,
        phase=phase,
        progress=progress,
        report_id=report_id,
        error=error,
    )


def test_queued_and_running_progress_poll(monkeypatch) -> None:
    for status, phase, progress in (
        ("queued", "validating", 0.0),
        ("running", "scanning", 60.0),
    ):
        monkeypatch.setattr(
            routes,
            "runner",
            StubRunner(
                _state(
                    status,
                    phase=phase,
                    progress=progress,
                )
            ),
        )
        response = client.get("/partials/jobs/job-1")

        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/html")
        text = response.text
        assert 'id="job-progress"' in text
        assert 'hx-get="/partials/jobs/job-1"' in text
        assert 'hx-trigger="every 1s"' in text
        assert 'hx-swap="outerHTML"' in text
        assert "正在分析仓库" in text
        assert "/api/" not in text


def test_failed_job_stops_polling_and_escapes_error(monkeypatch) -> None:
    error = JobError(
        code="ANALYSIS_TIMEOUT",
        message="<script>alert(1)</script>",
        hint='bad "hint"',
    )
    monkeypatch.setattr(
        routes,
        "runner",
        StubRunner(_state("failed", phase="fetching", error=error)),
    )

    response = client.get("/partials/jobs/job-1")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    text = response.text
    assert "ANALYSIS_TIMEOUT" in text
    assert "分析超时" in text
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in text
    assert "<script>" not in text
    assert "bad &#34;hint&#34;" in text or "bad &quot;hint&quot;" in text
    assert "hx-trigger" not in text
    assert "hx-get" not in text
    assert "hx-swap" not in text
    assert "返回首页" in text
    assert "重试" in text


def test_not_found_job_stops_polling(monkeypatch) -> None:
    monkeypatch.setattr(routes, "runner", StubRunner(None))

    response = client.get("/partials/jobs/metadata-only")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    text = response.text
    assert "JOB_NOT_FOUND" in text
    assert "任务不存在" in text
    assert "hx-trigger" not in text
    assert "hx-get" not in text


def test_succeeded_job_returns_hx_redirect(monkeypatch) -> None:
    monkeypatch.setattr(
        routes,
        "runner",
        StubRunner(
            _state(
                "succeeded",
                phase="done",
                progress=100.0,
                report_id="report-123",
            )
        ),
    )

    response = client.get("/partials/jobs/job-1")

    assert response.status_code == 200
    assert response.headers["HX-Redirect"] == "/reports/report-123"
    assert response.text == ""
    assert "hx-trigger" not in response.text


def test_post_analyze_returns_progress_html(monkeypatch) -> None:
    stub = StubRunner(_state("queued", phase="validating", progress=0.0))
    monkeypatch.setattr(routes, "runner", stub)

    response = client.post(
        "/analyze",
        data={
            "url": "https://github.com/octocat/Hello-World",
            "target_platform": "linux_ci",
        },
    )

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert stub.submit_calls == [
        ("https://github.com/octocat/Hello-World", "linux_ci")
    ]
    text = response.text
    assert 'hx-get="/partials/jobs/job-1"' in text
    assert 'hx-trigger="every 1s"' in text
    assert "/api/" not in text


def test_post_analyze_invalid_url_returns_200_html_error() -> None:
    response = client.post(
        "/analyze",
        data={"url": "https://gitlab.com/octocat/Hello-World"},
    )

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    text = response.text
    assert "INVALID_URL" in text
    assert "hx-trigger" not in text
    assert "hx-get" not in text
    assert not text.lstrip().startswith("{")


def test_report_not_found_is_html_404(monkeypatch) -> None:
    monkeypatch.setattr(routes, "runner", StubRunner(None))

    response = client.get("/reports/does-not-exist")

    assert response.status_code == 404
    assert response.headers["content-type"].startswith("text/html")
    assert "REPORT_NOT_FOUND" in response.text
    assert "报告不存在" in response.text
    assert "hx-trigger" not in response.text


def test_index_uses_htmx_html_endpoint() -> None:
    response = client.get("/")

    assert response.status_code == 200
    text = response.text
    assert 'hx-post="/analyze"' in text
    assert 'hx-target="#job-progress"' in text
    assert 'hx-swap="outerHTML"' in text
    assert 'id="job-progress"' in text
    assert "Linux/CI" in text
    assert "/reports/demo" in text
    assert "/api/" not in text


def test_app_js_stops_polling_and_uses_text_content() -> None:
    response = client.get("/static/app.js")

    assert response.status_code == 200
    text = response.text
    assert "htmx:responseError" in text
    assert "htmx:sendError" in text
    assert "removeAttribute(\"hx-get\")" in text
    assert "removeAttribute(\"hx-trigger\")" in text
    assert "textContent" in text
    assert "innerHTML" not in text
