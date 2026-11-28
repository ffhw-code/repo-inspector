"""HTML and JSON routes for the V1 analysis flow."""

import atexit
from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response
from fastapi.templating import Jinja2Templates

from app.config import ANALYZER_VERSION
from app.core.errors import RepoError
from app.core.jobs import JobRunner
from app.core.schemas import CheckId, Finding, JobError, Report, Severity

BASE_DIR = Path(__file__).resolve().parent.parent
TEMPLATES_DIR = BASE_DIR / "templates"
DEMO_REPORT_PATH = BASE_DIR / "fixtures" / "demo_report.json"

templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
runner = JobRunner()
atexit.register(runner.shutdown, wait=False)
router = APIRouter()

_ERROR_STATUS = {
    "INVALID_URL": 400,
    "UNSUPPORTED_PLATFORM": 400,
    "REPO_NOT_FOUND": 404,
    "RATE_LIMITED": 429,
    "REPO_TOO_LARGE": 413,
    "TARBALL_TOO_LARGE": 413,
    "DOWNLOAD_TIMEOUT": 504,
    "ANALYSIS_TIMEOUT": 504,
    "JOB_NOT_FOUND": 404,
    "REPORT_NOT_FOUND": 404,
    "EXTRACT_LIMIT": 413,
    "EMPTY_REPO": 422,
    "NETWORK_ERROR": 502,
    "INTERNAL_ERROR": 500,
}

_SEVERITY_ORDER = {
    "critical": 0,
    "high": 1,
    "medium": 2,
    "low": 3,
    "info": 4,
}

_REPORT_NOT_FOUND = JobError(
    code="REPORT_NOT_FOUND",
    message="报告不存在或已过期",
    hint="请重新分析仓库",
)
_JOB_NOT_FOUND = JobError(
    code="JOB_NOT_FOUND",
    message="任务不存在或已过期",
    hint="请重新分析仓库",
)
_INTERNAL_ERROR = JobError(
    code="INTERNAL_ERROR",
    message="分析过程中发生未预期错误",
    hint="请稍后重试或反馈问题",
)


def _severity_sort_key(finding: Finding) -> tuple[int, int, str]:
    severity = (
        finding.severity.value
        if finding.severity is not None
        else Severity.INFO.value
    )
    return (_SEVERITY_ORDER[severity], -finding.deduction, finding.id)


def _render_report(request: Request, report: Report) -> HTMLResponse:
    ordered_findings = sorted(report.findings, key=_severity_sort_key)
    return templates.TemplateResponse(
        request=request,
        name="report.html",
        context={
            "report": report,
            "top_findings": ordered_findings[:5],
            "other_findings": ordered_findings[5:],
        },
    )


def _progress_context(
    *,
    job=None,
    error: JobError | None = None,
    job_id: str | None = None,
) -> dict:
    return {"job": job, "error": error, "job_id": job_id}


def _progress_response(
    request: Request,
    *,
    status_code: int = 200,
    job=None,
    error: JobError | None = None,
    job_id: str | None = None,
) -> HTMLResponse:
    return templates.TemplateResponse(
        request=request,
        name="partials/_progress.html",
        context=_progress_context(job=job, error=error, job_id=job_id),
        status_code=status_code,
    )


def _error_response(
    request: Request, error: JobError, *, status_code: int = 200
) -> HTMLResponse:
    return _progress_response(
        request,
        status_code=status_code,
        error=error,
    )


def _json_error(error: JobError, *, status_code: int | None = None) -> JSONResponse:
    return JSONResponse(
        {
            "error": {
                "code": error.code,
                "message": error.message,
                "hint": error.hint,
            }
        },
        status_code=(
            status_code
            if status_code is not None
            else _ERROR_STATUS.get(error.code, 500)
        ),
    )


def _job_error() -> JSONResponse:
    return _json_error(
        JobError(
            code="JOB_NOT_FOUND",
            message=_JOB_NOT_FOUND.message,
            hint=_JOB_NOT_FOUND.hint,
        )
    )


def _error_from_repo_error(exc: RepoError) -> JobError:
    return JobError(code=exc.code, message=exc.message, hint=exc.hint)


def _report_repository():
    return getattr(runner, "repo", None) or getattr(
        runner, "repository", None
    )


def _api_report_copy(report: Report) -> Report:
    """Return an output-safe copy without raw README content."""
    raw_headings = [
        heading for heading in report.repo_context.readme_headings if heading
    ]
    safe = report.model_copy(deep=True)
    safe.repo_context = safe.repo_context.model_copy(
        update={
            "readme_excerpt": "",
            "readme_headings": [],
        }
    )
    if raw_headings:
        for check in safe.checks:
            if check.check_id is not CheckId.README:
                continue
            # README notes include raw heading lines, which may contain
            # URLs, local paths, or secrets.
            check.notes = [
                note
                for note in check.notes
                if not any(heading in note for heading in raw_headings)
            ]
    return safe


