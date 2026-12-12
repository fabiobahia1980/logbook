"""Localhost HTTP sidecar so a tool-calling agent can query the logbook.

Bind 127.0.0.1 only. Endpoints:
  GET  /health   -> {"ok", "chunks", "fts", "home"}
  POST /search   -> {"query","k","mode","role","since","session"} -> {"hits":[...]}
  POST /reindex  -> runs the incremental index and returns its tail
"""
from __future__ import annotations

import argparse
import json
import sys
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import config, hybrid

_index_lock = threading.Lock()
_reindex = {"busy": False, "last": None}


def _search(req: dict) -> dict:
    q = (req.get("query") or "").strip()
    if not q:
        return {"hits": [], "error": "empty query"}
    k = max(1, min(int(req.get("k") or 5), 20))
    snippet = max(120, min(int(req.get("snippet") or 700), 2000))
    mode = (req.get("mode") or "hybrid").lower()
    if mode not in ("hybrid", "vector", "fts"):
        mode = "hybrid"
    where = {}
    if req.get("session"):
        where["session"] = req["session"]
    if req.get("role"):
        where["role"] = req["role"]
    if req.get("since"):
        where["since"] = time.mktime(time.strptime(req["since"], "%Y-%m-%d"))
    with _index_lock:
        hits = hybrid.search(q, k=k, where=where or None, mode=mode)
    out = []
    for h in hits:
        out.append(
            {
                "similarity": h.get("similarity", 0),
                "rrf": h.get("rrf"),
                "matched": h.get("matched"),
                "date": h.get("date", ""),
                "role": h.get("role", ""),
                "tool": h.get("tool", ""),
                "title": h.get("title", ""),
                "session_id": h.get("session_id", ""),
                "msg_id": h.get("msg_id"),
                "text": " ".join((h.get("text") or "").split())[:snippet],
            }
        )
    return {"query": q, "mode": mode, "hits": out}


def _run_reindex() -> dict:
    if _reindex["busy"]:
        return {"ok": False, "error": "already running"}
    _reindex["busy"] = True
    try:
        from . import index

        res = index.run(quiet=True)
        _reindex["last"] = {"at": time.strftime("%Y-%m-%dT%H:%M:%S"), **res}
        return {"ok": True, **res}
    except Exception as exc:  # noqa: BLE001
        _reindex["last"] = {"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "error": str(exc)}
        return {"ok": False, "error": str(exc)}
    finally:
        _reindex["busy"] = False


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def _send(self, code: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):  # quiet
        return

    def do_GET(self):
        if self.path.startswith("/health"):
            try:
                n = hybrid.collection().count()
                self._send(200, {"ok": True, "chunks": n, "fts": hybrid.fts_available(), "home": str(config.mem_home()), "reindex": _reindex})
            except Exception as exc:  # noqa: BLE001
                self._send(500, {"ok": False, "error": str(exc)})
            return
        self._send(404, {"error": "not found"})

    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
            req = json.loads(self.rfile.read(length) or b"{}")
        except Exception as exc:  # noqa: BLE001
            self._send(400, {"error": f"bad json: {exc}"})
            return
        try:
            if self.path.startswith("/search"):
                self._send(200, _search(req))
            elif self.path.startswith("/reindex"):
                self._send(200, _run_reindex())
            else:
                self._send(404, {"error": "not found"})
        except Exception as exc:  # noqa: BLE001
            self._send(500, {"error": str(exc)})


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="logbook serve")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=int(__import__("os").environ.get("MEM_PORT", "7799")))
    args = ap.parse_args(argv)
    if hybrid.collection().count() == 0:
        print("collection is empty — run `logbook index` first", file=sys.stderr)
        return 2
    # Another logbook sidecar may already own the port (launcher + lazy adapter spawn).
    # That is success, not a failure: exit 0 so a KeepAlive job does not crash-loop.
    try:
        with urllib.request.urlopen(f"http://{args.host}:{args.port}/health", timeout=1.5) as r:
            if json.loads(r.read()).get("ok") is True:
                print(f"logbook sidecar already running on {args.host}:{args.port}")
                return 0
    except Exception:
        pass
    try:
        srv = ThreadingHTTPServer((args.host, args.port), Handler)
    except OSError as exc:
        if exc.errno in (48, 98, 10048):  # address in use, non-logbook occupant
            print(f"port {args.port} is taken by something that is not logbook", file=sys.stderr)
            return 3
        raise
    print(f"logbook sidecar on http://{args.host}:{args.port} (chunks={hybrid.collection().count()}, fts={hybrid.fts_available()})", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
