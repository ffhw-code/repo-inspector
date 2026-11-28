"""Scoring v1: fact mapping, formula, caps, copies, and downgrades."""

import pytest

from app.core.errors import RepoError
from app.core.schemas import (
    CheckId,
    Confidence,
    Dimension,
    DimensionScores,
    FileContext,
    Finding,
    Grade,
    Severity,
    TargetPlatform,
)
from app.detectors.secrets import SecretsDetector
from app.scoring import POLICY, POLICY_VERSION, grade_for

ENV_EXAMPLE_MESSAGE = "`.env.example` 中可能包含疑似真实的密钥，请确认。"
SK_TOKEN = "sk-abcdefghijklmnop1234"


def fact(
    rule_id: str,
    *,
    tags: tuple[str, ...] = (),
    context: FileContext = FileContext.UNKNOWN,
    file: str = "src/app.py",
    line: int = 1,
    check_id: CheckId | None = None,
) -> Finding:
    """Build a detector-style fact finding with no scoring fields filled."""
    return Finding(
        id=f"{rule_id}-{file}-{line}",
        check_id=check_id or CheckId(rule_id.split(".", 1)[0]),
        rule_id=rule_id,
        title=rule_id,
        file=file,
        line=line,
        evidence_masked="masked-evidence",
        rationale="原始 rationale",
        recommendation="原始 recommendation",
        confidence=Confidence.HIGH,
        context=context,
        tags=list(tags),
    )


def score_one(finding: Finding):
    result = POLICY.score([finding], TargetPlatform.LINUX_CI)
    return result, result.findings[0], result.scores


@pytest.mark.parametrize(
    (
        "rule_id",
        "tags",
        "context",
        "dimension",
        "severity",
        "points",
    ),
    [
        (
            "readme.missing",
            ("readme", "missing"),
            FileContext.DOCS,
            Dimension.DOCS,
            Severity.HIGH,
            70,
        ),
        (
            "readme.missing_section",
            ("readme", "install"),
            FileContext.DOCS,
            Dimension.DOCS,
            Severity.MEDIUM,
            25,
        ),
        (
            "readme.missing_section",
            ("readme", "usage"),
            FileContext.DOCS,
            Dimension.DOCS,
            Severity.MEDIUM,
            25,
        ),
        (
            "readme.missing_section",
            ("readme", "config"),
            FileContext.DOCS,
            Dimension.DOCS,
            Severity.MEDIUM,
            15,
        ),
        (
            "readme.missing_section",
            ("readme", "license"),
            FileContext.DOCS,
            Dimension.DOCS,
            Severity.LOW,
            10,
        ),
        (
            "readme.missing_section",
            ("readme", "examples"),
            FileContext.DOCS,
            Dimension.DOCS,
            Severity.LOW,
            5,
        ),
        (
            "readme.missing_section",
            ("readme", "screenshots"),
            FileContext.DOCS,
            Dimension.DOCS,
            Severity.LOW,
            5,
        ),
        (
            "deps.no_manifest",
            ("deps", "manifest"),
            FileContext.CONFIG,
            Dimension.BUILD,
            Severity.HIGH,
            40,
        ),
        (
            "deps.parse_error",
            ("deps", "parse"),
            FileContext.CONFIG,
            Dimension.BUILD,
            Severity.HIGH,
            30,
        ),
        (
            "deps.no_lockfile",
            ("deps", "lockfile"),
            FileContext.CONFIG,
            Dimension.BUILD,
            Severity.MEDIUM,
            15,
        ),
        (
            "startup.no_run",
            ("startup", "run"),
            FileContext.UNKNOWN,
            Dimension.BUILD,
            Severity.HIGH,
            30,
        ),
        (
            "startup.no_install",
            ("startup", "install"),
            FileContext.UNKNOWN,
            Dimension.BUILD,
            Severity.MEDIUM,
            15,
        ),
        (
            "startup.no_env_docs",
            ("startup", "env"),
            FileContext.UNKNOWN,
            Dimension.BUILD,
            Severity.MEDIUM,
            15,
        ),
        (
            "windows.only_start",
            ("windows", "portability"),
            FileContext.BUILD,
            Dimension.PORTABILITY,
            Severity.HIGH,
            30,
        ),
        (
            "windows.script",
            ("windows", "cross_platform_alt"),
            FileContext.BUILD,
            Dimension.PORTABILITY,
            Severity.LOW,
            5,
        ),
        (
            "secrets.pattern",
            ("secrets", "kind:private_key"),
            FileContext.SOURCE,
            Dimension.SECURITY,
            Severity.CRITICAL,
            80,
        ),
        (
            "secrets.pattern",
            ("secrets", "kind:akid"),
            FileContext.SOURCE,
            Dimension.SECURITY,
            Severity.CRITICAL,
            80,
        ),
        (
            "secrets.pattern",
            ("secrets", "kind:sk"),
            FileContext.SOURCE,
            Dimension.SECURITY,
            Severity.CRITICAL,
            80,
        ),
        (
            "secrets.pattern",
            ("secrets", "kind:bearer"),
            FileContext.SOURCE,
            Dimension.SECURITY,
            Severity.CRITICAL,
            80,
        ),
        (
            "secrets.pattern",
            ("secrets", "kind:generic"),
            FileContext.SOURCE,
            Dimension.SECURITY,
            Severity.HIGH,
            25,
        ),
        (
            "secrets.pattern",
            ("secrets",),
            FileContext.SOURCE,
            Dimension.SECURITY,
            Severity.HIGH,
            25,
        ),
        (
            "secrets.env_committed",
            ("secrets", "env"),
            FileContext.UNKNOWN,
            Dimension.SECURITY,
            Severity.CRITICAL,
            80,
        ),
        (
            "secrets.env_placeholder",
            ("secrets", "env"),
            FileContext.UNKNOWN,
            Dimension.SECURITY,
            Severity.MEDIUM,
            10,
        ),
    ],
)
def test_rule_mapping(
    rule_id,
    tags,
    context,
    dimension,
    severity,
    points,
) -> None:
    finding = fact(rule_id, tags=tags, context=context)
    _, scored, scores = score_one(finding)

    assert scored.severity is severity
    assert scored.deduction == points
    assert len(scores.deductions) == 1
    deduction = scores.deductions[0]
    assert deduction.finding_id == finding.id
    assert deduction.dimension is dimension
    assert deduction.points == points
    assert deduction.reason


