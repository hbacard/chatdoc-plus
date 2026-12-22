# Contributing

## Setup

```bash
git clone https://github.com/hbacard/chatdoc-plus.git && cd chatdoc-plus
uv sync
uv run chatdoc-plus --data-dir ./data
```

Before a pull request:

```bash
uv run ruff check . && uv run ruff format .
uv run mypy
uv run pytest
```

The tests use a fake model server (`tests/fake_llm.py`), so they need neither Ollama nor a GPU.

## The interface

It needs Node 22. With the app running on port 8501:

```bash
cd frontend
npm ci
npm run dev      # http://localhost:5173, updates as you edit
npm run build    # writes src/chatdoc_plus/web
```

Commit the build along with your change: it lets people install ChatDoc+ without Node. The CI
checks that it matches the source. Every text exists in English and French, in `src/i18n.ts`.

## Where things are

| File | Role |
|---|---|
| `parsing.py` | Files to pages of text |
| `chunking.py`, `sparse.py`, `index.py` | Passages, keyword vectors, Qdrant |
| `ingest.py` | Background indexing and summaries |
| `llm.py` | Model servers: discovery, chat, embeddings |
| `chat.py`, `grounding.py` | The agent, its tools and its citations |
| `studio.py` | One-click notes |
| `store.py` | SQLite |
| `api.py`, `security.py`, `cli.py` | HTTP API, protections, command line |

## Releasing

Once only: on PyPI, add a [trusted publisher](https://docs.pypi.org/trusted-publishers/) for this
repository with the workflow `release.yml` and the environment `pypi`.

Then, for each version: update `__version__` in `src/chatdoc_plus/__init__.py` and
`CHANGELOG.md`, merge, and push a tag such as `v2.0.0`.
