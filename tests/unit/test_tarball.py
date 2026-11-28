import io
import os
import tarfile

import httpx
import pytest

from app.config import Settings
from app.core.errors import RepoError
from app.core.schemas import FileContext, SkippedFile
from app.sources import github_tarball
from app.sources.github_tarball import GitHubTarballSource

OWNER = "octocat"
REPO = "Hello-World"
SHA = "a" * 40
ROOT = f"{REPO}-{SHA[:7]}"


def _tar_gz(
    files: list[tuple[str, bytes]],
    *,
    special: list[tarfile.TarInfo] | None = None,
) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
        for name, data in files:
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
        for info in special or []:
            tar.addfile(info)
    return buffer.getvalue()


def _meta_payload(**overrides) -> dict:
    payload = {
        "default_branch": "main",
        "description": "demo repo",
        "stargazers_count": 42,
        "language": "Python",
        "license": {"spdx_id": "MIT"},
        "size": 12,
        "archived": False,
        "pushed_at": "2024-01-02T03:04:05Z",
    }
    payload.update(overrides)
    return payload


def _head_payload(**overrides) -> dict:
    payload = {
        "sha": SHA,
        "commit": {"committer": {"date": "2024-01-02T03:04:05Z"}},
    }
    payload.update(overrides)
    return payload


class MockGitHub:
    def __init__(
        self,
        tarball: bytes = b"",
        *,
        meta: dict | None = None,
        head: dict | None = None,
        meta_status: int = 200,
        head_status: int = 200,
        download_status: int = 200,
        fail_meta_times: int = 0,
        fail_download_times: int = 0,
        rate_limited: bool = False,
    ) -> None:
        self.tarball = tarball
        self.meta = _meta_payload() if meta is None else meta
        self.head = _head_payload() if head is None else head
        self.meta_status = meta_status
        self.head_status = head_status
        self.download_status = download_status
        self.fail_meta_times = fail_meta_times
        self.fail_download_times = fail_download_times
        self.rate_limited = rate_limited
        self.requests: list[httpx.Request] = []
        self.meta_attempts = 0
        self.head_attempts = 0
        self.download_attempts = 0

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        host = request.url.host
        path = request.url.path

        if host == "api.github.com" and path == f"/repos/{OWNER}/{REPO}":
            self.meta_attempts += 1
            if self.meta_attempts <= self.fail_meta_times:
                raise httpx.ReadTimeout("meta timeout", request=request)
            if self.meta_status != 200:
                headers = (
                    {
                        "X-RateLimit-Remaining": "0",
                        "X-RateLimit-Reset": "1700000000",
                    }
                    if self.rate_limited
                    else {}
                )
                return httpx.Response(
                    self.meta_status, json={"message": "error"}, headers=headers
                )
            return httpx.Response(200, json=self.meta)

        if (
            host == "api.github.com"
            and path.startswith(f"/repos/{OWNER}/{REPO}/commits/")
        ):
            self.head_attempts += 1
            if self.head_status != 200:
                return httpx.Response(self.head_status, json={"message": "error"})
            return httpx.Response(200, json=self.head)

        if host == "codeload.github.com":
            self.download_attempts += 1
            if self.download_attempts <= self.fail_download_times:
                raise httpx.ReadTimeout("download timeout", request=request)
            if self.download_status != 200:
                return httpx.Response(self.download_status)
            return httpx.Response(200, content=self.tarball)

        return httpx.Response(404)


def _source(handler: MockGitHub, **overrides) -> GitHubTarballSource:
    settings = Settings(_env_file=None, **overrides)
    return GitHubTarballSource(
        settings=settings, transport=httpx.MockTransport(handler)
    )


def _fetch(tarball: bytes, **overrides):
    mock = MockGitHub(tarball)
    snapshot = _source(mock, **overrides).fetch(
        f"https://github.com/{OWNER}/{REPO}"
    )
    return snapshot, mock


