# FastCode MCP

**Bring semantic code intelligence to every AI coding agent.**

[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![MCP Compatible](https://img.shields.io/badge/MCP-compatible-purple.svg)](https://modelcontextprotocol.io/)

---

## Overview

**FastCode MCP** is an [MCP (Model Context Protocol)](https://modelcontextprotocol.io/) server that wraps [FastCode](https://github.com/HKUDS/FastCode) — a repository-level code understanding and analysis framework by HKUDS.

It gives coding agents — **Claude Desktop, Claude Code, Cline, Kilo Code, Cursor, Windsurf**, and any MCP-compatible client — direct access to FastCode's powerful code understanding capabilities through **15 tools** covering repository management, semantic querying, session management, and caching.

### Two Modes of Operation

FastCode MCP supports two modes so you can choose the setup that fits your workflow:

| | Local Mode *(default)* | Remote Mode |
|---|---|---|
| **How it works** | Embeds FastCode engine directly in the MCP server process | Connects to a running FastCode API server via HTTP |
| **Setup** | Single process — no separate server needed | Requires a FastCode API server running |
| **Install size** | ~2.5 GB (PyTorch, sentence-transformers) | Lightweight (~few MB) |
| **Best for** | Individual developers, quick start | Teams, Docker deployments, shared servers |

### Why this matters

Today's coding agents rely on naive file reading, `grep`, and brute-force context stuffing. They read entire files hoping to find what they need, burning through tokens and missing the bigger picture. **FastCode changes that.** It provides:

- **Semantic understanding** — not just text search, but AST-aware, meaning-aware code retrieval
- **Code graph navigation** — trace imports, call chains, and dependencies across an entire repository
- **Intelligent retrieval** — budget-aware context selection that delivers exactly what the agent needs
- **Dramatic efficiency gains** — up to **10× token savings** compared to naive approaches

By wrapping FastCode in an MCP server, *any* agent that speaks MCP can instantly upgrade from "read files and hope" to "understand codebases deeply."

---

## Quick Start

### Local Mode (recommended)

No separate API server needed — FastCode runs embedded in the MCP server process:

```bash
# Install with local dependencies
uvx --from "fastcode-mcp[local]" fastcode-mcp

# Or install globally
uv tool install "fastcode-mcp[local]"
fastcode-mcp
```

Requires LLM environment variables — see [Environment Variables](#environment-variables).

### Remote Mode

Connect to a running FastCode API server:

```bash
# 1. Start the FastCode API server
cd reference/FastCode && python api.py

# 2. Run the MCP server (lightweight — no heavy dependencies)
FASTCODE_MODE=remote uvx fastcode-mcp
```

Then configure your MCP client to connect — see [Client Configuration](#client-configuration) below.

---

## What is FastCode?

[FastCode](https://github.com/HKUDS/FastCode) is a repository-level code understanding framework that works in three phases:

### Phase 1: Semantic-Structural Code Representation
- **AST-based multi-level indexing** — parses code into Abstract Syntax Trees, building hierarchical indexes from repository → file → class → function → statement level
- **Hybrid semantic + keyword search** — combines embedding-based semantic retrieval with BM25 keyword matching for high-recall, high-precision results
- **Multi-layer code graphs** — constructs import, call, and dependency graphs that capture the structural relationships across the entire codebase

### Phase 2: Lightning-Fast Codebase Navigation
- **Two-stage search** — first narrows to relevant files via global index, then drills into specific code elements
- **Graph tracing** — follows import chains, call hierarchies, and dependency edges to find related code
- **Code skimming** — intelligently summarizes and filters code to extract what matters

### Phase 3: Cost-Efficient Context Management
- **Budget-aware decisions** — dynamically allocates context budget based on query complexity
- **Value-first selection** — prioritizes the most informative code snippets, discarding noise

### Performance

| Metric | FastCode vs. Cursor/Claude Code |
|---|---|
| Speed | **3–4× faster** |
| Cost | **44–55% cheaper** |
| Accuracy | **Highest** on SWE-QA, LongCodeQA, LOC-BENCH, GitTaskBench |
| Token savings | **Up to 10×** reduction in context tokens |

FastCode supports **8+ languages**: Python, JavaScript, TypeScript, Java, Go, C/C++, Rust, and C#.

---

## MCP Tools

The MCP server exposes **15 tools** organized into four categories:

### Repository Management

| Tool | Description |
|---|---|
| `fastcode_load_repo` | Load & index a repository from a Git URL or local path |
| `fastcode_load_cwd` | Load & index a local directory (convenience wrapper) |
| `fastcode_load_from_cache` | Reload previously indexed repositories from disk cache |
| `fastcode_list_repos` | List available and currently loaded repositories |
| `fastcode_status` | Get system health and status |
| `fastcode_repo_summary` | Get detailed repository summary and statistics |
| `fastcode_delete_repos` | Delete repositories and their indexes |
| `fastcode_unload_repo` | Unload a repository from memory without deleting its index |

### Query

| Tool | Description |
|---|---|
| `fastcode_query` | Ask a natural language question with multi-turn conversation support |

### Sessions

| Tool | Description |
|---|---|
| `fastcode_session_new` | Create a new conversation session |
| `fastcode_session_list` | List active sessions |
| `fastcode_session_history` | Get full dialogue history for a session |
| `fastcode_session_delete` | Delete a session |

### Cache

| Tool | Description |
|---|---|
| `fastcode_cache_clear` | Clear query and embedding cache |
| `fastcode_cache_stats` | Get cache hit/miss statistics |

---

## Architecture

```
┌─────────────────────────────────────────────────┐
│  Coding Agent (Claude Code / Cline / Kilo Code) │
└──────────────────────┬──────────────────────────┘
                       │ MCP Protocol (stdio)
┌──────────────────────▼──────────────────────────┐
│           FastCode MCP Server                    │
│                                                  │
│  ┌─────────────┐    ┌──────────────────────┐    │
│  │ Local Mode  │ OR │    Remote Mode       │    │
│  │ (embedded   │    │ (HTTP client →       │    │
│  │  FastCode   │    │  FastCode API)       │    │
│  │  engine)    │    │                      │    │
│  └─────────────┘    └──────────────────────┘    │
└─────────────────────────────────────────────────┘
```

**Local mode** embeds the FastCode engine directly — the MCP server *is* the engine. No network calls, no separate process.

**Remote mode** acts as a thin HTTP client that forwards tool calls to a running FastCode API server, keeping the MCP server lightweight.

For detailed architecture documentation, see [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

---

## Prerequisites

- **Python 3.11+**
- **[uv](https://docs.astral.sh/uv/)** — for running via `uvx` (recommended) or installing globally
- **An LLM API key** — required by FastCode for answer generation (OpenAI, OpenRouter, or local Ollama)

### Additional prerequisites by mode

| | Local Mode | Remote Mode |
|---|---|---|
| **Dependencies** | `pip install -e ".[local]"` or FastCode's `requirements.txt` | Only `mcp[cli]` and `httpx` |
| **FastCode source** | Auto-detected in `reference/FastCode/` submodule, or set `FASTCODE_PATH` | Not needed (runs on the API server) |
| **API server** | Not needed | Must be running (e.g., `cd reference/FastCode && python api.py`) |

---

## Getting Started

### Option A: Local Mode (recommended)

Local mode embeds FastCode directly — no separate API server needed.

#### 1. Clone with submodules

```bash
git clone --recurse-submodules https://github.com/codeseys/FastCode-mcp.git
cd FastCode-mcp
```

#### 2. Install with local extras

```bash
uv venv
source .venv/bin/activate
uv pip install -e ".[local]"
```

Or install FastCode dependencies directly:

```bash
uv pip install -r reference/FastCode/requirements.txt
```

#### 3. Set environment variables

```bash
export OPENAI_API_KEY="your-key-here"
export MODEL="gpt-4o"
# Optional: export BASE_URL="https://your-llm-endpoint.com/v1"
```

#### 4. Run the MCP server

```bash
fastcode-mcp
# Or: python -m fastcode_mcp.server
```

The server auto-detects FastCode in `reference/FastCode/`. Override with `FASTCODE_PATH` if needed.

### Option B: Remote Mode

Remote mode connects to a running FastCode API server — the MCP server stays lightweight.

#### 1. Start the FastCode API server

```bash
cd reference/FastCode
python api.py
# Or via Docker:
docker compose up -d
```

Verify it's running:

```bash
curl http://localhost:8000/status
```

#### 2. Run the MCP server

```bash
FASTCODE_MODE=remote uvx fastcode-mcp
```

Or install and run:

```bash
uv tool install fastcode-mcp
FASTCODE_MODE=remote fastcode-mcp
```

The server connects to `http://localhost:8000` by default. Override with `FASTCODE_API_URL`.

### 3. Configure your MCP client

See [Client Configuration](#client-configuration) below for copy-paste configs.

---

## Client Configuration

### Local Mode (recommended — no API server needed)

```json
{
  "mcpServers": {
    "fastcode": {
      "command": "uvx",
      "args": ["--from", "fastcode-mcp[local]", "fastcode-mcp"],
      "env": {
        "FASTCODE_MODE": "local",
        "OPENAI_API_KEY": "your-key-here",
        "MODEL": "gpt-4o"
      }
    }
  }
}
```

### Remote Mode (connect to running API)

```json
{
  "mcpServers": {
    "fastcode": {
      "command": "uvx",
      "args": ["fastcode-mcp"],
      "env": {
        "FASTCODE_MODE": "remote",
        "FASTCODE_API_URL": "http://localhost:8000"
      }
    }
  }
}
```

### Other MCP Clients

Any MCP-compatible client can connect by running the appropriate command as a stdio subprocess. Set environment variables as shown above for your chosen mode.

---

## Environment Variables

| Variable | Default | Mode | Description |
|---|---|---|---|
| `FASTCODE_MODE` | `local` | Both | `local` (embedded engine) or `remote` (HTTP API) |
| `FASTCODE_API_URL` | `http://localhost:8000` | Remote | FastCode API server URL |
| `FASTCODE_TIMEOUT_LOAD` | `1800` | Remote | Load/index timeout (seconds) |
| `FASTCODE_TIMEOUT_QUERY` | `600` | Remote | Query timeout (seconds) |
| `FASTCODE_TIMEOUT_DEFAULT` | `30` | Remote | Default timeout (seconds) |
| `FASTCODE_TIMEOUT_SESSION` | `10` | Remote | Session ops timeout (seconds) |
| `FASTCODE_PATH` | *(auto-detect)* | Local | Path to FastCode source directory |
| `FASTCODE_CONFIG_PATH` | *(auto-detect)* | Local | Path to FastCode `config.yaml` |
| `FASTCODE_REPO_ROOT` | `./repos` | Local | Where to store cloned repos |
| `FASTCODE_DATA_DIR` | `./data` | Local | Where to store indexes/cache |
| `OPENAI_API_KEY` | — | Local | LLM API key (required for local mode) |
| `MODEL` | — | Local | LLM model name (e.g., `gpt-4o`) |
| `BASE_URL` | — | Local | Custom LLM API base URL |

---

## Project Structure

```
FastCode-mcp/
├── README.md
├── pyproject.toml              # Package config with [local] extras
├── .gitignore
├── .gitmodules
├── docs/
│   └── ARCHITECTURE.md         # Detailed architecture document
├── reference/
│   └── FastCode/               # Git submodule — upstream FastCode
├── src/
│   └── fastcode_mcp/
│       ├── __init__.py         # Package init (v0.1.0)
│       ├── config.py           # Settings — mode, env vars
│       ├── errors.py           # Error types with agent-friendly messages
│       ├── client.py           # Remote mode — async HTTP client
│       ├── local_client.py     # Local mode — embedded FastCode engine
│       └── server.py           # MCP server — 15 tools, dual-mode
```

---

## Development

### Setup

```bash
# Clone with submodules
git clone --recurse-submodules https://github.com/codeseys/FastCode-mcp.git
cd FastCode-mcp

# Create a virtual environment and install in editable mode (with local extras)
uv venv
source .venv/bin/activate
uv pip install -e ".[local]"

# Run the MCP server locally
python -m fastcode_mcp.server
# Or use the entry point:
fastcode-mcp
```

### Project conventions

- **Python 3.11+** with `from __future__ import annotations`
- **Async throughout** — all client calls and tool handlers are async
- **Agent-friendly errors** — all errors are caught and formatted with actionable suggestions
- **Dual-mode architecture** — [`server.py`](src/fastcode_mcp/server.py) dispatches to either [`local_client.py`](src/fastcode_mcp/local_client.py) or [`client.py`](src/fastcode_mcp/client.py) based on `FASTCODE_MODE`
- **Single-file server** — all 15 tools are defined in [`server.py`](src/fastcode_mcp/server.py) using `FastMCP` decorators

---

## Contributing

Contributions are welcome!

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/my-feature`)
3. Commit your changes (`git commit -m 'Add my feature'`)
4. Push to the branch (`git push origin feature/my-feature`)
5. Open a Pull Request

Please open an issue first to discuss major changes.

---

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE) for details.

---

## Acknowledgments

- **[FastCode](https://github.com/HKUDS/FastCode)** by [HKUDS](https://github.com/HKUDS) — the core code understanding engine that powers this project
- **[Model Context Protocol](https://modelcontextprotocol.io/)** by Anthropic — the open protocol that makes tool interoperability possible
