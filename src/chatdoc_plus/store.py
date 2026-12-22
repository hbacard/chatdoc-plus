"""Everything except vectors lives in one SQLite file: notebooks, text, conversations and notes."""

import json
import sqlite3
import threading
import uuid
from collections.abc import Iterable, Sequence
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .chunking import Chunk
from .errors import AppError, not_found
from .parsing import ParsedDocument

SCHEMA_VERSION = 1
SCHEMA = """
CREATE TABLE notebooks (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    named INTEGER NOT NULL DEFAULT 0,          -- 1 once the user chose the title
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE sources (
    id TEXT PRIMARY KEY,
    notebook_id TEXT NOT NULL REFERENCES notebooks(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    unit TEXT NOT NULL,                        -- page, slide or part
    sha256 TEXT NOT NULL,
    color INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'indexing',   -- indexing, ready or error
    progress REAL NOT NULL DEFAULT 0,
    error TEXT,
    index_key TEXT,                            -- the vector collection this source is in
    summary TEXT,                              -- NULL until written, '' if that failed
    questions TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL,
    UNIQUE (notebook_id, sha256)
);
CREATE TABLE pages (
    source_id TEXT NOT NULL REFERENCES sources(id) ON DELETE CASCADE,
    number INTEGER NOT NULL,
    text TEXT NOT NULL,
    PRIMARY KEY (source_id, number)
) WITHOUT ROWID;
CREATE TABLE chunks (
    id TEXT PRIMARY KEY,
    source_id TEXT NOT NULL REFERENCES sources(id) ON DELETE CASCADE,
    page INTEGER NOT NULL,
    start INTEGER NOT NULL,
    stop INTEGER NOT NULL,
    section TEXT NOT NULL
);
CREATE INDEX chunks_source ON chunks(source_id);
CREATE TABLE messages (
    id TEXT PRIMARY KEY,
    notebook_id TEXT NOT NULL REFERENCES notebooks(id) ON DELETE CASCADE,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    citations TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL
);
CREATE INDEX messages_notebook ON messages(notebook_id);
CREATE TABLE notes (
    id TEXT PRIMARY KEY,
    notebook_id TEXT NOT NULL REFERENCES notebooks(id) ON DELETE CASCADE,
    kind TEXT NOT NULL,
    title TEXT NOT NULL,
    content TEXT NOT NULL DEFAULT '',
    citations TEXT NOT NULL DEFAULT '[]',
    coverage REAL NOT NULL DEFAULT 1,          -- share of the sources that was read
    status TEXT NOT NULL DEFAULT 'ready',      -- writing, ready or error
    progress REAL NOT NULL DEFAULT 0,
    error TEXT,
    created_at TEXT NOT NULL
);
CREATE INDEX notes_notebook ON notes(notebook_id);
CREATE TABLE preferences (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""

SOURCE_COLORS = 6
_JSON_COLUMNS = {"questions", "citations"}

Row = dict[str, Any]


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds")


def _new_id() -> str:
    return str(uuid.uuid4())


def _decode(row: sqlite3.Row) -> Row:
    return {k: json.loads(row[k]) if k in _JSON_COLUMNS else row[k] for k in row.keys()}  # noqa: SIM118


class Store:
    def __init__(self, path: Path):
        self._lock = threading.RLock()
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._db.execute("PRAGMA journal_mode = WAL")
        self._db.execute("PRAGMA foreign_keys = ON")
        # Deleted documents and conversations are erased, not just unlinked.
        self._db.execute("PRAGMA secure_delete = ON")
        version = self._db.execute("PRAGMA user_version").fetchone()[0]
        if version == 0:
            self._db.executescript(
                f"BEGIN; {SCHEMA} PRAGMA user_version = {SCHEMA_VERSION}; COMMIT;"
            )
        elif version != SCHEMA_VERSION:
            raise AppError("newer_data", "This data folder was made by a newer version of ChatDoc+")

    def close(self) -> None:
        with self._lock:
            self._db.close()

    def _all(self, sql: str, *args: Any) -> list[Row]:
        with self._lock, closing(self._db.execute(sql, args)) as cursor:
            return [_decode(row) for row in cursor.fetchall()]

    def _one(self, sql: str, *args: Any) -> Row | None:
        rows = self._all(sql, *args)
        return rows[0] if rows else None

    def _run(self, sql: str, *args: Any) -> int:
        with self._lock, self._db:
            return self._db.execute(sql, args).rowcount

    def _insert(self, table: str, row: Row) -> None:
        columns = ", ".join(row)
        self._run(
            f"INSERT INTO {table} ({columns}) VALUES ({', '.join('?' * len(row))})", *row.values()
        )

    def _update(self, table: str, row_id: str, changes: Row) -> bool:
        assignments = ", ".join(f"{column} = ?" for column in changes)
        values = [json.dumps(v) if k in _JSON_COLUMNS else v for k, v in changes.items()]
        return self._run(f"UPDATE {table} SET {assignments} WHERE id = ?", *values, row_id) > 0

    # Notebooks

    def list_notebooks(self) -> list[Row]:
        return self._all(
            "SELECT n.*, (SELECT COUNT(*) FROM sources s WHERE s.notebook_id = n.id) AS source_count"
            " FROM notebooks n ORDER BY n.updated_at DESC"
        )

    def create_notebook(self, title: str) -> Row:
        now = _now()
        row = {"id": _new_id(), "title": title, "named": 0, "created_at": now, "updated_at": now}
        self._insert("notebooks", row)
        return row

    def get_notebook(self, notebook_id: str) -> Row:
        row = self._one("SELECT * FROM notebooks WHERE id = ?", notebook_id)
        if row is None:
            raise not_found("Notebook")
        return row

    def rename_notebook(self, notebook_id: str, title: str, *, by_user: bool = True) -> None:
        self._update("notebooks", notebook_id, {"title": title, "named": int(by_user)})

    def touch_notebook(self, notebook_id: str) -> None:
        self._update("notebooks", notebook_id, {"updated_at": _now()})

    def delete_notebook(self, notebook_id: str) -> None:
        self._run("DELETE FROM notebooks WHERE id = ?", notebook_id)

    # Sources

    def list_sources(self, notebook_id: str) -> list[Row]:
        return self._all(
            "SELECT s.*, (SELECT COUNT(*) FROM pages p WHERE p.source_id = s.id) AS page_count"
            " FROM sources s WHERE notebook_id = ? ORDER BY created_at, rowid",
            notebook_id,
        )

    def get_source(self, source_id: str) -> Row:
        row = self.find_source(source_id)
        if row is None:
            raise not_found("Source")
        return row

    def find_source(self, source_id: str) -> Row | None:
        return self._one("SELECT * FROM sources WHERE id = ?", source_id)

    def add_source(self, notebook_id: str, name: str, sha256: str, document: ParsedDocument) -> Row:
        source_id = _new_id()
        with self._lock, self._db:
            used = [r["color"] for r in self.list_sources(notebook_id)]
            # The color used least so far, so that neighbors stay easy to tell apart.
            color = min(range(SOURCE_COLORS), key=lambda c: (used.count(c), c))
            try:
                self._db.execute(
                    "INSERT INTO sources (id, notebook_id, name, unit, sha256, color, created_at)"
                    " VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (source_id, notebook_id, name, document.unit, sha256, color, _now()),
                )
            except sqlite3.IntegrityError as exc:
                self.get_notebook(notebook_id)
                raise AppError(
                    "duplicate", "This document is already in the notebook", 409
                ) from exc
            self._db.executemany(
                "INSERT INTO pages VALUES (?, ?, ?)",
                [(source_id, n, text) for n, text in enumerate(document.pages, start=1)],
            )
        return self.get_source(source_id)

    def update_source(self, source_id: str, **changes: Any) -> bool:
        return self._update("sources", source_id, changes)

    def delete_source(self, source_id: str) -> None:
        self._run("DELETE FROM sources WHERE id = ?", source_id)

    def sources_to_index(self, index_key: str) -> list[Row]:
        """Sources whose indexing was interrupted, or done with another embedding model."""
        return self._all(
            "SELECT * FROM sources WHERE status = 'indexing' OR"
            " (status = 'ready' AND index_key IS NOT ?) ORDER BY created_at",
            index_key,
        )

    def sources_without_overview(self) -> list[Row]:
        return self._all("SELECT * FROM sources WHERE status = 'ready' AND summary IS NULL")

    def pages(self, source_id: str, first: int = 1, last: int | None = None) -> list[Row]:
        return self._all(
            "SELECT number, text FROM pages WHERE source_id = ? AND number BETWEEN ? AND ?"
            " ORDER BY number",
            source_id,
            first,
            last if last is not None else 2**31,
        )

    def replace_chunks(self, source_id: str, chunks: Sequence[Chunk]) -> list[str]:
        ids = [_new_id() for _ in chunks]
        with self._lock, self._db:
            self._db.execute("DELETE FROM chunks WHERE source_id = ?", (source_id,))
            self._db.executemany(
                "INSERT INTO chunks VALUES (?, ?, ?, ?, ?, ?)",
                [
                    (chunk_id, source_id, c.page, c.start, c.end, c.section)
                    for chunk_id, c in zip(ids, chunks, strict=True)
                ],
            )
        return ids

    def get_chunks(self, ids: Iterable[str]) -> list[Row]:
        """The passages with these ids, in the same order, with their text and source name."""
        wanted = list(ids)
        rows = self._all(
            "SELECT c.*, s.name AS source_name, s.unit, s.color,"
            " substr(p.text, c.start + 1, c.stop - c.start) AS text"
            " FROM chunks c JOIN sources s ON s.id = c.source_id"
            " JOIN pages p ON p.source_id = c.source_id AND p.number = c.page"
            f" WHERE c.id IN ({', '.join('?' * len(wanted))})",
            *wanted,
        )
        by_id = {row["id"]: row for row in rows}
        return [by_id[i] for i in wanted if i in by_id]

    # Conversation

    def list_messages(self, notebook_id: str) -> list[Row]:
        return self._all("SELECT * FROM messages WHERE notebook_id = ? ORDER BY rowid", notebook_id)

    def get_message(self, message_id: str) -> Row:
        row = self._one("SELECT * FROM messages WHERE id = ?", message_id)
        if row is None:
            raise not_found("Message")
        return row

    def add_message(
        self, notebook_id: str, role: str, content: str, citations: Sequence[Row] = ()
    ) -> Row:
        row = {
            "id": _new_id(),
            "notebook_id": notebook_id,
            "role": role,
            "content": content,
            "citations": json.dumps(list(citations)),
            "created_at": _now(),
        }
        try:
            self._insert("messages", row)
        except sqlite3.IntegrityError as exc:  # the notebook was deleted meanwhile
            raise not_found("Notebook") from exc
        return {**row, "citations": list(citations)}

    def clear_messages(self, notebook_id: str) -> None:
        self._run("DELETE FROM messages WHERE notebook_id = ?", notebook_id)

    # Notes

    def list_notes(self, notebook_id: str) -> list[Row]:
        return self._all(
            "SELECT * FROM notes WHERE notebook_id = ? ORDER BY rowid DESC", notebook_id
        )

    def add_note(self, notebook_id: str, kind: str, title: str, **fields: Any) -> Row:
        note_id = _new_id()
        self._insert(
            "notes",
            {
                "id": note_id,
                "notebook_id": notebook_id,
                "kind": kind,
                "title": title,
                "created_at": _now(),
                **{k: json.dumps(v) if k in _JSON_COLUMNS else v for k, v in fields.items()},
            },
        )
        return self.get_note(note_id)

    def get_note(self, note_id: str) -> Row:
        row = self._one("SELECT * FROM notes WHERE id = ?", note_id)
        if row is None:
            raise not_found("Note")
        return row

    def update_note(self, note_id: str, **changes: Any) -> bool:
        return self._update("notes", note_id, changes)

    def delete_note(self, note_id: str) -> None:
        self._run("DELETE FROM notes WHERE id = ?", note_id)

    def fail_unfinished_notes(self) -> None:
        self._run(
            "UPDATE notes SET status = 'error', error = 'interrupted' WHERE status = 'writing'"
        )

    # Preferences

    def get_preference(self, key: str) -> str | None:
        row = self._one("SELECT value FROM preferences WHERE key = ?", key)
        return row["value"] if row else None

    def set_preference(self, key: str, value: str) -> None:
        self._run("INSERT OR REPLACE INTO preferences VALUES (?, ?)", key, value)
