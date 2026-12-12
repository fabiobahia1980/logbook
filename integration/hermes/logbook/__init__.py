"""logbook — Hermes memory provider over the local logbook engine.

This adapter is the ONLY Hermes-specific file. It never imports chromadb: it talks to
`logbook serve` over localhost, so Hermes's managed venv stays clean and a dead sidecar
can only lose recall, never break a turn.

Install:  logbook install-hermes   (symlinks this directory into ~/.hermes/plugins/logbook)
"""
from __future__ import annotations

import json
import logging
import os
import socket
import subprocess
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from agent.memory_provider import MemoryProvider
from tools.registry import tool_error

logger = logging.getLogger(__name__)

# repo root: <repo>/integration/hermes/logbook/__init__.py
REPO = Path(__file__).resolve().parents[2]
VENV_PY = REPO / ".venv" / "bin" / "python"
MEM_HOME = Path(os.environ.get("MEM_HOME", Path.home() / ".logbook")).expanduser()
STORE = Path(os.environ.get("MEM_STORE", MEM_HOME / "store")).expanduser()
DEFAULT_PORT = int(os.environ.get("MEM_PORT", "7799"))

SEARCH_SCHEMA = {
    "name": "recall_search",
    "description": (
        "Search this agent's own memory: past sessions (verbatim) and written notes. "
        "Use it before saying you don't remember something, and whenever the user "
        "references earlier work, decisions, paths, errors, or preferences."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "Natural-language query."},
            "k": {"type": "integer", "description": "Results to return (default 5, max 12)."},
            "mode": {"type": "string", "enum": ["hybrid", "fts", "vector"],
                     "description": "fts for literal strings (paths, ids, errors)."},
            "role": {"type": "string", "enum": ["user", "assistant", "tool", "note"]},
            "since": {"type": "string", "description": "Only messages on/after this date (YYYY-MM-DD)."},
        },
        "required": ["query"],
    },
}


