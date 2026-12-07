from typing import Optional


class AppException(Exception):
    def __init__(
        self, message: str, error_code: Optional[str], metadata: dict | None = None
    ):
        self.message = message
        self.error_code = error_code
        self.metadata = metadata or {}
        super().__init__(message)

    def __str__(self):
        return f"[{self.error_code}] {self.message} | Metadata: {self.metadata}"
