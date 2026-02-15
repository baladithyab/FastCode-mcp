"""FastCode MCP Server — exposes FastCode capabilities as MCP tools."""

from __future__ import annotations

import json
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from mcp.server.fastmcp import FastMCP

from fastcode_mcp.client import FastCodeClient
from fastcode_mcp.config import load_settings
from fastcode_mcp.errors import FastCodeError
from fastcode_mcp.local_client import LocalFastCodeClient

logger = logging.getLogger(__name__)

# ── Lifespan ───────────────────────────────────────────────────────


@asynccontextmanager
async def lifespan(server: FastMCP) -> AsyncIterator[dict[str, Any]]:
    """Manage the client lifecycle — local or remote mode."""
    settings = load_settings()
    
    if settings.mode == "local":
        client = LocalFastCodeClient(settings)
        await client.start()
        logger.info(
            "FastCode MCP server started — LOCAL mode (embedded engine)"
        )
    else:
        client = FastCodeClient(settings)
        await client.start()
        logger.info(
            "FastCode MCP server started — REMOTE mode (API: %s)",
            settings.fastcode_api_url,
        )
    
    try:
        yield {"client": client}
    finally:
        await client.stop()
        logger.info("FastCode MCP server stopped")


mcp = FastMCP(
    "FastCode",
    instructions=(
        "Repository-level code understanding for AI coding agents. "
        "Load, index, and query codebases with semantic search, "
        "code graph navigation, and intelligent retrieval."
    ),
    lifespan=lifespan,
)


# ── Helpers ────────────────────────────────────────────────────────


def _get_client(ctx) -> FastCodeClient | LocalFastCodeClient:
    """Extract the client from the MCP context."""
    return ctx.request_context.lifespan_context["client"]


def _format_json(data: Any, indent: int = 2) -> str:
    """Format data as indented JSON string."""
    return json.dumps(data, indent=indent, default=str)


# ── Repository Management Tools ───────────────────────────────────


@mcp.tool()
async def fastcode_load_repo(
    ctx,
    source: str,
    is_url: bool = True,
    force: bool = False,
) -> str:
    """Load and index a repository for code analysis.

    This is typically the first step — provide a Git URL or local path
    to a repository, and FastCode will clone/load it, parse the code,
    build semantic indexes and code graphs.

    Args:
        source: Git repository URL (e.g., "https://github.com/user/repo")
                or absolute local path (e.g., "/home/user/projects/myrepo").
        is_url: True if source is a URL, False if it's a local path.
        force: If True, re-index even if a cached index exists.

    Returns:
        Summary of the loaded and indexed repository.
    """
    try:
        client = _get_client(ctx)
        result = await client.load_and_index(source, is_url=is_url, force=force)

        parts = ["✅ Repository loaded and indexed successfully!"]
        if isinstance(result, dict):
            if "repository" in result:
                parts.append(f"📁 Repository: {result['repository']}")
            if "files" in result:
                parts.append(f"📄 Files: {result['files']}")
            if "elements" in result:
                parts.append(f"🧩 Code elements: {result['elements']}")
            if "languages" in result:
                parts.append(f"🔤 Languages: {result['languages']}")
            # Include any other info
            for key, value in result.items():
                if key not in ("repository", "files", "elements", "languages"):
                    parts.append(f"  {key}: {value}")
        else:
            parts.append(_format_json(result))

        return "\n".join(parts)
    except FastCodeError as exc:
        return exc.format_for_agent()


@mcp.tool()
async def fastcode_load_cwd(
    ctx,
    path: str,
    force: bool = False,
) -> str:
    """Load and index a local directory as a repository.

    Convenience tool for indexing the current working directory or any
    local project folder. Equivalent to fastcode_load_repo with is_url=False.

    Args:
        path: Absolute path to the local directory to index
              (e.g., "/home/user/projects/myrepo").
        force: If True, re-index even if a cached index exists.

    Returns:
        Summary of the loaded and indexed repository.
    """
    try:
        client = _get_client(ctx)
        result = await client.load_and_index(path, is_url=False, force=force)

        parts = ["✅ Local repository loaded and indexed successfully!"]
        if isinstance(result, dict):
            if "repository" in result:
                parts.append(f"📁 Repository: {result['repository']}")
            if "files" in result:
                parts.append(f"📄 Files: {result['files']}")
            if "elements" in result:
                parts.append(f"🧩 Code elements: {result['elements']}")
            if "languages" in result:
                parts.append(f"🔤 Languages: {result['languages']}")
            for key, value in result.items():
                if key not in ("repository", "files", "elements", "languages"):
                    parts.append(f"  {key}: {value}")
        else:
            parts.append(_format_json(result))

        return "\n".join(parts)
    except FastCodeError as exc:
        return exc.format_for_agent()


