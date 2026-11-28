import time

import pytest

from app.core.schemas import CheckStatus
from app.detectors.paths import UNC_RE, WINDOWS_DRIVE_RE, PathsDetector
from app.detectors.secrets import SecretsDetector

ONE_MIB = 1024 * 1024
MAX_PATTERN_SECONDS = 0.1

PAYLOADS = {
    "plain": "a" * ONE_MIB,
    "backslashes": "\\" * ONE_MIB,
    "slashes": "/" * ONE_MIB,
    "repeated_sk": "sk-" * (ONE_MIB // 3),
    "bearer_prefix": "Bearer " + "a" * ONE_MIB,
    "pem_headers": "-----BEGIN" * (ONE_MIB // 10),
    "windows_drives": "C:" * (ONE_MIB // 2),
    "unc_prefixes": "\\\\server\\share " * (ONE_MIB // 15),
    "repeated_akid": ("AKID" + "a" * 32 + " ") * (ONE_MIB // 37),
    "users_paths": "/Users/alice/project " * (ONE_MIB // 21),
    "home_paths": "/home/alice/project " * (ONE_MIB // 20),
    "file_uris": "file:///opt/data " * (ONE_MIB // 17),
}


@pytest.mark.parametrize("payload", PAYLOADS.values(), ids=PAYLOADS.keys())
def test_paths_detector_finishes_quickly_on_1mib_input(
    make_snapshot, payload: str
) -> None:
    snapshot = make_snapshot({"src/adversarial.txt": payload})

    started = time.perf_counter()
    result = PathsDetector().run(snapshot)
    elapsed = time.perf_counter() - started

    assert elapsed < MAX_PATTERN_SECONDS
    assert result.status in {
        CheckStatus.PASS,
        CheckStatus.WARN,
        CheckStatus.FAIL,
    }


@pytest.mark.parametrize("payload", PAYLOADS.values(), ids=PAYLOADS.keys())
def test_secrets_detector_finishes_quickly_on_1mib_input(
    make_snapshot, payload: str
) -> None:
    snapshot = make_snapshot({"src/adversarial.txt": payload})

    started = time.perf_counter()
    result = SecretsDetector().run(snapshot)
    elapsed = time.perf_counter() - started

    assert elapsed < MAX_PATTERN_SECONDS
    assert result.status in {
        CheckStatus.PASS,
        CheckStatus.WARN,
        CheckStatus.FAIL,
    }


@pytest.mark.parametrize(
    ("pattern", "adversarial"),
    [
        (WINDOWS_DRIVE_RE, "C:" * 2048),
        (UNC_RE, "\\\\" * 2048),
    ],
    ids=["windows_drive", "unc"],
)
def test_path_regexes_stay_linear_on_bounded_line(pattern, adversarial) -> None:
    started = time.perf_counter()
    for _ in pattern.finditer(adversarial):
        pass
    elapsed = time.perf_counter() - started

    assert elapsed < MAX_PATTERN_SECONDS
