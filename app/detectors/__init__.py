"""V1 detector registry."""

from app.detectors.base import Detector
from app.detectors.deps import DepsDetector
from app.detectors.paths import PathsDetector
from app.detectors.readme import ReadmeDetector
from app.detectors.secrets import SecretsDetector
from app.detectors.startup import StartupDetector
from app.detectors.windows_scripts import WindowsScriptDetector

ALL_DETECTORS: list[Detector] = [
    ReadmeDetector(),
    DepsDetector(),
    StartupDetector(),
    WindowsScriptDetector(),
    PathsDetector(),
    SecretsDetector(),
]

__all__ = [
    "ALL_DETECTORS",
    "DepsDetector",
    "Detector",
    "PathsDetector",
    "ReadmeDetector",
    "SecretsDetector",
    "StartupDetector",
    "WindowsScriptDetector",
]
