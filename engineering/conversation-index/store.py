"""Local, append-preserving SQLite store for human-facing conversation excerpts."""
from __future__ import annotations

import os
from pathlib import Path
import re
import sqlite3
import stat
from datetime import datetime, timezone

from history import parse

SCHEMA = 1
DB_DEFAULT = Path.home() / ".local" / "share" / "playbook" / "conversation-index.sqlite3"
SECRET_PATTERNS = (
    re.compile(r"\b(?:sk-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9_]{20,}|github_pat_[A-Za-z0-9_]{20,})\b"),
    re.compile(r"(?i)\b(Bearer\s+)[^\s\"']{12,}"),
    re.compile(r"(?i)\b([A-Z0-9_]*(?:TOKEN|SECRET|PASSWORD|API_KEY)\s*=\s*)[^\s\"']{8,}"),
)


def scrub(text: str) -> str:
    for i, pattern in enumerate(SECRET_PATTERNS):
        text = pattern.sub("[REDACTED]" if i == 0 else r"\1[REDACTED]", text)
    return text


def stamp() -> str:
    return datetime.now(timezone.utc).isoformat()


def open_db(path: Path) -> sqlite3.Connection:
    path = path.expanduser().absolute()
    if path.is_symlink():
        raise ValueError("Database path cannot be a symlink")
    if path.exists() and (not path.is_file() or path.stat().st_nlink != 1):
        raise ValueError("Database is not a private regular file")
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    if os.name != "nt":
        os.chmod(path.parent, 0o700) if path.parent.name == "playbook" else None
    existed = path.exists()
    db = sqlite3.connect(str(path), timeout=15)
    db.row_factory = sqlite3.Row
    # Literal, case-insensitive substring matching; SQL LIKE wildcards must not
    # broaden the set of private projects sent to a remote embedding provider.
    db.create_function("project_contains", 2,
                       lambda project, needle: int(needle.casefold() in project.casefold()),
                       deterministic=True)
    if not existed and os.name != "nt":
        os.chmod(path, 0o600)
    db.execute("PRAGMA busy_timeout=15000")
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA synchronous=FULL")
    db.execute("PRAGMA secure_delete=ON")
    db.execute("PRAGMA foreign_keys=ON")
    db.executescript("""
        CREATE TABLE IF NOT EXISTS info (key TEXT PRIMARY KEY, value TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS sessions (
            provider TEXT NOT NULL, sid TEXT NOT NULL,
            project TEXT NOT NULL DEFAULT '', source TEXT NOT NULL,
            first_seen TEXT NOT NULL, last_seen TEXT NOT NULL,
            PRIMARY KEY(provider,sid)
        );
        CREATE TABLE IF NOT EXISTS sources (
            provider TEXT NOT NULL, source TEXT NOT NULL, sid TEXT NOT NULL,
            size INTEGER NOT NULL, mtime_ns INTEGER NOT NULL,
            indexed_at TEXT NOT NULL,
            PRIMARY KEY(provider,source)
        );
        CREATE TABLE IF NOT EXISTS forgotten (
            provider TEXT NOT NULL, sid TEXT NOT NULL,
            forgotten_at TEXT NOT NULL,
            PRIMARY KEY(provider,sid)
        );
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY, provider TEXT NOT NULL, sid TEXT NOT NULL,
            pos INTEGER NOT NULL, role TEXT NOT NULL,
            text TEXT NOT NULL, text_hash TEXT NOT NULL,
            timestamp TEXT NOT NULL, source TEXT NOT NULL,
            FOREIGN KEY(provider,sid) REFERENCES sessions(provider,sid) ON DELETE CASCADE,
            UNIQUE(provider,sid,pos)
        );
        CREATE VIRTUAL TABLE IF NOT EXISTS messages_fts USING fts5(
            text, content='messages', content_rowid='id', tokenize='unicode61'
        );
        CREATE TRIGGER IF NOT EXISTS msg_ai AFTER INSERT ON messages BEGIN
            INSERT INTO messages_fts(rowid,text) VALUES(new.id,new.text);
        END;
        CREATE TRIGGER IF NOT EXISTS msg_ad AFTER DELETE ON messages BEGIN
            INSERT INTO messages_fts(messages_fts,rowid,text)
            VALUES('delete',old.id,old.text);
        END;
        CREATE TRIGGER IF NOT EXISTS msg_au AFTER UPDATE OF text ON messages BEGIN
            INSERT INTO messages_fts(messages_fts,rowid,text)
            VALUES('delete',old.id,old.text);
            INSERT INTO messages_fts(rowid,text) VALUES(new.id,new.text);
        END;
        CREATE TABLE IF NOT EXISTS vectors (
            message_id INTEGER NOT NULL REFERENCES messages(id) ON DELETE CASCADE,
            chunk_index INTEGER NOT NULL, chunk_start INTEGER NOT NULL,
            model TEXT NOT NULL, text_hash TEXT NOT NULL,
            embedding BLOB NOT NULL,
            PRIMARY KEY(message_id,chunk_index)
        );
        CREATE INDEX IF NOT EXISTS messages_project ON messages(provider,sid,pos);
        CREATE INDEX IF NOT EXISTS vectors_model ON vectors(model);
    """)
    with db:
        row = db.execute("SELECT value FROM info WHERE key='schema'").fetchone()
        if row and int(row[0]) != SCHEMA:
            raise ValueError("Unsupported database schema; use a compatible version")
        if not row:
            db.execute("INSERT INTO info(key,value) VALUES('schema',?)", (str(SCHEMA),))
    return db


