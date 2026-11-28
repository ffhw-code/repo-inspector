"""User-facing repository errors.

Codes follow docs/DESIGN.md 1.5. Messages and hints must stay readable and
must never embed stack traces, internal paths or credentials.
"""


class RepoError(Exception):
    def __init__(self, code: str, message: str, hint: str | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.hint = hint

    def __str__(self) -> str:
        return self.message
