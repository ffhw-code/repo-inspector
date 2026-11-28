import pytest

from app.core.schemas import (
    BaseCommit,
    Coverage,
    FileContext,
    FileEntry,
    RepoMeta,
)
from app.sources.base import RepoSnapshot, classify_context


@pytest.fixture
def make_snapshot():
    def _make(
        contents: dict[str, str] | None = None,
        *,
        contexts: dict[str, FileContext] | None = None,
        extra_files: list[FileEntry] | None = None,
    ) -> RepoSnapshot:
        content_map = dict(contents or {})
        context_map = dict(contexts or {})
        entries: dict[str, FileEntry] = {}

        for path, text in content_map.items():
            entries[path] = FileEntry(
                path=path,
                size=len(text.encode("utf-8")),
                is_text=True,
                context=context_map.get(path, classify_context(path)),
            )
        for entry in extra_files or []:
            if entry.path in context_map:
                entry = entry.model_copy(
                    update={"context": context_map[entry.path]}
                )
            entries[entry.path] = entry

        files = list(entries.values())
        eligible = len(files)
        scanned = len(content_map)
        ratio = round(scanned / eligible, 3) if eligible else 0.0
        coverage = Coverage(
            eligible_files=eligible,
            scanned_files=scanned,
            ratio=ratio,
        )
        meta = RepoMeta(
            owner="octocat",
            name="Hello-World",
            url="https://github.com/octocat/Hello-World",
            default_branch="main",
        )
        base_commit = BaseCommit(
            sha="a" * 40,
            short_sha="a" * 7,
            url="https://github.com/octocat/Hello-World/commit/" + "a" * 40,
        )
        return RepoSnapshot(
            meta=meta,
            base_commit=base_commit,
            files=files,
            coverage=coverage,
            contents=content_map,
        )

    return _make