@mcp.tool()
async def fastcode_load_from_cache(
    ctx,
    repo_names: list[str],
) -> str:
    """Load previously indexed repositories from disk cache.

    Use this to quickly reload repositories that were indexed in a
    previous session without re-indexing them.

    Args:
        repo_names: List of repository names to load from cache.

    Returns:
        Status of the loaded repositories.
    """
    try:
        client = _get_client(ctx)
        result = await client.load_repos_from_cache(repo_names)
        parts = ["✅ Repositories loaded from cache!"]
        parts.append(_format_json(result))
        return "\n".join(parts)
    except FastCodeError as exc:
        return exc.format_for_agent()


@mcp.tool()
async def fastcode_list_repos(ctx) -> str:
    """List all available and currently loaded repositories.

    Shows repositories that are indexed on disk (available) and
    those currently loaded in memory (active).

    Returns:
        List of repositories with their status and details.
    """
    try:
        client = _get_client(ctx)
        result = await client.list_repositories()

        parts = ["📚 Repositories:"]
        if isinstance(result, dict):
            if "loaded" in result:
                loaded = result["loaded"]
                parts.append(f"\n🟢 Loaded ({len(loaded) if isinstance(loaded, list) else 'N/A'}):")
                if isinstance(loaded, list):
                    for repo in loaded:
                        if isinstance(repo, dict):
                            name = repo.get("name", repo.get("repository", "unknown"))
                            elements = repo.get("elements", "?")
                            parts.append(f"  • {name} ({elements} elements)")
                        else:
                            parts.append(f"  • {repo}")
                else:
                    parts.append(f"  {loaded}")

            if "available" in result:
                available = result["available"]
                parts.append(f"\n💾 Available on disk ({len(available) if isinstance(available, list) else 'N/A'}):")
                if isinstance(available, list):
                    for repo in available:
                        if isinstance(repo, dict):
                            name = repo.get("name", repo.get("repository", "unknown"))
                            parts.append(f"  • {name}")
                        else:
                            parts.append(f"  • {repo}")
                else:
                    parts.append(f"  {available}")
        else:
            parts.append(_format_json(result))

        return "\n".join(parts)
    except FastCodeError as exc:
        return exc.format_for_agent()


@mcp.tool()
async def fastcode_status(ctx, full_scan: bool = False) -> str:
    """Get the current status of the FastCode system.

    Shows whether repositories are loaded, indexed, and system health.

    Args:
        full_scan: If True, forces a fresh scan of available repositories.

    Returns:
        System status information.
    """
    try:
        client = _get_client(ctx)
        result = await client.get_status(full_scan=full_scan)

        parts = ["📊 FastCode Status:"]
        if isinstance(result, dict):
            for key, value in result.items():
                if isinstance(value, (dict, list)):
                    parts.append(f"\n{key}:")
                    parts.append(f"  {_format_json(value)}")
                else:
                    parts.append(f"  {key}: {value}")
        else:
            parts.append(_format_json(result))

        return "\n".join(parts)
    except FastCodeError as exc:
        return exc.format_for_agent()


@mcp.tool()
async def fastcode_repo_summary(ctx) -> str:
    """Get a detailed summary of the currently loaded repository.

    Provides statistics about the indexed codebase including file counts,
    code elements, languages, and structural information.

    Returns:
        Detailed repository summary and statistics.
    """
    try:
        client = _get_client(ctx)
        result = await client.get_summary()

        parts = ["📈 Repository Summary:"]
        parts.append(_format_json(result))
        return "\n".join(parts)
    except FastCodeError as exc:
        return exc.format_for_agent()


