import hashlib
import re
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.config import ANALYZER_VERSION
from app.core.schemas import (
    SCHEMA_VERSION,
    CheckId,
    CheckStatus,
    Confidence,
    Coverage,
    Dimension,
    FileContext,
    Finding,
    Grade,
    Report,
    Severity,
    TargetPlatform,
    make_finding_id,
    make_report_id,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEMO_REPORT_PATH = PROJECT_ROOT / "app" / "fixtures" / "demo_report.json"


def load_demo_report() -> Report:
    return Report.model_validate_json(DEMO_REPORT_PATH.read_text(encoding="utf-8"))


def test_demo_report_loads_with_expected_contract_shape() -> None:
    report = load_demo_report()

    assert {check.check_id for check in report.checks} == set(CheckId)
    assert len(report.checks) == 6
    assert {check.status for check in report.checks} >= {
        CheckStatus.PASS,
        CheckStatus.WARN,
        CheckStatus.FAIL,
    }

    assert report.ai is None
    assert report.target_platform == TargetPlatform.LINUX_CI
    assert report.schema_version == SCHEMA_VERSION
    assert report.analyzer_version == ANALYZER_VERSION == "1.0.0"

    assert report.repo_context.readme_path
    assert report.repo_context.readme_headings
    assert report.repo_context.readme_excerpt
    assert len(report.repo_context.readme_excerpt) <= 4000
    assert report.repo_context.manifests_summary

    skipped_reasons = {item.reason for item in report.coverage.skipped}
    assert {"binary", "too_large"} <= skipped_reasons
    assert round(report.coverage.ratio, 3) == report.coverage.ratio

    assert report.scores.capped is True
    assert report.scores.total <= 49
    assert report.scores.grade == Grade.D
    assert report.scores.policy_version == "1.0-linux-simple"
    assert report.policy_version == report.scores.policy_version

    assert all(
        value > 0
        for value in (
            report.timing.fetch_ms,
            report.timing.scan_ms,
            report.timing.score_ms,
            report.timing.total_ms,
        )
    )


def test_demo_top_level_findings_are_scored_copies() -> None:
    report = load_demo_report()
    raw_findings = [finding for check in report.checks for finding in check.findings]

    assert len(report.findings) >= 6
    assert {finding.severity for finding in report.findings} >= {
        Severity.HIGH,
        Severity.CRITICAL,
    }
    assert all(finding.severity is not None for finding in report.findings)

    assert raw_findings
    assert all(finding.severity is None for finding in raw_findings)
    assert all(finding.deduction == 0 for finding in raw_findings)
    assert {finding.id for finding in raw_findings} == {
        finding.id for finding in report.findings
    }
    assert len({finding.id for finding in report.findings}) == len(report.findings)


def test_new_finding_defaults_to_unscored() -> None:
    finding = Finding(
        id="readme-00000000",
        check_id=CheckId.README,
        rule_id="readme.missing",
        title="README missing",
        rationale="No README.",
        recommendation="Add a README.",
    )

    assert finding.severity is None
    assert finding.deduction == 0
    assert finding.confidence == Confidence.MEDIUM
    assert finding.context == FileContext.UNKNOWN


def test_invalid_severity_is_rejected() -> None:
    with pytest.raises(ValidationError):
        Finding(
            id="readme-00000000",
            check_id=CheckId.README,
            rule_id="readme.missing",
            title="README missing",
            rationale="No README.",
            recommendation="Add a README.",
            severity="bogus",
        )


def test_make_finding_id_is_deterministic_and_unique() -> None:
    args = (CheckId.SECRETS, "secrets.pattern", "app/config.py", 10, "masked evidence")

    first = make_finding_id(*args)
    assert first == make_finding_id(*args)
    assert re.fullmatch(r"^[a-z]+-[0-9a-f]{8}$", first)

    second = make_finding_id(
        CheckId.SECRETS, "secrets.pattern", "app/config.py", 11, "masked evidence"
    )
    assert second != first

    no_components = make_finding_id(CheckId.README, "readme.missing", None, None, None)
    assert no_components == make_finding_id(
        CheckId.README, "readme.missing", None, None, None
    )
    assert re.fullmatch(r"^[a-z]+-[0-9a-f]{8}$", no_components)


def test_coverage_ratio_rounds_to_three_decimals() -> None:
    assert Coverage(ratio=0.94159).ratio == 0.942
    assert Coverage(ratio=0.9414).ratio == 0.941
    assert Coverage().ratio == 0.0


def test_make_report_id_matches_design_formula() -> None:
    owner = "demo-org"
    name = "demo-service"
    sha = "a" * 40

    expected = hashlib.sha1(
        f"{owner}/{name}@{sha}:{ANALYZER_VERSION}".encode("utf-8")
    ).hexdigest()
    actual = make_report_id(owner, name, sha)

    assert actual == expected
    assert len(actual) == 40
    assert re.fullmatch(r"^[0-9a-f]{40}$", actual)

    report = load_demo_report()
    assert report.report_id == make_report_id(
        report.repo.owner, report.repo.name, report.base_commit.sha
    )


def test_demo_finding_ids_are_generated_by_helper() -> None:
    report = load_demo_report()

    for finding in report.findings:
        assert finding.id == make_finding_id(
            finding.check_id,
            finding.rule_id,
            finding.file,
            finding.line,
            finding.evidence_masked,
        )


def test_demo_score_breakdown_is_self_consistent() -> None:
    report = load_demo_report()
    finding_ids = {finding.id for finding in report.findings}
    points_by_dimension = {dimension.value: 0 for dimension in Dimension}

    for deduction in report.scores.deductions:
        assert deduction.finding_id in finding_ids
        assert 0 < deduction.points <= 100
        points_by_dimension[deduction.dimension.value] += deduction.points

    dimensions = report.scores.dimensions
    for dimension in Dimension:
        dimension_score = getattr(dimensions, dimension.value)
        assert dimension_score == 100 - points_by_dimension[dimension.value]
        assert dimension_score > 0

    uncapped_total = round(
        0.20 * dimensions.docs
        + 0.30 * dimensions.build
        + 0.20 * dimensions.portability
        + 0.30 * dimensions.security
    )
    assert uncapped_total > 49
    assert report.scores.total == min(uncapped_total, 49)


def test_demo_json_contains_only_masked_evidence() -> None:
    text = DEMO_REPORT_PATH.read_text(encoding="utf-8")

    assert not re.search(r"AKID[A-Za-z0-9]{13,}", text)
    assert not re.search(r"sk-[A-Za-z0-9]{20,}", text)
    assert "-----BEGIN" not in text
    assert not re.search(r"[A-Za-z0-9+/=]{64,}", text)


def test_demo_json_masks_home_directory_paths() -> None:
    text = DEMO_REPORT_PATH.read_text(encoding="utf-8")

    assert "/home/***/" in text
    assert not re.search(r"/(?:home|Users)/(?!\*\*\*/)[^/\s\"]+/", text)


def test_report_roundtrips_and_serializes_datetimes_as_json() -> None:
    report = load_demo_report()

    assert Report.model_validate_json(report.model_dump_json()) == report

    assert report.analyzed_at.utcoffset() == timedelta(0)
    assert report.repo.pushed_at is not None
    assert report.repo.pushed_at.utcoffset() == timedelta(0)

    dumped = report.model_dump(mode="json")
    stack = [dumped]
    while stack:
        value = stack.pop()
        assert not isinstance(value, datetime)
        if isinstance(value, dict):
            stack.extend(value.values())
        elif isinstance(value, list):
            stack.extend(value)
