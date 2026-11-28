"""High-confidence secret pattern detector (five P0 classes)."""

import hashlib
import time
from pathlib import PurePosixPath

from app.config import settings
from app.core.schemas import (
    CheckId,
    CheckResult,
    CheckStatus,
    Confidence,
    FileContext,
)
from app.core.security import is_ignored_path, mask_secret
from app.detectors.base import (
    iter_lines,
    make_finding,
    scan_time_exceeded,
    total_scan_exceeded,
)
from app.sources.base import RepoSnapshot

_ASCII_ALNUM = frozenset(
    "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
)
_SK_CHARS = _ASCII_ALNUM | frozenset("_-")
_BEARER_CHARS = _ASCII_ALNUM | frozenset("._~+/-")
_WORD_CHARS = _ASCII_ALNUM | frozenset("_")

_PLACEHOLDER_TOKENS = (
    "<",
    "${",
    "your_",
    "xxx",
    "example",
    "changeme",
    "dummy",
    "test",
    "***",
    "api_key_here",
    "your_api_key",
    "your_token",
    "token_here",
    "secret_here",
    "replace_me",
    "placeholder",
    "insert_your",
    "redacted",
    "not_a_real",
    "fake_key",
    "sample_key",
)
_PEM_HEADERS = (
    "-----BEGIN PRIVATE KEY-----",
    "-----BEGIN RSA PRIVATE KEY-----",
    "-----BEGIN EC PRIVATE KEY-----",
    "-----BEGIN OPENSSH PRIVATE KEY-----",
    "-----BEGIN DSA PRIVATE KEY-----",
    "-----BEGIN PGP PRIVATE KEY-----",
)
_ENV_FILES = frozenset({".env", ".env.local", ".env.production"})
_TEMPLATE_FILES = frozenset(
    {".env.example", ".env.sample", ".env.template"}
)
_LOCK_FILES = frozenset(
    {
        "package-lock.json",
        "yarn.lock",
        "pnpm-lock.yaml",
        "poetry.lock",
        "pipfile.lock",
        "go.sum",
        "gemfile.lock",
        "composer.lock",
        "cargo.lock",
    }
)

_KIND_TITLES = {
    "sk": "疑似 OpenAI 风格 API Key",
    "akid": "疑似腾讯云 AKID",
    "bearer": "疑似 Bearer Token",
    "private_key": "提交了私钥头",
}


def _is_placeholder(value: str) -> bool:
    lowered = value.lower()
    return any(token in lowered for token in _PLACEHOLDER_TOKENS)


def _scan_sk(line: str):
    position = 0
    while True:
        start = line.find("sk-", position)
        if start < 0:
            break
        position = start + 3
        if start > 0 and line[start - 1] in _WORD_CHARS:
            continue
        end = start + 3
        while (
            end < len(line)
            and line[end] in _SK_CHARS
            and end - start < 128
        ):
            end += 1
        token = line[start:end]
        rest = token[3:]
        if rest.startswith("ant-"):
            secret_part = rest[4:]
        elif rest.startswith("proj-"):
            secret_part = rest[5:]
        else:
            secret_part = rest
        if len(secret_part) >= 16 and not _is_placeholder(token):
            yield "sk", token


def _scan_akid(line: str):
    position = 0
    while True:
        start = line.find("AKID", position)
        if start < 0:
            break
        position = start + 4
        if start > 0 and line[start - 1] in _WORD_CHARS:
            continue
        token = line[start : start + 36]
        if len(token) != 36:
            continue
        if not all(char in _ASCII_ALNUM for char in token[4:]):
            continue
        following = line[start + 36 : start + 37]
        if following and following in _WORD_CHARS:
            continue
        if not _is_placeholder(token):
            yield "akid", token