def test_fetch_builds_snapshot_with_metadata_and_files() -> None:
    tarball = _tar_gz(
        [
            (f"{ROOT}/README.md", b"# Demo\n"),
            (f"{ROOT}/src/app.py", b"print('hi')\n"),
            (f"{ROOT}/tests/test_app.py", b"def test_x(): pass\n"),
            (f"{ROOT}/.github/workflows/ci.yml", b"jobs: {}\n"),
            (f"{ROOT}/Dockerfile", b"FROM python:3.13\n"),
            (f"{ROOT}/config.json", b"{}\n"),
            (f"{ROOT}/LICENSE", b"MIT\n"),
        ]
    )
    snapshot, mock = _fetch(tarball)

    assert snapshot.meta.owner == OWNER
    assert snapshot.meta.name == REPO
    assert snapshot.meta.url == f"https://github.com/{OWNER}/{REPO}"
    assert snapshot.meta.default_branch == "main"
    assert snapshot.meta.stars == 42
    assert snapshot.meta.language == "Python"
    assert snapshot.meta.license == "MIT"
    assert snapshot.meta.size_kb == 12
    assert snapshot.meta.archived is False
    assert snapshot.base_commit.sha == SHA
    assert snapshot.base_commit.short_sha == SHA[:7]
    assert snapshot.base_commit.url.endswith(SHA)
    assert snapshot.base_commit.committed_at is not None

    assert set(snapshot.contents) == {
        "README.md",
        "src/app.py",
        "tests/test_app.py",
        ".github/workflows/ci.yml",
        "Dockerfile",
        "config.json",
        "LICENSE",
    }
    assert snapshot.read_text("src/app.py") == "print('hi')\n"
    assert snapshot.read_text("missing.py") is None
    assert snapshot.read_text("README.md", max_bytes=2) == "# "
    assert snapshot.has_file("README.md")
    assert snapshot.has_file("config.json")
    assert not snapshot.has_file("missing.py")

    contexts = {entry.path: entry.context for entry in snapshot.files}
    assert contexts["README.md"] is FileContext.DOCS
    assert contexts["src/app.py"] is FileContext.SOURCE
    assert contexts["tests/test_app.py"] is FileContext.TEST
    assert contexts[".github/workflows/ci.yml"] is FileContext.CI
    assert contexts["Dockerfile"] is FileContext.BUILD
    assert contexts["config.json"] is FileContext.CONFIG
    assert contexts["LICENSE"] is FileContext.UNKNOWN

    assert snapshot.coverage.eligible_files == 7
    assert snapshot.coverage.scanned_files == 7
    assert snapshot.coverage.ratio == 1.0
    assert snapshot.coverage.skipped == []
    assert snapshot.coverage.notes == []

    assert mock.meta_attempts == 1
    assert mock.head_attempts == 1
    assert mock.download_attempts == 1

    api_requests = [r for r in mock.requests if r.url.host == "api.github.com"]
    assert len(api_requests) == 2
    for request in api_requests:
        assert request.headers["user-agent"] == "repo-inspector/1.0"
        assert request.headers["accept"] == "application/vnd.github+json"
        assert "authorization" not in request.headers
    download_requests = [
        r for r in mock.requests if r.url.host == "codeload.github.com"
    ]
    assert len(download_requests) == 1
    assert download_requests[0].url.path == f"/{OWNER}/{REPO}/tar.gz/{SHA}"
    assert download_requests[0].headers["accept-encoding"] == "identity"


def test_gbk_text_is_decoded() -> None:
    tarball = _tar_gz([(f"{ROOT}/notes.txt", "中文内容".encode("gbk"))])
    snapshot, _ = _fetch(tarball)
    assert snapshot.read_text("notes.txt") == "中文内容"
    assert snapshot.coverage.ratio == 1.0


def test_binary_extension_and_nul_files_are_skipped() -> None:
    tarball = _tar_gz(
        [
            (f"{ROOT}/logo.png", b"PNG\x00data"),
            (f"{ROOT}/blob.dat", b"text but binary extension"),
            (f"{ROOT}/data.txt", b"abc\x00def"),
            (f"{ROOT}/ok.txt", b"plain text"),
        ]
    )
    snapshot, _ = _fetch(tarball)
    assert set(snapshot.contents) == {"ok.txt"}
    reasons = {skipped.path: skipped.reason for skipped in snapshot.coverage.skipped}
    assert reasons["logo.png"] == "binary"
    assert reasons["blob.dat"] == "binary"
    assert reasons["data.txt"] == "binary"
    assert snapshot.coverage.eligible_files == 1
    assert snapshot.coverage.scanned_files == 1
    assert snapshot.coverage.ratio == 1.0