@pytest.mark.parametrize(
    ("context", "severity", "points"),
    [
        (FileContext.SOURCE, Severity.HIGH, 15),
        (FileContext.CONFIG, Severity.MEDIUM, 10),
        (FileContext.DOCS, Severity.LOW, 3),
        (FileContext.TEST, Severity.LOW, 3),
        (FileContext.CI, Severity.LOW, 3),
        (FileContext.BUILD, Severity.LOW, 3),
        (FileContext.UNKNOWN, Severity.MEDIUM, 10),
    ],
)
def test_path_rule_mapping_by_context(context, severity, points) -> None:
    finding = fact(
        "paths.absolute",
        tags=("paths", "kind:user_home"),
        context=context,
    )
    _, scored, scores = score_one(finding)

    assert scored.severity is severity
    assert scored.deduction == points
    deduction = scores.deductions[0]
    assert deduction.dimension is Dimension.PORTABILITY
    assert deduction.points == points


def test_windows_script_without_alternative_is_ignored() -> None:
    finding = fact(
        "windows.script",
        tags=("windows", "purpose:start", "no_cross_platform_alt"),
        context=FileContext.BUILD,
    )
    result, scored, scores = score_one(finding)

    assert scored.severity is None
    assert scored.deduction == 0
    assert scores.deductions == []
    assert scores.dimensions == DimensionScores()
    assert scores.total == 100
    assert result.findings[0] is not finding


def test_readme_unknown_section_is_ignored() -> None:
    finding = fact(
        "readme.missing_section",
        tags=("readme", "faq"),
        context=FileContext.DOCS,
    )
    _, scored, scores = score_one(finding)

    assert scored.severity is None
    assert scored.deduction == 0
    assert scores.deductions == []
    assert scores.total == 100


def test_unknown_rule_is_ignored_without_exception() -> None:
    finding = fact(
        "mystery.rule",
        tags=("mystery",),
        check_id=CheckId.README,
    )
    result, scored, scores = score_one(finding)

    assert scored.model_dump() == finding.model_dump()
    assert scored is not finding
    assert scores.deductions == []
    assert scores.dimensions == DimensionScores()
    assert scores.total == 100
    assert scores.grade is Grade.A
    assert result.findings == [scored]


