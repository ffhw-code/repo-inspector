"""Startup/install documentation evidence detector."""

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
    makefile_targets,
    parse_package_json,
    readme_code_lines,
    root_files,
)
from app.sources.base import RepoSnapshot

_PACKAGE_SCRIPT_KEYS = {"start", "dev", "serve", "run", "build", "test"}
_MAKE_TARGETS = {"run", "start", "dev", "build"}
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
_INSTALL_TOKENS = ("install", "pip install", "npm install", "yarn", "pnpm")
_CONFIG_KEYWORDS = (
    "config",
    "configuration",
    "environment",
    "env",
    "settings",
    "配置",
    "环境变量",
)


def _is_command_line(line: str) -> bool:
    cleaned = line.strip()
    if cleaned.startswith("$"):
        cleaned = cleaned[1:].strip()
    lowered = cleaned.lower()
    return any(
        lowered == prefix
        or lowered.startswith(f"{prefix} ")
        or lowered.startswith(f"{prefix}\t")
        for prefix in _COMMAND_PREFIXES
    )


def _shell_scripts(snapshot: RepoSnapshot) -> list[str]:
    found = []
    for entry in snapshot.files:
        lowered = entry.path.lower()
        if lowered in {"run.sh", "start.sh", "dev.sh"}:
            found.append(entry.path)
        elif lowered.startswith("scripts/") and lowered.endswith(".sh"):
            found.append(entry.path)
    return found


def _compose_files(snapshot: RepoSnapshot) -> list[str]:
    found = []
    for entry in snapshot.files:
        if "/" in entry.path:
            continue
        lowered = entry.path.lower()
        if lowered.endswith((".yml", ".yaml")) and (
            lowered.startswith("docker-compose")
            or lowered.startswith("compose")
        ):
            found.append(entry.path)
    return found


class StartupDetector:
    check_id = CheckId.STARTUP

    def run(self, snapshot: RepoSnapshot) -> CheckResult:
        root = root_files(snapshot)
        notes: list[str] = []
        findings = []

        run_evidence: list[str] = []
        payload = parse_package_json(snapshot)
        scripts = payload.get("scripts") if payload else None
        if isinstance(scripts, dict):
            keys = sorted(
                key for key in scripts if key in _PACKAGE_SCRIPT_KEYS
            )
            run_evidence.extend(f"package.json scripts.{key}" for key in keys)

        targets = makefile_targets(snapshot)
        for target in sorted(targets & _MAKE_TARGETS):
            run_evidence.append(f"Makefile target {target}")

        for path in _compose_files(snapshot):
            run_evidence.append(path)
        if "procfile" in root:
            run_evidence.append(root["procfile"])
        run_evidence.extend(_shell_scripts(snapshot))

        code_lines = readme_code_lines(snapshot)
        readme_commands = [
            line for line in code_lines if _is_command_line(line)
        ]
        if readme_commands:
            run_evidence.append("README 代码块命令")

        install_found = any(
            token in line.lower()
            for line in code_lines
            for token in _INSTALL_TOKENS
        )

        readme_path = find_readme_path(snapshot)
        env_docs = any(
            name in root for name in (".env.example", ".env.sample")
        )
        readme_config = False
        if readme_path is not None:
            headings = extract_headings(snapshot.read_text(readme_path) or "")
            readme_config = any(
                keyword in title.casefold()
                for _, title in headings
                for keyword in _CONFIG_KEYWORDS
            )
        if readme_config:
            env_docs = True

        if run_evidence:
            notes.append(f"运行证据: {', '.join(run_evidence[:10])}")
        else:
            notes.append("运行证据: 无")
        notes.append(
            "安装命令: " + ("README 代码块" if install_found else "未找到")
        )
        if readme_config and env_docs:
            notes.append("环境变量说明: .env 示例文件, README 配置章节")
        elif readme_config:
            notes.append("环境变量说明: README 配置章节")
        elif env_docs:
            notes.append("环境变量说明: .env 示例文件")
        else:
            notes.append("环境变量说明: 未找到")

        if not run_evidence:
            findings.append(
                make_finding(
                    self.check_id,
                    "startup.no_run",
                    "缺少运行命令",
                    rationale="未找到面向 Linux/CI 的启动命令，新环境无法启动服务。",
                    recommendation="在 README 或 package.json/Makefile 中记录运行命令。",
                    evidence="未找到 package.json/Makefile/compose/Procfile/shell/README 运行命令",
                    confidence=Confidence.HIGH,
                    context=FileContext.UNKNOWN,
                    tags=["startup", "run"],
                )
            )
        if not install_found:
            findings.append(
                make_finding(
                    self.check_id,
                    "startup.no_install",
                    "缺少安装命令",
                    rationale="README 没有安装步骤，新贡献者无法准备依赖环境。",
                    recommendation="在 README 代码块中增加依赖安装命令。",
                    file=readme_path,
                    evidence="README 代码块未包含安装命令",
                    confidence=Confidence.MEDIUM,
                    context=FileContext.DOCS,
                    tags=["startup", "install"],
                )
            )
        if not env_docs:
            findings.append(
                make_finding(
                    self.check_id,
                    "startup.no_env_docs",
                    "缺少环境变量说明",
                    rationale="未找到 .env 示例或 README 配置章节，运行所需变量不明确。",
                    recommendation="添加 .env.example 或在 README 中说明环境变量。",
                    evidence="未找到 .env.example/.env.sample 或 README 配置章节",
                    confidence=Confidence.MEDIUM,
                    context=FileContext.DOCS,
                    tags=["startup", "env"],
                )
            )

        if not run_evidence:
            status = CheckStatus.FAIL
            summary = "缺少 Linux/CI 运行命令。"
        elif not install_found or not env_docs:
            status = CheckStatus.WARN
            summary = "已有运行方式，但安装或环境变量说明不完整。"
        else:
            status = CheckStatus.PASS
            summary = "已找到运行、安装与环境变量说明。"

        return CheckResult(
            check_id=self.check_id,
            status=status,
            summary=summary,
            findings=findings,
            confidence=Confidence.HIGH,
            notes=notes,
        )
