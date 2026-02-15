"""Local FastCode client — embeds the FastCode engine directly (no API server)."""

from __future__ import annotations

import asyncio
import logging
import os
import sys
import uuid
from pathlib import Path
from typing import Any

from fastcode_mcp.config import Settings
from fastcode_mcp import errors

logger = logging.getLogger(__name__)


def _find_fastcode_path(settings: Settings) -> str:
    """Find the FastCode source directory.
    
    Search order:
    1. FASTCODE_PATH env var (explicit)
    2. reference/FastCode/ in the project (submodule)
    3. Anywhere on sys.path (already installed)
    """
    # Option 1: Explicit path
    if settings.fastcode_path:
        path = Path(settings.fastcode_path)
        if (path / "fastcode" / "__init__.py").exists():
            return str(path)
        raise errors.FastCodeError(
            f"FASTCODE_PATH={settings.fastcode_path} does not contain a 'fastcode' package",
            suggestion="Ensure FASTCODE_PATH points to the FastCode repository root directory.",
        )

    # Option 2: Submodule at reference/FastCode/
    # Check relative to this file, then CWD
    candidates = [
        Path(__file__).parent.parent.parent / "reference" / "FastCode",
        Path.cwd() / "reference" / "FastCode",
    ]
    for candidate in candidates:
        if (candidate / "fastcode" / "__init__.py").exists():
            return str(candidate.resolve())

    # Option 3: Already importable
    try:
        import fastcode  # noqa: F401
        return ""  # No path manipulation needed
    except ImportError:
        pass

    raise errors.FastCodeError(
        "Cannot find FastCode. Not installed and not found in reference/FastCode/",
        suggestion=(
            "Either:\n"
            "  1. Clone with submodules: git clone --recurse-submodules <repo>\n"
            "  2. Set FASTCODE_PATH=/path/to/FastCode\n"
            "  3. Install FastCode: pip install -e reference/FastCode\n"
            "  4. Use remote mode: FASTCODE_MODE=remote"
        ),
    )


