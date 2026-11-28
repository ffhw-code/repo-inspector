from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app

PROJECT_ROOT = Path(__file__).resolve().parents[2]

client = TestClient(app)


def test_demo_report_page_renders_core_sections() -> None:
    response = client.get("/reports/demo")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")

    text = response.text
    assert "主要风险" in text
    assert "文档" in text
    assert "构建" in text
    assert "可移植性" in text
    assert "安全" in text

    assert "README 完整度" in text
    assert "依赖清单" in text
    assert "启动脚本" in text
    assert "Windows 脚本" in text
    assert "硬编码路径" in text
    assert "密钥与敏感信息" in text

    assert "49" in text
    assert "严重" in text
    assert "高风险" in text
    assert "README 缺少安装说明" in text

    assert "覆盖率" in text
    assert "470" in text
    assert "500" in text
    assert "二进制" in text
    assert "超过大小" in text


def test_demo_report_page_has_new_analysis_and_repository_links() -> None:
    response = client.get("/reports/demo")

    assert response.status_code == 200
    text = response.text
    assert '<a class="button" href="/">新分析</a>' in text
    assert "仓库主页" in text


def test_demo_report_page_escapes_content_and_hides_enum_repr() -> None:
    response = client.get("/reports/demo")

    assert response.status_code == 200
    text = response.text
    assert "&lt;repo-root&gt;" in text
    assert "<repo-root>" not in text
    assert '{"schema_version"' not in text

    for enum_prefix in (
        "Grade.",
        "CheckId.",
        "Severity.",
        "CheckStatus.",
        "TargetPlatform.",
        "Dimension.",
        "Confidence.",
    ):
        assert enum_prefix not in text


def test_templates_do_not_use_safe_filter() -> None:
    template_files = sorted((PROJECT_ROOT / "app" / "templates").glob("**/*.html"))

    assert template_files
    for template_file in template_files:
        source = template_file.read_text(encoding="utf-8")
        assert "|safe" not in source, f"{template_file} uses |safe"


def test_index_links_to_demo_report() -> None:
    response = client.get("/")

    assert response.status_code == 200
    assert "/reports/demo" in response.text
