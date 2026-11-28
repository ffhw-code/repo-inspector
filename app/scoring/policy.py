"""V1 Linux/CI scoring policy.

The policy is a pure function over facts: it never scans a repository or reads
files.  It returns copies of findings with severity/deduction filled in.
"""

from app.core.errors import RepoError
from app.core.schemas import (
    CheckId,
    Deduction,
    Dimension,
    DimensionScores,
    Finding,
    Grade,
    ScoreBreakdown,
    ScoreResult,
    Severity,
    TargetPlatform,
)
from app.scoring.rules import resolve_rule

POLICY_VERSION = "1.0-linux-simple"

_CRITICAL_TOTAL_CAP = 49


def grade_for(total: int) -> Grade:
    if total >= 85:
        return Grade.A
    if total >= 70:
        return Grade.B
    if total >= 50:
        return Grade.C
    return Grade.D


def _dimension_score(points: int) -> int:
    return max(0, 100 - min(100, points))


class LinuxCiScoringPolicy:
    version = POLICY_VERSION
    policy_version = POLICY_VERSION

    def score(
        self,
        findings: list[Finding],
        target_platform: TargetPlatform,
    ) -> ScoreResult:
        if target_platform != TargetPlatform.LINUX_CI:
            raise RepoError(
                "UNSUPPORTED_PLATFORM",
                "V1 仅支持 Linux/CI 平台评分",
                "使用默认平台，或等待平台矩阵版本",
            )

        scored_findings: list[Finding] = []
        deductions: list[Deduction] = []
        points_by_dimension = {dimension: 0 for dimension in Dimension}
        path_points: dict[str, int] = {}
        path_caps: dict[str, int] = {}
        has_critical_secret = False

        for finding in findings:
            effect = resolve_rule(finding)
            if effect is None:
                scored_findings.append(finding.model_copy(deep=True))
                continue

            update: dict = {
                "severity": effect.severity,
                "deduction": effect.points,
            }
            if effect.rationale is not None:
                update["rationale"] = effect.rationale
            scored_findings.append(
                finding.model_copy(deep=True, update=update)
            )

            deductions.append(
                Deduction(
                    finding_id=finding.id,
                    dimension=effect.dimension,
                    points=effect.points,
                    reason=effect.reason,
                )
            )

            if effect.cap_key is None:
                points_by_dimension[effect.dimension] += effect.points
            else:
                path_points[effect.cap_key] = (
                    path_points.get(effect.cap_key, 0) + effect.points
                )
                path_caps[effect.cap_key] = effect.cap or 0

            if (
                effect.severity is Severity.CRITICAL
                and finding.check_id is CheckId.SECRETS
            ):
                has_critical_secret = True

        for key, points in path_points.items():
            points_by_dimension[Dimension.PORTABILITY] += min(
                points, path_caps[key]
            )

        dimensions = DimensionScores(
            docs=_dimension_score(points_by_dimension[Dimension.DOCS]),
            build=_dimension_score(points_by_dimension[Dimension.BUILD]),
            portability=_dimension_score(
                points_by_dimension[Dimension.PORTABILITY]
            ),
            security=_dimension_score(
                points_by_dimension[Dimension.SECURITY]
            ),
        )
        total = round(
            0.20 * dimensions.docs
            + 0.30 * dimensions.build
            + 0.20 * dimensions.portability
            + 0.30 * dimensions.security
        )
        capped = has_critical_secret
        if capped:
            total = min(total, _CRITICAL_TOTAL_CAP)

        scores = ScoreBreakdown(
            total=total,
            grade=grade_for(total),
            dimensions=dimensions,
            deductions=deductions,
            capped=capped,
            policy_version=POLICY_VERSION,
        )
        return ScoreResult(findings=scored_findings, scores=scores)
