"""Async HTTP client for the FastCode REST API."""

from __future__ import annotations

import logging
from typing import Any

import httpx

from fastcode_mcp.config import Settings
from fastcode_mcp import errors

logger = logging.getLogger(__name__)


class FastCodeClient:
    """Async HTTP client that wraps the FastCode REST API."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._base_url = settings.fastcode_api_url.rstrip("/")
        self._client: httpx.AsyncClient | None = None

    async def start(self) -> None:
        """Initialize the HTTP client."""
        self._client = httpx.AsyncClient(
            base_url=self._base_url,
            headers={"Content-Type": "application/json"},
        )

    async def stop(self) -> None:
        """Close the HTTP client."""
        if self._client:
            await self._client.aclose()
            self._client = None

    async def _request(
        self,
        method: str,
        path: str,
        *,
        timeout: float | None = None,
        json: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
    ) -> Any:
        """Make an HTTP request to the FastCode API.

        Returns the parsed JSON response body.
        Raises appropriate FastCodeError subclasses on failure.
        """
        if not self._client:
            raise errors.ConnectionError(self._base_url)

        effective_timeout = timeout or self._settings.timeout_default

        try:
            response = await self._client.request(
                method,
                path,
                json=json,
                params=params,
                timeout=effective_timeout,
            )
            response.raise_for_status()
            return response.json()
        except httpx.ConnectError:
            raise errors.ConnectionError(self._base_url)
        except httpx.TimeoutException:
            raise errors.TimeoutError(f"{method} {path}", effective_timeout)
        except httpx.HTTPStatusError as exc:
            detail = ""
            try:
                body = exc.response.json()
                detail = body.get("detail", str(body))
            except Exception:
                detail = exc.response.text[:500]
            raise errors.APIError(exc.response.status_code, detail)

    # ── Repository Management ──────────────────────────────────────

    async def load_and_index(
        self, source: str, *, is_url: bool = True, force: bool = False
    ) -> dict[str, Any]:
        """Load and index a repository."""
        params = {"force": "true"} if force else None
        return await self._request(
            "POST",
            "/load-and-index",
            json={"source": source, "is_url": is_url},
            params=params,
            timeout=self._settings.timeout_load,
        )

    async def load_repos_from_cache(self, repo_names: list[str]) -> dict[str, Any]:
        """Load previously indexed repositories from disk cache."""
        return await self._request(
            "POST",
            "/load-repositories",
            json={"repo_names": repo_names},
            timeout=self._settings.timeout_load,
        )

    async def list_repositories(self) -> dict[str, Any]:
        """List available and loaded repositories."""
        return await self._request("GET", "/repositories")

    async def get_status(self, *, full_scan: bool = False) -> dict[str, Any]:
        """Get system status."""
        params = {"full_scan": "true"} if full_scan else None
        return await self._request("GET", "/status", params=params)

    async def get_summary(self) -> dict[str, Any]:
        """Get repository summary statistics."""
        return await self._request("GET", "/summary")

    async def delete_repos(
        self, repo_names: list[str], *, delete_source: bool = False
    ) -> dict[str, Any]:
        """Delete repositories and their indexes."""
        return await self._request(
            "POST",
            "/delete-repos",
            json={"repo_names": repo_names, "delete_source": delete_source},
        )

    async def unload_repository(self) -> dict[str, Any]:
        """Unload the currently loaded repository from memory."""
        return await self._request("DELETE", "/repository")

    # ── Query ──────────────────────────────────────────────────────

    async def query(
        self,
        question: str,
        *,
        multi_turn: bool = True,
        session_id: str | None = None,
        repo_filter: list[str] | None = None,
        filters: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Query the indexed codebase with a natural language question."""
        body: dict[str, Any] = {
            "question": question,
            "multi_turn": multi_turn,
        }
        if session_id:
            body["session_id"] = session_id
        if repo_filter:
            body["repo_filter"] = repo_filter
        if filters:
            body["filters"] = filters
        return await self._request(
            "POST",
            "/query",
            json=body,
            timeout=self._settings.timeout_query,
        )

    # ── Sessions ───────────────────────────────────────────────────

    async def create_session(
        self, *, clear_session_id: str | None = None
    ) -> dict[str, Any]:
        """Create a new conversation session."""
        body: dict[str, Any] = {}
        if clear_session_id:
            body["clear_session_id"] = clear_session_id
        return await self._request(
            "POST",
            "/new-session",
            json=body,
            timeout=self._settings.timeout_session,
        )

    async def list_sessions(self) -> dict[str, Any]:
        """List all dialogue sessions."""
        return await self._request(
            "GET", "/sessions", timeout=self._settings.timeout_session
        )

    async def get_session_history(self, session_id: str) -> dict[str, Any]:
        """Get full dialogue history for a session."""
        return await self._request(
            "GET",
            f"/session/{session_id}",
            timeout=self._settings.timeout_session,
        )

    async def delete_session(self, session_id: str) -> dict[str, Any]:
        """Delete a dialogue session."""
        return await self._request(
            "DELETE",
            f"/session/{session_id}",
            timeout=self._settings.timeout_session,
        )

    # ── Cache ──────────────────────────────────────────────────────

    async def clear_cache(self) -> dict[str, Any]:
        """Clear the query/embedding cache."""
        return await self._request("POST", "/clear-cache")

    async def get_cache_stats(self) -> dict[str, Any]:
        """Get cache hit/miss statistics."""
        return await self._request("GET", "/cache-stats")