def test_vendor_paths_are_skipped_and_not_in_denominator() -> None:
    tarball = _tar_gz(
        [
            (f"{ROOT}/vendor/lib.js", b"var x = 1;"),
            (f"{ROOT}/node_modules/a.js", b"var y = 2;"),
            (f"{ROOT}/dist/bundle.js", b"var z = 3;"),
            (f"{ROOT}/.git/config", b"[core]"),
            (f"{ROOT}/third_party/code.c", b"int main() {}"),
            (f"{ROOT}/src/app.py", b"pass\n"),
        ]
    )
    snapshot, _ = _fetch(tarball)
    assert set(snapshot.contents) == {"src/app.py"}
    vendor = [s for s in snapshot.coverage.skipped if s.reason == "vendor"]
    assert {s.path for s in vendor} == {
        "vendor/lib.js",
        "node_modules/a.js",
        "dist/bundle.js",
        ".git/config",
        "third_party/code.c",
    }
    assert snapshot.coverage.eligible_files == 1
    assert snapshot.coverage.scanned_files == 1
    assert snapshot.coverage.ratio == 1.0


def test_lfs_pointer_is_recorded_and_not_scanned() -> None:
    pointer = (
        b"version https://git-lfs.github.com/spec/v1\n"
        b"oid sha256:1234567890abcdef\n"
        b"size 12\n"
    )
    tarball = _tar_gz(
        [(f"{ROOT}/model.bin.txt", pointer), (f"{ROOT}/README.md", b"# Demo\n")]
    )
    snapshot, _ = _fetch(tarball)
    assert "model.bin.txt" not in snapshot.contents
    lfs = [s for s in snapshot.coverage.skipped if s.reason == "lfs_pointer"]
    assert [s.path for s in lfs] == ["model.bin.txt"]
    assert snapshot.coverage.eligible_files == 2
    assert snapshot.coverage.scanned_files == 1
    assert snapshot.coverage.ratio == 0.5
    assert any("LFS" in note for note in snapshot.coverage.notes)


def test_unsafe_members_and_links_are_ignored() -> None:
    symlink = tarfile.TarInfo(f"{ROOT}/link")
    symlink.type = tarfile.SYMTYPE
    symlink.linkname = "/etc/passwd"
    directory = tarfile.TarInfo(f"{ROOT}/emptydir")
    directory.type = tarfile.DIRTYPE
    absolute = tarfile.TarInfo("/etc/passwd")
    absolute.size = 3
    tarball = _tar_gz(
        [
            (f"{ROOT}/ok.txt", b"ok"),
            (f"{ROOT}/../evil.txt", b"evil"),
            ("/etc/passwd", b"bad"),
            ("single-segment.txt", b"bad"),
        ],
        special=[symlink, directory],
    )
    snapshot, _ = _fetch(tarball)
    assert set(snapshot.contents) == {"ok.txt"}
    assert not snapshot.has_file("evil.txt")
    assert not snapshot.has_file("passwd")
    assert snapshot.coverage.eligible_files == 1
    assert snapshot.coverage.scanned_files == 1


def test_oversized_file_is_skipped_without_reading() -> None:
    big = b"a" * (1024 * 1024 + 10)
    tarball = _tar_gz(
        [(f"{ROOT}/big.txt", big), (f"{ROOT}/small.txt", b"small")]
    )
    snapshot, _ = _fetch(tarball, max_file_mb=1)
    assert "big.txt" not in snapshot.contents
    too_large = [s for s in snapshot.coverage.skipped if s.reason == "too_large"]
    assert [s.path for s in too_large] == ["big.txt"]
    assert snapshot.contents["small.txt"] == "small"
    assert snapshot.coverage.eligible_files == 1
    assert snapshot.coverage.scanned_files == 1
    assert snapshot.coverage.ratio == 1.0


def test_max_files_limit_stops_extraction() -> None:
    tarball = _tar_gz(
        [
            (f"{ROOT}/a.txt", b"a"),
            (f"{ROOT}/b.txt", b"b"),
            (f"{ROOT}/c.txt", b"c"),
        ]
    )
    snapshot, _ = _fetch(tarball, max_files=2)
    assert set(snapshot.contents) == {"a.txt", "b.txt"}
    limit = [s for s in snapshot.coverage.skipped if s.reason == "limit"]
    assert [s.path for s in limit] == ["c.txt"]
    assert snapshot.coverage.eligible_files == 3
    assert snapshot.coverage.scanned_files == 2
    assert snapshot.coverage.ratio == 0.667


