"""Repository snapshot and file context classification."""

from pathlib import PurePosixPath

from app.core.schemas import (
    BaseCommit,
    Coverage,
    FileContext,
    FileEntry,
    RepoMeta,
)

_TEST_SEGMENTS = {"tests", "test", "spec", "fixtures", "testdata"}
_BUILD_FILENAMES = {"dockerfile", "makefile", "cmakelists.txt"}
_CONFIG_EXTENSIONS = {".json", ".toml", ".yaml", ".yml", ".ini", ".cfg"}
_SOURCE_EXTENSIONS = {
    ".py",
    ".pyi",
    ".js",
    ".jsx",
    ".mjs",
    ".cjs",
    ".ts",
    ".tsx",
    ".go",
    ".java",
    ".kt",
    ".kts",
    ".rb",
    ".php",
    ".rs",
    ".cs",
    ".c",
    ".h",
    ".hh",
    ".hpp",
    ".cc",
    ".cpp",
    ".cxx",
    ".m",
    ".mm",
    ".swift",
    ".scala",
    ".sh",
    ".bash",
    ".zsh",
    ".fish",
    ".ps1",
    ".bat",
    ".cmd",
    ".pl",
    ".pm",
    ".lua",
    ".r",
    ".dart",
    ".ex",
    ".exs",
    ".erl",
    ".hrl",
    ".hs",
    ".clj",
    ".cljs",
    ".vue",
    ".svelte",
    ".sql",
}


def classify_context(path: str) -> FileContext:
    """Classify a normalized repo path following DESIGN 2.5.4 order."""
    pure = PurePosixPath(path)
    name = pure.name.lower()
    suffix = pure.suffix.lower()
    segments = [part.lower() for part in pure.parts]

    if name.startswith("readme") or "docs" in segments or suffix == ".md":
        return FileContext.DOCS
    if any(part in _TEST_SEGMENTS for part in segments):
        return FileContext.TEST
    if path.lower().startswith(".github/workflows/") or name in {
        ".gitlab-ci.yml",
        "jenkinsfile",
    }:
        return FileContext.CI
    if (
        name in _BUILD_FILENAMES
        or name.startswith("docker-compose")
        or name.startswith("compose")
    ):
        return FileContext.BUILD
    if suffix in _CONFIG_EXTENSIONS or name.startswith(".env"):
        return FileContext.CONFIG
    if suffix in _SOURCE_EXTENSIONS:
        return FileContext.SOURCE
    return FileContext.UNKNOWN


class RepoSnapshot:
    """In-memory snapshot of a fetched repository."""

    def __init__(
        self,
        meta: RepoMeta,
        base_commit: BaseCommit,
        files: list[FileEntry] | None = None,
        coverage: Coverage | None = None,
        contents: dict[str, str] | None = None,
    ) -> None:
        self.meta = meta
        self.base_commit = base_commit
        self.files = files if files is not None else []
        self.coverage = coverage if coverage is not None else Coverage()
        self.contents = contents if contents is not None else {}

    def read_text(self, path: str, max_bytes: int = 1_000_000) -> str | None:
        text = self.contents.get(path)
        if text is None:
            return None
        return text[:max_bytes]

    def has_file(self, path: str) -> bool:
        if path in self.contents:
            return True
        return any(entry.path == path for entry in self.files)
