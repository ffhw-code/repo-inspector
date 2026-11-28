"""Windows-only script inventory detector."""

from pathlib import PurePosixPath

from app.core.schemas import (
    CheckId,
    CheckResult,
    CheckStatus,
    Confidence,
    FileContext,
)
from app.core.security import is_ignored_path
from app.detectors.base import (
    iter_lines,
    make_finding,
    makefile_targets,
    parse_package_json,
    readme_code_lines,
    root_files,
)
from app.sources.base import RepoSnapshot

_WINDOWS_EXTENSIONS = {".bat", ".cmd", ".ps1", ".vbs"}
_COMMAND_PREFIXES = (
    "npm",
    "yarn",
    "pnpm",
    "pip",
    "python",
    "go run",
    "docker compose",
    "docker-compose",
    "make",
)
_PURPOSE_KEYWORDS = (
    ("install", ("install", "setup")),
    ("build", ("build", "compile")),
    ("start", ("start", "run")),
    ("deploy", ("deploy", "publish")),
    ("test", ("test",)),
)


def _is_ignored(entry_path: str) -> bool:
    return is_ignored_path(entry_path)


def _infer_purpose(path: str, text: str) -> str:
    haystack = PurePosixPath(path).name.lower()
    if text:
        first_lines = [
            line.lower() for _, line in list(iter_lines(text))[:20]
        ]
        haystack = f"{haystack}\n" + "\n".join(first_lines)
    for purpose, keywords in _PURPOSE_KEYWORDS:
        if any(keyword in haystack for keyword in keywords):
            return purpose
    return "other"


def _non_windows_readme_command(snapshot: RepoSnapshot) -> bool:
    for line in readme_code_lines(snapshot):
        cleaned = line.strip().lstrip("$").strip()
        lowered = cleaned.lower()
        if any(
            marker in lowered
            for marker in ("powershell", "pwsh", ".ps1", ".bat", ".cmd")
        ):
            continue
        if any(
            lowered == prefix
            or lowered.startswith(f"{prefix} ")
            or lowered.startswith(f"{prefix}\t")
            for prefix in _COMMAND_PREFIXES
        ):
            return True
    return False


def _alternative_sources(snapshot: RepoSnapshot) -> list[str]:
    sources: list[str] = []
    payload = parse_package_json(snapshot)
    scripts = payload.get("scripts") if payload else None
    if isinstance(scripts, dict) and (
        "start" in scripts or "dev" in scripts
    ):
        sources.append("package.json start/dev")
    if makefile_targets(snapshot) & {"run", "start", "dev"}:
        sources.append("Makefile run/start/dev")
    if any(entry.path.lower().endswith(".sh") for entry in snapshot.files):
        sources.append("shell 脚本")
    root = root_files(snapshot)
    if "dockerfile" in root:
        sources.append("Dockerfile")
    for entry in snapshot.files:
        if "/" in entry.path:
            continue
        lowered = entry.path.lower()
        if lowered.endswith((".yml", ".yaml")) and (
            lowered.startswith("docker-compose")
            or lowered.startswith("compose")
        ):
            sources.append(entry.path)
            break
    if _non_windows_readme_command(snapshot):
        sources.append("README 非 Windows 命令")
    return sources


class WindowsScriptDetector:
    check_id = CheckId.WINDOWS

    def run(self, snapshot: RepoSnapshot) -> CheckResult:
        scripts = [
            entry
            for entry in snapshot.files
            if PurePosixPath(entry.path).suffix.lower() in _WINDOWS_EXTENSIONS
            and not _is_ignored(entry.path)
        ]
        if not scripts:
            return CheckResult(
                check_id=self.check_id,
                status=CheckStatus.NOT_APPLICABLE,
                summary="未发现 Windows 专用脚本。",
                confidence=Confidence.HIGH,
                notes=["未发现 .bat/.cmd/.ps1/.vbs 脚本"],
            )

        alternatives = _alternative_sources(snapshot)
        has_alternative = bool(alternatives)
        findings = []
        only_start_file: str | None = None
        for entry in scripts:
            text = snapshot.read_text(entry.path) or ""
            purpose = _infer_purpose(entry.path, text)
            alt_tag = (
                "cross_platform_alt" if has_alternative
                else "no_cross_platform_alt"
            )
            findings.append(
                make_finding(
                    self.check_id,
                    "windows.script",
                    f"Windows 脚本：{entry.path}",
                    rationale="仓库包含 Windows 专用脚本；Linux/CI 不能直接执行。",
                    recommendation="确认是否存在跨平台等价命令，并在 README 中记录。",
                    file=entry.path,
                    evidence=f"{entry.path}（用途：{purpose}）",
                    confidence=Confidence.MEDIUM,
                    context=entry.context,
                    tags=["windows", f"purpose:{purpose}", alt_tag],
                    policy_dependent=True,
                )
            )
            if (
                purpose == "start"
                and not has_alternative
                and only_start_file is None
            ):
                only_start_file = entry.path

        if only_start_file is not None:
            findings.append(
                make_finding(
                    self.check_id,
                    "windows.only_start",
                    "启动方式仅覆盖 Windows",
                    rationale="启动脚本只有 Windows 版本，Linux/CI 使用者无法按仓库内容启动。",
                    recommendation="提供并记录跨平台启动命令。",
                    file=only_start_file,
                    evidence=f"{only_start_file} 是启动脚本，未找到跨平台替代",
                    confidence=Confidence.HIGH,
                    context=FileContext.BUILD,
                    tags=["windows", "portability"],
                    policy_dependent=True,
                )
            )
            status = CheckStatus.FAIL
            summary = "存在 Windows-only 启动脚本，且未找到跨平台替代。"
        else:
            status = CheckStatus.WARN
            summary = "发现 Windows 专用脚本，需确认跨平台替代方式。"

        notes = [f"Windows 脚本数: {len(scripts)}"]
        if alternatives:
            notes.append(f"跨平台替代: {', '.join(alternatives)}")
        else:
            notes.append("跨平台替代: 未找到")

        return CheckResult(
            check_id=self.check_id,
            status=status,
            summary=summary,
            findings=findings,
            confidence=Confidence.HIGH,
            notes=notes,
        )