def sha(text: str) -> str:
    import hashlib
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def safe_file(path: Path, roots: list[Path]) -> Path:
    if path.is_symlink():
        raise ValueError("Symlinked session files are excluded")
    absolute = path.expanduser().resolve(strict=True)
    if not absolute.is_file() or absolute.suffix != ".jsonl":
        raise ValueError("Not a persisted JSONL session")
    if absolute.stat().st_nlink != 1:
        raise ValueError("Linked session files are excluded")
    if "subagents" in absolute.parts or absolute.name.startswith("agent-"):
        raise ValueError("Internal agent transcripts are excluded")
    if not any(absolute.is_relative_to(root.expanduser().resolve(strict=True)) for root in roots):
        raise ValueError("Transcript path is outside configured source roots")
    return absolute


def ingest(db: sqlite3.Connection, path: Path, provider: str, roots: list[Path],
           *, finalized: bool = False, exclude_projects: tuple[str,...] = (),
           max_bytes: int = 256 * 1024 * 1024) -> dict:
    if provider not in {"codex", "claude"}:
        raise ValueError("Unsupported provider")
    path = safe_file(path, roots)
    statinfo = path.stat()
    if statinfo.st_size > max_bytes:
        return {"status": "skipped_large", "path": str(path), "bytes": statinfo.st_size}
    existing = db.execute("SELECT size,mtime_ns FROM sources WHERE provider=? AND source=?",
                          (provider, str(path))).fetchone()
    if existing and existing["size"] == statinfo.st_size and existing["mtime_ns"] == statinfo.st_mtime_ns and not finalized:
        return {"status": "unchanged", "path": str(path)}
    result = parse(path, provider, finalized=finalized)
    # Guard against mid-read rotation: an incomplete read must not replace a
    # previous good snapshot. Reconciliation never deletes past messages.
    after = path.stat()
    if (statinfo.st_size, statinfo.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        return {"status": "source_changed_retry", "path": str(path)}
    sid = result["session_id"]
    if any(word.casefold() in result["project"].casefold()
           for word in exclude_projects if word):
        return {"status": "excluded_project", "path": str(path)}
    messages = result["messages"]
    if not messages:
        return {"status": "no_eligible_messages", "path": str(path)}
    now = stamp()
    db.execute("BEGIN IMMEDIATE")
    try:
        # Serialize with forget and other imports; do not commit a stale read.
        if db.execute("SELECT 1 FROM forgotten WHERE provider=? AND sid=?",
                      (provider,sid)).fetchone():
            db.rollback()
            return {"status": "forgotten", "path": str(path)}
        current = path.stat()
        if (statinfo.st_size, statinfo.st_mtime_ns) != (current.st_size, current.st_mtime_ns):
            db.rollback()
            return {"status": "source_changed_retry", "path": str(path)}
        previous = db.execute("SELECT pos,role,text,timestamp,source FROM messages WHERE provider=? AND sid=? ORDER BY pos",
                              (provider,sid)).fetchall()
        for old, new in zip(previous, messages):
            if (old["role"] != new["role"] or old["timestamp"] != (new["timestamp"] or "")
                    or (old["source"] != str(path) and old["text"] != scrub(new["text"]))):
                db.rollback()
                return {"status": "ambiguous_snapshot", "path": str(path)}
        db.execute("""
            INSERT INTO sessions(provider,sid,project,source,first_seen,last_seen)
            VALUES(?,?,?,?,?,?)
            ON CONFLICT(provider,sid) DO UPDATE SET
            project=CASE WHEN excluded.project!='' THEN excluded.project ELSE sessions.project END,
            source=excluded.source,last_seen=excluded.last_seen
        """, (provider,sid,result["project"],str(path),now,now))
        for pos, msg in enumerate(messages):
            text = scrub(msg["text"])
            db.execute("""
                INSERT INTO messages(provider,sid,pos,role,text,text_hash,timestamp,source)
                VALUES(?,?,?,?,?,?,?,?)
                ON CONFLICT(provider,sid,pos) DO UPDATE SET
                role=excluded.role,text=excluded.text,text_hash=excluded.text_hash,
                timestamp=excluded.timestamp,source=excluded.source
            """, (provider,sid,pos,msg["role"],text,sha(text),
                  msg["timestamp"],str(path)))
        db.execute("""
            INSERT INTO sources(provider,source,sid,size,mtime_ns,indexed_at)
            VALUES(?,?,?,?,?,?)
            ON CONFLICT(provider,source) DO UPDATE SET
            sid=excluded.sid,size=excluded.size,mtime_ns=excluded.mtime_ns,
            indexed_at=excluded.indexed_at
        """, (provider,str(path),sid,statinfo.st_size,statinfo.st_mtime_ns,now))
        db.commit()
    except BaseException:
        db.rollback()
        raise
    return {"status": "indexed", "provider": provider, "session_id": sid,
            "messages": len(messages), "path": str(path)}


def sources_from_home() -> list[tuple[str,Path]]:
    codex_home = Path(os.environ.get("CODEX_HOME", str(Path.home() / ".codex"))).expanduser()
    return [(provider, path) for provider, paths in {
        "codex": (codex_home / "sessions", codex_home / "archived_sessions"),
        "claude": (Path.home() / ".claude" / "projects",)
    }.items() for path in paths if path.is_dir()]


def scan(db: sqlite3.Connection, sources: list[tuple[str,Path]], *,
         limit: int = 0, finalized: bool = False,
         exclude_projects: tuple[str,...] = ()) -> dict:
    count = {"indexed":0, "unchanged":0,"skipped":0,"failed":0}
    errors: list[str] = []
    processed = 0
    for provider, root in sources:
        if not root.is_dir() or root.is_symlink():
            errors.append(f"Unavailable source root ({provider}): {root}")
            continue
        for directory, subdirs, filenames in os.walk(root, followlinks=False):
            subdirs[:] = [name for name in subdirs if name != "subagents"
                          and not (Path(directory)/name).is_symlink()]
            for name in sorted(filenames):
                if not name.endswith(".jsonl") or name.startswith("agent-"):
                    continue
                if limit and processed >= limit:
                    return {"counts": count, "errors": errors}
                processed += 1
                try:
                    file_path = Path(directory)/name
                    entry = ingest(db, file_path, provider, [root],
                                   finalized=finalized,
                                   exclude_projects=exclude_projects)
                    state = entry["status"]
                    if state in {"ambiguous_snapshot", "source_changed_retry"}:
                        errors.append(f"{provider}:{name}: {state}")
                    count["indexed" if state == "indexed" else "unchanged" if state == "unchanged" else "skipped"] += 1
                except (OSError,ValueError,sqlite3.Error) as exc:
                    count["failed"] += 1
                    errors.append(f"{provider}:{name}: {type(exc).__name__}")
    return {"counts": count, "errors": errors}


def forget(db: sqlite3.Connection, provider: str, sid: str) -> int:
    # Durable tombstone: a later backfill must not re-import a forgotten session.
    with db:
        db.execute("INSERT OR IGNORE INTO forgotten(provider,sid,forgotten_at) VALUES(?,?,?)",
                   (provider,sid,stamp()))
        rows = db.execute("SELECT count(*) FROM messages WHERE provider=? AND sid=?",
                          (provider,sid)).fetchone()[0]
        db.execute("DELETE FROM sessions WHERE provider=? AND sid=?", (provider,sid))
        db.execute("DELETE FROM sources WHERE provider=? AND sid=?", (provider,sid))
    return rows


def status(db: sqlite3.Connection) -> dict:
    sessions = db.execute("SELECT count(*) FROM sessions").fetchone()[0]
    messages = db.execute("SELECT count(*) FROM messages").fetchone()[0]
    vectors = db.execute("""
        SELECT count(DISTINCT v.message_id) FROM vectors v
        JOIN messages m ON m.id=v.message_id
        WHERE v.text_hash=m.text_hash AND v.chunk_index=0
    """).fetchone()[0]
    return {"sessions":sessions,"messages":messages,"semantic_vectors_current":vectors,
            "semantic_vectors_pending":messages-vectors,
            "fts":"available","semantic":"ready" if messages and vectors==messages else "partial_or_uninitialized",
            "meaning":"Search history only. Not canonical project state or proof of execution."}
