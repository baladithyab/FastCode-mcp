# FastCode MCP Server — Architecture Document

> **Package**: `fastcode-mcp`
> **Entry point**: `uvx fastcode-mcp`
> **Transport**: stdio (standard for coding-agent MCP servers)
> **SDK**: `mcp` (PyPI) — using `mcp.server.fastmcp.FastMCP`

---

## Table of Contents

1. [Overview](#1-overview)
2. [Package Structure](#2-package-structure)
3. [pyproject.toml Design](#3-pyprojecttoml-design)
4. [Server Design](#4-server-design)
5. [Tool Design](#5-tool-design)
6. [HTTP Client Design](#6-http-client-design)
7. [Configuration](#7-configuration)
8. [Error Handling Strategy](#8-error-handling-strategy)
9. [Example MCP Client Configurations](#9-example-mcp-client-configurations)
10. [Data Flow Diagram](#10-data-flow-diagram)

---

## 1. Overview

The FastCode MCP Server is a thin **bridge** between MCP-compatible coding agents (Kilo Code, Claude Desktop, Cline, etc.) and the FastCode REST API. It translates MCP tool calls into HTTP requests against a running FastCode API instance.

```
┌─────────────┐   stdio/MCP    ┌──────────────────┐   HTTP/REST   ┌──────────────┐
│ Coding Agent │ ◄────────────► │  fastcode-mcp    │ ────────────► │ FastCode API │
│ (Kilo Code)  │               │  (this package)   │               │ (port 8000)  │
└─────────────┘                └──────────────────┘               └──────────────┘
```

### Key Design Decisions

| Decision | Rationale |
|----------|-----------|
| **Thin HTTP bridge** (not embedding FastCode) | Keeps the MCP server lightweight; FastCode has heavy dependencies (PyTorch, FAISS, etc.) |
| **FastMCP** (not low-level Server) | Simplest API — decorator-based tool registration, auto docstring extraction |
| **Lifespan-managed httpx client** | Single `httpx.AsyncClient` shared across all tool calls; proper startup/shutdown |
| **CWD repo support** | Agents typically operate in a repo checkout — `fastcode_load_cwd` loads the current working directory |
| **src layout** | Best practice for Python packaging; avoids accidental imports from project root |

---

## 2. Package Structure

```
fastcode-mcp/
├── pyproject.toml              # Package metadata, deps, entry points
├── README.md                   # User-facing documentation
├── LICENSE                     # License file
├── docs/
│   └── ARCHITECTURE.md         # This file
├── src/
│   └── fastcode_mcp/
│       ├── __init__.py         # Package version, re-exports
│       ├── server.py           # FastMCP instance, tool registration, main()
│       ├── client.py           # FastCodeClient — async HTTP wrapper around FastCode API
│       ├── config.py           # Configuration from env vars with defaults
│       └── errors.py           # Custom exception types and error formatting
└── tests/
    ├── __init__.py
    ├── test_server.py          # Integration tests for MCP tools
    ├── test_client.py          # Unit tests for FastCodeClient
    └── test_config.py          # Config resolution tests
```

### File Responsibilities

| File | Purpose |
|------|---------|
| `server.py` | Creates `FastMCP` instance, registers all `@mcp.tool()` handlers, defines `main()` entry point |
| `client.py` | `FastCodeClient` class — all HTTP calls to FastCode API in one place, with typed return values |
| `config.py` | Reads `FASTCODE_API_URL` and other env vars, provides a typed `Settings` dataclass |
| `errors.py` | `FastCodeAPIError`, `FastCodeConnectionError`; formats errors into agent-friendly strings |

---

## 3. pyproject.toml Design

```toml
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "fastcode-mcp"
version = "0.1.0"
description = "MCP server for FastCode — repository-level code understanding"
readme = "README.md"
license = "MIT"
requires-python = ">=3.10"
authors = [
    { name = "FastCode Team" }
]
keywords = ["mcp", "fastcode", "code-understanding", "coding-agent"]
classifiers = [
    "Development Status :: 3 - Alpha",
    "Programming Language :: Python :: 3",
    "License :: OSI Approved :: MIT License",
]

dependencies = [
    "mcp[cli]>=1.0.0",
    "httpx>=0.27.0",
]

[project.scripts]
fastcode-mcp = "fastcode_mcp.server:main"

[tool.hatch.build.targets.wheel]
packages = ["src/fastcode_mcp"]
```

### Key Points

- **`mcp[cli]`**: Includes the `mcp` CLI tooling and all transport dependencies
- **`httpx`**: Async HTTP client — the only runtime dependency besides `mcp`
- **`[project.scripts]`**: Creates the `fastcode-mcp` console command → `uvx fastcode-mcp` works
- **`hatchling`**: Modern, fast build backend; supports src layout via `[tool.hatch.build]`
- **No FastCode dependency**: This package does NOT depend on `fastcode` itself — it talks to it via HTTP

---

## 4. Server Design

### 4.1 FastMCP Initialization with Lifespan

The server uses FastMCP's lifespan pattern to manage a shared `httpx.AsyncClient`:

```python
# src/fastcode_mcp/server.py
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass

import httpx
from mcp.server.fastmcp import FastMCP

from .client import FastCodeClient
from .config import get_settings


@dataclass
class AppContext:
    """Shared application state available to all tools."""
    client: FastCodeClient


@asynccontextmanager
async def app_lifespan(server: FastMCP) -> AsyncIterator[AppContext]:
    """Manage the httpx client lifecycle."""
    settings = get_settings()
    async with httpx.AsyncClient(
        base_url=settings.api_url,
        timeout=httpx.Timeout(
            connect=10.0,
            read=600.0,      # 10 min for queries
            write=10.0,
            pool=10.0,
        ),
    ) as http_client:
        yield AppContext(client=FastCodeClient(http_client))


mcp = FastMCP(
    "FastCode",
    lifespan=app_lifespan,
    instructions=(
        "FastCode is a repository-level code understanding system. "
        "Use fastcode_load_repo or fastcode_load_cwd to load a repository, "
        "then fastcode_query to ask questions about the codebase."
    ),
)
```

### 4.2 Tool Registration Pattern

Each tool is a decorated async function that receives user parameters plus a `ctx` for accessing the shared `FastCodeClient`:

```python
from mcp.server.fastmcp import Context


@mcp.tool()
async def fastcode_query(
    question: str,
    ctx: Context,
    repo_filter: list[str] | None = None,
    session_id: str | None = None,
    multi_turn: bool = False,
) -> str:
    """Ask a question about the indexed codebase.

    Args:
        question: The question to ask about the code
        repo_filter: Optional list of repo names to search within
        session_id: Session ID for multi-turn conversations
        multi_turn: Enable multi-turn conversation mode
    """
    app = ctx.request_context.lifespan_context
    result = await app.client.query(
        question=question,
        repo_filter=repo_filter,
        session_id=session_id,
        multi_turn=multi_turn,
    )
    return result
```

### 4.3 Entry Point

```python
def main():
    """Console script entry point for uvx."""
    mcp.run(transport="stdio")
```

---

## 5. Tool Design

### 5.1 Repository Management Tools

#### `fastcode_load_repo`

| Property | Value |
|----------|-------|
| **Description** | Load and index a repository from a URL or local path. This is a long-running operation — indexing large repos can take up to 30 minutes. |
| **API endpoint** | `POST /load-and-index` |
| **Timeout** | 1800s (30 min) |

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `source` | `str` | Yes | Git URL (e.g. `https://github.com/user/repo`) or absolute local path |
| `is_url` | `bool` | No (default: `True`) | Set to `False` when `source` is a local filesystem path |

**Returns**: Formatted string with status, repo name, file count, and indexing summary.

---

#### `fastcode_load_cwd`

| Property | Value |
|----------|-------|
| **Description** | Load and index the current working directory as a repository. Ideal for coding agents working in a local checkout. Resolves CWD to an absolute path and sends it to FastCode. |
| **API endpoint** | `POST /load-and-index` with `is_url=false` |
| **Timeout** | 1800s (30 min) |

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `path` | `str` | No (default: `.`) | Relative or absolute path. Defaults to current working directory. |

**Returns**: Formatted string with status and indexing summary.

**Implementation note**: Resolves the path with `os.path.abspath()` before sending to FastCode API. The FastCode `RepositoryLoader.load_from_path()` also calls `os.path.abspath()`, so relative paths work correctly.

---

#### `fastcode_load_repos_from_cache`

| Property | Value |
|----------|-------|
| **Description** | Load previously indexed repositories from the FastCode cache. Much faster than re-indexing — use when repos have already been indexed. |
| **API endpoint** | `POST /load-repositories` |
| **Timeout** | 120s |

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `repo_names` | `list[str]` | Yes | Names of previously indexed repositories to load |

**Returns**: Formatted string with loaded repo names and element counts.

---

#### `fastcode_list_repos`

| Property | Value |
|----------|-------|
| **Description** | List all available (indexed on disk) and currently loaded repositories. |
| **API endpoint** | `GET /repositories` |
| **Timeout** | 30s |

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| *(none)* | — | — | — |

**Returns**: Formatted list of repos with names, element counts, and load status.

---

#### `fastcode_status`

| Property | Value |
|----------|-------|
| **Description** | Get FastCode system health and status: repo loaded/indexed state, available repos, loaded repos. |
| **API endpoint** | `GET /status` |
| **Timeout** | 30s |

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| *(none)* | — | — | — |

**Returns**: Formatted status string with system state.

---

#### `fastcode_repo_summary`

| Property | Value |
|----------|-------|
| **Description** | Get a summary of the currently loaded repository: file count, size, indexed element count. |
| **API endpoint** | `GET /summary` |
| **Timeout** | 30s |

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| *(none)* | — | — | — |

**Returns**: Repository summary string.

---

#### `fastcode_delete_repos`

| Property | Value |
|----------|-------|
| **Description** | Permanently delete repositories and their indexes from disk. Frees storage space. |
| **API endpoint** | `POST /delete-repos` |
| **Timeout** | 60s |

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `repo_names` | `list[str]` | Yes | Repository names to delete |
| `delete_source` | `bool` | No (default: `True`) | Also delete cloned source code in `repos/` |

**Returns**: Deletion summary with freed disk space.

---

#### `fastcode_unload_repo`

| Property | Value |
|----------|-------|
| **Description** | Unload the currently loaded repository from memory without deleting files. |
| **API endpoint** | `DELETE /repository` |
| **Timeout** | 30s |

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| *(none)* | — | — | — |

**Returns**: Confirmation message.

---

### 5.2 Query Tools

#### `fastcode_query`

| Property | Value |
|----------|-------|
| **Description** | Ask a question about the indexed codebase. Uses FastCode's hybrid retrieval (semantic + keyword + graph) and LLM-powered answer generation. |
| **API endpoint** | `POST /query` |
| **Timeout** | 600s (10 min) |

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `question` | `str` | Yes | Natural language question about the code |
| `repo_filter` | `list[str]` | No | Restrict search to specific repository names |
| `session_id` | `str` | No | Session ID for multi-turn conversations |
| `multi_turn` | `bool` | No (default: `False`) | Enable multi-turn conversation mode |

**Returns**: Formatted answer string including:
- The answer text
- Source references (file, function/class name, line numbers)
- Token usage stats (if available)
- Session ID (if multi-turn)

---

### 5.3 Session Tools

#### `fastcode_session_new`

| Property | Value |
|----------|-------|
| **Description** | Create a new conversation session for multi-turn queries. Returns a session ID to use in subsequent `fastcode_query` calls. |
| **API endpoint** | `POST /new-session` |
| **Timeout** | 10s |

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| *(none)* | — | — | — |

**Returns**: Session ID string.

---

#### `fastcode_session_list`

| Property | Value |
|----------|-------|
| **Description** | List all conversation sessions with titles, turn counts, and timestamps. |
| **API endpoint** | `GET /sessions` |
| **Timeout** | 30s |

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| *(none)* | — | — | — |

**Returns**: Formatted list of sessions.

---

#### `fastcode_session_history`

| Property | Value |
|----------|-------|
| **Description** | Get the full conversation history for a session: all questions and answers. |
| **API endpoint** | `GET /session/{session_id}` |
| **Timeout** | 30s |

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `session_id` | `str` | Yes | Session ID to retrieve |

**Returns**: Formatted conversation history.

---

#### `fastcode_session_delete`

| Property | Value |
|----------|-------|
| **Description** | Delete a conversation session and its history. |
| **API endpoint** | `DELETE /session/{session_id}` |
| **Timeout** | 10s |

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `session_id` | `str` | Yes | Session ID to delete |

**Returns**: Confirmation message.

---

### 5.4 Cache Tools

#### `fastcode_cache_clear`

| Property | Value |
|----------|-------|
| **Description** | Clear the FastCode query cache. |
| **API endpoint** | `POST /clear-cache` |
| **Timeout** | 30s |

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| *(none)* | — | — | — |

**Returns**: Confirmation message.

---

#### `fastcode_cache_stats`

| Property | Value |
|----------|-------|
| **Description** | Get cache statistics: hit rate, size, entry count. |
| **API endpoint** | `GET /cache-stats` |
| **Timeout** | 30s |

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| *(none)* | — | — | — |

**Returns**: Formatted cache statistics.

---

### 5.5 Tool Summary Matrix

| Tool | HTTP Method | Endpoint | Timeout | Params |
|------|------------|----------|---------|--------|
| `fastcode_load_repo` | POST | `/load-and-index` | 30 min | `source`, `is_url?` |
| `fastcode_load_cwd` | POST | `/load-and-index` | 30 min | `path?` |
| `fastcode_load_repos_from_cache` | POST | `/load-repositories` | 2 min | `repo_names` |
| `fastcode_list_repos` | GET | `/repositories` | 30s | — |
| `fastcode_status` | GET | `/status` | 30s | — |
| `fastcode_repo_summary` | GET | `/summary` | 30s | — |
| `fastcode_delete_repos` | POST | `/delete-repos` | 60s | `repo_names`, `delete_source?` |
| `fastcode_unload_repo` | DELETE | `/repository` | 30s | — |
| `fastcode_query` | POST | `/query` | 10 min | `question`, `repo_filter?`, `session_id?`, `multi_turn?` |
| `fastcode_session_new` | POST | `/new-session` | 10s | — |
| `fastcode_session_list` | GET | `/sessions` | 30s | — |
| `fastcode_session_history` | GET | `/session/{id}` | 30s | `session_id` |
| `fastcode_session_delete` | DELETE | `/session/{id}` | 10s | `session_id` |
| `fastcode_cache_clear` | POST | `/clear-cache` | 30s | — |
| `fastcode_cache_stats` | GET | `/cache-stats` | 30s | — |

---

## 6. HTTP Client Design

### 6.1 FastCodeClient Class

All HTTP interactions are centralized in a single `FastCodeClient` class in `client.py`:

```python
# src/fastcode_mcp/client.py
import httpx
from .errors import FastCodeAPIError, FastCodeConnectionError


class FastCodeClient:
    """Async HTTP client for the FastCode REST API."""

    def __init__(self, http_client: httpx.AsyncClient):
        self._http = http_client

    async def _request(
        self,
        method: str,
        path: str,
        *,
        json: dict | None = None,
        params: dict | None = None,
        timeout: float | None = None,
    ) -> dict:
        """Make an HTTP request with error handling."""
        try:
            response = await self._http.request(
                method,
                path,
                json=json,
                params=params,
                timeout=timeout,
            )
            response.raise_for_status()
            return response.json()
        except httpx.ConnectError as e:
            raise FastCodeConnectionError(
                f"Cannot connect to FastCode API at {self._http.base_url}. "
                f"Is the FastCode server running? Error: {e}"
            )
        except httpx.TimeoutException as e:
            raise FastCodeAPIError(
                f"Request to {path} timed out after {timeout}s. "
                f"For long operations like indexing, this may need more time."
            )
        except httpx.HTTPStatusError as e:
            body = e.response.text
            raise FastCodeAPIError(
                f"FastCode API returned {e.response.status_code}: {body}"
            )

    # --- Repository Management ---

    async def load_and_index(
        self, source: str, is_url: bool = True
    ) -> dict:
        return await self._request(
            "POST", "/load-and-index",
            json={"source": source, "is_url": is_url},
            timeout=1800.0,  # 30 min
        )

    async def load_repositories(self, repo_names: list[str]) -> dict:
        return await self._request(
            "POST", "/load-repositories",
            json={"repo_names": repo_names},
            timeout=120.0,
        )

    async def list_repositories(self) -> dict:
        return await self._request("GET", "/repositories")

    async def get_status(self) -> dict:
        return await self._request("GET", "/status")

    async def get_summary(self) -> dict:
        return await self._request("GET", "/summary")

    async def delete_repos(
        self, repo_names: list[str], delete_source: bool = True
    ) -> dict:
        return await self._request(
            "POST", "/delete-repos",
            json={"repo_names": repo_names, "delete_source": delete_source},
            timeout=60.0,
        )

    async def unload_repository(self) -> dict:
        return await self._request("DELETE", "/repository")

    # --- Query ---

    async def query(
        self,
        question: str,
        repo_filter: list[str] | None = None,
        session_id: str | None = None,
        multi_turn: bool = False,
    ) -> dict:
        payload = {
            "question": question,
            "multi_turn": multi_turn,
        }
        if repo_filter:
            payload["repo_filter"] = repo_filter
        if session_id:
            payload["session_id"] = session_id
        return await self._request(
            "POST", "/query",
            json=payload,
            timeout=600.0,  # 10 min
        )

    # --- Sessions ---

    async def new_session(self) -> dict:
        return await self._request("POST", "/new-session", timeout=10.0)

    async def list_sessions(self) -> dict:
        return await self._request("GET", "/sessions")

    async def get_session(self, session_id: str) -> dict:
        return await self._request("GET", f"/session/{session_id}")

    async def delete_session(self, session_id: str) -> dict:
        return await self._request("DELETE", f"/session/{session_id}")

    # --- Cache ---

    async def clear_cache(self) -> dict:
        return await self._request("POST", "/clear-cache")

    async def get_cache_stats(self) -> dict:
        return await self._request("GET", "/cache-stats")
```

### 6.2 Timeout Strategy

| Operation Category | Timeout | Rationale |
|--------------------|---------|-----------|
| Load + Index | 1800s (30 min) | Cloning large repos + building embeddings is slow |
| Load from cache | 120s (2 min) | Much faster — just loading FAISS indexes from disk |
| Query | 600s (10 min) | Iterative agent mode can do multiple LLM rounds |
| Simple GETs | 30s | Status, list, summary — should be near-instant |
| Simple POSTs | 10-60s | Session create, cache clear, delete |

### 6.3 Connection Pooling

The `httpx.AsyncClient` is created once during server lifespan and reused for all requests. This provides:
- **Connection pooling** — HTTP keep-alive across multiple tool calls
- **Proper cleanup** — `async with` in lifespan ensures connections are closed on shutdown
- **Thread safety** — httpx.AsyncClient is safe for concurrent use in async context

---

## 7. Configuration

### 7.1 Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `FASTCODE_API_URL` | `http://localhost:8000` | Base URL of the FastCode REST API |

### 7.2 Settings Implementation

```python
# src/fastcode_mcp/config.py
import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    """Server configuration from environment variables."""
    api_url: str

    def __post_init__(self):
        # Validate URL format
        if not self.api_url.startswith(("http://", "https://")):
            raise ValueError(
                f"FASTCODE_API_URL must start with http:// or https://, got: {self.api_url}"
            )


def get_settings() -> Settings:
    """Load settings from environment variables."""
    return Settings(
        api_url=os.environ.get("FASTCODE_API_URL", "http://localhost:8000").rstrip("/"),
    )
```

---

## 8. Error Handling Strategy

### 8.1 Error Types

```python
# src/fastcode_mcp/errors.py

class FastCodeError(Exception):
    """Base error for FastCode MCP operations."""
    pass

class FastCodeConnectionError(FastCodeError):
    """FastCode API is unreachable."""
    pass

class FastCodeAPIError(FastCodeError):
    """FastCode API returned an error response."""
    pass
```

### 8.2 Error Flow

```mermaid
flowchart TD
    A[MCP Tool Called] --> B{HTTP Request}
    B -->|ConnectError| C[FastCodeConnectionError]
    B -->|TimeoutException| D[FastCodeAPIError - timeout]
    B -->|HTTPStatusError 4xx/5xx| E[FastCodeAPIError - status]
    B -->|Success| F[Parse JSON response]
    C --> G[Return friendly error message to agent]
    D --> G
    E --> G
    F --> H[Format response as readable string]
    H --> I[Return to agent]
```

### 8.3 Principles

1. **Never crash the MCP server** — all errors are caught and returned as descriptive text strings
2. **Agent-friendly messages** — errors explain what went wrong AND what to do about it
3. **Connection errors** get a specific message: *"Cannot connect to FastCode API at http://localhost:8000. Is the FastCode server running?"*
4. **Timeout errors** explain the operation may need more time
5. **API errors** (4xx/5xx) include the status code and response body from FastCode

### 8.4 Tool-Level Error Handling Pattern

Each tool wraps its client call in try/except and returns a formatted error string:

```python
@mcp.tool()
async def fastcode_query(question: str, ctx: Context, ...) -> str:
    """..."""
    app = ctx.request_context.lifespan_context
    try:
        result = await app.client.query(question=question, ...)
        return _format_query_result(result)
    except FastCodeConnectionError as e:
        return f"Error: {e}\n\nTip: Start FastCode with `python api.py` or `docker compose up`"
    except FastCodeAPIError as e:
        return f"Error: {e}"
```

---

## 9. Example MCP Client Configurations

### 9.1 Kilo Code / Cline (VS Code)

In `cline_mcp_settings.json` or the MCP server settings UI:

```json
{
  "mcpServers": {
    "fastcode": {
      "command": "uvx",
      "args": ["fastcode-mcp"],
      "env": {
        "FASTCODE_API_URL": "http://localhost:8000"
      }
    }
  }
}
```

### 9.2 Claude Desktop

In `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "fastcode": {
      "command": "uvx",
      "args": ["fastcode-mcp"],
      "env": {
        "FASTCODE_API_URL": "http://localhost:8000"
      }
    }
  }
}
```

### 9.3 Using with Docker-hosted FastCode

If FastCode runs in Docker:

```json
{
  "mcpServers": {
    "fastcode": {
      "command": "uvx",
      "args": ["fastcode-mcp"],
      "env": {
        "FASTCODE_API_URL": "http://host.docker.internal:8000"
      }
    }
  }
}
```

### 9.4 Direct invocation (testing/development)

```bash
# Install in dev mode
uv pip install -e ".[dev]"

# Run directly
fastcode-mcp

# Or via uvx from PyPI
uvx fastcode-mcp

# Or via uv run from source
uv run fastcode-mcp
```

---

## 10. Data Flow Diagram

### 10.1 Load and Query Flow

```mermaid
sequenceDiagram
    participant Agent as Coding Agent
    participant MCP as fastcode-mcp
    participant API as FastCode API

    Note over Agent, API: Phase 1 - Load Repository
    Agent->>MCP: fastcode_load_cwd [path="."]
    MCP->>MCP: Resolve to absolute path
    MCP->>API: POST /load-and-index<br>source=/abs/path, is_url=false
    API-->>MCP: 200 OK - summary, file count
    MCP-->>Agent: Repo loaded: myrepo, 150 files, 2.3 MB

    Note over Agent, API: Phase 2 - Query
    Agent->>MCP: fastcode_query [question="How does auth work?"]
    MCP->>API: POST /query<br>question="How does auth work?"
    API-->>MCP: 200 OK - answer, sources, tokens
    MCP-->>Agent: [Formatted answer with sources]

    Note over Agent, API: Phase 3 - Multi-turn Follow-up
    Agent->>MCP: fastcode_session_new
    MCP->>API: POST /new-session
    API-->>MCP: 200 OK - session_id="abc123"
    MCP-->>Agent: Session ID: abc123

    Agent->>MCP: fastcode_query [question="Show me the middleware", session_id="abc123", multi_turn=true]
    MCP->>API: POST /query<br>question="Show me the middleware"<br>session_id="abc123", multi_turn=true
    API-->>MCP: 200 OK - answer with context from previous turn
    MCP-->>Agent: [Formatted answer with sources]
```

### 10.2 Typical Agent Workflow

```mermaid
flowchart LR
    A[Agent starts in repo] --> B[fastcode_load_cwd]
    B --> C{Already indexed?}
    C -->|Yes - fast| D[fastcode_load_repos_from_cache]
    C -->|No - slow| E[Wait for indexing]
    D --> F[fastcode_query]
    E --> F
    F --> G{Need follow-up?}
    G -->|Yes| H[fastcode_session_new]
    H --> I[fastcode_query with session_id]
    I --> G
    G -->|No| J[Done]
```

---

## Appendix: FastCode API Endpoints Not Wrapped

The following FastCode endpoints are intentionally **not** exposed as MCP tools:

| Endpoint | Reason |
|----------|--------|
| `POST /query-stream` (SSE) | MCP tool return values are strings; streaming is not a natural fit. The non-streaming `/query` endpoint is used instead. |
| `POST /upload-zip` | File upload via MCP is non-trivial; agents have filesystem access and can use `fastcode_load_repo` with a local path instead. |
| `POST /upload-and-index` | Same rationale as upload-zip. |
| `POST /index` | The combined `/load-and-index` is preferred. Separate load/index is an advanced workflow. |
| `POST /load` | Same — use `/load-and-index` instead. |
| `POST /index-multiple` | Use multiple `fastcode_load_repo` calls or `fastcode_load_repos_from_cache`. |
| `GET /health` | Less useful than `/status` — agents should use `fastcode_status`. |
| `POST /refresh-index-cache` | Internal maintenance; not useful for agents. |
