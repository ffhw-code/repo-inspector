from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.config import ANALYZER_VERSION
from app.core.schemas import Finding, Report, Severity

BASE_DIR = Path(__file__).resolve().parent
TEMPLATES_DIR = BASE_DIR / "templates"
STATIC_DIR = BASE_DIR / "static"
DEMO_REPORT_PATH = BASE_DIR / "fixtures" / "demo_report.json"

app = FastAPI(title="repo-inspector", version=ANALYZER_VERSION)
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

_SEVERITY_ORDER = {
    "critical": 0,
    "high": 1,
    "medium": 2,
    "low": 3,
    "info": 4,
}


def _severity_sort_key(finding: Finding) -> tuple[int, int, str]:
    severity = (
        finding.severity.value if finding.severity is not None else Severity.INFO.value
    )
    return (_SEVERITY_ORDER[severity], -finding.deduction, finding.id)


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return """
    <!doctype html>
    <html lang="zh-CN">
      <head><meta charset="utf-8"><title>repo-inspector</title></head>
      <body style="font-family: system-ui, sans-serif; max-width: 720px; margin: 48px auto;">
        <h1>repo-inspector</h1>
        <p>Scaffold is running.</p>
        <p><a href="/reports/demo">查看 demo 报告</a></p>
        <p><a href="/healthz">/healthz</a></p>
      </body>
    </html>
    """


@app.get("/reports/demo", response_class=HTMLResponse)
def report_demo(request: Request) -> HTMLResponse:
    report = Report.model_validate_json(DEMO_REPORT_PATH.read_text(encoding="utf-8"))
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


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok", "version": ANALYZER_VERSION}
