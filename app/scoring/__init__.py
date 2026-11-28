"""Scoring policies for V1.

``POLICY`` is the single Linux/CI policy instance used by the report pipeline.
"""

from app.scoring.policy import (
    POLICY_VERSION,
    LinuxCiScoringPolicy,
    grade_for,
)

POLICY = LinuxCiScoringPolicy()

__all__ = [
    "LinuxCiScoringPolicy",
    "POLICY",
    "POLICY_VERSION",
    "grade_for",
]
