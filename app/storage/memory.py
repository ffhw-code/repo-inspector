"""Thread-safe in-memory report repository for V1."""

import threading

from app.core.schemas import Report


class MemoryReportRepository:
    def __init__(self) -> None:
        self._reports: dict[str, Report] = {}
        self._lock = threading.Lock()

    def save(self, report: Report) -> None:
        with self._lock:
            self._reports[report.report_id] = report.model_copy(deep=True)

    def get(self, report_id: str) -> Report | None:
        with self._lock:
            report = self._reports.get(report_id)
            if report is None:
                return None
            return report.model_copy(deep=True)

    def delete(self, report_id: str) -> bool:
        with self._lock:
            return self._reports.pop(report_id, None) is not None

    def list_by_repo(
        self, owner: str, name: str, limit: int = 50
    ) -> list[dict]:
        with self._lock:
            matches = [
                report
                for report in self._reports.values()
                if report.repo.owner == owner and report.repo.name == name
            ]
        matches.sort(
            key=lambda report: (report.analyzed_at, report.report_id),
            reverse=True,
        )
        return [
            {
                "report_id": report.report_id,
                "commit": report.base_commit.short_sha,
                "analyzed_at": report.analyzed_at.isoformat(),
                "total": report.scores.total,
                "grade": report.scores.grade.value,
                "platform": report.target_platform.value,
            }
            for report in matches[:limit]
        ]
