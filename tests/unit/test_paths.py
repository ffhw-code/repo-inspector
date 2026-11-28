from app.config import settings
from app.core.schemas import CheckStatus, FileContext
from app.detectors.paths import PathsDetector


def test_windows_drive_paths_are_masked(make_snapshot) -> None:
    snapshot = make_snapshot(
        {
            "src/config.py": (
                r'DATA = "C:\Users\alice\project\data"' "\n"
                r'ALT = "C:\\Users\\bob\\project\\data"' "\n"
            )
        }
    )
    result = PathsDetector().run(snapshot)

    assert result.status is CheckStatus.FAIL
    assert len(result.findings) == 2
    for finding in result.findings:
        assert finding.rule_id == "paths.absolute"
        assert "kind:windows_drive" in finding.tags
        assert finding.context is FileContext.SOURCE
        assert finding.severity is None
        assert finding.deduction == 0
        assert "alice" not in finding.evidence_masked
        assert "bob" not in finding.evidence_masked
        assert "C:\\Users\\***" in finding.evidence_masked


def test_unc_path_is_reported(make_snapshot) -> None:
    snapshot = make_snapshot(
        {"src/share.py": r'SHARE = r"\\server\share\file"' + "\n"}
    )
    result = PathsDetector().run(snapshot)

    assert result.status is CheckStatus.FAIL
    finding = result.findings[0]
    assert "kind:unc" in finding.tags
    assert "server" in finding.evidence_masked


def test_user_home_paths_preserve_docs_and_test_context(make_snapshot) -> None:
    snapshot = make_snapshot(
        {
            "docs/USAGE.md": "Run /Users/alice/project/demo\n",
            "tests/test_path.py": "path = '/home/bob/project/demo'\n",
        }
    )
    result = PathsDetector().run(snapshot)

    assert result.status is CheckStatus.WARN
    contexts = {finding.context for finding in result.findings}
    assert contexts == {FileContext.DOCS, FileContext.TEST}
    evidence = " ".join(
        finding.evidence_masked for finding in result.findings
    )
    assert "/Users/***/" in evidence
    assert "/home/***/" in evidence
    assert "alice" not in evidence
    assert "bob" not in evidence


def test_file_uri_is_reported(make_snapshot) -> None:
    snapshot = make_snapshot(
        {"src/loader.py": 'uri = "file:///opt/demo/data"\n'}
    )
    result = PathsDetector().run(snapshot)

    assert len(result.findings) == 1
    finding = result.findings[0]
    assert "kind:file_uri" in finding.tags
    assert finding.evidence_masked.startswith("file:///")


def test_urls_and_placeholders_are_excluded(make_snapshot) -> None:
    lines = [
        "See https://example.com/Users/alice/project",
        "RUNNER=/home/runner/work/repo",
        "HOME_PATH=${HOME}/project",
        "example=/path/to/project",
        "TILDE=~/project",
        "TILDE_USER=~alice/project",
        "ROOT=<repo-root>/data",
        "WINDOWS=C:/path/to/file",
        "DOCS=/home/example/project",
    ]
    snapshot = make_snapshot({"src/config.py": "\n".join(lines) + "\n"})
    result = PathsDetector().run(snapshot)

    assert result.status is CheckStatus.PASS
    assert result.findings == []


def test_same_line_and_kind_is_deduplicated(make_snapshot) -> None:
    snapshot = make_snapshot(
        {"src/config.py": "A=/home/alice/x B=/home/bob/y\n"}
    )
    result = PathsDetector().run(snapshot)

    assert len(result.findings) == 1
    assert result.findings[0].line == 1
    assert result.findings[0].tags == ["paths", "kind:user_home"]


def test_overlong_line_only_checks_prefix(make_snapshot) -> None:
    snapshot = make_snapshot(
        {"src/config.py": "a" * 5000 + " C:/Users/alice/data\n"}
    )
    result = PathsDetector().run(snapshot)

    assert result.findings == []


def test_forward_slash_drive_is_not_duplicated_as_user_home(
    make_snapshot,
) -> None:
    snapshot = make_snapshot(
        {"src/config.py": "ROOT = 'C:/Users/alice/project'\n"}
    )
    result = PathsDetector().run(snapshot)

    assert len(result.findings) == 1
    finding = result.findings[0]
    assert finding.tags == ["paths", "kind:windows_drive"]
    assert finding.evidence_masked == "C:/Users/***/project"


def test_standalone_home_path_still_reports_user_home(make_snapshot) -> None:
    snapshot = make_snapshot(
        {"src/config.py": "ROOT = '/home/alice/project'\n"}
    )
    result = PathsDetector().run(snapshot)

    assert len(result.findings) == 1
    finding = result.findings[0]
    assert finding.tags == ["paths", "kind:user_home"]
    assert finding.evidence_masked == "/home/***/project"


def test_double_forward_slash_drive_is_not_duplicated(
    make_snapshot,
) -> None:
    snapshot = make_snapshot(
        {"src/config.py": "ROOT = 'C://Users/alice/project'\n"}
    )
    result = PathsDetector().run(snapshot)

    assert len(result.findings) == 1
    finding = result.findings[0]
    assert finding.tags == ["paths", "kind:windows_drive"]
    assert finding.evidence_masked == "C://Users/***/project"


def test_file_match_limit_does_not_stop_later_files(
    make_snapshot, monkeypatch
) -> None:
    monkeypatch.setattr(settings, "max_matches_per_file", 1)
    snapshot = make_snapshot(
        {
            "src/first.py": "A = 'C:/one'\nB = 'C:/two'\n",
            "src/second.py": "C = 'C:/three'\n",
        }
    )
    result = PathsDetector().run(snapshot)

    assert any(
        finding.file == "src/second.py" for finding in result.findings
    )
    assert any("src/first.py" in note for note in result.notes)
