import json

from app.core.schemas import CheckStatus
from app.detectors.deps import DepsDetector


def test_package_json_with_lock_passes(make_snapshot) -> None:
    package = json.dumps(
        {
            "scripts": {"start": "node index.js", "test": "node test.js"},
            "dependencies": {"express": "4.0.0"},
            "devDependencies": {"jest": "1.0.0"},
        }
    )
    snapshot = make_snapshot(
        {"package.json": package, "package-lock.json": "{}"}
    )
    result = DepsDetector().run(snapshot)

    assert result.status is CheckStatus.PASS
    assert result.findings == []
    note = "\n".join(result.notes)
    assert "Node" in note
    assert "scripts=start, test" in note
    assert "dependencies=1" in note


def test_package_json_without_lock_warns(make_snapshot) -> None:
    snapshot = make_snapshot(
        {"package.json": json.dumps({"dependencies": {}})}
    )
    result = DepsDetector().run(snapshot)

    assert result.status is CheckStatus.WARN
    finding = result.findings[0]
    assert finding.rule_id == "deps.no_lockfile"
    assert finding.file == "package.json"
    assert finding.tags == ["deps", "lockfile"]
    assert finding.severity is None
    assert finding.deduction == 0


def test_invalid_package_json_fails(make_snapshot) -> None:
    snapshot = make_snapshot({"package.json": "{not json"})
    result = DepsDetector().run(snapshot)

    assert result.status is CheckStatus.FAIL
    assert any(
        finding.rule_id == "deps.parse_error"
        for finding in result.findings
    )


def test_missing_manifest_and_build_definition_fails(make_snapshot) -> None:
    snapshot = make_snapshot({"src/app.py": "print('hi')\n"})
    result = DepsDetector().run(snapshot)

    assert result.status is CheckStatus.FAIL
    assert [finding.rule_id for finding in result.findings] == [
        "deps.no_manifest"
    ]


def test_requirements_with_poetry_lock_passes(make_snapshot) -> None:
    snapshot = make_snapshot(
        {
            "requirements.txt": "# deps\nflask\n\nrequests\n",
            "poetry.lock": "# lock\n",
        }
    )
    result = DepsDetector().run(snapshot)

    assert result.status is CheckStatus.PASS
    assert any("非注释行数=2" in note for note in result.notes)


def test_requirements_without_lock_warns(make_snapshot) -> None:
    snapshot = make_snapshot({"requirements.txt": "flask\n"})
    result = DepsDetector().run(snapshot)

    assert result.status is CheckStatus.WARN
    assert result.findings[0].rule_id == "deps.no_lockfile"
    assert result.findings[0].file == "requirements.txt"


def test_makefile_alone_counts_as_build_definition(make_snapshot) -> None:
    snapshot = make_snapshot({"Makefile": "build:\n\ttouch out\n"})
    result = DepsDetector().run(snapshot)

    assert result.status is CheckStatus.PASS
    assert result.findings == []
    assert any("构建定义" in note for note in result.notes)


def test_multiple_ecosystems_missing_locks(make_snapshot) -> None:
    snapshot = make_snapshot(
        {
            "package.json": "{}",
            "go.mod": "module example.com/demo\n",
        }
    )
    result = DepsDetector().run(snapshot)

    assert result.status is CheckStatus.WARN
    lock_findings = [
        finding
        for finding in result.findings
        if finding.rule_id == "deps.no_lockfile"
    ]
    assert {finding.file for finding in lock_findings} == {
        "package.json",
        "go.mod",
    }


def test_csproj_needs_no_lock(make_snapshot) -> None:
    snapshot = make_snapshot({"App.csproj": "<Project />"})
    result = DepsDetector().run(snapshot)

    assert result.status is CheckStatus.PASS
    assert result.findings == []
