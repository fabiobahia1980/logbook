"""Index an agent's transcript store into a local ChromaDB collection.

Read-only on the source DB. Incremental via a message-id watermark, so it is cheap to
run on a schedule and never rewrites history.
"""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
import time
from pathlib import Path

from . import config

CHUNK_CHARS = 1200
CHUNK_OVERLAP = 200
MIN_CONTENT = 25
MAX_CONTENT = 6000  # cap per message so one tool dump cannot dominate retrieval
INCLUDE_HEADER = True  # [date] role · session: title — off = embed the bare body

SKIP_PREFIXES = ("[PRIOR CONTEXT", "CONTEXT:", "[IMPORTANT", "[Note:")


def connect_ro(db: Path) -> sqlite3.Connection:
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=30)
    con.row_factory = sqlite3.Row
    return con


def chunk(text: str) -> list[str]:
    text = text.strip()
    if len(text) <= CHUNK_CHARS:
        return [text]
    out: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + CHUNK_CHARS, len(text))
        if end < len(text):
            window = text[start:end]
            cut = max(window.rfind("\n"), window.rfind(". "))
            if cut > int(CHUNK_CHARS * 0.6):
                end = start + cut + 1
        piece = text[start:end].strip()
        if piece:
            out.append(piece)
        if end >= len(text):
            break
        start = max(end - CHUNK_OVERLAP, start + 1)
    return out


_EF = None


def embed_batch(texts: list[str]) -> list[list[float]]:
    """Embed with ChromaDB's default model (all-MiniLM-L6-v2 via onnxruntime)."""
    global _EF
    if _EF is None:
        from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2

        _EF = ONNXMiniLM_L6_V2()
    out: list[list[float]] = []
    for i in range(0, len(texts), 128):
        out.extend(_EF(texts[i : i + 128]))
    return out


def load_state(path: Path) -> dict:
    if path.exists():
        try:
            return json.loads(path.read_text())
        except Exception:
            pass
    return {"last_msg_id": 0, "collection": config.COLLECTION}


def save_state(path: Path, state: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=2))


def fetch_rows(con: sqlite3.Connection, after_id: int, limit: int | None, roles: tuple[str, ...]) -> list[sqlite3.Row]:
    marks = ",".join("?" * len(roles))
    sql = f"""
        SELECT m.id, m.session_id, m.role, m.content, m.timestamp, m.tool_name,
               s.title, s.source, s.started_at
        FROM messages m
        JOIN sessions s ON s.id = m.session_id
        WHERE m.id > ?
          AND m.content IS NOT NULL
          AND length(m.content) >= ?
          AND m.role IN ({marks})
          AND COALESCE(m.active, 1) = 1
          AND COALESCE(m.display_kind, '') NOT IN ('notice', 'system')
          AND m.content NOT LIKE '[PRIOR CONTEXT%'
          AND m.content NOT LIKE 'CONTEXT:%'
          AND m.content NOT LIKE '[IMPORTANT%'
          AND m.content NOT LIKE '[Note:%'
        ORDER BY m.id
    """
    params: list = [after_id, MIN_CONTENT, *roles]
    if limit is not None:
        sql += " LIMIT ?"
        params.append(limit)
    return con.execute(sql, params).fetchall()


