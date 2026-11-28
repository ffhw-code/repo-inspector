from app.core.schemas import CheckStatus
from app.detectors.startup import StartupDetector

RUN_README = """# Demo

## Installation
```bash
pip install -r requirements.txt
```

## Usage
```bash
python -m demo_service
```

## Configuration
Set DEMO_TOKEN.
"""


def test_complete_startup_evidence_passes(make_snapshot) -> None:
    snapshot = make_snapshot(
        {
            "package.json": '{"scripts": {"start": "node index.js"}}',
            "README.md": RUN_README,
            ".env.example": "DEMO_TOKEN=\n",
        }
    )
    result = StartupDetector().run(snapshot)

    assert result.status is CheckStatus.PASS
    assert result.findings == []
    notes = "\n".join(result.notes)
    assert "package.json scripts.start" in notes
    assert "README 代码块" in notes
    assert ".env 示例文件" in notes


def test_no_startup_evidence_fails(make_snapshot) -> None:
    snapshot = make_snapshot({"src/app.py": "print('hi')\n"})
    result = StartupDetector().run(snapshot)

    assert result.status is CheckStatus.FAIL
    assert [finding.rule_id for finding in result.findings] == [
        "startup.no_run",
        "startup.no_install",
        "startup.no_env_docs",
    ]
    assert result.findings[0].severity is None
    assert result.findings[0].deduction == 0


def test_run_without_install_or_env_docs_warns(make_snapshot) -> None:
    snapshot = make_snapshot({"README.md": RUN_README.split("## Installation")[0] + "## Usage\n```bash\nmake run\n```\n"})
    result = StartupDetector().run(snapshot)

    assert result.status is CheckStatus.WARN
    rule_ids = {finding.rule_id for finding in result.findings}
    assert rule_ids == {"startup.no_install", "startup.no_env_docs"}


def test_makefile_target_is_run_evidence(make_snapshot) -> None:
    snapshot = make_snapshot(
        {
            "Makefile": "run:\n\tpython -m demo\n",
            "README.md": "```bash\npip install .\n```\n",
            ".env.sample": "TOKEN=\n",
        }
    )
    result = StartupDetector().run(snapshot)

    assert result.status is CheckStatus.PASS
    assert any("Makefile target run" in note for note in result.notes)


def test_compose_and_readme_config_pass(make_snapshot) -> None:
    snapshot = make_snapshot(
        {
            "docker-compose.yml": "services: {}\n",
            "README.md": "## Configuration\n```bash\npip install .\n```\n",
        }
    )
    result = StartupDetector().run(snapshot)

    assert result.status is CheckStatus.PASS
    assert any("docker-compose.yml" in note for note in result.notes)


def test_windows_only_commands_are_not_run_evidence(make_snapshot) -> None:
    snapshot = make_snapshot(
        {
            "README.md": "## Usage\n```powershell\npowershell -File start.ps1\n```\n"
        }
    )
    result = StartupDetector().run(snapshot)

    assert result.status is CheckStatus.FAIL
    assert any(
        finding.rule_id == "startup.no_run"
        for finding in result.findings
    )


def test_procfile_and_shell_script_count_as_run_evidence(make_snapshot) -> None:
    snapshot = make_snapshot(
        {
            "Procfile": "web: python app.py\n",
            "scripts/dev.sh": "#!/bin/sh\npython app.py\n",
            "README.md": "```bash\npip install .\n```\n",
            ".env.example": "A=\n",
        }
    )
    result = StartupDetector().run(snapshot)

    assert result.status is CheckStatus.PASS
    notes = "\n".join(result.notes)
    assert "Procfile" in notes
    assert "scripts/dev.sh" in notes