@mcp.tool()
async def fastcode_delete_repos(
    ctx,
    repo_names: list[str],
    delete_source: bool = False,
) -> str:
    """Delete repositories and their indexes.

    Removes the index data for specified repositories. Optionally also
    deletes the source code from disk.

    Args:
        repo_names: List of repository names to delete.
        delete_source: If True, also delete the cloned source code.

    Returns:
        Confirmation of deletion.
    """
    try:
        client = _get_client(ctx)
        result = await client.delete_repos(repo_names, delete_source=delete_source)
        parts = [f"🗑️ Deleted {len(repo_names)} repository(ies)"]
        parts.append(_format_json(result))
        return "\n".join(parts)
    except FastCodeError as exc:
        return exc.format_for_agent()


@mcp.tool()
async def fastcode_unload_repo(ctx) -> str:
    """Unload the currently loaded repository from memory.

    Frees memory by unloading the repository without deleting its
    index from disk. The repo can be quickly reloaded later.

    Returns:
        Confirmation of unload.
    """
    try:
        client = _get_client(ctx)
        result = await client.unload_repository()
        parts = ["✅ Repository unloaded from memory"]
        parts.append(_format_json(result))
        return "\n".join(parts)
    except FastCodeError as exc:
        return exc.format_for_agent()


# ── Query Tools ────────────────────────────────────────────────────


@mcp.tool()
async def fastcode_query(
    ctx,
    question: str,
    multi_turn: bool = True,
    session_id: str | None = None,
    repo_filter: list[str] | None = None,
) -> str:
    """Ask a natural language question about the indexed codebase.

    Uses FastCode's semantic search, code graph navigation, and
    intelligent retrieval to find relevant code and generate an answer.
    Supports multi-turn conversations for follow-up questions.

    Args:
        question: Natural language question about the code
                  (e.g., "How does the authentication middleware work?").
        multi_turn: Enable multi-turn conversation (default True).
                    When True, follow-up questions maintain context.
        session_id: Session ID for continuing a conversation.
                    If None and multi_turn is True, a new session is created.
        repo_filter: Optional list of repo names to search within
                     (for multi-repo setups).

    Returns:
        Answer with source references and token usage statistics.
    """
    try:
        client = _get_client(ctx)
        result = await client.query(
            question,
            multi_turn=multi_turn,
            session_id=session_id,
            repo_filter=repo_filter,
        )

        parts = []

        # Main answer
        if isinstance(result, dict):
            answer = result.get("answer", "")
            if answer:
                parts.append(answer)

            # Sources
            sources = result.get("sources", [])
            if sources:
                parts.append("\n📎 Sources:")
                for src in sources[:10]:  # Limit to 10 sources
                    if isinstance(src, dict):
                        file_path = src.get("file", src.get("path", "unknown"))
                        element = src.get("element", src.get("name", ""))
                        line = src.get("line", "")
                        loc = f"{file_path}"
                        if element:
                            loc += f" → {element}"
                        if line:
                            loc += f" (line {line})"
                        parts.append(f"  • {loc}")
                    else:
                        parts.append(f"  • {src}")

            # Token usage
            prompt_tokens = result.get("prompt_tokens")
            completion_tokens = result.get("completion_tokens")
            total_tokens = result.get("total_tokens")
            if total_tokens:
                parts.append(
                    f"\n📊 Tokens: {total_tokens} total"
                    f" ({prompt_tokens or '?'} prompt"
                    f" + {completion_tokens or '?'} completion)"
                )

            # Session info
            sid = result.get("session_id")
            if sid:
                parts.append(f"🔗 Session: {sid}")
        else:
            parts.append(str(result))

        return "\n".join(parts)
    except FastCodeError as exc:
        return exc.format_for_agent()


# ── Session Tools ──────────────────────────────────────────────────


