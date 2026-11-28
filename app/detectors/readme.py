"""README presence and section coverage detector."""

from app.core.schemas import (
    CheckId,
    CheckResult,
    CheckStatus,
    Confidence,
    FileContext,
)
from app.detectors.base import (
    extract_headings,
    find_readme_path,
    make_finding,
)
from app.sources.base import RepoSnapshot

_SECTION_KEYWORDS = {
    "intro": ("intro", "overview", "about", "简介", "介绍"),
    "install": (
        "install",
        "installation",
        "setup",
        "getting started",
        "prerequisite",
        "安装",
        "前置",
    ),
    "usage": (
        "usage",
        "run",
        "running",
        "quick start",
        "使用",
        "运行",
        "快速开始",
    ),
    "config": (
        "config",
        "configuration",
        "environment",
        "env",
        "settings",
        "配置",
        "环境变量",
    ),
    "license": ("license", "licence", "许可", "协议"),
    "examples": ("example", "screenshot", "demo", "示例", "截图", "演示"),
}

_SECTION_LABELS = {
    "install": "安装",
    "usage": "使用",
    "config": "配置",
    "license": "License",
    "examples": "示例/截图",
}


def _has_section(headings: list[str], section: str) -> bool:
    keywords = _SECTION_KEYWORDS[section]
    return any(
        keyword in heading.casefold()
        for heading in headings
        for keyword in keywords
    )


def _has_license_file(snapshot: RepoSnapshot) -> bool:
    return any(
        "/" not in entry.path and entry.path.lower() in {"license", "copying"}
        for entry in snapshot.files
    )


class ReadmeDetector:
    check_id = CheckId.README

    def run(self, snapshot: RepoSnapshot) -> CheckResult:
        path = find_readme_path(snapshot)
        if path is None:
            finding = make_finding(
                self.check_id,
                "readme.missing",
                "缺少 README",
                rationale="仓库没有根目录 README.md/README.rst/README，也没有 docs/README.md。",
                recommendation="新增 README，说明项目简介、安装、使用、配置和许可证。",
                evidence="未找到 README.md、README.rst、README 或 docs/README.md",
                confidence=Confidence.HIGH,
                context=FileContext.DOCS,
                tags=["readme", "missing"],
            )
            return CheckResult(
                check_id=self.check_id,
                status=CheckStatus.FAIL,
                summary="README 缺失，新贡献者无法了解项目。",
                findings=[finding],
                confidence=Confidence.HIGH,
            )

        text = snapshot.read_text(path) or ""
        headings = extract_headings(text)
        heading_texts = [title for _, title in headings]
        notes = [f"README: {path}"]
        notes.extend(
            f"第 {line} 行标题: {title}" for line, title in headings[:20]
        )
        if not text:
            notes.append("README 内容为空或不可读")

        found = {
            section: _has_section(heading_texts, section)
            for section in _SECTION_KEYWORDS
        }
        if _has_license_file(snapshot):
            found["license"] = True

        findings = []
        for section in ("install", "usage", "config", "license", "examples"):
            if found[section]:
                continue
            label = _SECTION_LABELS[section]
            findings.append(
                make_finding(
                    self.check_id,
                    "readme.missing_section",
                    f"README 缺少{label}说明",
                    rationale=f"README 中没有可识别的{label}章节，读者需要自行猜测。",
                    recommendation=f"在 README 中增加{label}章节并给出可执行步骤。",
                    file=path,
                    evidence=f"{path} 未找到 {section}（{label}）章节",
                    confidence=Confidence.HIGH,
                    context=FileContext.DOCS,
                    tags=["readme", section],
                )
            )

        core_missing = not found["install"] or not found["usage"]
        low_missing = any(
            not found[section] for section in ("config", "license", "examples")
        )
        if core_missing:
            status = CheckStatus.FAIL
            summary = "README 存在，但缺少安装或使用说明。"
        elif low_missing:
            status = CheckStatus.WARN
            summary = "README 存在，但配置/License/示例章节不完整。"
        else:
            status = CheckStatus.PASS
            summary = "README 包含安装、使用、配置、License 与示例说明。"

        return CheckResult(
            check_id=self.check_id,
            status=status,
            summary=summary,
            findings=findings,
            confidence=Confidence.HIGH,
            notes=notes,
        )
