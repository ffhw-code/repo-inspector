from app.core.schemas import CheckId, CheckStatus
from app.detectors import ALL_DETECTORS
from app.detectors.readme import ReadmeDetector

COMPLETE_README = """# Demo

## Introduction
Demo service.

## Installation
pip install -r requirements.txt

## Usage
python -m demo_service

## Configuration
Set DEMO_TOKEN.

## License
MIT

## Examples
See screenshots.
"""


def test_registry_contains_six_detectors() -> None:
    assert {detector.check_id for detector in ALL_DETECTORS} == set(CheckId)
    assert len(ALL_DETECTORS) == 6


def test_readme_complete_passes(make_snapshot) -> None:
    snapshot = make_snapshot({"README.md": COMPLETE_README})
    result = ReadmeDetector().run(snapshot)

    assert result.status is CheckStatus.PASS
    assert result.findings == []
    assert any("README.md" in note for note in result.notes)


def test_missing_readme_fails(make_snapshot) -> None:
    snapshot = make_snapshot({"src/app.py": "print('hi')\n"})
    result = ReadmeDetector().run(snapshot)

    assert result.status is CheckStatus.FAIL
    assert len(result.findings) == 1
    finding = result.findings[0]
    assert finding.rule_id == "readme.missing"
    assert finding.file is None
    assert finding.severity is None
    assert finding.deduction == 0
    assert finding.id.startswith("readme-")


def test_missing_install_and_usage_are_reported(make_snapshot) -> None:
    snapshot = make_snapshot({"README.md": "# Demo\n\n## Overview\nOnly a summary.\n"})
    result = ReadmeDetector().run(snapshot)

    assert result.status is CheckStatus.FAIL
    by_tag = {
        finding.tags[1]: finding
        for finding in result.findings
        if len(finding.tags) > 1
    }
    assert by_tag["install"].rule_id == "readme.missing_section"
    assert by_tag["usage"].rule_id == "readme.missing_section"
    assert by_tag["install"].line is None
    assert by_tag["usage"].line is None
    assert "install" in by_tag["install"].evidence_masked
    assert "usage" in by_tag["usage"].evidence_masked
    for finding in result.findings:
        assert finding.severity is None
        assert finding.deduction == 0


def test_license_file_satisfies_license_section(make_snapshot) -> None:
    readme = """# Demo

## Installation
pip install .

## Usage
python -m demo

## Configuration
See env.

## Examples
Example output.
"""
    snapshot = make_snapshot({"README.md": readme, "LICENSE": "MIT\n"})
    result = ReadmeDetector().run(snapshot)

    assert result.status is CheckStatus.PASS
    assert not any("license" in finding.tags for finding in result.findings)


def test_low_level_sections_produce_warn(make_snapshot) -> None:
    readme = """# Sample Service

## Installation
pip install .

## Usage
python -m demo
"""
    snapshot = make_snapshot({"README.md": readme})
    result = ReadmeDetector().run(snapshot)

    assert result.status is CheckStatus.WARN
    tags = {finding.tags[1] for finding in result.findings}
    assert tags == {"config", "license", "examples"}
    assert all(finding.rule_id == "readme.missing_section" for finding in result.findings)


def test_docs_readme_fallback(make_snapshot) -> None:
    snapshot = make_snapshot({"docs/README.md": COMPLETE_README})
    result = ReadmeDetector().run(snapshot)

    assert result.status is CheckStatus.PASS
    assert any("docs/README.md" in note for note in result.notes)


def test_empty_readme_does_not_raise(make_snapshot) -> None:
    snapshot = make_snapshot({"README.md": ""})
    result = ReadmeDetector().run(snapshot)

    assert result.status is CheckStatus.FAIL
    assert len(result.findings) == 5
    assert any("内容为空" in note for note in result.notes)
