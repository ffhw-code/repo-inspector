import pytest

from app.config import settings
from app.core.schemas import CheckStatus
from app.detectors.secrets import SecretsDetector

SK_TOKEN = "sk-abcdefghijklmnop1234"
AKID_TOKEN = "AKIDABCDEFGHIJKLMNOPQRSTUVWXYZ012345"
BEARER_TOKEN = "Bearer abcdefghijklmnopqrstuvwxyz012345"
PEM_HEADER = "-----BEGIN RSA PRIVATE KEY-----"
PEM_BODY = "MIIFAKEBODYDOESNOTAPPEAR"


def test_five_secret_classes_are_detected(make_snapshot) -> None:
    snapshot = make_snapshot(
        {
            "src/config.py": (
                f'OPENAI = "{SK_TOKEN}"\n'
                f'TENCENT = "{AKID_TOKEN}"\n'
                f'AUTH = "{BEARER_TOKEN}"\n'
                f"{PEM_HEADER}\n{PEM_BODY}\n-----END RSA PRIVATE KEY-----\n"
            )
        }
    )
    result = SecretsDetector().run(snapshot)

    assert result.status is CheckStatus.FAIL
    kinds = {
        finding.tags[1]
        for finding in result.findings
        if finding.rule_id == "secrets.pattern"
    }
    assert kinds == {
        "kind:sk",
        "kind:akid",
        "kind:bearer",
        "kind:private_key",
    }
    for finding in result.findings:
        assert finding.severity is None
        assert finding.deduction == 0
        assert finding.id.startswith("secrets-")
        evidence = finding.evidence_masked or ""
        assert SK_TOKEN not in evidence
        assert AKID_TOKEN not in evidence
        assert BEARER_TOKEN not in evidence
    pem = next(
        finding
        for finding in result.findings
        if "kind:private_key" in finding.tags
    )
    assert pem.evidence_masked == PEM_HEADER
    assert PEM_BODY not in (pem.evidence_masked or "")


def test_placeholders_are_ignored(make_snapshot) -> None:
    lines = [
        "A=sk-YOUR_TOKEN_1234567890",
        "B=sk-xxxxxxxxxxxxxxxxxxxx",
        "C=sk-example1234567890abcdef",
        "D=sk-changeme1234567890abcdef",
        "E=sk-dummy1234567890abcdef",
        "F=sk-test1234567890abcdef",
        "G=Bearer ${SERVICE_TOKEN}",
        "H=Bearer your_token_1234567890",
        "I=AKIDxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx",
    ]
    snapshot = make_snapshot({"src/config.py": "\n".join(lines) + "\n"})
    result = SecretsDetector().run(snapshot)

    assert result.status is CheckStatus.PASS
    assert result.findings == []


def test_committed_env_reports_keys_only(make_snapshot) -> None:
    snapshot = make_snapshot(
        {
            ".env": "API_KEY=realvalue123\nEMPTY=\n",
            ".env.example": "API_KEY=changeme\n",
        }
    )
    result = SecretsDetector().run(snapshot)

    assert result.status is CheckStatus.FAIL
    env = next(
        finding
        for finding in result.findings
        if finding.rule_id == "secrets.env_committed"
    )
    assert env.file == ".env"
    assert "API_KEY" in env.evidence_masked
    assert "realvalue123" not in env.evidence_masked
    assert not any(
        finding.rule_id == "secrets.env_committed"
        for finding in result.findings
        if finding.file == ".env.example"
    )


def test_placeholder_env_warns_and_keeps_values_out(make_snapshot) -> None:
    snapshot = make_snapshot(
        {".env.local": "API_KEY=\nOTHER=changeme\n"}
    )
    result = SecretsDetector().run(snapshot)

    assert result.status is CheckStatus.WARN
    finding = result.findings[0]
    assert finding.rule_id == "secrets.env_placeholder"
    assert "API_KEY" in finding.evidence_masked
    assert "OTHER" in finding.evidence_masked
    assert "changeme" not in finding.evidence_masked


def test_env_example_is_not_reported(make_snapshot) -> None:
    snapshot = make_snapshot({".env.example": "API_KEY=realvalue123\n"})
    result = SecretsDetector().run(snapshot)

    assert result.status is CheckStatus.PASS
    assert result.findings == []


