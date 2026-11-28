from app.core.schemas import CheckStatus, FileEntry
from app.sources.base import classify_context
from app.detectors.windows_scripts import WindowsScriptDetector


def test_no_windows_scripts_is_not_applicable(make_snapshot) -> None:
    snapshot = make_snapshot({"src/app.py": "print('hi')\n"})
    result = WindowsScriptDetector().run(snapshot)

    assert result.status is CheckStatus.NOT_APPLICABLE
    assert result.findings == []


def test_windows_only_start_fails(make_snapshot) -> None:
    snapshot = make_snapshot({"start.ps1": "Write-Host 'starting'\n"})
    result = WindowsScriptDetector().run(snapshot)

    assert result.status is CheckStatus.FAIL
    rules = {finding.rule_id for finding in result.findings}
    assert rules == {"windows.script", "windows.only_start"}
    script = next(
        finding
        for finding in result.findings
        if finding.rule_id == "windows.script"
    )
    assert script.tags[1] == "purpose:start"
    assert "no_cross_platform_alt" in script.tags
    assert script.severity is None
    assert script.deduction == 0
    only_start = next(
        finding
        for finding in result.findings
        if finding.rule_id == "windows.only_start"
    )
    assert only_start.policy_dependent is True
    assert only_start.file == "start.ps1"


def test_build_script_with_makefile_alternative_warns(make_snapshot) -> None:
    snapshot = make_snapshot(
        {
            "build.bat": "@echo off\n",
            "Makefile": "run:\n\tpython -m demo\n",
        }
    )
    result = WindowsScriptDetector().run(snapshot)

    assert result.status is CheckStatus.WARN
    assert [finding.rule_id for finding in result.findings] == [
        "windows.script"
    ]
    finding = result.findings[0]
    assert finding.tags[1] == "purpose:build"
    assert "cross_platform_alt" in finding.tags


def test_package_dev_script_is_cross_platform_alternative(make_snapshot) -> None:
    snapshot = make_snapshot(
        {
            "start.cmd": "python app.py\n",
            "package.json": '{"scripts": {"dev": "vite"}}',
        }
    )
    result = WindowsScriptDetector().run(snapshot)

    assert result.status is CheckStatus.WARN
    assert not any(
        finding.rule_id == "windows.only_start"
        for finding in result.findings
    )
    assert "cross_platform_alt" in result.findings[0].tags


def test_readme_non_windows_command_is_alternative(make_snapshot) -> None:
    snapshot = make_snapshot(
        {
            "start.ps1": "Write-Host 'start'\n",
            "README.md": "## Usage\n```bash\npython -m demo\n```\n",
        }
    )
    result = WindowsScriptDetector().run(snapshot)

    assert result.status is CheckStatus.WARN
    assert not any(
        finding.rule_id == "windows.only_start"
        for finding in result.findings
    )


def test_vendored_script_is_ignored(make_snapshot) -> None:
    entry = FileEntry(
        path="vendor/install.ps1",
        size=10,
        is_text=True,
        context=classify_context("vendor/install.ps1"),
    )
    snapshot = make_snapshot(extra_files=[entry])
    result = WindowsScriptDetector().run(snapshot)

    assert result.status is CheckStatus.NOT_APPLICABLE
    assert result.findings == []


def test_uppercase_extension_and_empty_content(make_snapshot) -> None:
    snapshot = make_snapshot({"DEPLOY.PS1": ""})
    result = WindowsScriptDetector().run(snapshot)

    assert result.status is CheckStatus.WARN
    finding = result.findings[0]
    assert finding.rule_id == "windows.script"
    assert finding.tags[1] == "purpose:deploy"
    assert "DEPLOY.PS1" in finding.evidence_masked


def test_multiple_start_scripts_produce_single_only_start(
    make_snapshot,
) -> None:
    snapshot = make_snapshot(
        {
            "start.bat": "@echo off\n",
            "run.ps1": "Write-Host 'run'\n",
        }
    )
    result = WindowsScriptDetector().run(snapshot)

    assert result.status is CheckStatus.FAIL
    scripts = [
        finding
        for finding in result.findings
        if finding.rule_id == "windows.script"
    ]
    only_start = [
        finding
        for finding in result.findings
        if finding.rule_id == "windows.only_start"
    ]
    assert len(scripts) == 2
    assert len(only_start) == 1
    assert only_start[0].file == "start.bat"


def test_multiple_start_scripts_with_alternative_skip_only_start(
    make_snapshot,
) -> None:
    snapshot = make_snapshot(
        {
            "start.bat": "@echo off\n",
            "run.ps1": "Write-Host 'run'\n",
            "Makefile": "run:\n\tpython app.py\n",
        }
    )
    result = WindowsScriptDetector().run(snapshot)

    assert result.status is CheckStatus.WARN
    assert not any(
        finding.rule_id == "windows.only_start"
        for finding in result.findings
    )
    assert len(
        [
            finding
            for finding in result.findings
            if finding.rule_id == "windows.script"
        ]
    ) == 2
