"""Hard-coded absolute path detector (P0 patterns)."""

import re
import time

from app.config import settings
from app.core.schemas import (
    CheckId,
    CheckResult,
    CheckStatus,
    Confidence,
    FileContext,
)
from app.core.security import mask_user_path
from app.detectors.base import (
    iter_lines,
    make_finding,
    scan_time_exceeded,
    total_scan_exceeded,
)
from app.sources.base import RepoSnapshot

WINDOWS_DRIVE_RE = re.compile(r"(?<![A-Za-z0-9])[A-Za-z]:(?:\\+|/)")
UNC_RE = re.compile(r"\\\\[^\\\s]+\\[^\\\s]+")

_URL_SCHEMES = (
    "http://",
    "https://",
    "git://",
    "ssh://",
    "s3://",
    "gs://",
    "ftp://",
)
_PLACEHOLDER_TOKENS = ("%userprofile%", "path/to", "your_", "example")

_TITLES = {
    "windows_drive": "Windows 盘符绝对路径",
    "unc": "UNC 网络绝对路径",
    "user_home": "用户主目录绝对路径",
    "file_uri": "file:// URI",
}


def _line_excluded(line: str) -> bool:
    lowered = line.lower()
    if any(scheme in lowered for scheme in _URL_SCHEMES):
        return True
    if "<" in line or "${" in line:
        return True
    if any(token in lowered for token in _PLACEHOLDER_TOKENS):
        return True
    if "~" in line:
        return True
    if "/github/workspace" in lowered:
        return True
    return False


def _window(line: str, start: int) -> str:
    end = start
    while (
        end < len(line)
        and end - start < 120
        and not line[end].isspace()
        and line[end] not in "\"'`,;)"
    ):
        end += 1
    return mask_user_path(line[start:end])


def _is_drive_prefixed(line: str, start: int) -> bool:
    if start >= 2 and line[start - 2].isalpha() and line[start - 1] == ":":
        return True
    slash = start
    while slash > 0 and line[slash - 1] == "/":
        slash -= 1
    if (
        slash < 2
        or not line[slash - 2].isalpha()
        or line[slash - 1] != ":"
    ):
        return False
    return slash == 2 or not line[slash - 3].isalnum()


def _user_home_matches(line: str):
    for prefix in ("/Users/", "/home/"):
        position = 0
        while True:
            start = line.find(prefix, position)
            if start < 0:
                break
            if _is_drive_prefixed(line, start):
                position = start + len(prefix)
                continue
            name_start = start + len(prefix)
            end = name_start
            while (
                end < len(line)
                and line[end] != "/"
                and not line[end].isspace()
                and line[end] not in "\"'`"
            ):
                end += 1
            if (
                end > name_start
                and end < len(line)
                and line[end] == "/"
            ):
                name = line[name_start:end]
                if not (prefix == "/home/" and name.lower() == "runner"):
                    yield start
            position = start + len(prefix)


class PathsDetector:
    check_id = CheckId.PATHS

    def run(self, snapshot: RepoSnapshot) -> CheckResult:
        findings = []
        notes: list[str] = []
        started_scan = time.perf_counter()
        scanned_files = 0

        for entry in snapshot.files:
            if total_scan_exceeded(started_scan):
                notes.append("达到总扫描时间预算，停止路径扫描")
                break
            if not entry.is_text:
                continue
            text = snapshot.read_text(entry.path)
            if text is None:
                continue
            scanned_files += 1
            started_file = time.perf_counter()
            seen_line_kinds: set[tuple[int, str]] = set()
            per_file = 0
            for line_number, line in iter_lines(text):
                if total_scan_exceeded(started_scan):
                    notes.append("达到总扫描时间预算，停止路径扫描")
                    break
                if scan_time_exceeded(started_file):
                    notes.append(
                        f"{entry.path}: 超过单文件扫描预算，已停止"
                    )
                    break
                if not line or _line_excluded(line):
                    continue

                matches: list[tuple[str, int]] = []
                for match in WINDOWS_DRIVE_RE.finditer(line):
                    matches.append(("windows_drive", match.start()))
                for match in UNC_RE.finditer(line):
                    matches.append(("unc", match.start()))
                for start in _user_home_matches(line):
                    matches.append(("user_home", start))
                position = 0
                while True:
                    start = line.find("file:///", position)
                    if start < 0:
                        break
                    matches.append(("file_uri", start))
                    position = start + len("file:///")

                for kind, start in matches:
                    key = (line_number, kind)
                    if key in seen_line_kinds:
                        continue
                    seen_line_kinds.add(key)
                    evidence = _window(line, start)
                    findings.append(
                        make_finding(
                            self.check_id,
                            "paths.absolute",
                            _TITLES[kind],
                            rationale="硬编码绝对路径在其他机器或 CI 上无法解析。",
                            recommendation="改用相对路径、环境变量或占位符。",
                            file=entry.path,
                            line=line_number,
                            evidence=evidence,
                            confidence=(
                                Confidence.HIGH
                                if entry.context
                                in {FileContext.SOURCE, FileContext.CONFIG}
                                else Confidence.MEDIUM
                            ),
                            context=entry.context,
                            tags=["paths", f"kind:{kind}"],
                            policy_dependent=True,
                        )
                    )
                    per_file += 1
                    if per_file >= settings.max_matches_per_file:
                        notes.append(
                            f"{entry.path}: 达到单文件匹配上限，已停止"
                        )
                        break
                if per_file >= settings.max_matches_per_file:
                    break

        if not findings:
            status = CheckStatus.PASS
            summary = "未发现硬编码绝对路径。"
        else:
            risky = any(
                finding.context
                in {FileContext.SOURCE, FileContext.CONFIG}
                for finding in findings
            )
            status = CheckStatus.FAIL if risky else CheckStatus.WARN
            summary = f"发现 {len(findings)} 处硬编码绝对路径。"
        notes.insert(0, f"扫描文本文件数: {scanned_files}")

        return CheckResult(
            check_id=self.check_id,
            status=status,
            summary=summary,
            findings=findings,
            confidence=Confidence.HIGH,
            notes=notes,
        )