def test_text_total_budget_stops_extraction() -> None:
    chunk = b"a" * (600 * 1024)
    tarball = _tar_gz(
        [
            (f"{ROOT}/one.txt", chunk),
            (f"{ROOT}/two.txt", chunk),
            (f"{ROOT}/three.txt", b"c"),
        ]
    )
    snapshot, _ = _fetch(tarball, max_text_total_mb=1)
    assert set(snapshot.contents) == {"one.txt"}
    limit = [s for s in snapshot.coverage.skipped if s.reason == "limit"]
    assert [s.path for s in limit] == ["two.txt"]
    assert snapshot.coverage.eligible_files == 2
    assert snapshot.coverage.scanned_files == 1
    assert snapshot.coverage.ratio == 0.5


def test_total_raw_budget_limit_is_counted_in_coverage(monkeypatch) -> None:
    """Defensive branch: a real tar stream never exceeds the declared size.

    tarfile normally returns at most ``member.size`` bytes, so this path is
    unreachable with a well-formed archive. The fake tar simulates a broken
    extractor returning more bytes than declared to exercise the guard.
    """
    max_uncompressed_bytes = 1024 * 1024
    oversized_payload = b"a" * (max_uncompressed_bytes + 1)

    class FakeMember:
        name = "root-abc/one.txt"
        size = 1

        def isfile(self) -> bool:
            return True

    class FakeExtractedFile:
        def read(self, size: int) -> bytes:
            assert size == 2 * 1024 * 1024
            return oversized_payload

    class FakeTar:
        def __enter__(self):
            return self

        def __exit__(self, *exc_info) -> bool:
            return False

        def __iter__(self):
            return iter([FakeMember()])

        def extractfile(self, member):
            assert member.name == "root-abc/one.txt"
            return FakeExtractedFile()

    monkeypatch.setattr(
        github_tarball.tarfile, "open", lambda *args, **kwargs: FakeTar()
    )
    settings = Settings(
        _env_file=None, max_uncompressed_mb=1, max_file_mb=2
    )
    source = GitHubTarballSource(settings=settings)

    contents, files, coverage = source._extract_tarball(io.BytesIO(b""))

    assert contents == {}
    assert files == []
    assert coverage.eligible_files == 1
    assert coverage.scanned_files == 0
    assert coverage.ratio == 0.0
    assert coverage.skipped == [
        SkippedFile(path="one.txt", reason="limit")
    ]


def test_gitmodules_produces_note() -> None:
    tarball = _tar_gz(
        [
            (f"{ROOT}/.gitmodules", b'[submodule "x"]\n\tpath = x\n'),
            (f"{ROOT}/README.md", b"# Demo\n"),
        ]
    )
    snapshot, _ = _fetch(tarball)
    assert ".gitmodules" in snapshot.contents
    assert any("子模块" in note for note in snapshot.coverage.notes)


@pytest.mark.parametrize(
    ("kwargs", "expected_code"),
    [
        ({"meta_status": 404}, "REPO_NOT_FOUND"),
        ({"meta_status": 403, "rate_limited": True}, "RATE_LIMITED"),
        ({"meta_status": 429}, "RATE_LIMITED"),
        ({"meta_status": 409}, "EMPTY_REPO"),
        ({"meta_status": 500}, "NETWORK_ERROR"),
        ({"head_status": 404}, "REPO_NOT_FOUND"),
        ({"head_status": 500}, "NETWORK_ERROR"),
    ],
)
def test_api_status_maps_to_error_code(
    kwargs: dict, expected_code: str
) -> None:
    mock = MockGitHub(b"", **kwargs)
    with pytest.raises(RepoError) as exc_info:
        _source(mock).fetch(f"https://github.com/{OWNER}/{REPO}")
    assert exc_info.value.code == expected_code
    assert mock.download_attempts == 0