def test_same_token_is_aggregated_with_at_most_five_locations(
    make_snapshot,
) -> None:
    lines = [f'ITEM_{number} = "{SK_TOKEN}"' for number in range(7)]
    snapshot = make_snapshot({"src/keys.py": "\n".join(lines) + "\n"})
    result = SecretsDetector().run(snapshot)

    sk_findings = [
        finding
        for finding in result.findings
        if "kind:sk" in finding.tags
    ]
    assert len(sk_findings) == 1
    evidence = sk_findings[0].evidence_masked or ""
    assert "共 7 处" in evidence
    assert evidence.count("src/keys.py:") == 5


def test_lockfiles_and_minified_assets_are_skipped(make_snapshot) -> None:
    snapshot = make_snapshot(
        {
            "package-lock.json": f'{{"token": "{SK_TOKEN}"}}\n',
            "static/app.min.js": f'var token="{AKID_TOKEN}";\n',
        }
    )
    result = SecretsDetector().run(snapshot)

    assert result.status is CheckStatus.PASS
    assert result.findings == []


def test_empty_and_unusual_content_does_not_raise(make_snapshot) -> None:
    snapshot = make_snapshot(
        {
            "src/empty.py": "",
            "src/odd.py": "��\nplain text\n",
        }
    )
    result = SecretsDetector().run(snapshot)

    assert result.status is CheckStatus.PASS
    assert result.findings == []


def test_file_match_limit_does_not_stop_later_files(
    make_snapshot, monkeypatch
) -> None:
    monkeypatch.setattr(settings, "max_matches_per_file", 1)
    snapshot = make_snapshot(
        {
            "src/first.py": (
                'A = "sk-abcdefghijklmnop0001"\n'
                'B = "sk-abcdefghijklmnop0002"\n'
            ),
            "src/second.py": 'C = "sk-abcdefghijklmnop0003"\n',
        }
    )
    result = SecretsDetector().run(snapshot)

    assert any(
        finding.file == "src/second.py" for finding in result.findings
    )
    assert any("src/first.py" in note for note in result.notes)


EXPLICIT_PLACEHOLDERS = (
    "api_key_here",
    "your_api_key",
    "your_token",
    "token_here",
    "secret_here",
    "replace_me",
    "placeholder",
    "insert_your",
    "redacted",
    "not_a_real",
    "fake_key",
    "sample_key",
)


@pytest.mark.parametrize("placeholder", EXPLICIT_PLACEHOLDERS)
def test_explicit_placeholder_tokens_are_ignored(
    make_snapshot, placeholder
) -> None:
    padded = placeholder + "0" * (20 - len(placeholder))
    snapshot = make_snapshot({"src/config.py": f'KEY = "sk-{padded}"\n'})
    result = SecretsDetector().run(snapshot)

    assert result.status is CheckStatus.PASS
    assert result.findings == []


def test_real_sk_token_is_still_reported(make_snapshot) -> None:
    snapshot = make_snapshot({"src/config.py": f'KEY = "{SK_TOKEN}"\n'})
    result = SecretsDetector().run(snapshot)

    assert result.status is CheckStatus.FAIL
    assert any(
        finding.rule_id == "secrets.pattern"
        and "kind:sk" in finding.tags
        for finding in result.findings
    )


def test_template_then_source_promotes_source_as_primary(
    make_snapshot,
) -> None:
    snapshot = make_snapshot(
        {
            ".env.example": f'OPENAI_API_KEY="{SK_TOKEN}"\n',
            "src/config.py": f'OPENAI_API_KEY="{SK_TOKEN}"\n',
        }
    )
    result = SecretsDetector().run(snapshot)

    patterns = [
        finding
        for finding in result.findings
        if finding.rule_id == "secrets.pattern"
    ]
    assert len(patterns) == 1
    finding = patterns[0]
    assert finding.file == "src/config.py"
    assert finding.context.value == "source"
    evidence = finding.evidence_masked or ""
    assert ".env.example:1" in evidence
    assert "src/config.py:1" in evidence


def test_two_template_files_keep_first_template_primary(
    make_snapshot,
) -> None:
    snapshot = make_snapshot(
        {
            ".env.example": f'OPENAI_API_KEY="{SK_TOKEN}"\n',
            ".env.sample": f'OPENAI_API_KEY="{SK_TOKEN}"\n',
        }
    )
    result = SecretsDetector().run(snapshot)

    patterns = [
        finding
        for finding in result.findings
        if finding.rule_id == "secrets.pattern"
    ]
    assert len(patterns) == 1
    finding = patterns[0]
    assert finding.file == ".env.example"
    evidence = finding.evidence_masked or ""
    assert ".env.example:1" in evidence
    assert ".env.sample:1" in evidence
