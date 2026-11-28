"""Streaming GitHub tarball source with a bounded, in-memory extractor."""

import gzip
import io
import tarfile
import tempfile
import zlib
from pathlib import PurePosixPath
from typing import BinaryIO

import httpx
from pydantic import ValidationError

from app.config import Settings
from app.config import settings as default_settings
from app.core.errors import RepoError
from app.core.schemas import BaseCommit, Coverage, FileEntry, RepoMeta, SkippedFile
from app.core.security import is_ignored_path, normalize_tar_path, parse_repo_url
from app.sources.base import RepoSnapshot, classify_context

USER_AGENT = "repo-inspector/1.0"
API_BASE = "https://api.github.com"
CODELOAD_BASE = "https://codeload.github.com"
SPOOL_MAX_BYTES = 8 * 1024 * 1024
MAX_RETRIES = 1

LFS_POINTER_PREFIX = b"version https://git-lfs.github.com/spec/v1"

BINARY_EXTENSIONS = frozenset(
    {
        ".png",
        ".jpg",
        ".jpeg",
        ".gif",
        ".bmp",
        ".ico",
        ".webp",
        ".tiff",
        ".pdf",
        ".zip",
        ".gz",
        ".tgz",
        ".bz2",
        ".xz",
        ".7z",
        ".rar",
        ".jar",
        ".war",
        ".class",
        ".exe",
        ".dll",
        ".so",
        ".dylib",
        ".o",
        ".a",
        ".bin",
        ".dat",
        ".woff",
        ".woff2",
        ".ttf",
        ".otf",
        ".eot",
        ".mp3",
        ".mp4",
        ".wav",
        ".avi",
        ".mov",
        ".mkv",
        ".webm",
        ".pyc",
        ".pyo",
        ".wasm",
        ".sqlite",
        ".db",
    }
)


class ArchiveTooLarge(Exception):
    pass


class LimitedReader(io.RawIOBase):
    """Bounds total decompressed bytes and the size of a single read.

    Only forward seeks are allowed; all bytes consumed while skipping count
    against the budget.
    """

    def __init__(self, raw: BinaryIO, max_total: int, max_read: int) -> None:
        self.raw = raw
        self.max_total = max_total
        self.max_read = max_read
        self.count = 0

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def tell(self) -> int:
        return self.count

    def read(self, n: int = -1) -> bytes:
        if n is None or n < 0:
            n = self.max_read
        if n > self.max_read:
            raise ArchiveTooLarge(f"single read {n} > {self.max_read}")
        if n > self.max_total - self.count:
            raise ArchiveTooLarge("uncompressed budget exhausted")
        data = self.raw.read(n)
        self.count += len(data)
        return data

    def readinto(self, b) -> int:
        data = self.read(len(b))
        b[: len(data)] = data
        return len(data)

    def seek(self, offset: int, whence: int = io.SEEK_SET) -> int:
        if whence != io.SEEK_SET:
            raise OSError("only SEEK_SET supported")
        if offset < self.count:
            raise OSError("backward seek not allowed")
        while self.count < offset:
            chunk = self.read(min(self.max_read, offset - self.count))
            if not chunk:
                break
        return self.count

    def close(self) -> None:
        try:
            self.raw.close()
        finally:
            super().close()


def _has_binary_extension(path: str) -> bool:
    return PurePosixPath(path).suffix.lower() in BINARY_EXTENSIONS