class LocalFastCodeClient:
    """Client that embeds FastCode engine directly — no API server needed.
    
    Provides the same interface as FastCodeClient (remote HTTP client)
    so the MCP tools work identically in both modes.
    """

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._fc: Any = None  # FastCode instance (lazy init)
        self._fastcode_path: str = ""

    async def start(self) -> None:
        """Initialize the embedded FastCode engine."""
        # Find and add FastCode to path
        self._fastcode_path = _find_fastcode_path(self._settings)
        if self._fastcode_path and self._fastcode_path not in sys.path:
            sys.path.insert(0, self._fastcode_path)
            logger.info("Added FastCode to sys.path: %s", self._fastcode_path)

        # Import and initialize FastCode in a thread (it's heavy — loads ML model)
        def _init_fastcode() -> Any:
            from fastcode import FastCode  # noqa: F811

            config_path = self._settings.fastcode_config_path or None
            fc = FastCode(config_path=config_path)
            return fc

        try:
            self._fc = await asyncio.to_thread(_init_fastcode)
            logger.info("FastCode engine initialized (local mode)")
        except ImportError as exc:
            raise errors.FastCodeError(
                f"Failed to import FastCode: {exc}",
                suggestion=(
                    "Install FastCode dependencies:\n"
                    "  pip install -r reference/FastCode/requirements.txt\n"
                    "Or use remote mode: FASTCODE_MODE=remote"
                ),
            )
        except Exception as exc:
            raise errors.FastCodeError(
                f"Failed to initialize FastCode engine: {exc}",
                suggestion="Check the FastCode logs for details.",
            )

    async def stop(self) -> None:
        """Cleanup the FastCode engine."""
        if self._fc:
            try:
                await asyncio.to_thread(self._fc.cleanup)
            except Exception:
                pass
            self._fc = None

    def _ensure_engine(self) -> Any:
        """Ensure the FastCode engine is initialized."""
        if not self._fc:
            raise errors.FastCodeError(
                "FastCode engine not initialized",
                suggestion="The server may still be starting up. Try again in a moment.",
            )
        return self._fc

    # ── Repository Management ──────────────────────────────────────

    async def load_and_index(
        self, source: str, *, is_url: bool = True, force: bool = False
    ) -> dict[str, Any]:
        """Load and index a repository."""
        fc = self._ensure_engine()

        def _do() -> dict[str, Any]:
            fc.load_repository(source, is_url=is_url)
            fc.index_repository(force=force)

            # Build a response dict similar to the API
            stats = {}
            try:
                stats = fc.get_repository_stats()
            except Exception:
                pass

            return {
                "status": "success",
                "repository": source,
                "message": "Repository loaded and indexed successfully",
                **stats,
            }

        return await asyncio.to_thread(_do)

    async def load_repos_from_cache(self, repo_names: list[str]) -> dict[str, Any]:
        """Load previously indexed repositories from disk cache."""
        fc = self._ensure_engine()

        def _do() -> dict[str, Any]:
            try:
                fc._load_multi_repo_cache(repo_names=repo_names)
                return {
                    "status": "success",
                    "loaded": repo_names,
                    "message": f"Loaded {len(repo_names)} repository(ies) from cache",
                }
            except Exception as exc:
                return {"status": "error", "message": str(exc)}

        return await asyncio.to_thread(_do)

    async def list_repositories(self) -> dict[str, Any]:
        """List available and loaded repositories."""
        fc = self._ensure_engine()

        def _do() -> dict[str, Any]:
            try:
                repos = fc.list_repositories()
                loaded = []
                if fc.repo_loaded:
                    try:
                        stats = fc.get_repository_stats()
                        loaded = [stats] if isinstance(stats, dict) else stats
                    except Exception:
                        loaded = [{"name": "current", "status": "loaded"}]
                return {"available": repos, "loaded": loaded}
            except Exception as exc:
                return {"available": [], "loaded": [], "error": str(exc)}

        return await asyncio.to_thread(_do)

    async def get_status(self, *, full_scan: bool = False) -> dict[str, Any]:
        """Get system status."""
        fc = self._ensure_engine()

        def _do() -> dict[str, Any]:
            return {
                "mode": "local",
                "engine": "embedded",
                "repo_loaded": getattr(fc, "repo_loaded", False),
                "repo_indexed": getattr(fc, "repo_indexed", False),
                "config": {
                    "repo_root": fc.config.get("repo_root", "unknown"),
                    "embedding_model": fc.config.get("embedding", {}).get("model", "unknown"),
                    "generation_model": os.environ.get("MODEL", "unknown"),
                },
            }

        return await asyncio.to_thread(_do)

    async def get_summary(self) -> dict[str, Any]:
        """Get repository summary statistics."""
        fc = self._ensure_engine()

        def _do() -> dict[str, Any]:
            try:
                return fc.get_repository_stats()
            except Exception as exc:
                return {"error": str(exc)}

        return await asyncio.to_thread(_do)

    async def delete_repos(
        self, repo_names: list[str], *, delete_source: bool = False
    ) -> dict[str, Any]:
        """Delete repositories and their indexes."""
        fc = self._ensure_engine()

        def _do() -> dict[str, Any]:
            results = {}
            for name in repo_names:
                try:
                    fc.remove_repository(name, delete_source=delete_source)
                    results[name] = "deleted"
                except Exception as exc:
                    results[name] = f"error: {exc}"
            return {"status": "success", "results": results}

        return await asyncio.to_thread(_do)

    async def unload_repository(self) -> dict[str, Any]:
        """Unload the currently loaded repository from memory."""
        fc = self._ensure_engine()

        def _do() -> dict[str, Any]:
            fc.cleanup()
            return {"status": "success", "message": "Repository unloaded"}

        return await asyncio.to_thread(_do)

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
        fc = self._ensure_engine()

        def _do() -> dict[str, Any]:
            result = fc.query(
                question,
                filters=filters,
                repo_filter=repo_filter,
                session_id=session_id,
                enable_multi_turn=multi_turn,
            )
            return result

        return await asyncio.to_thread(_do)

    # ── Sessions ───────────────────────────────────────────────────

    async def create_session(
        self, *, clear_session_id: str | None = None
    ) -> dict[str, Any]:
        """Create a new conversation session."""
        fc = self._ensure_engine()

        def _do() -> dict[str, Any]:
            if clear_session_id:
                try:
                    fc.delete_session(clear_session_id)
                except Exception:
                    pass
            new_id = str(uuid.uuid4())[:8]
            return {"session_id": new_id}

        return await asyncio.to_thread(_do)

    async def list_sessions(self) -> dict[str, Any]:
        """List all dialogue sessions."""
        fc = self._ensure_engine()

        def _do() -> dict[str, Any]:
            try:
                sessions = fc.list_sessions()
                return {"sessions": sessions}
            except Exception as exc:
                return {"sessions": [], "error": str(exc)}

        return await asyncio.to_thread(_do)

    async def get_session_history(self, session_id: str) -> dict[str, Any]:
        """Get full dialogue history for a session."""
        fc = self._ensure_engine()

        def _do() -> dict[str, Any]:
            history = fc.get_session_history(session_id)
            return {"session_id": session_id, "history": history}

        return await asyncio.to_thread(_do)

    async def delete_session(self, session_id: str) -> dict[str, Any]:
        """Delete a dialogue session."""
        fc = self._ensure_engine()

        def _do() -> dict[str, Any]:
            success = fc.delete_session(session_id)
            return {
                "session_id": session_id,
                "deleted": success,
            }

        return await asyncio.to_thread(_do)

    # ── Cache ──────────────────────────────────────────────────────

    async def clear_cache(self) -> dict[str, Any]:
        """Clear the query/embedding cache."""
        fc = self._ensure_engine()

        def _do() -> dict[str, Any]:
            try:
                if hasattr(fc, "cache_manager") and fc.cache_manager:
                    fc.cache_manager.clear()
                return {"status": "success", "message": "Cache cleared"}
            except Exception as exc:
                return {"status": "error", "message": str(exc)}

        return await asyncio.to_thread(_do)

    async def get_cache_stats(self) -> dict[str, Any]:
        """Get cache hit/miss statistics."""
        fc = self._ensure_engine()

        def _do() -> dict[str, Any]:
            try:
                if hasattr(fc, "cache_manager") and fc.cache_manager:
                    return fc.cache_manager.get_stats()
                return {"message": "Cache manager not available"}
            except Exception as exc:
                return {"error": str(exc)}

        return await asyncio.to_thread(_do)
