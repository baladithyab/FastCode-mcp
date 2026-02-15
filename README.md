# FastCode MCP

**Bring semantic code intelligence to every AI coding agent.**

<!-- TODO: Add badges once CI/CD and publishing are set up -->
<!-- ![Build Status](badge-url) -->
<!-- ![License](badge-url) -->
<!-- ![Python Version](badge-url) -->
<!-- ![MCP Compatible](badge-url) -->

---

## Overview

**FastCode MCP** creates an [MCP (Model Context Protocol)](https://modelcontextprotocol.io/) server **and** a Claude Code plugin that wrap [FastCode](https://github.com/HKUDS/FastCode) — a repository-level code understanding and analysis framework by HKUDS.

The goal is simple: give coding agents — **Claude Code, Cline, Kilo Code, Cursor, Windsurf**, and any MCP-compatible client — direct access to FastCode's powerful code understanding capabilities.

### Why this matters

Today's coding agents rely on naive file reading, `grep`, and brute-force context stuffing. They read entire files hoping to find what they need, burning through tokens and missing the bigger picture. **FastCode changes that.** It provides:

- **Semantic understanding** — not just text search, but AST-aware, meaning-aware code retrieval
- **Code graph navigation** — trace imports, call chains, and dependencies across an entire repository
- **Intelligent retrieval** — budget-aware context selection that delivers exactly what the agent needs
- **Dramatic efficiency gains** — up to **10× token savings** compared to naive approaches

By wrapping FastCode in an MCP server, *any* agent that speaks MCP can instantly upgrade from "read files and hope" to "understand codebases deeply."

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

## 🎯 Vision & Goals

### MCP Server

A standalone MCP server that any MCP-compatible client can connect to. Tools map directly to FastCode's REST API endpoints, meaning any agent that supports MCP — Claude Desktop, Cline, Kilo Code, and others — can leverage FastCode's intelligence without any custom integration work.

### Claude Code Plugin

A native Claude Code plugin (e.g., `/fastcode` slash commands) that integrates FastCode directly into the Claude Code workflow. This provides a seamless code exploration experience: index a repo, ask questions, and navigate code graphs without leaving your conversation.

### Dual Interface, Single Backend

Both the MCP server and Claude Code plugin communicate with the **same FastCode API instance**. One FastCode backend powers every connected agent.

### The Goal

Make FastCode a **plug-and-play code intelligence backend** for any AI coding assistant. Load a repository once, and every connected agent instantly gains deep understanding of that codebase.

---

## Planned MCP Tools

The following tools will be exposed via the MCP server, mapping to FastCode's REST API:

| Tool | Description | Maps to API |
|---|---|---|
| `fastcode_load_repo` | Load and index a repository (URL or local path) | `POST /load-and-index` |
| `fastcode_query` | Ask a natural language question about the codebase | `POST /query` |
| `fastcode_query_stream` | Stream a query response with real-time updates | `POST /query-stream` |
| `fastcode_list_repos` | List available and loaded repositories | `GET /repositories` |
| `fastcode_status` | Get system health and status | `GET /status` |
| `fastcode_session_new` | Create a new conversation session | `POST /new-session` |
| `fastcode_session_list` | List all dialogue sessions | `GET /sessions` |
| `fastcode_session_history` | Get full dialogue history for a session | `GET /session/{id}` |
| `fastcode_session_delete` | Delete a dialogue session | `DELETE /session/{id}` |
| `fastcode_repo_summary` | Get repository summary and statistics | `GET /summary` |
| `fastcode_cache_clear` | Clear query/embedding cache | `POST /clear-cache` |
| `fastcode_delete_repos` | Delete repositories and their indexes | `POST /delete-repos` |

---

## Planned Claude Code Integration

The Claude Code plugin will provide a native experience within Claude Code sessions:

- **Slash commands** — `/fastcode-index` to load a repo, `/fastcode-query` to ask questions, `/fastcode-repos` to manage loaded repositories
- **Automatic repository detection** — detect the current working directory and offer to index it automatically
- **Seamless multi-turn conversations** — leverage FastCode's session management to maintain context across dialogue turns within a Claude Code session

---

## Architecture

```
┌─────────────────────────────────────────────────┐
│  Coding Agent                                   │
│  (Claude Code / Cline / Kilo Code / Cursor ...) │
└──────────────────────┬──────────────────────────┘
                       │ MCP Protocol / Plugin API
                       ▼
┌─────────────────────────────────────────────────┐
│  FastCode MCP Server                            │
│  (tool definitions, request routing, streaming) │
└──────────────────────┬──────────────────────────┘
                       │ HTTP REST
                       ▼
┌─────────────────────────────────────────────────┐
│  FastCode API Server (port 8000)                │
│  (FastAPI — repo management, query, sessions)   │
└──────────────────────┬──────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────┐
│  FastCode Engine                                │
│  (AST parsing, indexing, retrieval, code graphs,│
│   embedding, LLM integration)                   │
└─────────────────────────────────────────────────┘
```

---

## Project Structure

```
FastCode-mcp/
├── README.md
├── reference/
│   └── FastCode/              # Git submodule — upstream FastCode
├── src/
│   ├── mcp/                   # MCP server implementation
│   │   ├── server.py          # MCP server entry point
│   │   ├── tools/             # Tool definitions (one per tool)
│   │   └── config.py          # Configuration & defaults
│   └── claude-code/           # Claude Code plugin
│       ├── plugin.py          # Plugin entry point
│       └── commands/          # Slash command handlers
├── tests/
├── pyproject.toml
└── docker-compose.yml         # Optional: run FastCode + MCP server together
```

---

## Prerequisites

- **Python 3.12+**
- **A running FastCode API instance** — local, Docker, or remote (see [FastCode docs](https://github.com/HKUDS/FastCode))
- **An LLM API key** — OpenAI, OpenRouter, or a local Ollama instance for FastCode's answer generation

---

## Getting Started

> 🚧 **Coming soon — implementation in progress.**

The general workflow will be:

```bash
# 1. Clone with submodules
git clone --recurse-submodules https://github.com/your-org/FastCode-mcp.git
cd FastCode-mcp

# 2. Start the FastCode API server
cd reference/FastCode
docker compose up -d
cd ../..

# 3. Configure environment
cp .env.example .env
# Edit .env with your LLM API key and FastCode API URL

# 4. Install dependencies
pip install -e .

# 5. Run the MCP server
python -m src.mcp.server

# 6. Connect from your coding agent
# Add the MCP server URL to your agent's MCP configuration
```

Detailed setup instructions will be provided once the implementation is ready.

---

## Contributing

Contributions are welcome! This project is in its early stages and there's plenty to build.

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/my-feature`)
3. Commit your changes (`git commit -m 'Add my feature'`)
4. Push to the branch (`git push origin feature/my-feature`)
5. Open a Pull Request

Please open an issue first to discuss major changes.

---

## License

<!-- TODO: Choose and add license -->

License TBD. See [LICENSE](LICENSE) for details once selected.

---

## Acknowledgments

- **[FastCode](https://github.com/HKUDS/FastCode)** by [HKUDS](https://github.com/HKUDS) — the core code understanding engine that powers this project
- **[Model Context Protocol](https://modelcontextprotocol.io/)** by Anthropic — the open protocol that makes tool interoperability possible