@mcp.tool()
async def fastcode_session_new(
    ctx,
    clear_session_id: str | None = None,
) -> str:
    """Create a new conversation session.

    Sessions enable multi-turn conversations where follow-up questions
    maintain context from previous exchanges.

    Args:
        clear_session_id: Optional session ID to clear before creating
                          the new one.

    Returns:
        New session ID.
    """
    try:
        client = _get_client(ctx)
        result = await client.create_session(clear_session_id=clear_session_id)

        if isinstance(result, dict):
            sid = result.get("session_id", result)
            return f"✅ New session created: {sid}"
        return f"✅ New session created: {result}"
    except FastCodeError as exc:
        return exc.format_for_agent()


@mcp.tool()
async def fastcode_session_list(ctx) -> str:
    """List all active conversation sessions.

    Returns:
        List of sessions with their IDs, titles, and turn counts.
    """
    try:
        client = _get_client(ctx)
        result = await client.list_sessions()

        parts = ["💬 Sessions:"]
        if isinstance(result, dict):
            sessions = result.get("sessions", result)
            if isinstance(sessions, list):
                if not sessions:
                    parts.append("  No active sessions")
                for session in sessions:
                    if isinstance(session, dict):
                        sid = session.get("session_id", "?")
                        title = session.get("title", "Untitled")
                        turns = session.get("turns", "?")
                        parts.append(f"  • [{sid}] {title} ({turns} turns)")
                    else:
                        parts.append(f"  • {session}")
            else:
                parts.append(_format_json(sessions))
        else:
            parts.append(_format_json(result))

        return "\n".join(parts)
    except FastCodeError as exc:
        return exc.format_for_agent()


@mcp.tool()
async def fastcode_session_history(
    ctx,
    session_id: str,
) -> str:
    """Get the full dialogue history for a conversation session.

    Args:
        session_id: The session ID to retrieve history for.

    Returns:
        Full conversation history with questions and answers.
    """
    try:
        client = _get_client(ctx)
        result = await client.get_session_history(session_id)

        parts = [f"💬 Session History ({session_id}):"]
        if isinstance(result, dict):
            history = result.get("history", result.get("dialogue", []))
            if isinstance(history, list):
                for i, turn in enumerate(history, 1):
                    if isinstance(turn, dict):
                        q = turn.get("question", turn.get("query", ""))
                        a = turn.get("answer", turn.get("response", ""))
                        parts.append(f"\n--- Turn {i} ---")
                        parts.append(f"Q: {q}")
                        parts.append(f"A: {a[:500]}{'...' if len(str(a)) > 500 else ''}")
                    else:
                        parts.append(f"  {turn}")
            else:
                parts.append(_format_json(history))
        else:
            parts.append(_format_json(result))

        return "\n".join(parts)
    except FastCodeError as exc:
        return exc.format_for_agent()


@mcp.tool()
async def fastcode_session_delete(
    ctx,
    session_id: str,
) -> str:
    """Delete a conversation session.

    Args:
        session_id: The session ID to delete.

    Returns:
        Confirmation of deletion.
    """
    try:
        client = _get_client(ctx)
        await client.delete_session(session_id)
        return f"✅ Session {session_id} deleted"
    except FastCodeError as exc:
        return exc.format_for_agent()


# ── Cache Tools ────────────────────────────────────────────────────


@mcp.tool()
async def fastcode_cache_clear(ctx) -> str:
    """Clear the FastCode query and embedding cache.

    Useful when you want to force fresh results or free disk space.

    Returns:
        Confirmation of cache clear.
    """
    try:
        client = _get_client(ctx)
        result = await client.clear_cache()
        return f"✅ Cache cleared\n{_format_json(result)}"
    except FastCodeError as exc:
        return exc.format_for_agent()


@mcp.tool()
async def fastcode_cache_stats(ctx) -> str:
    """Get cache hit/miss statistics.

    Returns:
        Cache performance statistics.
    """
    try:
        client = _get_client(ctx)
        result = await client.get_cache_stats()

        parts = ["📊 Cache Statistics:"]
        if isinstance(result, dict):
            for key, value in result.items():
                parts.append(f"  {key}: {value}")
        else:
            parts.append(_format_json(result))

        return "\n".join(parts)
    except FastCodeError as exc:
        return exc.format_for_agent()


# ── Entry Point ────────────────────────────────────────────────────


def main() -> None:
    """Run the FastCode MCP server (stdio transport)."""
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