def _scan_bearer(line: str):
    position = 0
    while True:
        start = line.find("Bearer ", position)
        if start < 0:
            break
        position = start + 7
        if start > 0 and line[start - 1] in _WORD_CHARS:
            continue
        token_start = start + 7
        while token_start < len(line) and line[token_start] in " \t":
            token_start += 1
        end = token_start
        while (
            end < len(line)
            and line[end] in _BEARER_CHARS
            and end - token_start < 128
        ):
            end += 1
        equals = 0
        while end < len(line) and line[end] == "=" and equals < 2:
            end += 1
            equals += 1
        token = line[token_start:end]
        if len(token.rstrip("=")) >= 20 and not _is_placeholder(token):
            yield "bearer", token


def _scan_pem(line: str):
    start = line.find("-----BEGIN")
    if start < 0:
        return None
    for header in _PEM_HEADERS:
        if line.startswith(header, start):
            return "private_key", header
    return None


def _scan_line(line: str) -> list[tuple[str, str]]:
    matches = list(_scan_sk(line))
    matches.extend(_scan_akid(line))
    matches.extend(_scan_bearer(line))
    pem = _scan_pem(line)
    if pem is not None:
        matches.append(pem)
    return matches


def _is_env_file(path: str) -> bool:
    return PurePosixPath(path).name.lower() in _ENV_FILES


def _is_template_file(path: str) -> bool:
    return PurePosixPath(path).name.lower() in _TEMPLATE_FILES


def _skip_file(path: str) -> bool:
    if is_ignored_path(path):
        return True
    name = PurePosixPath(path).name.lower()
    if name in _LOCK_FILES:
        return True
    return name.endswith(".min.js") or name.endswith(".min.css")


def _parse_env(text: str) -> list[tuple[int, str, str]]:
    entries: list[tuple[int, str, str]] = []
    for line_number, line in iter_lines(text):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.startswith("export "):
            stripped = stripped[7:].lstrip()
        if "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        key = key.strip()
        if not key:
            continue
        value = value.strip()
        if (
            len(value) >= 2
            and value[0] == value[-1]
            and value[0] in "'\""
        ):
            value = value[1:-1]
        entries.append((line_number, key, value))
    return entries