@router.get("/", response_class=HTMLResponse)
def index(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={"recent_reports": []},
    )


@router.get("/reports/demo", response_class=HTMLResponse)
def report_demo(request: Request) -> HTMLResponse:
    report = Report.model_validate_json(
        DEMO_REPORT_PATH.read_text(encoding="utf-8")
    )
    return _render_report(request, report)


@router.post("/analyze", response_class=HTMLResponse)
async def analyze_form(request: Request) -> HTMLResponse:
    try:
        form = await request.form()
    except Exception:
        return _error_response(
            request,
            JobError(
                code="INVALID_URL",
                message="无法读取表单内容",
                hint="请使用正常浏览器表单重新提交",
            ),
        )

    url = form.get("url", "")
    target_platform = form.get("target_platform") or "linux_ci"
    try:
        job_id = runner.submit(url, target_platform)
    except RepoError as exc:
        return _error_response(request, _error_from_repo_error(exc))
    except Exception:
        return _error_response(request, _INTERNAL_ERROR)

    try:
        job = runner.get(job_id)
    except Exception:
        return _error_response(request, _INTERNAL_ERROR)
    if job is None:
        return _error_response(request, _INTERNAL_ERROR)
    return _progress_response(request, job=job, job_id=job_id)


@router.get("/partials/jobs/{job_id}", response_class=HTMLResponse)
def job_progress(request: Request, job_id: str) -> Response:
    try:
        job = runner.get(job_id)
    except Exception:
        return _progress_response(
            request,
            error=_INTERNAL_ERROR,
            job_id=job_id,
        )
    if job is None:
        return _progress_response(
            request,
            error=_JOB_NOT_FOUND,
            job_id=job_id,
        )

    if job.status == "succeeded":
        if not job.report_id:
            return _progress_response(
                request,
                error=_INTERNAL_ERROR,
                job_id=job_id,
            )
        return Response(
            status_code=200,
            headers={"HX-Redirect": f"/reports/{job.report_id}"},
        )

    if job.status == "failed":
        return _progress_response(
            request,
            error=job.error or _INTERNAL_ERROR,
            job_id=job_id,
        )

    return _progress_response(request, job=job, job_id=job_id)


@router.get("/reports/{report_id}", response_class=HTMLResponse)
def report_page(request: Request, report_id: str) -> Response:
    try:
        repository = _report_repository()
        report = repository.get(report_id) if repository is not None else None
        if report is None:
            return _error_response(
                request,
                _REPORT_NOT_FOUND,
                status_code=404,
            )
        return _render_report(request, _api_report_copy(report))
    except Exception:
        return _error_response(
            request,
            _INTERNAL_ERROR,
            status_code=500,
        )


@router.post("/api/analyze", response_class=JSONResponse)
async def api_analyze(request: Request) -> Response:
    try:
        payload = await request.json()
    except Exception:
        payload = None
    if not isinstance(payload, dict):
        return _json_error(
            JobError(
                code="INVALID_URL",
                message="请求体必须是 JSON 对象",
                hint="请求体包含 url 字段",
            )
        )

    url = payload.get("url", "")
    target_platform = payload.get("target_platform") or "linux_ci"
    try:
        job_id = runner.submit(url, target_platform)
    except RepoError as exc:
        return _json_error(_error_from_repo_error(exc))
    except Exception:
        return _json_error(_INTERNAL_ERROR)
    return JSONResponse({"job_id": job_id}, status_code=202)


@router.get("/api/jobs/{job_id}", response_class=JSONResponse)
def api_job(request: Request, job_id: str) -> Response:
    try:
        job = runner.get(job_id)
        if job is None:
            return _job_error()
        return JSONResponse(job.model_dump(mode="json"))
    except Exception:
        return _json_error(_INTERNAL_ERROR)


@router.get("/api/reports/{report_id}", response_class=JSONResponse)
def api_report(request: Request, report_id: str) -> Response:
    try:
        repository = _report_repository()
        report = repository.get(report_id) if repository is not None else None
        if report is None:
            return _json_error(_REPORT_NOT_FOUND)
        return JSONResponse(
            _api_report_copy(report).model_dump(mode="json")
        )
    except Exception:
        return _json_error(_INTERNAL_ERROR)


@router.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok", "version": ANALYZER_VERSION}