def test_formula_and_rounding_for_mixed_findings() -> None:
    findings = [
        fact("readme.missing", tags=("readme", "missing"), file="README.md"),
        fact(
            "deps.no_manifest",
            tags=("deps", "manifest"),
            file="requirements.txt",
        ),
        fact(
            "deps.no_lockfile",
            tags=("deps", "lockfile"),
            file="requirements.txt",
            line=2,
        ),
        fact("windows.only_start", tags=("windows", "portability")),
        fact(
            "secrets.env_placeholder",
            tags=("secrets", "env"),
            file=".env",
        ),
    ]
    scores = POLICY.score(findings, TargetPlatform.LINUX_CI).scores

    assert scores.dimensions == DimensionScores(
        docs=30,
        build=45,
        portability=70,
        security=90,
    )
    assert scores.total == 60
    assert scores.grade is Grade.C
    assert scores.capped is False
    assert len(scores.deductions) == 5
    assert scores.policy_version == POLICY_VERSION
    assert POLICY.version == "1.0-linux-simple"


def test_empty_findings_score_perfect() -> None:
    result = POLICY.score([], TargetPlatform.LINUX_CI)

    assert result.findings == []
    assert result.scores.total == 100
    assert result.scores.grade is Grade.A
    assert result.scores.dimensions == DimensionScores()
    assert result.scores.deductions == []
    assert result.scores.capped is False
    assert result.scores.policy_version == "1.0-linux-simple"


@pytest.mark.parametrize(
    ("total", "grade"),
    [
        (0, Grade.D),
        (49, Grade.D),
        (50, Grade.C),
        (69, Grade.C),
        (70, Grade.B),
        (84, Grade.B),
        (85, Grade.A),
        (100, Grade.A),
    ],
)
def test_grade_boundaries(total, grade) -> None:
    assert grade_for(total) is grade


def test_policy_produces_grade_b_c_and_d() -> None:
    base = [
        fact("readme.missing", tags=("readme", "missing"), file="README.md"),
        fact(
            "deps.no_manifest",
            tags=("deps", "manifest"),
            file="requirements.txt",
        ),
    ]
    grade_b = POLICY.score(base, TargetPlatform.LINUX_CI).scores
    assert grade_b.total == 74
    assert grade_b.grade is Grade.B

    grade_c_findings = base + [
        fact("windows.only_start", tags=("windows", "portability"))
    ]
    grade_c = POLICY.score(grade_c_findings, TargetPlatform.LINUX_CI).scores
    assert grade_c.total == 68
    assert grade_c.grade is Grade.C

    grade_d_findings = grade_c_findings + [
        fact(
            "deps.no_lockfile",
            tags=("deps", "lockfile"),
            file="requirements.txt",
            line=2,
        ),
        fact("startup.no_run", tags=("startup", "run"), line=1),
        fact("startup.no_install", tags=("startup", "install"), line=2),
        fact("startup.no_env_docs", tags=("startup", "env"), line=3),
        fact(
            "secrets.env_placeholder",
            tags=("secrets", "env"),
            file=".env",
        ),
    ]
    grade_d = POLICY.score(grade_d_findings, TargetPlatform.LINUX_CI).scores
    assert grade_d.dimensions == DimensionScores(
        docs=30,
        build=0,
        portability=70,
        security=90,
    )
    assert grade_d.total == 47
    assert grade_d.grade is Grade.D


@pytest.mark.parametrize(
    ("rule_id", "tags", "file"),
    [
        ("secrets.pattern", ("secrets", "kind:private_key"), "src/key.py"),
        ("secrets.pattern", ("secrets", "kind:sk"), "src/config.py"),
        ("secrets.env_committed", ("secrets", "env"), ".env"),
    ],
)
def test_critical_secret_caps_total(rule_id, tags, file) -> None:
    finding = fact(rule_id, tags=tags, file=file)
    _, scored, scores = score_one(finding)

    assert scored.severity is Severity.CRITICAL
    assert scored.deduction == 80
    assert scores.dimensions.security == 20
    assert scores.total == 49
    assert scores.grade is Grade.D
    assert scores.capped is True


def test_dimension_score_floors_at_zero_with_two_criticals() -> None:
    findings = [
        fact(
            "secrets.pattern",
            tags=("secrets", "kind:sk"),
            file="src/one.py",
        ),
        fact(
            "secrets.pattern",
            tags=("secrets", "kind:private_key"),
            file="src/two.py",
        ),
    ]
    scores = POLICY.score(findings, TargetPlatform.LINUX_CI).scores

    assert scores.dimensions.security == 0
    assert scores.total == 49
    assert scores.capped is True


