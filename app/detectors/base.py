"""Shared detector protocol, registry helpers, and bounded text scanning."""

import json
import re
import time
from collections.abc import Iterator
from typing import Protocol

from app.config import settings
from app.core.schemas import (
    CheckId,
    CheckResult,
    Confidence,
    FileContext,
    Finding,
    make_finding_id,
)
from app.sources.base import RepoSnapshot

PER_FILE_SCAN_SECONDS = 0.2

_MAKEFILE_TARGET_RE = re.compile(r"^([A-Za-z0-9_.-]+):")


class Detector(Protocol):
    check_id: CheckId

    def run(self, snapshot: RepoSnapshot) -> CheckResult: ...


def iter_lines(
    text: str, max_length: int | None = None
) -> Iterator[tuple[int, str]]:
    """Yield 1-based line numbers with a bounded prefix per line."""
    limit = settings.max_line_length if max_length is None else max_length
    for number, line in enumerate(text.splitlines(), start=1):
        yield number, line[:limit]


def scan_time_exceeded(
    started: float, budget: float = PER_FILE_SCAN_SECONDS
) -> bool:
    return time.perf_counter() - started > budget


def total_scan_exceeded(started: float) -> bool:
    return time.perf_counter() - started > settings.scan_timeout_seconds


def root_files(snapshot: RepoSnapshot) -> dict[str, str]:
    return {
        entry.path.lower(): entry.path
        for entry in snapshot.files
        if "/" not in entry.path
    }


def find_readme_path(snapshot: RepoSnapshot) -> str | None:
    files = {entry.path.lower(): entry.path for entry in snapshot.files}
    for name in ("readme.md", "readme.rst", "readme"):
        if name in files:
            return files[name]
    return files.get("docs/readme.md")


def parse_package_json(snapshot: RepoSnapshot) -> dict | None:
    path = root_files(snapshot).get("package.json")
    if path is None:
        return None
    text = snapshot.read_text(path)
    if text is None:
        return None
    try:
        payload = json.loads(text)
    except (TypeError, ValueError):
        return None
    return payload if isinstance(payload, dict) else None


def makefile_targets(snapshot: RepoSnapshot) -> set[str]:
    path = root_files(snapshot).get("makefile")
    if path is None:
        return set()
    text = snapshot.read_text(path) or ""
    targets: set[str] = set()
    for _, line in iter_lines(text):
        match = _MAKEFILE_TARGET_RE.match(line)
        if match:
            targets.add(match.group(1).lower())
    return targets


def readme_code_lines(snapshot: RepoSnapshot) -> list[str]:
    path = find_readme_path(snapshot)
    if path is None:
        return []
    text = snapshot.read_text(path) or ""
    lines: list[str] = []
    in_fence = False
    for _, line in iter_lines(text):
        stripped = line.strip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            in_fence = not in_fence
            continue
        if in_fence and stripped:
            lines.append(stripped)
    return lines


def _is_setext_underline(line: str) -> bool:
    if len(line) < 3:
        return False
    first = line[0]
    return first in "=-~^" and all(char == first for char in line)


def extract_headings(text: str) -> list[tuple[int, str]]:
    """Extract Markdown/RST headings as ``(line_number, title)``."""
    headings: list[tuple[int, str]] = []
    in_fence = False
    previous: tuple[int, str] | None = None
    for number, line in iter_lines(text):
        stripped = line.strip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            in_fence = not in_fence
            previous = None
            continue
        if in_fence:
            previous = None
            continue
        if stripped.startswith("#"):
            title = stripped.lstrip("#").strip().rstrip("#").strip()
            if title:
                headings.append((number, title))
            previous = None
            continue
        if previous is not None and _is_setext_underline(stripped):
            headings.append(previous)
            previous = None
            continue
        previous = (number, stripped) if stripped else None
    return headings


def make_finding(
    check_id: CheckId,
    rule_id: str,
    title: str,
    *,
    rationale: str,
    recommendation: str,
    file: str | None = None,
    line: int | None = None,
    evidence: str | None = None,
    confidence: Confidence = Confidence.MEDIUM,
    context: FileContext = FileContext.UNKNOWN,
    tags: list[str] | None = None,
    policy_dependent: bool = False,
) -> Finding:
    """Build a fact-only finding: severity/deduction belong to scoring."""
    return Finding(
        id=make_finding_id(check_id, rule_id, file, line, evidence),
        check_id=check_id,
        rule_id=rule_id,
        title=title,
        file=file,
        line=line,
        evidence_masked=evidence,
        rationale=rationale,
        recommendation=recommendation,
        confidence=confidence,
        context=context,
        tags=list(tags or []),
        severity=None,
        deduction=0,
        policy_dependent=policy_dependent,
    )
