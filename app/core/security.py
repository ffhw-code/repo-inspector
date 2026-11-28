"""URL validation and archive path normalization.

Only github.com is allowed. No network access happens here.
"""

import re
from pathlib import PurePosixPath
from urllib.parse import urlsplit

from app.core.errors import RepoError

MAX_URL_LENGTH = 200

_HTTP_SCHEMES = {"http", "https"}
_OWNER_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?$")
_REPO_RE = re.compile(r"^[A-Za-z0-9._-]{1,100}$")
_SSH_RE = re.compile(r"^git@github\.com:([^/]+)/([^/]+)$")

_IGNORED_SEGMENTS = {
    "node_modules",
    "vendor",
    ".git",
    "dist",
    "build",
    "third_party",
}


def _invalid(message: str) -> RepoError:
    return RepoError(
        "INVALID_URL",
        message,
        "请使用 https://github.com/owner/repo 形式的公开仓库链接",
    )


def _validate_owner_repo(owner: str, repo: str) -> tuple[str, str]:
    if not _OWNER_RE.fullmatch(owner) or owner in {".", ".."}:
        raise _invalid("仓库 owner 不合法")
    if not _REPO_RE.fullmatch(repo) or repo in {".", ".."}:
        raise _invalid("仓库名不合法")
    return owner, repo


def _strip_git_suffix(repo: str) -> str:
    if repo.endswith(".git"):
        repo = repo[: -len(".git")]
    if not repo:
        raise _invalid("仓库名不能为空")
    return repo


def _parse_ssh(value: str) -> tuple[str, str]:
    match = _SSH_RE.fullmatch(value)
    if match is None:
        raise _invalid("不支持的 SSH 仓库地址")
    owner, repo = match.group(1), _strip_git_suffix(match.group(2))
    return _validate_owner_repo(owner, repo)


def _parse_http(value: str) -> tuple[str, str]:
    try:
        parsed = urlsplit(value)
        port = parsed.port
    except ValueError as exc:
        raise _invalid("仓库地址无法解析") from exc

    scheme = parsed.scheme.lower()
    if scheme not in _HTTP_SCHEMES:
        raise _invalid("只支持 http(s) 仓库地址")
    if parsed.username is not None or parsed.password is not None or "@" in parsed.netloc:
        raise _invalid("仓库地址不允许包含用户信息")

    host = parsed.hostname
    if host is None or host.lower() != "github.com":
        raise _invalid("只支持 github.com 仓库地址")

    if port is not None:
        default_port = 443 if scheme == "https" else 80
        if port != default_port:
            raise _invalid("只支持默认端口")

    segments = parsed.path.split("/")[1:]
    while segments and segments[-1] == "":
        segments.pop()
    if len(segments) != 2 or not segments[0] or not segments[1]:
        raise _invalid("路径必须恰好是 owner/repo")

    owner, repo = segments[0], _strip_git_suffix(segments[1])
    return _validate_owner_repo(owner, repo)


def parse_repo_url(value: str) -> tuple[str, str]:
    """Parse a GitHub repo URL into ``(owner, repo)``.

    Raises ``RepoError("INVALID_URL", ...)`` for anything that is not a
    github.com owner/repo URL. Nothing is fetched here.
    """
    if not isinstance(value, str):
        raise _invalid("仓库地址必须是字符串")
    candidate = value.strip()
    if not candidate or len(candidate) > MAX_URL_LENGTH:
        raise _invalid("仓库地址为空或过长")

    if candidate.startswith("git@") or candidate.startswith("ssh://"):
        return _parse_ssh(candidate)
    return _parse_http(candidate)


def normalize_tar_path(name: str) -> str | None:
    """Normalize a tar member name, dropping the GitHub tarball root.

    Returns ``None`` for absolute paths, ``..``/``.``/empty segments, NUL
    bytes, or names that do not contain at least one file below the root.
    """
    if not name or "\x00" in name:
        return None
    if name.startswith("/"):
        return None

    raw_parts = name.split("/")
    if any(part in ("", ".", "..") for part in raw_parts):
        return None

    pure = PurePosixPath(name)
    if pure.is_absolute() or len(pure.parts) < 2:
        return None

    normalized = "/".join(pure.parts[1:])
    if not normalized:
        return None
    return normalized


def is_ignored_path(path: str) -> bool:
    """True when any path segment is a vendor/derived directory."""
    return any(part.lower() in _IGNORED_SEGMENTS for part in path.split("/"))


_WIN_USER_PATH_RE = re.compile(r"(?i)([A-Za-z]):\\+Users\\+[^\\\s]+")
_MAC_USER_PATH_RE = re.compile(r"/Users/[^/\s]+/")
_LINUX_USER_PATH_RE = re.compile(r"/home/[^/\s]+/")


def mask_secret(value: str) -> str:
    """Mask a secret, keeping only the first and last four characters."""
    if len(value) > 12:
        return f"{value[:4]}***{value[-4:]}"
    return "***"


def mask_user_path(text: str) -> str:
    """Replace user names in Unix and Windows home paths with ``***``."""
    text = _WIN_USER_PATH_RE.sub(
        lambda match: f"{match.group(1)}:\\Users\\***", text
    )
    text = _MAC_USER_PATH_RE.sub("/Users/***/", text)
    return _LINUX_USER_PATH_RE.sub("/home/***/", text)
