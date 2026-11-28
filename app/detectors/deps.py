"""Dependency manifest and lockfile presence detector (P0, shallow)."""

from app.core.schemas import (
    CheckId,
    CheckResult,
    CheckStatus,
    Confidence,
    FileContext,
)
from app.detectors.base import (
    iter_lines,
    make_finding,
    parse_package_json,
    root_files,
)
from app.sources.base import RepoSnapshot

_PYTHON_MANIFESTS = ("requirements.txt", "pyproject.toml", "pipfile")
_PYTHON_LOCKS = ("poetry.lock", "pipfile.lock")


class _Manifest:
    def __init__(
        self,
        ecosystem: str,
        path: str,
        locks: tuple[str, ...],
        *,
        requires_lock: bool = True,
    ) -> None:
        self.ecosystem = ecosystem
        self.path = path
        self.locks = locks
        self.requires_lock = requires_lock


class DepsDetector:
    check_id = CheckId.DEPS

    def run(self, snapshot: RepoSnapshot) -> CheckResult:
        root = root_files(snapshot)
        manifests: list[_Manifest] = []
        notes: list[str] = []
        findings = []

        if "package.json" in root:
            path = root["package.json"]
            manifests.append(
                _Manifest(
                    "Node",
                    path,
                    ("package-lock.json", "yarn.lock", "pnpm-lock.yaml"),
                )
            )
            payload = parse_package_json(snapshot)
            if payload is None:
                findings.append(
                    make_finding(
                        self.check_id,
                        "deps.parse_error",
                        "package.json 无法解析",
                        rationale="依赖清单不是合法 JSON，自动化工具无法读取脚本和依赖。",
                        recommendation="修复 package.json 的 JSON 语法。",
                        file=path,
                        evidence="package.json 无法解析为 JSON",
                        confidence=Confidence.HIGH,
                        context=FileContext.CONFIG,
                        tags=["deps", "parse"],
                    )
                )
            else:
                scripts = payload.get("scripts")
                dependencies = payload.get("dependencies")
                dev_dependencies = payload.get("devDependencies")
                script_names = (
                    sorted(scripts) if isinstance(scripts, dict) else []
                )
                dep_count = (
                    len(dependencies) if isinstance(dependencies, dict) else 0
                )
                dev_count = (
                    len(dev_dependencies)
                    if isinstance(dev_dependencies, dict)
                    else 0
                )
                notes.append(
                    "Node: package.json；scripts="
                    f"{', '.join(script_names) or '无'}；"
                    f"dependencies={dep_count}；devDependencies={dev_count}"
                )

        python_manifests = [
            root[name] for name in _PYTHON_MANIFESTS if name in root
        ]
        if python_manifests:
            for path in python_manifests:
                manifests.append(
                    _Manifest("Python", path, _PYTHON_LOCKS)
                )
            requirements = root.get("requirements.txt")
            if requirements is not None:
                text = snapshot.read_text(requirements) or ""
                count = sum(
                    1
                    for _, line in iter_lines(text)
                    if line.strip() and not line.strip().startswith("#")
                )
                notes.append(
                    f"Python: requirements.txt 非注释行数={count}"
                )

        if "go.mod" in root:
            manifests.append(
                _Manifest("Go", root["go.mod"], ("go.sum",))
            )
            notes.append("Go: go.mod")

        for name, lock in (
            ("gemfile", "gemfile.lock"),
            ("composer.json", "composer.lock"),
            ("cargo.toml", "cargo.lock"),
        ):
            if name in root:
                manifests.append(
                    _Manifest(name, root[name], (lock,))
                )
                notes.append(f"{name}: 已识别")

        for name in ("pom.xml", "build.gradle"):
            if name in root:
                manifests.append(
                    _Manifest(
                        name,
                        root[name],
                        (),
                        requires_lock=False,
                    )
                )
                notes.append(f"{name}: 已识别")

        for entry in snapshot.files:
            if entry.path.lower().endswith(".csproj"):
                manifests.append(
                    _Manifest(
                        "dotnet",
                        entry.path,
                        (),
                        requires_lock=False,
                    )
                )
                notes.append(f"dotnet: {entry.path}")

        build_definitions = [
            root[name]
            for name in ("makefile", "cmakelists.txt")
            if name in root
        ]

        if not manifests and not build_definitions:
            findings.append(
                make_finding(
                    self.check_id,
                    "deps.no_manifest",
                    "缺少依赖清单",
                    rationale="仓库没有可识别的依赖清单或构建定义，无法复现构建环境。",
                    recommendation="添加 package.json、requirements.txt、go.mod 或 Makefile 等清单。",
                    evidence="未识别到依赖清单或构建定义",
                    confidence=Confidence.HIGH,
                    context=FileContext.UNKNOWN,
                    tags=["deps", "manifest"],
                )
            )
            return CheckResult(
                check_id=self.check_id,
                status=CheckStatus.FAIL,
                summary="未发现依赖清单或构建定义。",
                findings=findings,
                confidence=Confidence.HIGH,
                notes=notes,
            )

        if build_definitions:
            notes.append(f"构建定义: {', '.join(build_definitions)}")

        warned_ecosystems: set[str] = set()
        for manifest in manifests:
            if not manifest.requires_lock:
                continue
            if manifest.ecosystem in warned_ecosystems:
                continue
            if any(lock in root for lock in manifest.locks):
                continue
            warned_ecosystems.add(manifest.ecosystem)
            lock_list = "、".join(manifest.locks)
            findings.append(
                make_finding(
                    self.check_id,
                    "deps.no_lockfile",
                    "缺少依赖锁文件",
                    rationale="清单存在但没有锁文件，依赖版本无法稳定复现。",
                    recommendation=f"提交 {lock_list} 等锁文件。",
                    file=manifest.path,
                    evidence=f"{manifest.path} 缺少锁文件（{lock_list}）",
                    confidence=Confidence.MEDIUM,
                    context=FileContext.CONFIG,
                    tags=["deps", "lockfile"],
                )
            )

        has_parse_error = any(
            finding.rule_id == "deps.parse_error" for finding in findings
        )
        has_lock_warning = any(
            finding.rule_id == "deps.no_lockfile" for finding in findings
        )
        if has_parse_error:
            status = CheckStatus.FAIL
            summary = "依赖清单无法解析。"
        elif has_lock_warning:
            status = CheckStatus.WARN
            summary = "已识别依赖清单，但缺少锁文件。"
        else:
            status = CheckStatus.PASS
            summary = "已识别依赖清单，锁文件齐全。"

        return CheckResult(
            check_id=self.check_id,
            status=status,
            summary=summary,
            findings=findings,
            confidence=Confidence.HIGH,
            notes=notes,
        )