class SecretsDetector:
    check_id = CheckId.SECRETS

    def run(self, snapshot: RepoSnapshot) -> CheckResult:
        findings = []
        notes: list[str] = []
        started_scan = time.perf_counter()
        records: dict[tuple[str, str], dict] = {}
        env_committed = False
        env_placeholder = False
        scanned_files = 0
        limit_hit = False

        for entry in snapshot.files:
            if total_scan_exceeded(started_scan):
                notes.append("达到总扫描时间预算，停止密钥扫描")
                break
            if not entry.is_text or _skip_file(entry.path):
                continue
            text = snapshot.read_text(entry.path)
            if text is None:
                continue
            scanned_files += 1

            if _is_env_file(entry.path):
                env_entries = _parse_env(text)
                real_keys = [
                    (line_number, key)
                    for line_number, key, value in env_entries
                    if value and not _is_placeholder(value)
                ]
                all_keys = [key for _, key, _ in env_entries]
                if real_keys:
                    env_committed = True
                    key_text = ", ".join(key for _, key in real_keys[:20])
                    if len(real_keys) > 20:
                        key_text += " 等"
                    findings.append(
                        make_finding(
                            self.check_id,
                            "secrets.env_committed",
                            "提交了包含值的 .env 文件",
                            rationale=".env 文件包含非占位值，可能泄露真实凭据。",
                            recommendation="移除 .env 并轮换其中凭据，改提交 .env.example。",
                            file=entry.path,
                            line=real_keys[0][0],
                            evidence=f"{entry.path} 键: {key_text}",
                            confidence=Confidence.HIGH,
                            context=entry.context,
                            tags=["secrets", "env"],
                        )
                    )
                elif all_keys:
                    env_placeholder = True
                    key_text = ", ".join(all_keys[:20])
                    if len(all_keys) > 20:
                        key_text += " 等"
                    findings.append(
                        make_finding(
                            self.check_id,
                            "secrets.env_placeholder",
                            ".env 文件只有占位值",
                            rationale=".env 已入库，但当前只包含空值或占位值。",
                            recommendation="将 .env 加入 .gitignore，仅提交 .env.example。",
                            file=entry.path,
                            line=env_entries[0][0],
                            evidence=f"{entry.path} 键: {key_text}",
                            confidence=Confidence.MEDIUM,
                            context=entry.context,
                            tags=["secrets", "env"],
                        )
                    )

            started_file = time.perf_counter()
            per_file = 0
            for line_number, line in iter_lines(text):
                if total_scan_exceeded(started_scan):
                    limit_hit = True
                    notes.append("达到总扫描时间预算，停止密钥扫描")
                    break
                if scan_time_exceeded(started_file):
                    limit_hit = True
                    notes.append(
                        f"{entry.path}: 超过单文件扫描预算，已停止"
                    )
                    break
                for kind, token in _scan_line(line):
                    per_file += 1
                    if per_file > settings.max_matches_per_file:
                        limit_hit = True
                        notes.append(
                            f"{entry.path}: 达到单文件匹配上限，已停止"
                        )
                        break
                    masked = (
                        token if kind == "private_key" else mask_secret(token)
                    )
                    digest = hashlib.sha1(
                        token.encode("utf-8")
                    ).hexdigest()
                    key = (kind, digest)
                    record = records.get(key)
                    if record is None:
                        record = {
                            "masked": masked,
                            "locations": [],
                            "location_total": 0,
                            "primary": (entry.path, line_number),
                            "context": entry.context,
                        }
                        records[key] = record
                    location = (entry.path, line_number)
                    record["location_total"] += 1
                    if (
                        _is_template_file(record["primary"][0])
                        and not _is_template_file(entry.path)
                    ):
                        record["primary"] = (entry.path, line_number)
                        record["context"] = entry.context
                    if (
                        location not in record["locations"]
                        and len(record["locations"]) < 5
                    ):
                        record["locations"].append(location)
                if per_file > settings.max_matches_per_file:
                    break

        for (kind, _), record in records.items():
            locations = record["locations"]
            primary_file, primary_line = record["primary"]
            evidence = record["masked"]
            if record["location_total"] > 1:
                shown = ", ".join(
                    f"{path}:{line}" for path, line in locations
                )
                evidence += f"；共 {record['location_total']} 处；位置: {shown}"
                if record["location_total"] > len(locations):
                    evidence += " 等"
            findings.append(
                make_finding(
                    self.check_id,
                    "secrets.pattern",
                    _KIND_TITLES[kind],
                    rationale="仓库文本中出现高置信度凭据特征，可能已泄露。",
                    recommendation="移除并轮换凭据，改用环境变量或密钥管理服务。",
                    file=primary_file,
                    line=primary_line,
                    evidence=evidence,
                    confidence=Confidence.HIGH,
                    context=record["context"],
                    tags=["secrets", f"kind:{kind}"],
                )
            )

        notes.insert(0, f"扫描文本文件数: {scanned_files}")
        if limit_hit:
            notes.append("部分文件达到扫描预算")
        if records:
            notes.append(f"密钥模式类型数: {len(records)}")

        if records or env_committed:
            status = CheckStatus.FAIL
            summary = "发现疑似提交的凭据或含值 .env 文件。"
        elif env_placeholder:
            status = CheckStatus.WARN
            summary = ".env 文件已入库，但仅含占位值。"
        else:
            status = CheckStatus.PASS
            summary = "未发现 P0 密钥模式或含值 .env 文件。"

        return CheckResult(
            check_id=self.check_id,
            status=status,
            summary=summary,
            findings=findings,
            confidence=Confidence.HIGH,
            notes=notes,
        )
