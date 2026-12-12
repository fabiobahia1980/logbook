"""Hybrid retrieval: vectors + BM25 keyword search, fused with reciprocal-rank fusion.

Why hybrid: on a real agent corpus, vectors alone miss literal strings (paths, ids, error
text) and keyword search alone misses paraphrase. Measured on 40 frozen cases over ~8k
chunks: vector 72% hit@5, BM25 88%, fused 93%.

Keyword search uses SQLite FTS5 when the source store exposes it (Hermes keeps
`messages_fts`) and silently degrades to vector-only when it does not.
"""
from __future__ import annotations

import re
import sqlite3
import time

from . import config

RRF_K = 60
STOP = {
    "the", "and", "for", "with", "that", "this", "from", "have", "was", "were", "are", "not",
    "but", "you", "your", "our", "they", "them", "then", "than", "what", "when", "which",
    "who", "how", "why", "all", "any", "can", "will", "would", "should", "about", "into",
    "uma", "que", "para", "com", "nao", "não", "por", "dos", "das", "como", "mais", "mas",
    "seu", "sua", "ele", "ela", "isso", "isto", "aqui", "onde", "qual", "quais", "sobre",
}

_col = None
_fts_checked: bool | None = None


def collection():
    global _col
    if _col is None:
        import chromadb

        _col = chromadb.PersistentClient(path=str(config.store_dir())).get_collection(
            config.COLLECTION
        )
    return _col


def _connect_ro() -> sqlite3.Connection | None:
    try:
        con = sqlite3.connect(f"file:{config.source_db()}?mode=ro", uri=True, timeout=10)
        con.row_factory = sqlite3.Row
        return con
    except Exception:
        return None


def fts_available() -> bool:
    global _fts_checked
    if _fts_checked is None:
        con = _connect_ro()
        if con is None:
            _fts_checked = False
        else:
            try:
                row = con.execute(
                    "SELECT name FROM sqlite_master WHERE name='messages_fts' LIMIT 1"
                ).fetchone()
                _fts_checked = row is not None
            except Exception:
                _fts_checked = False
            finally:
                con.close()
    return bool(_fts_checked)


def terms(query: str, limit: int = 24) -> list[str]:
    """More terms than before: needle queries are literal sentences, and the old cap of 12
    truncated them before FTS5 saw the distinctive ones."""
    seen, out = set(), []
    for t in re.findall(r"[A-Za-zÀ-ÿ0-9][A-Za-zÀ-ÿ0-9_.\-]{1,}", query):
        t = t.lower()
        if t in STOP or t in seen:
            continue
        seen.add(t)
        out.append(t)
        if len(out) >= limit:
            break
    return out


def fts_hits(query: str, limit: int = 40, where: dict | None = None) -> list[dict]:
    ts = terms(query)
    if not ts or not fts_available():
        return []
    con = _connect_ro()
    if con is None:
        return []
    expr = " OR ".join(f'"{t}"' for t in ts)
    try:
        rows = con.execute(
            "SELECT rowid FROM messages_fts WHERE messages_fts MATCH ? ORDER BY rank LIMIT ?",
            (expr, limit),
        ).fetchall()
    except Exception:
        return []
    ids = [r[0] for r in rows]
    if not ids:
        return []
    qm = ",".join("?" * len(ids))
    sql = (
        "SELECT m.id, m.session_id, m.role, m.tool_name, m.timestamp, m.content, s.title "
        "FROM messages m JOIN sessions s ON s.id = m.session_id "
        f"WHERE m.id IN ({qm}) AND COALESCE(m.active,1)=1 AND m.content IS NOT NULL"
    )
    params: list = list(ids)
    w = where or {}
    if w.get("session"):
        sql += " AND m.session_id = ?"
        params.append(w["session"])
    if w.get("role"):
        sql += " AND m.role = ?"
        params.append(w["role"])
    if w.get("since"):
        sql += " AND m.timestamp >= ?"
        params.append(w["since"])
    try:
        rows = con.execute(sql, params).fetchall()
    finally:
        con.close()
    order = {mid: i for i, mid in enumerate(ids)}
    out = []
    for r in sorted(rows, key=lambda r: order.get(r["id"], 999)):
        out.append(
            {
                "msg_id": r["id"],
                "session_id": r["session_id"],
                "role": r["role"],
                "tool": r["tool_name"] or "",
                "date": time.strftime("%Y-%m-%d", time.localtime(r["timestamp"])) if r["timestamp"] else "",
                "title": (r["title"] or "")[:200],
                "text": (r["content"] or "")[:6000],
                "matched": "fts",
            }
        )
    return out


def _chroma_where(where: dict | None) -> dict | None:
    if not where:
        return None
    conds = []
    if where.get("session"):
        conds.append({"session_id": where["session"]})
    if where.get("role"):
        conds.append({"role": where["role"]})
    if where.get("since"):
        conds.append({"ts": {"$gte": where["since"]}})
    if not conds:
        return None
    return conds[0] if len(conds) == 1 else {"$and": conds}


def vector_hits(query: str, limit: int = 40, where: dict | None = None) -> list[dict]:
    res = collection().query(
        query_texts=[query],
        n_results=max(limit, 1),
        where=_chroma_where(where),
        include=["documents", "metadatas", "distances"],
    )
    docs = (res.get("documents") or [[]])[0]
    metas = (res.get("metadatas") or [[]])[0]
    dists = (res.get("distances") or [[]])[0]
    out = []
    for doc, m, d in zip(docs, metas, dists):
        body = doc or ""
        if "\n" in body:
            body = body.split("\n", 1)[1]
        out.append(
            {
                "msg_id": m.get("msg_id"),
                "session_id": m.get("session_id", ""),
                "role": m.get("role", ""),
                "tool": m.get("tool_name", ""),
                "date": m.get("date", ""),
                "title": m.get("title", ""),
                "text": body,
                "similarity": round(1 - d, 3),
                "matched": "vector",
            }
        )
    return out


def search(query: str, k: int = 5, where: dict | None = None, mode: str = "hybrid") -> list[dict]:
    """Top-k passages. mode: hybrid (default) | vector | fts."""
    if mode == "vector":
        return vector_hits(query, limit=max(k * 4, 20), where=where)[:k]
    if mode == "fts":
        return fts_hits(query, limit=max(k * 4, 20), where=where)[:k]

    pool = max(k * 4, 20)
    v = vector_hits(query, limit=pool, where=where)
    f = fts_hits(query, limit=pool, where=where)
    scores: dict = {}
    by_id: dict = {}
    for name, lst in (("v", v), ("f", f)):
        for rank, h in enumerate(lst):
            mid = h.get("msg_id")
            if mid is None:
                continue
            scores[mid] = scores.get(mid, 0.0) + 1.0 / (RRF_K + rank + 1)
            if mid not in by_id or (name == "v" and by_id[mid].get("matched") == "fts"):
                by_id[mid] = dict(h)
    ranked = sorted(scores.items(), key=lambda kv: -kv[1])[: k * 2]
    out = []
    seen_sessions: dict = {}
    for mid, score in ranked:
        h = by_id[mid]
        # one chunk per message is enough for a reader; collapse duplicates
        if any(o.get("msg_id") == mid for o in out):
            continue
        h["rrf"] = round(score, 5)
        h.setdefault("similarity", 0.5)  # fts-only hits: neutral, not a fake cosine
        out.append(h)
        if len(out) >= k:
            break
    return out