@pytest.mark.parametrize(
    ("rule_id", "tags", "severity", "expected_security"),
    [
        (
            "secrets.pattern",
            ("secrets", "kind:generic"),
            Severity.HIGH,
            75,
        ),
        (
            "secrets.env_placeholder",
            ("secrets", "env"),
            Severity.MEDIUM,
            90,
        ),
    ],
)
def test_non_critical_security_does_not_cap(
    rule_id,
    tags,
    severity,
    expected_security,
) -> None:
    finding = fact(rule_id, tags=tags)
    _, scored, scores = score_one(finding)

    assert scored.severity is severity
    assert scores.dimensions.security == expected_security
    assert scores.capped is False
    assert scores.total > 49


def path_findings(context: FileContext, count: int) -> list[Finding]:
    return [
        fact(
            "paths.absolute",
            tags=("paths", "kind:user_home"),
            context=context,
            file=f"src/{context.value}_{index}.py",
            line=index + 1,
        )
        for index in range(count)
    ]


@pytest.mark.parametrize(
    (
        "context",
        "expected_portability",
        "expected_severity",
        "expected_points",
    ),
    [
        (FileContext.SOURCE, 55, Severity.HIGH, 15),
        (FileContext.CONFIG, 70, Severity.MEDIUM, 10),
        (FileContext.DOCS, 91, Severity.LOW, 3),
        (FileContext.TEST, 91, Severity.LOW, 3),
        (FileContext.CI, 91, Severity.LOW, 3),
        (FileContext.BUILD, 91, Severity.LOW, 3),
        (FileContext.UNKNOWN, 70, Severity.MEDIUM, 10),
    ],
)
def test_path_caps_are_per_context(
    context,
    expected_portability,
    expected_severity,
    expected_points,
) -> None:
    findings = path_findings(context, 4)
    result = POLICY.score(findings, TargetPlatform.LINUX_CI)
    scores = result.scores

    assert scores.dimensions.portability == expected_portability
    assert scores.dimensions.docs == 100
    assert scores.dimensions.build == 100
    assert scores.dimensions.security == 100
    assert len(scores.deductions) == 4
    for finding, scored in zip(findings, result.findings):
        assert scored.severity is expected_severity
        assert scored.deduction == expected_points
    for deduction in scores.deductions:
        assert deduction.dimension is Dimension.PORTABILITY
        assert deduction.points == expected_points


def test_low_risk_path_contexts_share_one_cap() -> None:
    docs_and_test = path_findings(FileContext.DOCS, 4) + path_findings(
        FileContext.TEST, 4
    )
    scores = POLICY.score(docs_and_test, TargetPlatform.LINUX_CI).scores

    # docs + test: 8 * 3 = 24 raw points, one shared cap at 9.
    assert scores.dimensions.portability == 91
    assert len(scores.deductions) == 8

    all_low = (
        path_findings(FileContext.DOCS, 4)
        + path_findings(FileContext.TEST, 4)
        + path_findings(FileContext.CI, 4)
        + path_findings(FileContext.BUILD, 4)
    )
    mixed_scores = POLICY.score(all_low, TargetPlatform.LINUX_CI).scores

    # docs + test + ci + build: 16 * 3 = 48 raw points, cap still 9.
    assert mixed_scores.dimensions.portability == 91
    assert len(mixed_scores.deductions) == 16


def test_source_config_unknown_path_caps_stay_independent() -> None:
    source_and_config = path_findings(
        FileContext.SOURCE, 4
    ) + path_findings(FileContext.CONFIG, 4)
    scores = POLICY.score(
        source_and_config, TargetPlatform.LINUX_CI
    ).scores

    # source: 4 * 15 = 60, capped at 45; config: 4 * 10 = 40, capped at 30.
    assert scores.dimensions.portability == 25

    config_and_unknown = path_findings(
        FileContext.CONFIG, 4
    ) + path_findings(FileContext.UNKNOWN, 4)
    unknown_scores = POLICY.score(
        config_and_unknown, TargetPlatform.LINUX_CI
    ).scores

    # config capped at 30; unknown capped at 30; the caps are separate.
    assert unknown_scores.dimensions.portability == 40


