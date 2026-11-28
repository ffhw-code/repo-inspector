"""Report assembly for the V1 analysis pipeline."""

import json
import logging
import re
import time
import tomllib
from collections.abc import Callable
from datetime import datetime, timezone

from app.config import ANALYZER_VERSION, Settings
from app.config import settings as default_settings
from app.core.schemas import (
    RepoContext,
    Report,
    TargetPlatform,
    Timing,
    make_report_id,
)
from app.detectors import ALL_DETECTORS
from app.detectors.base import extract_headings, find_readme_path, root_files
from app.scoring import POLICY
from app.sources.base import RepoSnapshot
from app.sources.github_tarball import GitHubTarballSource

_MAX_EXCERPT_CHARS = 4000
_MAKEFILE_TARGET_RE = re.compile(r"^([A-Za-z0-9_.-]+):")
_PYPROJECT_GROUPS = ("dependencies", "dev-dependencies")

logger = logging.getLogger(__name__)


def _elapsed_ms(started: float) -> int:
    return round((time.perf_counter() - started) * 1000)


def _count_package_json(text: str) -> int:
    try:
        payload = json.loads(text)
    except (TypeError, ValueError):
        return 0
    if not isinstance(payload, dict):
        return 0
    count = 0
    for section_name in (
        "dependencies",
        "devDependencies",
        "optionalDependencies",
    ):
        section = payload.get(section_name)
        if isinstance(section, dict):
            count += len(section)
    return count


def _count_requirements(text: str) -> int:
    count = 0
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.startswith("-"):
            continue
        count += 1
    return count


def _count_pyproject(text: str) -> int:
    try:
        payload = tomllib.loads(text)
    except (TypeError, tomllib.TOMLDecodeError):
        return 0
    count = 0
    project = payload.get("project")
    if isinstance(project, dict):
        dependencies = project.get("dependencies")
        if isinstance(dependencies, list):
            count += len(dependencies)
        optional = project.get("optional-dependencies")
        if isinstance(optional, dict):
            for values in optional.values():
                if isinstance(values, list):
                    count += len(values)

    tool = payload.get("tool")
    poetry = tool.get("poetry") if isinstance(tool, dict) else None
    if isinstance(poetry, dict):
        for section_name in _PYPROJECT_GROUPS:
            section = poetry.get(section_name)
            if isinstance(section, dict):
                count += len(
                    [
                        name
                        for name in section
                        if str(name).lower() != "python"
                    ]
                )
        groups = poetry.get("group")
        if isinstance(groups, dict):
            for group in groups.values():
                if not isinstance(group, dict):
                    continue
                dependencies = group.get("dependencies")
                if isinstance(dependencies, dict):
                    count += len(dependencies)
    return count


def _count_go_mod(text: str) -> int:
    count = 0
    in_require = False
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("//"):
            continue
        if stripped.startswith("require ("):
            in_require = True
            continue
        if in_require:
            if stripped == ")":
                in_require = False
                continue
            if not stripped.startswith("//"):
                count += 1
            continue
        if stripped.startswith("require "):
            rest = stripped[len("require ") :].strip()
            if rest and not rest.startswith("("):
                count += 1
    return count


def _count_pipfile(text: str) -> int:
    try:
        payload = tomllib.loads(text)
    except (TypeError, tomllib.TOMLDecodeError):
        return 0
    count = 0
    for section_name in ("packages", "dev-packages"):
        section = payload.get(section_name)
        if isinstance(section, dict):
            count += len(section)
    return count


def _count_makefile_targets(text: str) -> int:
    count = 0
    for line in text.splitlines():
        if not line or line[0].isspace() or line.startswith("#"):
            continue
        match = _MAKEFILE_TARGET_RE.match(line)
        if match is not None:
            count += 1
    return count


_MANIFESTS = (
    ("package.json", "npm", _count_package_json, "dependency_count"),
    ("requirements.txt", "pip", _count_requirements, "dependency_count"),
    ("pyproject.toml", "python", _count_pyproject, "dependency_count"),
    ("go.mod", "go", _count_go_mod, "dependency_count"),
    ("Pipfile", "pipenv", _count_pipfile, "dependency_count"),
    ("Makefile", "make", _count_makefile_targets, "target_count"),
)


