import httpx
import pytest

from app.core.errors import RepoError
from app.core.security import (
    is_ignored_path,
    mask_secret,
    mask_user_path,
    normalize_tar_path,
    parse_repo_url,
)
from app.core.schemas import FileContext
from app.sources.base import classify_context
from app.sources.github_tarball import GitHubTarballSource


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("https://github.com/octocat/Hello-World", ("octocat", "Hello-World")),
        ("https://github.com/octocat/Hello-World.git", ("octocat", "Hello-World")),
        ("https://github.com/octocat/Hello-World/", ("octocat", "Hello-World")),
        (
            "https://github.com/octocat/Hello-World?tab=readme",
            ("octocat", "Hello-World"),
        ),
        (
            "https://github.com/octocat/Hello-World#readme",
            ("octocat", "Hello-World"),
        ),
        ("http://github.com/octocat/Hello-World", ("octocat", "Hello-World")),
        (
            "https://github.com:443/octocat/Hello-World",
            ("octocat", "Hello-World"),
        ),
        ("git@github.com:octocat/Hello-World.git", ("octocat", "Hello-World")),
        ("git@github.com:octocat/Hello-World", ("octocat", "Hello-World")),
        (
            "  https://github.com/octocat/Hello-World  ",
            ("octocat", "Hello-World"),
        ),
    ],
)
def test_parse_repo_url_accepts(value: str, expected: tuple[str, str]) -> None:
    assert parse_repo_url(value) == expected


@pytest.mark.parametrize(
    "value",
    [
        "",
        "github.com/octocat/Hello-World",
        "https://gitlab.com/octocat/Hello-World",
        "https://192.168.1.10/octocat/Hello-World",
        "https://10.0.0.1/octocat/Hello-World",
        "https://github.com.evil.example/octocat/Hello-World",
        "https://user:pass@github.com/octocat/Hello-World",
        "https://github.com:8443/octocat/Hello-World",
        "https://github.com:not-a-port/octocat/Hello-World",
        "https://github.com/octocat",
        "https://github.com/octocat/Hello-World/extra",
        "https://github.com//Hello-World",
        "https://github.com/octocat/",
        "https://github.com/octocat/..",
        "https://github.com/../Hello-World",
        "https://github.com/octocat/.git",
        "ftp://github.com/octocat/Hello-World",
        "ssh://git@github.com/octocat/Hello-World.git",
        "file:///etc/passwd",
        "javascript:alert(1)",
        "git@github.com:octocat",
        "git@gitlab.com:octocat/Hello-World.git",
        "https://github.com/" + "a" * 190 + "/repo",
    ],
)
def test_parse_repo_url_rejects(value: str) -> None:
    with pytest.raises(RepoError) as exc_info:
        parse_repo_url(value)
    assert exc_info.value.code == "INVALID_URL"


def test_invalid_url_makes_no_network_request() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json={})

    source = GitHubTarballSource(transport=httpx.MockTransport(handler))
    with pytest.raises(RepoError) as exc_info:
        source.fetch("https://gitlab.com/octocat/Hello-World")

    assert exc_info.value.code == "INVALID_URL"
    assert requests == []


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("root-abc/README.md", "README.md"),
        ("root-abc/src/app.py", "src/app.py"),
        ("root-abc/a/b/c.txt", "a/b/c.txt"),
        ("root-abc", None),
        ("root-abc/", None),
        ("", None),
        ("/etc/passwd", None),
        ("root-abc/../evil.txt", None),
        ("root-abc/./file.txt", None),
        ("root-abc//file.txt", None),
        ("/root-abc/file.txt", None),
        ("root-abc/file\x00.txt", None),
    ],
)
def test_normalize_tar_path(name: str, expected: str | None) -> None:
    assert normalize_tar_path(name) == expected


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("vendor/lib.js", True),
        ("node_modules/a/index.js", True),
        ("src/.git/config", True),
        ("dist/bundle.js", True),
        ("build/out.o", True),
        ("third_party/code.c", True),
        ("Vendor/Lib.js", True),
        ("src/vendorish/lib.py", False),
        ("src/app.py", False),
        ("docs/vendor.md", False),
        ("docs/vendor/guide.md", True),
    ],
)
def test_is_ignored_path(path: str, expected: bool) -> None:
    assert is_ignored_path(path) is expected


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("README.md", FileContext.DOCS),
        ("README", FileContext.DOCS),
        ("README.MD", FileContext.DOCS),
        ("docs/guide.txt", FileContext.DOCS),
        ("src/notes.md", FileContext.DOCS),
        ("tests/test_app.py", FileContext.TEST),
        ("test/app.js", FileContext.TEST),
        ("spec/user_spec.rb", FileContext.TEST),
        ("fixtures/data.bin", FileContext.TEST),
        ("testdata/sample.txt", FileContext.TEST),
        (".github/workflows/ci.yml", FileContext.CI),
        (".gitlab-ci.yml", FileContext.CI),
        ("Jenkinsfile", FileContext.CI),
        ("Dockerfile", FileContext.BUILD),
        ("docker-compose.yml", FileContext.BUILD),
        ("compose.dev.yaml", FileContext.BUILD),
        ("Makefile", FileContext.BUILD),
        ("CMakeLists.txt", FileContext.BUILD),
        ("config.json", FileContext.CONFIG),
        ("pyproject.toml", FileContext.CONFIG),
        ("app.yaml", FileContext.CONFIG),
        ("app.yml", FileContext.CONFIG),
        ("settings.ini", FileContext.CONFIG),
        ("setup.cfg", FileContext.CONFIG),
        (".env.example", FileContext.CONFIG),
        ("src/app.py", FileContext.SOURCE),
        ("web/main.ts", FileContext.SOURCE),
        ("cmd/server.go", FileContext.SOURCE),
        ("lib.rs", FileContext.SOURCE),
        ("src/component.vue", FileContext.SOURCE),
        ("LICENSE", FileContext.UNKNOWN),
        ("assets/logo.png", FileContext.UNKNOWN),
        ("docs/config.json", FileContext.DOCS),
        ("tests/Makefile", FileContext.TEST),
        ("Tests/App.PY", FileContext.TEST),
    ],
)
def test_classify_context(path: str, expected: FileContext) -> None:
    assert classify_context(path) is expected


def test_mask_secret_keeps_only_four_chars_on_each_side() -> None:
    assert mask_secret("sk-abcdefghijklmnop1234") == "sk-a***1234"


def test_mask_secret_fully_masks_short_values() -> None:
    assert mask_secret("") == "***"
    assert mask_secret("short") == "***"
    assert mask_secret("exactly12chr") == "***"


def test_mask_secret_masks_thirteen_char_value() -> None:
    assert mask_secret("abcdefghijklm") == "abcd***jklm"


def test_mask_user_path_masks_mac_and_linux_homes() -> None:
    assert mask_user_path("/Users/alice/project") == "/Users/***/project"
    assert mask_user_path("/home/bob/project") == "/home/***/project"


def test_mask_user_path_masks_windows_home_with_escaped_slashes() -> None:
    single = "C:\\Users\\alice\\project"
    escaped = "C:\\\\Users\\\\bob\\\\project"

    masked_single = mask_user_path(single)
    masked_escaped = mask_user_path(escaped)

    assert masked_single == "C:\\Users\\***\\project"
    assert "C:\\Users\\***" in masked_escaped
    assert "alice" not in masked_single
    assert "bob" not in masked_escaped


def test_mask_user_path_leaves_other_text_unchanged() -> None:
    text = "user data in /var/tmp and https://github.com/octocat"
    assert mask_user_path(text) == text