@pytest.mark.parametrize(
    "kind", ["private_key", "sk", "akid", "bearer"]
)
@pytest.mark.parametrize(
    "file",
    [
        ".env.example",
        ".env.sample",
        ".env.template",
        "config/.env.example",
    ],
)
def test_env_template_secrets_are_downgraded(file, kind) -> None:
    finding = fact(
        "secrets.pattern",
        tags=("secrets", f"kind:{kind}"),
        file=file,
        context=FileContext.CONFIG,
    )
    result, scored, scores = score_one(finding)

    assert scored.severity is Severity.MEDIUM
    assert scored.deduction == 10
    assert scored.rationale == ENV_EXAMPLE_MESSAGE
    assert scores.dimensions.security == 90
    assert scores.total == 97
    assert scores.grade is Grade.A
    assert scores.capped is False
    assert len(scores.deductions) == 1
    deduction = scores.deductions[0]
    assert deduction.finding_id == finding.id
    assert deduction.dimension is Dimension.SECURITY
    assert deduction.points == 10
    assert deduction.reason == ENV_EXAMPLE_MESSAGE
    assert result.findings[0] is not finding


def test_env_example_fake_sk_is_downgraded_end_to_end(
    make_snapshot,
) -> None:
    snapshot = make_snapshot(
        {".env.example": f'OPENAI_API_KEY="{SK_TOKEN}"\n'}
    )
    check = SecretsDetector().run(snapshot)
    patterns = [
        finding
        for finding in check.findings
        if finding.rule_id == "secrets.pattern"
    ]
    assert [finding.file for finding in patterns] == [".env.example"]

    result = POLICY.score(check.findings, TargetPlatform.LINUX_CI)
    assert len(result.findings) == 1
    scored = result.findings[0]
    assert scored.severity is Severity.MEDIUM
    assert scored.deduction == 10
    assert scored.rationale == ENV_EXAMPLE_MESSAGE
    assert result.scores.capped is False
    assert result.scores.dimensions.security == 90


def test_template_and_source_same_token_scores_critical(
    make_snapshot,
) -> None:
    snapshot = make_snapshot(
        {
            ".env.example": f'OPENAI_API_KEY="{SK_TOKEN}"\n',
            "src/config.py": f'OPENAI_API_KEY="{SK_TOKEN}"\n',
        }
    )
    check = SecretsDetector().run(snapshot)
    patterns = [
        finding
        for finding in check.findings
        if finding.rule_id == "secrets.pattern"
    ]
    assert len(patterns) == 1
    assert patterns[0].file == "src/config.py"

    result = POLICY.score(check.findings, TargetPlatform.LINUX_CI)
    assert len(result.findings) == 1
    scored = result.findings[0]
    assert scored.severity is Severity.CRITICAL
    assert scored.deduction == 80
    assert result.scores.capped is True
    assert result.scores.total == 49


def test_two_template_files_same_token_stays_downgraded(
    make_snapshot,
) -> None:
    snapshot = make_snapshot(
        {
            ".env.example": f'OPENAI_API_KEY="{SK_TOKEN}"\n',
            ".env.sample": f'OPENAI_API_KEY="{SK_TOKEN}"\n',
        }
    )
    check = SecretsDetector().run(snapshot)
    patterns = [
        finding
        for finding in check.findings
        if finding.rule_id == "secrets.pattern"
    ]
    assert len(patterns) == 1
    assert patterns[0].file == ".env.example"

    result = POLICY.score(check.findings, TargetPlatform.LINUX_CI)
    assert len(result.findings) == 1
    scored = result.findings[0]
    assert scored.severity is Severity.MEDIUM
    assert scored.deduction == 10
    assert result.scores.capped is False
    assert result.scores.dimensions.security == 90


def test_real_env_fake_sk_is_critical_end_to_end(make_snapshot) -> None:
    snapshot = make_snapshot({".env": f"OPENAI_API_KEY={SK_TOKEN}\n"})
    check = SecretsDetector().run(snapshot)
    result = POLICY.score(check.findings, TargetPlatform.LINUX_CI)

    assert result.findings
    assert all(
        finding.severity is Severity.CRITICAL
        for finding in result.findings
        if finding.check_id is CheckId.SECRETS
    )
    assert result.scores.capped is True
    assert result.scores.total == 49


@pytest.mark.parametrize(
    "file", [".env", ".env.local", ".env.production", "config/.env"]
)
def test_real_env_secret_pattern_is_not_downgraded(file) -> None:
    finding = fact(
        "secrets.pattern",
        tags=("secrets", "kind:sk"),
        file=file,
    )
    _, scored, scores = score_one(finding)

    assert scored.severity is Severity.CRITICAL
    assert scored.deduction == 80
    assert scored.rationale == "原始 rationale"
    assert scores.dimensions.security == 20
    assert scores.total == 49
    assert scores.grade is Grade.D
    assert scores.capped is True