def _manifest_summaries(snapshot: RepoSnapshot) -> list[dict]:
    root = root_files(snapshot)
    summaries: list[dict] = []
    for filename, kind, counter, count_key in _MANIFESTS:
        path = root.get(filename.lower())
        if path is None:
            continue
        text = snapshot.read_text(path) or ""
        summaries.append(
            {
                "path": path,
                "kind": kind,
                count_key: counter(text),
            }
        )
    return summaries


def build_repo_context(
    snapshot: RepoSnapshot, checks: list | None = None
) -> RepoContext:
    """Build the small, non-sensitive context later used by the report/AI."""
    path = find_readme_path(snapshot)
    headings: list[str] = []
    excerpt = ""
    if path is not None:
        text = snapshot.read_text(path) or ""
        headings = [title for _, title in extract_headings(text)]
        excerpt = text[:_MAX_EXCERPT_CHARS]
    return RepoContext(
        readme_path=path,
        readme_headings=headings,
        readme_excerpt=excerpt,
        manifests_summary=_manifest_summaries(snapshot),
    )


def analyze(
    url: str,
    source=None,
    detectors=ALL_DETECTORS,
    policy=POLICY,
    repository=None,
    on_phase: Callable[[str, float], None] | None = None,
    settings: Settings | None = None,
) -> Report:
    """Fetch, scan, score, and assemble one report without re-reading facts."""
    runtime_settings = settings if settings is not None else default_settings
    if source is None:
        source = GitHubTarballSource(settings=runtime_settings)

    total_started = time.perf_counter()

    if on_phase is not None:
        on_phase("fetching", 25.0)
    fetch_started = time.perf_counter()
    snapshot = source.fetch(url)
    fetch_ms = _elapsed_ms(fetch_started)
    logger.info(
        "analyze repo=%s sha=%s phase=%s ms=%s",
        f"{snapshot.meta.owner}/{snapshot.meta.name}",
        snapshot.base_commit.sha,
        "fetching",
        fetch_ms,
    )

    if on_phase is not None:
        on_phase("scanning", 60.0)
    scan_started = time.perf_counter()
    checks = [detector.run(snapshot) for detector in detectors]
    repo_context = build_repo_context(snapshot)
    scan_ms = _elapsed_ms(scan_started)
    logger.info(
        "analyze repo=%s sha=%s phase=%s ms=%s",
        f"{snapshot.meta.owner}/{snapshot.meta.name}",
        snapshot.base_commit.sha,
        "scanning",
        scan_ms,
    )

    findings = [
        finding for check in checks for finding in check.findings
    ]
    if on_phase is not None:
        on_phase("scoring", 85.0)
    score_started = time.perf_counter()
    result = policy.score(findings, TargetPlatform.LINUX_CI)
    score_ms = _elapsed_ms(score_started)
    logger.info(
        "analyze repo=%s sha=%s phase=%s ms=%s",
        f"{snapshot.meta.owner}/{snapshot.meta.name}",
        snapshot.base_commit.sha,
        "scoring",
        score_ms,
    )

    analyzed_at = datetime.now(timezone.utc)
    total_ms = _elapsed_ms(total_started)
    logger.info(
        "analyze repo=%s sha=%s phase=%s ms=%s",
        f"{snapshot.meta.owner}/{snapshot.meta.name}",
        snapshot.base_commit.sha,
        "total",
        total_ms,
    )
    report = Report(
        report_id=make_report_id(
            snapshot.meta.owner,
            snapshot.meta.name,
            snapshot.base_commit.sha,
        ),
        analyzer_version=ANALYZER_VERSION,
        policy_version=result.scores.policy_version,
        repo=snapshot.meta,
        base_commit=snapshot.base_commit,
        analyzed_at=analyzed_at,
        target_platform=TargetPlatform.LINUX_CI,
        coverage=snapshot.coverage,
        repo_context=repo_context,
        checks=checks,
        findings=result.findings,
        scores=result.scores,
        ai=None,
        timing=Timing(
            fetch_ms=fetch_ms,
            scan_ms=scan_ms,
            score_ms=score_ms,
            total_ms=total_ms,
        ),
    )
    if repository is not None:
        repository.save(report)
    return report