class LogbookProvider(MemoryProvider):
    def __init__(self) -> None:
        self._port = DEFAULT_PORT
        self._base = f"http://127.0.0.1:{DEFAULT_PORT}"
        self._session_id = ""
        self._sidecar: subprocess.Popen | None = None
        self._start_lock = threading.Lock()
        self._cache_lock = threading.Lock()
        self._cache: str = ""
        self._cache_query: str = ""
        self._down_until: float = 0.0

    # -- lifecycle ---------------------------------------------------------
    @property
    def name(self) -> str:
        return "logbook"

    def is_available(self) -> bool:
        return (STORE / "chroma.sqlite3").exists()

    def unavailable_reason(self) -> str:
        return f"no logbook index at {STORE} — run: {REPO}/.venv/bin/logbook index"

    def initialize(self, session_id: str, **kwargs) -> None:
        self._session_id = session_id
        self._port = int(os.environ.get("MEM_PORT", DEFAULT_PORT))
        self._base = f"http://127.0.0.1:{self._port}"
        threading.Thread(target=self._ensure_sidecar, daemon=True).start()

    def system_prompt_block(self) -> str:
        return (
            "Long-term memory is available via the `recall_search` tool: verbatim past "
            "sessions plus written notes. Relevant excerpts may also arrive as a "
            "`[recall]` block. Cite date + session when you use either."
        )

    # -- sidecar -----------------------------------------------------------
    def _healthy(self) -> bool:
        try:
            with urllib.request.urlopen(f"{self._base}/health", timeout=1.5) as r:
                return json.loads(r.read()).get("ok") is True
        except Exception:
            return False

    def _port_open(self) -> bool:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(0.4)
            return s.connect_ex(("127.0.0.1", self._port)) == 0

    def _ensure_sidecar(self) -> None:
        if self._healthy():
            return
        with self._start_lock:
            if self._healthy():
                return
            if not VENV_PY.exists():
                logger.warning("logbook: no venv at %s", VENV_PY)
                return
            if not self._port_open():
                try:
                    # Sanitise the env: inheriting Hermes's PYTHONPATH/VIRTUAL_ENV makes the
                    # sidecar import Hermes modules instead of its own (chromadb then fails).
                    drop = ("PYTHONPATH", "PYTHONHOME", "PYTHONSTARTUP", "VIRTUAL_ENV", "PYTHONSAFEPATH")
                    env = {k: v for k, v in os.environ.items() if k not in drop}
                    env.setdefault("MEM_HOME", str(MEM_HOME))
                    MEM_HOME.mkdir(parents=True, exist_ok=True)
                    log = open(MEM_HOME / "sidecar.log", "a")
                    self._sidecar = subprocess.Popen(
                        [str(VENV_PY), "-m", "logbook.cli", "serve", "--port", str(self._port)],
                        stdout=log,
                        stderr=subprocess.STDOUT,
                        start_new_session=True,
                        cwd=str(REPO),
                        env=env,
                    )
                except Exception:
                    logger.warning("logbook: failed to start sidecar", exc_info=True)
                    return
            deadline = time.time() + 20
            while time.time() < deadline:
                if self._healthy():
                    logger.info("logbook sidecar ready on %s", self._base)
                    return
                time.sleep(0.4)
            logger.warning("logbook: sidecar did not become healthy in 20s")

    def _post(self, path: str, payload: dict, timeout: float = 8.0) -> dict | None:
        def _once() -> dict | None:
            req = urllib.request.Request(
                f"{self._base}{path}",
                data=json.dumps(payload).encode(),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read())

        try:
            return _once()
        except Exception as exc:  # noqa: BLE001 — fail open, always
            logger.debug("logbook %s failed (%s); retrying after sidecar start", path, exc)
        try:
            self._ensure_sidecar()
            out = _once()
            self._down_until = 0.0
            return out
        except Exception as exc:  # noqa: BLE001
            logger.warning("logbook %s unreachable: %s", path, exc)
            self._down_until = time.monotonic() + 60
            return None

    # -- recall hooks ------------------------------------------------------
    @staticmethod
    def _format(hits: list[dict]) -> str:
        if not hits:
            return ""
        lines = ["[recall] verbatim excerpts from earlier sessions (semantic search):"]
        kept = 0
        for h in hits:
            if h.get("matched") != "fts" and h.get("similarity", 0) < 0.35:
                continue
            who = h.get("role") or "?"
            if h.get("tool"):
                who += f":{h['tool']}"
            head = f"- {h.get('date') or '?'} · {who}"
            if h.get("title"):
                head += f" · {h['title'][:60]}"
            body = " ".join((h.get("text") or "").split())
            if not body:
                continue
            lines.append(head)
            lines.append(f"  {body[:380]}")
            kept += 1
        return "\n".join(lines) if kept else ""

    def prefetch(self, query: str, *, session_id: str = "") -> str:
        with self._cache_lock:
            cached, cached_query = self._cache, self._cache_query
            self._cache, self._cache_query = "", ""
        if cached and (not query or cached_query == query):
            return cached
        if not query or not query.strip():
            return ""
        if time.monotonic() < self._down_until:
            return ""
        data = self._post("/search", {"query": query, "k": 3, "snippet": 420}, timeout=2.5)
        return self._format((data or {}).get("hits") or [])

    def queue_prefetch(self, query: str, *, session_id: str = "") -> None:
        if not query or not query.strip():
            return

        def _run() -> None:
            data = self._post("/search", {"query": query, "k": 3, "snippet": 420}, timeout=8.0)
            block = self._format((data or {}).get("hits") or [])
            if block:
                with self._cache_lock:
                    self._cache, self._cache_query = block, query

        threading.Thread(target=_run, daemon=True).start()

    def sync_turn(self, user_content: str, assistant_content: str, *, session_id: str = "", **_kw) -> None:
        return None  # no per-turn writes; indexing is out of band

    def on_session_end(self, messages: list[dict[str, Any]]) -> None:
        def _run() -> None:
            self._post("/reindex", {}, timeout=900.0)

        try:
            threading.Thread(target=_run, daemon=True).start()
        except Exception:
            pass

    def shutdown(self) -> None:
        return None

    # -- tools -------------------------------------------------------------
    def get_tool_schemas(self) -> list[dict[str, Any]]:
        return [SEARCH_SCHEMA]

    def handle_tool_call(self, tool_name: str, args: dict[str, Any], **kwargs) -> str:
        if tool_name != "recall_search":
            return tool_error(f"Unknown tool: {tool_name}")
        query = (args.get("query") or "").strip()
        if not query:
            return tool_error("query is required")
        payload = {
            "query": query,
            "k": min(int(args.get("k") or 5), 12),
            "mode": args.get("mode") or "hybrid",
            "role": args.get("role"),
            "since": args.get("since"),
        }
        data = self._post("/search", payload, timeout=10.0)
        if data is None:
            return tool_error("logbook sidecar unreachable; run: logbook serve")
        return json.dumps(data, ensure_ascii=False)

    # -- config ------------------------------------------------------------
    def get_config_schema(self) -> list[dict[str, Any]]:
        return [
            {"key": "port", "description": "Localhost port for the logbook sidecar.",
             "default": DEFAULT_PORT, "required": False},
        ]


_provider: LogbookProvider | None = None


def register(ctx) -> None:
    global _provider
    _provider = LogbookProvider()
    ctx.register_memory_provider(_provider)
