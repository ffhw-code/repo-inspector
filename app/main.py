from fastapi import FastAPI
from fastapi.responses import HTMLResponse

from app.config import ANALYZER_VERSION

app = FastAPI(title="repo-inspector", version=ANALYZER_VERSION)


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return """
    <!doctype html>
    <html lang="zh-CN">
      <head><meta charset="utf-8"><title>repo-inspector</title></head>
      <body style="font-family: system-ui, sans-serif; max-width: 720px; margin: 48px auto;">
        <h1>repo-inspector</h1>
        <p>Scaffold is running.</p>
        <p><a href="/healthz">/healthz</a></p>
      </body>
    </html>
    """


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok", "version": ANALYZER_VERSION}
