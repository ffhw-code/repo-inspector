from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

ANALYZER_VERSION = "1.0.0"


class Settings(BaseSettings):
    """Runtime configuration loaded from environment variables / .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # GitHub
    github_token: str | None = None

    # Repository / archive limits (MB)
    max_repo_mb: int = 100
    max_tarball_mb: int = 80
    max_uncompressed_mb: int = 200
    max_read_chunk_mb: int = 8
    max_files: int = 20_000
    max_file_mb: int = 1
    max_text_total_mb: int = 50

    # Scan budgets
    max_line_length: int = 4096
    max_matches_per_file: int = 200
    scan_timeout_seconds: int = 30
    analysis_timeout_seconds: int = 180

    # Jobs / HTTP
    job_workers: int = 2
    http_timeout_seconds: int = 30
    download_timeout_seconds: int = 120

    # Source selection (V1.1)
    repo_source: Literal["tarball", "api", "auto"] = "tarball"
    max_api_files: int = 800

    # Persistence (V1.1)
    database_path: str = "data/repo.db"

    # AI (V1.2, optional)
    ai_enabled: bool = False
    deepseek_api_key: str | None = None
    deepseek_base_url: str = "https://api.deepseek.com"
    deepseek_model: str = "deepseek-chat"
    ai_timeout_seconds: int = 60
    ai_max_input_chars: int = 8000

    @property
    def max_repo_bytes(self) -> int:
        return self.max_repo_mb * 1024 * 1024

    @property
    def max_tarball_bytes(self) -> int:
        return self.max_tarball_mb * 1024 * 1024

    @property
    def max_uncompressed_bytes(self) -> int:
        return self.max_uncompressed_mb * 1024 * 1024

    @property
    def max_read_chunk_bytes(self) -> int:
        return self.max_read_chunk_mb * 1024 * 1024

    @property
    def max_file_bytes(self) -> int:
        return self.max_file_mb * 1024 * 1024

    @property
    def max_text_total_bytes(self) -> int:
        return self.max_text_total_mb * 1024 * 1024


settings = Settings()
