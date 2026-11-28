"""In-memory background job runner for V1 analysis tasks."""

import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

from app.config import settings as default_settings
from app.core.errors import RepoError
from app.core.pipeline import analyze
from app.core.schemas import (
    JobError,
    JobState,
    TargetPlatform,
)
from app.core.security import parse_repo_url
from app.storage.base import ReportRepository
from app.storage.memory import MemoryReportRepository

JOB_WORKERS = default_settings.job_workers
ANALYSIS_TIMEOUT_SECONDS = default_settings.analysis_timeout_seconds

_TIMEOUT_MESSAGE = "分析超时"
_TIMEOUT_HINT = "请稍后重试，或换一个更小的仓库"
_INTERNAL_MESSAGE = "分析过程中发生未预期错误"
_INTERNAL_HINT = "请稍后重试或反馈问题"


class _JobTimedOut(Exception):
    """Internal marker; never exposed to callers."""


def _as_platform(value: TargetPlatform | str) -> TargetPlatform:
    if isinstance(value, TargetPlatform):
        platform = value
    else:
        try:
            platform = TargetPlatform(value)
        except (TypeError, ValueError) as exc:
            raise RepoError(
                "UNSUPPORTED_PLATFORM",
                "V1 仅支持 Linux/CI 平台评分",
                "使用默认平台，或等待平台矩阵版本",
            ) from exc
    if platform is not TargetPlatform.LINUX_CI:
        raise RepoError(
            "UNSUPPORTED_PLATFORM",
            "V1 仅支持 Linux/CI 平台评分",
            "使用默认平台，或等待平台矩阵版本",
        )
    return platform


class JobRunner:
    """Run analysis jobs on a small thread pool with bounded state."""

    def __init__(
        self,
        source=None,
        repository: ReportRepository | None = None,
        max_workers: int = JOB_WORKERS,
        analysis_timeout: float = ANALYSIS_TIMEOUT_SECONDS,
    ) -> None:
        self._source = source
        self.repository = (
            repository if repository is not None else MemoryReportRepository()
        )
        self.repo = self.repository
        self._executor = ThreadPoolExecutor(
            max_workers=max_workers,
            thread_name_prefix="repo-inspector",
        )
        self._jobs: dict[str, JobState] = {}
        self._timers: dict[str, threading.Timer] = {}
        self._lock = threading.Lock()
        self._analysis_timeout = float(analysis_timeout)

    def submit(self, url: str, target_platform: TargetPlatform) -> str:
        parse_repo_url(url)
        platform = _as_platform(target_platform)
        job_id = uuid.uuid4().hex
        state = JobState(
            job_id=job_id,
            status="queued",
            phase="validating",
            progress=0.0,
        )
        with self._lock:
            self._jobs[job_id] = state
        try:
            self._executor.submit(self._run, job_id, url, platform)
        except Exception:
            self._mark_failed(
                job_id,
                JobError(
                    code="INTERNAL_ERROR",
                    message=_INTERNAL_MESSAGE,
                    hint=_INTERNAL_HINT,
                ),
            )
        return job_id

    def get(self, job_id: str) -> JobState | None:
        with self._lock:
            state = self._jobs.get(job_id)
            if state is None:
                return None
            return state.model_copy(deep=True)

    def _update(
        self,
        job_id: str,
        *,
        status: str | None = None,
        phase: str | None = None,
        progress: float | None = None,
        report_id: str | None = None,
        error: JobError | None = None,
    ) -> bool:
        with self._lock:
            state = self._jobs.get(job_id)
            if state is None or state.status in ("succeeded", "failed"):
                return False
            update: dict = {}
            if status is not None:
                update["status"] = status
            if phase is not None:
                update["phase"] = phase
            if progress is not None:
                update["progress"] = max(0.0, min(100.0, float(progress)))
            if report_id is not None:
                update["report_id"] = report_id
            if error is not None:
                update["error"] = error
            if not update:
                return True
            self._jobs[job_id] = state.model_copy(deep=True, update=update)
            return True

    def _mark_failed(self, job_id: str, error: JobError) -> bool:
        with self._lock:
            state = self._jobs.get(job_id)
            if state is None or state.status in ("succeeded", "failed"):
                return False
            self._jobs[job_id] = state.model_copy(
                deep=True,
                update={"status": "failed", "error": error},
            )
        return True

    def _mark_succeeded(self, job_id: str, report_id: str) -> bool:
        with self._lock:
            state = self._jobs.get(job_id)
            if state is None or state.status != "running":
                return False
            self._jobs[job_id] = state.model_copy(
                deep=True,
                update={
                    "status": "succeeded",
                    "phase": "done",
                    "progress": 100.0,
                    "report_id": report_id,
                    "error": None,
                },
            )
            return True

    def _on_timeout(self, job_id: str) -> None:
        self._mark_failed(
            job_id,
            JobError(
                code="ANALYSIS_TIMEOUT",
                message=_TIMEOUT_MESSAGE,
                hint=_TIMEOUT_HINT,
            ),
        )

    def _run(self, job_id: str, url: str, platform: TargetPlatform) -> None:
        started = time.monotonic()
        deadline = started + self._analysis_timeout
        if not self._update(
            job_id,
            status="running",
            phase="validating",
            progress=5.0,
        ):
            return

        timer = threading.Timer(
            self._analysis_timeout, self._on_timeout, args=(job_id,)
        )
        timer.daemon = True
        with self._lock:
            self._timers[job_id] = timer
        timer.start()

        def on_phase(phase: str, progress: float) -> None:
            if time.monotonic() > deadline:
                raise _JobTimedOut()
            if not self._update(
                job_id,
                status="running",
                phase=phase,
                progress=progress,
            ):
                raise _JobTimedOut()

        try:
            report = analyze(
                url,
                source=self._source,
                repository=self.repository,
                on_phase=on_phase,
            )
            self._mark_succeeded(job_id, report.report_id)
        except _JobTimedOut:
            self._on_timeout(job_id)
        except RepoError as exc:
            self._mark_failed(
                job_id,
                JobError(
                    code=exc.code,
                    message=exc.message,
                    hint=exc.hint,
                ),
            )
        except Exception:
            self._mark_failed(
                job_id,
                JobError(
                    code="INTERNAL_ERROR",
                    message=_INTERNAL_MESSAGE,
                    hint=_INTERNAL_HINT,
                ),
            )
        finally:
            timer.cancel()
            with self._lock:
                self._timers.pop(job_id, None)
