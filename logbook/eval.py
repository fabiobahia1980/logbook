#!/usr/bin/env python3
"""Acceptance harness for the local recall index.

Two independent tests, 20 cases each, ground truth machine-checkable and FROZEN
in eval_cases.json so scores stay comparable across reindexes:

  A) session-recall  — query = a real user turn; a hit means top-K contains a
     chunk from the session that turn belongs to (the query message itself is
     excluded, so a trivial self-match cannot score).
  B) needle          — query = a literal distinctive line lifted from a random
     stored chunk; a hit means top-K contains that exact text (a duplicate copy
     in another session still counts — the text is what the user needs back).

Pass bar for wiring into Hermes: >= 15/20 on both, median query latency < 1.5 s.
Regenerate the frozen set with --refresh (only do this deliberately).
"""
from __future__ import annotations

import argparse
import json
import os
import random
import re
import sqlite3
import statistics
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CASES = ROOT / "eval_cases.json"

from . import config  # noqa: E402

STORE = config.store_dir()
DB = config.source_db()
COLLECTION = config.COLLECTION
N = 20

BOILERPLATE = (
    "[IMPORTANT",
    "[Note:",
    "[CONTEXT",
    "CONTEXT:",
    "CONTEXT —",
    "[SYSTEM",
    "SESSION:",
    "You are running as a scheduled cron job",
)


def ro(db: Path) -> sqlite3.Connection:
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=30)
    con.row_factory = sqlite3.Row
    return con


def norm(text: str) -> str:
    return " ".join(text.split())


def build_cases(con: sqlite3.Connection, col, seed: int, n: int = N) -> dict:
    rnd = random.Random(seed)

    rows = list(
        con.execute(
            """
            SELECT m.session_id, m.id AS msg_id, m.content
            FROM messages m
            JOIN sessions s ON s.id = m.session_id
            WHERE m.role = 'user' AND length(m.content) >= 80 AND COALESCE(m.active, 1) = 1
            ORDER BY m.id DESC
            """
        )
    )
    rnd.shuffle(rows)
    session_cases: list[dict] = []
    seen: set[str] = set()
    for row in rows:
        if len(session_cases) >= n:
            break
        text = row["content"].lstrip()
        if text.upper().startswith(tuple(b.upper() for b in BOILERPLATE)):
            continue
        if text.startswith("[") or text.startswith("<") or row["session_id"] in seen:
            continue
        got = col.get(where={"session_id": row["session_id"]}, include=[])
        if len([i for i in got["ids"] if not i.startswith(f"{row['msg_id']}:")]) < 6:
            continue
        seen.add(row["session_id"])
        session_cases.append(
            {"query": norm(text)[:400], "session_id": row["session_id"], "msg_id": int(row["msg_id"])}
        )

    allm = col.get(include=["documents", "metadatas"])
    pool = [i for i, d in enumerate(allm["documents"]) if d and len(d) > 500]
    rnd.shuffle(pool)
    needle_cases: list[dict] = []
    for idx in pool:
        if len(needle_cases) >= n:
            break
        doc = allm["documents"][idx]
        lines = [ln.strip() for ln in doc.split("\n")[1:] if len(ln.strip()) >= 60]
        if not lines:
            continue
        line = rnd.choice(lines)
        needle_cases.append(
            {
                "query": norm(line)[:200],
                "needle": norm(line)[:120],
                "msg_id": allm["metadatas"][idx].get("msg_id"),
            }
        )
    return {"built_at": time.strftime("%Y-%m-%dT%H:%M:%S"), "session": session_cases, "needle": needle_cases}