def _decode_text(data: bytes) -> str | None:
    for encoding in ("utf-8", "gb18030"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    try:
        return data.decode("latin-1")
    except UnicodeDecodeError:
        return None


def _optional_str(value: object) -> str | None:
    return value if isinstance(value, str) else None


def _optional_int(value: object) -> int | None:
    if isinstance(value, bool):
        return None
    return value if isinstance(value, int) else None


class GitHubTarballSource:
    def __init__(
        self,
        settings: Settings | None = None,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.settings = settings if settings is not None else default_settings
        self._transport = transport

    def _api_headers(self) -> dict[str, str]:
        headers = {
            "User-Agent": USER_AGENT,
            "Accept": "application/vnd.github+json",
        }
        token = self.settings.github_token
        if token:
            headers["Authorization"] = f"Bearer {token}"
        return headers

    @staticmethod
    def _raise_for_status(response: httpx.Response) -> None:
        status = response.status_code
        if 200 <= status < 300:
            return
        if status == 404:
            raise RepoError(
                "REPO_NOT_FOUND",
                "仓库不存在或不是公开仓库",
                "确认仓库公开且名称正确",
            )
        if status in (403, 429):
            hint = "配置 GITHUB_TOKEN 或稍后重试"
            details: list[str] = []
            remaining = response.headers.get("X-RateLimit-Remaining")
            reset = response.headers.get("X-RateLimit-Reset")
            if remaining is not None:
                details.append(f"剩余额度 {remaining}")
            if reset is not None:
                details.append(f"重置时间 {reset}")
            if details:
                hint = f"{hint}（{'；'.join(details)}）"
            raise RepoError("RATE_LIMITED", "GitHub API 限流", hint)
        if status == 409:
            raise RepoError(
                "EMPTY_REPO",
                "仓库为空，没有可分析的提交",
                "换一个包含提交的仓库",
            )
        if status >= 500:
            raise RepoError(
                "NETWORK_ERROR",
                "GitHub 服务暂时不可用",
                "稍后重试",
            )
        raise RepoError(
            "NETWORK_ERROR",
            f"GitHub 返回状态 {status}",
            "稍后重试",
        )

    def _api_get_json(self, client: httpx.Client, url: str) -> dict:
        attempt = 0
        while True:
            attempt += 1
            try:
                response = client.get(url)
            except httpx.TimeoutException as exc:
                if attempt <= MAX_RETRIES:
                    continue
                raise RepoError(
                    "DOWNLOAD_TIMEOUT",
                    "请求 GitHub API 超时",
                    "稍后重试",
                ) from exc
            except httpx.TransportError as exc:
                if attempt <= MAX_RETRIES:
                    continue
                raise RepoError(
                    "NETWORK_ERROR",
                    "无法连接 GitHub API",
                    "检查网络后重试",
                ) from exc

            self._raise_for_status(response)
            try:
                payload = response.json()
            except ValueError as exc:
                raise RepoError(
                    "NETWORK_ERROR",
                    "GitHub API 返回内容无法解析",
                    "稍后重试",
                ) from exc
            if not isinstance(payload, dict):
                raise RepoError(
                    "NETWORK_ERROR",
                    "GitHub API 返回内容格式错误",
                    "稍后重试",
                )
            return payload

    def _build_meta(self, owner: str, repo: str, payload: dict) -> RepoMeta:
        default_branch = payload.get("default_branch")
        if not isinstance(default_branch, str) or not default_branch:
            raise RepoError(
                "EMPTY_REPO",
                "仓库没有默认分支，可能是空仓库",
                "换一个包含提交的仓库",
            )
        license_payload = payload.get("license")
        license_id = (
            license_payload.get("spdx_id")
            if isinstance(license_payload, dict)
            else None
        )
        try:
            return RepoMeta(
                owner=owner,
                name=repo,
                url=f"https://github.com/{owner}/{repo}",
                default_branch=default_branch,
                description=_optional_str(payload.get("description")),
                stars=_optional_int(payload.get("stargazers_count")),
                language=_optional_str(payload.get("language")),
                license=_optional_str(license_id),
                size_kb=_optional_int(payload.get("size")),
                archived=bool(payload.get("archived", False)),
                pushed_at=payload.get("pushed_at"),
            )
        except ValidationError as exc:
            raise RepoError(
                "NETWORK_ERROR",
                "GitHub 仓库元数据无法解析",
                "稍后重试",
            ) from exc

    def _build_base_commit(
        self, owner: str, repo: str, payload: dict
    ) -> BaseCommit:
        sha = payload.get("sha")
        if not isinstance(sha, str) or not sha:
            raise RepoError(
                "NETWORK_ERROR",
                "GitHub 提交信息缺少 SHA",
                "稍后重试",
            )
        committed_at = None
        commit_payload = payload.get("commit")
        if isinstance(commit_payload, dict):
            committer = commit_payload.get("committer")
            if isinstance(committer, dict):
                committed_at = committer.get("date")
        try:
            return BaseCommit(
                sha=sha,
                short_sha=sha[:7],
                committed_at=committed_at,
                url=f"https://github.com/{owner}/{repo}/commit/{sha}",
            )
        except ValidationError as exc:
            raise RepoError(
                "NETWORK_ERROR",
                "GitHub 提交信息无法解析",
                "稍后重试",
            ) from exc

    def fetch(self, url: str) -> RepoSnapshot:
        owner, repo = parse_repo_url(url)

        with httpx.Client(
            timeout=self.settings.http_timeout_seconds,
            follow_redirects=True,
            transport=self._transport,
            headers=self._api_headers(),
        ) as client:
            meta_payload = self._api_get_json(
                client, f"{API_BASE}/repos/{owner}/{repo}"
            )
            meta = self._build_meta(owner, repo, meta_payload)
            head_payload = self._api_get_json(
                client,
                f"{API_BASE}/repos/{owner}/{repo}/commits/{meta.default_branch}",
            )
            base_commit = self._build_base_commit(owner, repo, head_payload)

            size_kb = meta.size_kb
            if size_kb is not None and size_kb > self.settings.max_repo_mb * 1024:
                raise RepoError(
                    "REPO_TOO_LARGE",
                    "仓库超过大小限制",
                    "换一个更小的仓库",
                )

        spool = self._download_tarball(owner, repo, base_commit.sha)
        try:
            contents, files, coverage = self._extract_tarball(spool)
        finally:
            spool.close()

        return RepoSnapshot(
            meta=meta,
            base_commit=base_commit,
            files=files,
            coverage=coverage,
            contents=contents,
        )

    def _download_tarball(self, owner: str, repo: str, sha: str) -> BinaryIO:
        url = f"{CODELOAD_BASE}/{owner}/{repo}/tar.gz/{sha}"
        spool = tempfile.SpooledTemporaryFile(max_size=SPOOL_MAX_BYTES)
        attempts = 0
        try:
            headers = {
                "User-Agent": USER_AGENT,
                "Accept-Encoding": "identity",
            }
            with httpx.Client(
                timeout=self.settings.download_timeout_seconds,
                follow_redirects=True,
                transport=self._transport,
                headers=headers,
            ) as client:
                while True:
                    attempts += 1
                    spool.seek(0)
                    spool.truncate(0)
                    try:
                        with client.stream("GET", url) as response:
                            self._raise_for_status(response)
                            downloaded = 0
                            for chunk in response.iter_bytes():
                                downloaded += len(chunk)
                                if downloaded > self.settings.max_tarball_bytes:
                                    raise RepoError(
                                        "TARBALL_TOO_LARGE",
                                        "仓库压缩包超过大小限制",
                                        "换一个更小的仓库",
                                    )
                                spool.write(chunk)
                        return spool
                    except httpx.TimeoutException as exc:
                        if attempts <= MAX_RETRIES:
                            continue
                        raise RepoError(
                            "DOWNLOAD_TIMEOUT",
                            "下载仓库压缩包超时",
                            "稍后重试",
                        ) from exc
                    except httpx.TransportError as exc:
                        if attempts <= MAX_RETRIES:
                            continue
                        raise RepoError(
                            "NETWORK_ERROR",
                            "下载仓库压缩包失败",
                            "检查网络后重试",
                        ) from exc
        except BaseException:
            spool.close()
            raise

    def _extract_tarball(
        self, spool: BinaryIO
    ) -> tuple[dict[str, str], list[FileEntry], Coverage]:
        settings = self.settings
        contents: dict[str, str] = {}
        files: list[FileEntry] = []
        skipped: list[SkippedFile] = []
        notes: list[str] = []

        eligible = 0
        file_count = 0
        total_declared = 0
        total_raw = 0
        total_text = 0
        has_lfs = False

        spool.seek(0)
        gzip_stream = gzip.GzipFile(fileobj=spool, mode="rb")
        limited = LimitedReader(
            gzip_stream,
            max_total=settings.max_uncompressed_bytes,
            max_read=settings.max_read_chunk_bytes,
        )
        try:
            try:
                with tarfile.open(fileobj=limited, mode="r:") as tar:
                    for member in tar:
                        if not member.isfile():
                            continue
                        path = normalize_tar_path(member.name)
                        if path is None:
                            continue
                        if is_ignored_path(path):
                            skipped.append(SkippedFile(path=path, reason="vendor"))
                            continue

                        file_count += 1
                        if file_count > settings.max_files:
                            eligible += 1
                            skipped.append(SkippedFile(path=path, reason="limit"))
                            break

                        if (
                            member.size < 0
                            or member.size > settings.max_uncompressed_bytes
                        ):
                            raise RepoError(
                                "EXTRACT_LIMIT",
                                "压缩包内文件大小超出限制",
                                "换一个更小的仓库",
                            )
                        total_declared += member.size
                        if total_declared > settings.max_uncompressed_bytes:
                            raise RepoError(
                                "EXTRACT_LIMIT",
                                "压缩包声明大小超出限制",
                                "换一个更小的仓库",
                            )
                        if member.size > settings.max_file_bytes:
                            skipped.append(
                                SkippedFile(path=path, reason="too_large")
                            )
                            continue
                        if _has_binary_extension(path):
                            skipped.append(SkippedFile(path=path, reason="binary"))
                            continue

                        extracted = tar.extractfile(member)
                        if extracted is None:
                            skipped.append(SkippedFile(path=path, reason="other"))
                            continue
                        data = extracted.read(settings.max_file_bytes)
                        total_raw += len(data)
                        if total_raw > settings.max_uncompressed_bytes:
                            eligible += 1
                            skipped.append(SkippedFile(path=path, reason="limit"))
                            break

                        if b"\x00" in data:
                            skipped.append(SkippedFile(path=path, reason="binary"))
                            continue
                        if data.startswith(LFS_POINTER_PREFIX):
                            eligible += 1
                            has_lfs = True
                            skipped.append(
                                SkippedFile(path=path, reason="lfs_pointer")
                            )
                            continue

                        text = _decode_text(data)
                        if text is None:
                            eligible += 1
                            skipped.append(
                                SkippedFile(path=path, reason="encoding")
                            )
                            continue
                        text_bytes = len(text.encode("utf-8"))
                        if total_text + text_bytes > settings.max_text_total_bytes:
                            eligible += 1
                            skipped.append(SkippedFile(path=path, reason="limit"))
                            break

                        total_text += text_bytes
                        eligible += 1
                        contents[path] = text
                        files.append(
                            FileEntry(
                                path=path,
                                size=member.size,
                                is_text=True,
                                context=classify_context(path),
                            )
                        )
            except ArchiveTooLarge as exc:
                raise RepoError(
                    "EXTRACT_LIMIT",
                    "解压产物超过大小限制",
                    "换一个更小的仓库",
                ) from exc
            except RepoError:
                raise
            except (
                tarfile.TarError,
                gzip.BadGzipFile,
                EOFError,
                OSError,
                zlib.error,
            ) as exc:
                raise RepoError(
                    "NETWORK_ERROR",
                    "仓库压缩包损坏或无法解析",
                    "稍后重试",
                ) from exc
        finally:
            gzip_stream.close()

        if ".gitmodules" in contents:
            notes.append("含子模块，未拉取")
        if has_lfs:
            notes.append("检测到 Git LFS 指针文件，未拉取实际内容")

        ratio = round(len(files) / eligible, 3) if eligible else 0.0
        coverage = Coverage(
            eligible_files=eligible,
            scanned_files=len(files),
            ratio=ratio,
            skipped=skipped,
            notes=notes,
        )
        return contents, files, coverage
