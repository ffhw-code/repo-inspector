"""Report repository protocol shared by in-memory and future backends."""

from typing import Protocol

from app.core.schemas import Report


class ReportRepository(Protocol):
    def save(self, report: Report) -> None: ...

    def get(self, report_id: str) -> Report | None: ...

    def list_by_repo(
        self, owner: str, name: str, limit: int = 50
    ) -> list[dict]: ...