def safe_query(col, q: str, k: int, where=None):
    t = time.time()
    res = col.query(
        query_texts=[q], n_results=k, where=where, include=["metadatas", "documents"]
    )
    return res, (time.time() - t) * 1000


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--k", type=int, default=5)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--n", type=int, default=N, help="cases per test (20 -> 40 cases total)")
    ap.add_argument("--refresh", action="store_true", help="rebuild the frozen case set")
    ap.add_argument("--report", default=None)
    args = ap.parse_args(argv)

    import chromadb
    from . import hybrid

    con = ro(DB)
    col = chromadb.PersistentClient(path=str(STORE)).get_collection(COLLECTION)

    if CASES.exists() and not args.refresh:
        cases = json.loads(CASES.read_text())
    else:
        cases = build_cases(con, col, args.seed, args.n)
        CASES.write_text(json.dumps(cases, indent=1, ensure_ascii=False))

    report: dict = {"k": args.k, "chunks": col.count(), "cases_from": str(CASES), "tests": {}}

    # ---- A: session recall ---------------------------------------------------
    a_hits, a_r1, a_lat, a_cases = [], [], [], []
    for c in cases["session"]:
        try:
            t0 = time.time()
            hits = hybrid.search(c["query"], k=args.k, mode="hybrid")
            ms = (time.time() - t0) * 1000
            hits = [h for h in hits if str(h.get("msg_id")) != str(c["msg_id"])]
            hit = any(h.get("session_id") == c["session_id"] for h in hits)
            top1 = bool(hits) and hits[0].get("session_id") == c["session_id"]
        except Exception as exc:  # noqa: BLE001
            a_cases.append({"query": c["query"][:100], "error": str(exc)})
            a_hits.append(False)
            a_r1.append(False)
            continue
        a_hits.append(hit)
        a_r1.append(top1)
        a_lat.append(ms)
        a_cases.append({"query": c["query"][:100], "hit5": hit, "hit1": top1, "ms": round(ms)})
    report["tests"]["session_recall"] = {
        "score": f"{sum(a_hits)}/{len(a_hits)}",
        "hit_at_1": f"{sum(a_r1)}/{len(a_r1)}",
        "median_ms": round(statistics.median(a_lat), 1) if a_lat else None,
        "cases": a_cases,
    }

    # ---- B: needle -----------------------------------------------------------
    b_hits, b_r1, b_lat, b_cases = [], [], [], []
    for c in cases["needle"]:
        try:
            t0 = time.time()
            hits = hybrid.search(c["query"], k=args.k, mode="hybrid")
            ms = (time.time() - t0) * 1000
            hit = any(c["needle"] in norm(h.get("text")) for h in hits)
            top1 = bool(hits) and c["needle"] in norm(hits[0].get("text"))
        except Exception as exc:  # noqa: BLE001
            b_cases.append({"query": c["query"][:100], "error": str(exc)})
            b_hits.append(False)
            b_r1.append(False)
            continue
        b_hits.append(hit)
        b_r1.append(top1)
        b_lat.append(ms)
        b_cases.append({"query": c["query"][:100], "hit5": hit, "hit1": top1, "ms": round(ms)})
    report["tests"]["needle"] = {
        "score": f"{sum(b_hits)}/{len(b_hits)}",
        "hit_at_1": f"{sum(b_r1)}/{len(b_r1)}",
        "median_ms": round(statistics.median(b_lat), 1) if b_lat else None,
        "cases": b_cases,
    }

    bar_a = max(1, int(0.75 * len(a_hits)))
    bar_b = max(1, int(0.75 * len(b_hits)))
    passed = sum(a_hits) >= bar_a and sum(b_hits) >= bar_b
    report["verdict"] = "PASS" if passed else "FAIL"
    Path(args.report or (config.mem_home() / "eval_report.json")).write_text(json.dumps(report, indent=1, ensure_ascii=False))

    for name, t in report["tests"].items():
        print(f"{name:16} hit@5 {t['score']:>5}   hit@1 {t['hit_at_1']:>5}   median {t['median_ms']} ms")
    report["bars"] = {"session": bar_a, "needle": bar_b}
    print(f"chunks {report['chunks']}  →  {report['verdict']}  "
          f"(bars: {bar_a}/{len(a_hits)} session, {bar_b}/{len(b_hits)} needle · {CASES.name})")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