def test_rate_limit_hint_contains_quota_details() -> None:
    mock = MockGitHub(b"", meta_status=403, rate_limited=True)
    with pytest.raises(RepoError) as exc_info:
        _source(mock).fetch(f"https://github.com/{OWNER}/{REPO}")
    assert exc_info.value.code == "RATE_LIMITED"
    hint = exc_info.value.hint or ""
    assert "剩余额度 0" in hint
    assert "1700000000" in hint
    assert "GITHUB_TOKEN" in hint


def test_meta_timeout_retries_once_then_succeeds() -> None:
    tarball = _tar_gz([(f"{ROOT}/a.txt", b"a")])
    mock = MockGitHub(tarball, fail_meta_times=1)
    snapshot = _source(mock).fetch(f"https://github.com/{OWNER}/{REPO}")
    assert snapshot.contents == {"a.txt": "a"}
    assert mock.meta_attempts == 2
    assert mock.download_attempts == 1


def test_meta_timeout_twice_raises_download_timeout() -> None:
    mock = MockGitHub(b"", fail_meta_times=2)
    with pytest.raises(RepoError) as exc_info:
        _source(mock).fetch(f"https://github.com/{OWNER}/{REPO}")
    assert exc_info.value.code == "DOWNLOAD_TIMEOUT"
    assert mock.meta_attempts == 2
    assert mock.download_attempts == 0


def test_repo_size_limit_skips_download() -> None:
    mock = MockGitHub(b"", meta=_meta_payload(size=2048))
    with pytest.raises(RepoError) as exc_info:
        _source(mock, max_repo_mb=1).fetch(
            f"https://github.com/{OWNER}/{REPO}"
        )
    assert exc_info.value.code == "REPO_TOO_LARGE"
    assert mock.head_attempts == 1
    assert mock.download_attempts == 0


def test_tarball_download_retries_once_then_succeeds() -> None:
    tarball = _tar_gz([(f"{ROOT}/a.txt", b"a")])
    mock = MockGitHub(tarball, fail_download_times=1)
    snapshot = _source(mock).fetch(f"https://github.com/{OWNER}/{REPO}")
    assert snapshot.contents == {"a.txt": "a"}
    assert mock.download_attempts == 2


@pytest.mark.parametrize(
    ("kwargs", "expected_code", "expected_attempts"),
    [
        ({"download_status": 404}, "REPO_NOT_FOUND", 1),
        ({"download_status": 500}, "NETWORK_ERROR", 1),
        ({"fail_download_times": 2}, "DOWNLOAD_TIMEOUT", 2),
    ],
)
def test_tarball_download_errors(
    kwargs: dict, expected_code: str, expected_attempts: int
) -> None:
    mock = MockGitHub(b"", **kwargs)
    with pytest.raises(RepoError) as exc_info:
        _source(mock).fetch(f"https://github.com/{OWNER}/{REPO}")
    assert exc_info.value.code == expected_code
    assert mock.download_attempts == expected_attempts


def test_tarball_compressed_size_limit() -> None:
    mock = MockGitHub(os.urandom(1024 * 1024 + 100))
    with pytest.raises(RepoError) as exc_info:
        _source(mock, max_tarball_mb=1).fetch(
            f"https://github.com/{OWNER}/{REPO}"
        )
    assert exc_info.value.code == "TARBALL_TOO_LARGE"
    assert mock.download_attempts == 1


def test_corrupt_tarball_maps_to_network_error() -> None:
    mock = MockGitHub(b"this is not gzip data")
    with pytest.raises(RepoError) as exc_info:
        _source(mock).fetch(f"https://github.com/{OWNER}/{REPO}")
    assert exc_info.value.code == "NETWORK_ERROR"
    assert "not gzip" not in str(exc_info.value)


def test_token_is_sent_only_to_api_and_never_exposed() -> None:
    token = "ghp_fake_fixture_token_0000"
    mock = MockGitHub(b"", meta_status=403)
    with pytest.raises(RepoError) as exc_info:
        _source(mock, github_token=token).fetch(
            f"https://github.com/{OWNER}/{REPO}"
        )
    api_requests = [r for r in mock.requests if r.url.host == "api.github.com"]
    assert api_requests
    for request in api_requests:
        assert request.headers["authorization"] == f"Bearer {token}"
    error = exc_info.value
    assert token not in str(error)
    assert token not in (error.hint or "")
    assert token not in error.message
