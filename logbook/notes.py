"""Durable notes — the write half of memory.

Transcripts are mined; *decisions* are written. `logbook remember` appends a dated markdown
note under $MEM_HOME/notes/ and the next index pass makes it searchable with the same
retrieval as conversations. Idempotent: a note file is re-indexed only when its mtime changes.
"""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

from . import config


def notes_dir() -> Path:
    return config.mem_home() / "notes"


def write(text: str, *, tag: str = "general", source: str = "agent") -> Path:
    """Append one dated note. Returns the file it landed in."""
    notes_dir().mkdir(parents=True, exist_ok=True)
    today = time.strftime("%Y-%m-%d")
    path = notes_dir() / f"{today}.md"
    stamp = time.strftime("%H:%M")
    body = text.strip()
    if not body:
        raise ValueError("empty note")
    if not path.exists():
        path.write_text(f"# logbook notes — {today}\n")
    with path.open("a") as fh:
        fh.write(f"\n## {stamp} · {tag} · {source}\n{body}\n")
    return path


def chunks(max_chars: int = 1200) -> list[dict]:
    """Yield note chunks with metadata shaped like transcript chunks."""
    out: list[dict] = []
    for path in sorted(notes_dir().glob("*.md")):
        try:
            text = path.read_text()
        except Exception:
            continue
        date = path.stem
        for i, para in enumerate(p for p in text.split("\n\n") if p.strip()):
            para = para.strip()
            if len(para) < 20:
                continue
            doc = f"[{date}] note\n{para[:max_chars]}"
            key = hashlib.sha256(doc.encode()).hexdigest()[:16]
            out.append(
                {
                    "id": f"note:{date}:{key}",
                    "document": doc,
                    "metadata": {
                        "msg_id": -1,
                        "session_id": f"notes:{date}",
                        "role": "note",
                        "tool_name": "",
                        "chunk_index": i,
                        "ts": path.stat().st_mtime,
                        "date": date,
                        "title": "logbook notes",
                        "source": "notes",
                    },
                }
            )
    return out


def notes_fingerprint() -> str:
    """Cheap change detector over the notes directory."""
    items = []
    for path in sorted(notes_dir().glob("*.md")):
        try:
            st = path.stat()
        except Exception:
            continue
        items.append(f"{path.name}:{int(st.st_mtime)}:{st.st_size}")
    return hashlib.sha256("|".join(items).encode()).hexdigest()[:16]


def load_seen(state: dict) -> set[str]:
    return set(state.get("notes_seen", []))


def save_seen(state: dict, ids: set[str]) -> None:
    state["notes_seen"] = sorted(ids)


def dumps(obj) -> str:
    return json.dumps(obj, ensure_ascii=False)
