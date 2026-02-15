"""Error types for the FastCode MCP server."""

from __future__ import annotations


class FastCodeError(Exception):
    """Base error for FastCode MCP operations."""

    def __init__(self, message: str, *, suggestion: str | None = None) -> None:
        self.message = message
        self.suggestion = suggestion
        super().__init__(message)

    def format_for_agent(self) -> str:
        """Format the error as a helpful message for the AI agent."""
        parts = [f"❌ FastCode Error: {self.message}"]
        if self.suggestion:
            parts.append(f"💡 Suggestion: {self.suggestion}")
        return "\n".join(parts)


class ConnectionError(FastCodeError):
    """FastCode API is unreachable."""

    def __init__(self, url: str) -> None:
        super().__init__(
            f"Cannot connect to FastCode API at {url}",
            suggestion=(
                "Ensure the FastCode API server is running. "
                "Start it with: cd reference/FastCode && python api.py\n"
                "Or set FASTCODE_API_URL to point to a running instance."
            ),
        )


class APIError(FastCodeError):
    """FastCode API returned an error response."""

    def __init__(self, status_code: int, detail: str) -> None:
        self.status_code = status_code
        super().__init__(
            f"FastCode API returned HTTP {status_code}: {detail}",
            suggestion=(
                "Check the FastCode API logs for more details."
                if status_code >= 500
                else None
            ),
        )


class TimeoutError(FastCodeError):
    """FastCode API request timed out."""

    def __init__(self, operation: str, timeout: float) -> None:
        super().__init__(
            f"Operation '{operation}' timed out after {timeout:.0f}s",
            suggestion=(
                "The operation may still be running on the FastCode server. "
                "Try increasing the timeout via environment variables "
                "(e.g., FASTCODE_TIMEOUT_LOAD=3600)."
            ),
        )