def run(rebuild: bool = False, limit: int | None = None, batch: int = 256, roles: tuple[str, ...] = ("user", "assistant", "tool"), quiet: bool = False) -> dict:
    db = config.source_db()
    store = config.store_dir()
    state_path = config.state_file()
    if not db.exists():
        raise FileNotFoundError(f"source db not found: {db}")

    import chromadb

    store.mkdir(parents=True, exist_ok=True)
    state = load_state(state_path)
    client = chromadb.PersistentClient(path=str(store))
    if rebuild:
        try:
            client.delete_collection(config.COLLECTION)
        except Exception:
            pass
        state = {"last_msg_id": 0, "collection": config.COLLECTION}
    col = client.get_or_create_collection(
        name=config.COLLECTION,
        metadata={"hnsw:space": "cosine", "embedding": "all-MiniLM-L6-v2"},
    )

    con = connect_ro(db)
    rows = fetch_rows(con, state["last_msg_id"], limit, roles)
    if not rows:
        return {"messages": 0, "chunks": 0, "total": int(col.count()), "last_msg_id": state["last_msg_id"]}

    t0 = time.time()
    pending_ids: list[str] = []
    pending_docs: list[str] = []
    pending_meta: list[dict] = []
    indexed = 0
    max_id = state["last_msg_id"]

    def flush() -> None:
        nonlocal pending_ids, pending_docs, pending_meta, indexed
        if not pending_ids:
            return
        col.upsert(
            ids=pending_ids,
            documents=pending_docs,
            metadatas=pending_meta,
            embeddings=embed_batch(list(pending_docs)),
        )
        indexed += len(pending_ids)
        pending_ids, pending_docs, pending_meta = [], [], []
        if not quiet:
            rate = indexed / max(time.time() - t0, 1e-6)
            print(f"  {indexed} chunks ({rate:.0f}/s)", flush=True)

    for row in rows:
        max_id = max(max_id, row["id"])
        title = (row["title"] or "").strip()
        tool_name = (row["tool_name"] or "").strip()
        when = time.strftime("%Y-%m-%d", time.localtime(row["timestamp"])) if row["timestamp"] else ""
        label = f"tool:{tool_name}" if row["role"] == "tool" and tool_name else row["role"]
        header = (f"[{when}] {label}" + (f" · session: {title}" if title else "")) if INCLUDE_HEADER else ""
        for i, piece in enumerate(chunk(row["content"][:MAX_CONTENT])):
            pending_ids.append(f"{row['id']}:{i}")
            pending_docs.append(f"{header}\n{piece}" if header else piece)
            pending_meta.append(
                {
                    "msg_id": int(row["id"]),
                    "session_id": str(row["session_id"]),
                    "role": row["role"],
                    "tool_name": tool_name[:60],
                    "chunk_index": i,
                    "ts": float(row["timestamp"] or 0),
                    "date": when,
                    "title": title[:200],
                    "source": (row["source"] or "")[:40],
                }
            )
            if len(pending_ids) >= batch:
                flush()
    flush()

    # notes: the write half. Re-indexed only when the notes directory changes.
    note_stats = index_notes(col, state, quiet=quiet)

    state["last_msg_id"] = max_id
    state["indexed_chunks"] = int(col.count())
    save_state(state_path, state)
    return {
        "messages": len(rows),
        "chunks": indexed,
        "notes": note_stats["chunks"],
        "total": int(col.count()),
        "last_msg_id": max_id,
        "seconds": round(time.time() - t0, 1),
    }


def index_notes(col, state: dict, quiet: bool = False) -> dict:
    """Upsert note chunks; skip the whole pass when nothing changed."""
    from . import notes

    fp = notes.notes_fingerprint()
    if state.get("notes_fingerprint") == fp and state.get("notes_seen"):
        return {"chunks": 0, "skipped": True}
    chunks = notes.chunks()
    if not chunks:
        state["notes_fingerprint"] = fp
        return {"chunks": 0, "skipped": False}
    ids = [c["id"] for c in chunks]
    col.upsert(
        ids=ids,
        documents=[c["document"] for c in chunks],
        metadatas=[c["metadata"] for c in chunks],
        embeddings=embed_batch([c["document"] for c in chunks]),
    )
    state["notes_fingerprint"] = fp
    state["notes_seen"] = ids[-2000:]
    if not quiet:
        print(f"  notes: {len(ids)} chunks", flush=True)
    return {"chunks": len(ids), "skipped": False}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="logbook index")
    ap.add_argument("--rebuild", action="store_true")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--batch", type=int, default=256)
    ap.add_argument("--roles", default="user,assistant,tool")
    args = ap.parse_args(argv)
    roles = tuple(r.strip() for r in args.roles.split(",") if r.strip())
    try:
        res = run(rebuild=args.rebuild, limit=args.limit, batch=args.batch, roles=roles)
    except FileNotFoundError as exc:
        print(exc, file=sys.stderr)
        return 2
    print(
        f"indexed {res['messages']} messages → {res['chunks']} chunks"
        f"{(' in ' + str(res['seconds']) + 's') if 'seconds' in res else ''}"
        f"; collection total {res['total']}; last_msg_id={res['last_msg_id']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
