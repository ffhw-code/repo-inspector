import gzip
import io
import tarfile

import httpx
import pytest

from app.config import Settings
from app.core.errors import RepoError
from app.sources.github_tarball import (
    ArchiveTooLarge,
    GitHubTarballSource,
    LimitedReader,
)

OWNER = "octocat"
REPO = "Hello-World"
SHA = "a" * 40
ROOT = f"{REPO}-{SHA[:7]}"
TEN_GB = 10 * 1024 * 1024 * 1024


def _size_field(size: int) -> bytes:
    if size < 8**11:
        return f"{size:011o}\x00".encode("ascii")
    raw = bytearray(12)
    raw[0] = 0x80
    raw[1:] = size.to_bytes(11, "big")
    return bytes(raw)


def _raw_header(name: bytes, size: int, typeflag: bytes) -> bytes:
    block = bytearray(512)
    block[0 : len(name)] = name
    block[100:108] = b"0000644\x00"
    block[108:116] = b"0000000\x00"
    block[116:124] = b"0000000\x00"
    block[124:136] = _size_field(size)
    block[136:148] = b"00000000000\x00"
    block[148:156] = b"        "
    block[156:157] = typeflag
    block[257:263] = b"ustar\x00"
    block[263:265] = b"00"
    checksum = sum(block)
    block[148:156] = f"{checksum:06o}\x00 ".encode("ascii")
    return bytes(block)


def _tar_gz(files: list[tuple[str, bytes]]) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
        for name, data in files:
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    return buffer.getvalue()


class _MockGitHub:
    def __init__(self, tarball: bytes) -> None:
        self.tarball = tarball
        self.download_attempts = 0

    def __call__(self, request: httpx.Request) -> httpx.Response:
        host = request.url.host
        path = request.url.path
        if host == "api.github.com" and path == f"/repos/{OWNER}/{REPO}":
            return httpx.Response(
                200,
                json={
                    "default_branch": "main",
                    "size": 1,
                    "license": {"spdx_id": "MIT"},
                },
            )
        if (
            host == "api.github.com"
            and path.startswith(f"/repos/{OWNER}/{REPO}/commits/")
        ):
            return httpx.Response(
                200,
                json={
                    "sha": SHA,
                    "commit": {"committer": {"date": "2024-01-02T03:04:05Z"}},
                },
            )
        if host == "codeload.github.com":
            self.download_attempts += 1
            return httpx.Response(200, content=self.tarball)
        return httpx.Response(404)


def _fetch(tarball: bytes, **overrides):
    settings = Settings(_env_file=None, **overrides)
    source = GitHubTarballSource(
        settings=settings, transport=httpx.MockTransport(_MockGitHub(tarball))
    )
    return source.fetch(f"https://github.com/{OWNER}/{REPO}")


@pytest.mark.parametrize(
    ("name", "typeflag"),
    [
        (b"././@LongLink", tarfile.GNUTYPE_LONGNAME),
        (b"PaxHeaders/big", tarfile.XHDTYPE),
        (b"root-abc/big.txt", tarfile.REGTYPE),
    ],
)
def test_declared_ten_gigabyte_member_is_rejected(
    name: bytes, typeflag: bytes
) -> None:
    raw_tar = _raw_header(name, TEN_GB, typeflag) + b"\x00" * 1024
    compressed = gzip.compress(raw_tar)

    with pytest.raises(RepoError) as exc_info:
        _fetch(compressed)

    assert exc_info.value.code == "EXTRACT_LIMIT"


def test_gzip_bomb_is_stopped_by_limited_reader() -> None:
    payload = b"\x00" * (3 * 1024 * 1024)
    compressed = gzip.compress(payload)
    raw = gzip.GzipFile(fileobj=io.BytesIO(compressed), mode="rb")
    reader = LimitedReader(raw, max_total=1024 * 1024, max_read=64 * 1024)

    try:
        with pytest.raises(ArchiveTooLarge):
            while reader.read(64 * 1024):
                pass
    finally:
        reader.close()

    assert reader.count == 1024 * 1024


def test_normal_tarball_still_passes() -> None:
    snapshot = _fetch(_tar_gz([(f"{ROOT}/a.txt", b"a")]))
    assert snapshot.contents == {"a.txt": "a"}
    assert snapshot.coverage.ratio == 1.0


def test_limited_reader_rejects_single_read_above_limit() -> None:
    reader = LimitedReader(
        io.BytesIO(b"a" * 1000), max_total=1000, max_read=100
    )
    with pytest.raises(ArchiveTooLarge):
        reader.read(101)
    assert reader.tell() == 0


def test_limited_reader_read_without_size_is_capped() -> None:
    reader = LimitedReader(
        io.BytesIO(b"a" * 100), max_total=10, max_read=4
    )
    try:
        assert reader.read() == b"a" * 4
        assert reader.tell() == 4
    finally:
        reader.close()


def test_limited_reader_total_budget_is_enforced() -> None:
    reader = LimitedReader(io.BytesIO(b"a" * 100), max_total=10, max_read=10)
    try:
        assert reader.read() == b"a" * 10
        assert reader.count == 10
        with pytest.raises(ArchiveTooLarge):
            reader.read(1)
    finally:
        reader.close()


def test_limited_reader_forward_seek_counts_and_backward_is_rejected() -> None:
    reader = LimitedReader(
        io.BytesIO(b"0123456789"), max_total=10, max_read=5
    )
    try:
        assert reader.seek(5) == 5
        assert reader.tell() == 5
        assert reader.read(5) == b"56789"
        with pytest.raises(OSError):
            reader.seek(0)
        with pytest.raises(OSError):
            reader.seek(1, io.SEEK_CUR)
    finally:
        reader.close()


def test_limited_reader_readinto_uses_bounded_read() -> None:
    reader = LimitedReader(io.BytesIO(b"abcdef"), max_total=6, max_read=3)
    try:
        buffer = bytearray(3)
        assert reader.readinto(buffer) == 3
        assert bytes(buffer) == b"abc"
        with pytest.raises(ArchiveTooLarge):
            reader.read(4)
    finally:
        reader.close()