@pytest.mark.parametrize(
    "file", [".env.example.local", ".env.example.bak", "env.example"]
)
def test_env_template_lookalike_is_not_downgraded(file) -> None:
    finding = fact(
        "secrets.pattern",
        tags=("secrets", "kind:sk"),
        file=file,
    )
    _, scored, scores = score_one(finding)

    assert scored.severity is Severity.CRITICAL
    assert scored.deduction == 80
    assert scores.capped is True


def test_downgrade_only_applies_to_secrets_pattern() -> None:
    finding = fact(
        "secrets.env_committed",
        tags=("secrets", "env"),
        file=".env.example",
    )
    _, scored, scores = score_one(finding)

    assert scored.severity is Severity.CRITICAL
    assert scored.deduction == 80
    assert scores.capped is True
    assert scores.total == 49


def test_scored_findings_are_deep_copies() -> None:
    finding = fact(
        "readme.missing",
        tags=("readme", "missing"),
        file="README.md",
    )
    result = POLICY.score([finding], TargetPlatform.LINUX_CI)
    scored = result.findings[0]

    assert scored.tags is not finding.tags
    scored.tags.append("mutated")
    assert finding.tags == ["readme", "missing"]


def test_unknown_rule_copy_is_deep() -> None:
    finding = fact(
        "mystery.rule",
        tags=("mystery",),
        check_id=CheckId.README,
    )
    result = POLICY.score([finding], TargetPlatform.LINUX_CI)
    scored = result.findings[0]

    assert scored.tags is not finding.tags
    scored.tags.append("mutated")
    assert finding.tags == ["mystery"]


def test_original_findings_are_not_mutated() -> None:
    finding = fact(
        "secrets.pattern",
        tags=("secrets", "kind:sk"),
        file=".env.example",
    )
    before = finding.model_dump()
    result = POLICY.score([finding], TargetPlatform.LINUX_CI)

    assert finding.model_dump() == before
    assert finding.severity is None
    assert finding.deduction == 0
    assert result.findings[0] is not finding
    assert result.findings[0].severity is Severity.MEDIUM
    assert result.findings[0].deduction == 10


@pytest.mark.parametrize(
    "platform",
    [TargetPlatform.WINDOWS, TargetPlatform.CROSS_PLATFORM],
)
def test_non_linux_ci_platform_is_rejected(platform) -> None:
    with pytest.raises(RepoError) as exc_info:
        POLICY.score([], platform)

    assert exc_info.value.code == "UNSUPPORTED_PLATFORM"
    assert exc_info.value.message
    assert exc_info.value.hint


def test_same_input_scores_identically_twice() -> None:
    findings = [
        fact("readme.missing", file="README.md"),
        fact(
            "deps.parse_error",
            tags=("deps", "parse"),
            file="package.json",
        ),
        fact(
            "paths.absolute",
            context=FileContext.CONFIG,
            file="config/settings.py",
        ),
        fact(
            "secrets.env_placeholder",
            tags=("secrets", "env"),
            file=".env",
        ),
    ]
    first = POLICY.score(findings, TargetPlatform.LINUX_CI)
    second = POLICY.score(findings, TargetPlatform.LINUX_CI)

    assert first.model_dump() == second.model_dump()


def test_finding_order_does_not_change_dimensions_or_total() -> None:
    findings = [
        fact("readme.missing", file="README.md"),
        fact(
            "deps.parse_error",
            tags=("deps", "parse"),
            file="package.json",
        ),
        fact(
            "paths.absolute",
            context=FileContext.SOURCE,
            file="src/one.py",
        ),
        fact(
            "paths.absolute",
            context=FileContext.SOURCE,
            file="src/two.py",
        ),
        fact(
            "secrets.env_placeholder",
            tags=("secrets", "env"),
            file=".env",
        ),
    ]
    forward = POLICY.score(findings, TargetPlatform.LINUX_CI).scores
    backward = POLICY.score(
        list(reversed(findings)), TargetPlatform.LINUX_CI
    ).scores

    assert forward.dimensions == backward.dimensions
    assert forward.total == backward.total
    assert forward.grade is backward.grade
    assert forward.capped is backward.capped
    assert sorted(
        (item.finding_id, item.dimension, item.points, item.reason)
        for item in forward.deductions
    ) == sorted(
        (item.finding_id, item.dimension, item.points, item.reason)
        for item in backward.deductions
    )
