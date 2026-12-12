"""`logbook` CLI — one entry point for the whole distro."""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

from . import __version__, config, notes


def _print_hits(hits: list[dict], snippet: int = 700, as_json: bool = False) -> None:
    if as_json:
        print(json.dumps({"hits": hits}, ensure_ascii=False, indent=1))
        return
    if not hits:
        print("no hits")
        return
    for i, h in enumerate(hits, 1):
        who = h.get("role") or "?"
        if h.get("tool"):
            who += f":{h['tool']}"
        title = f" · {h['title'][:60]}" if h.get("title") else ""
        print(f"\n[{i}] {h.get('date') or '?'} {who}{title}  ({h.get('matched')})")
        print(f"    session {h.get('session_id')}  msg {h.get('msg_id')}")
        print("    " + " ".join((h.get("text") or "").split())[:snippet])


def cmd_init(args) -> int:
    home = config.mem_home()
    home.mkdir(parents=True, exist_ok=True)
    (home / "notes").mkdir(exist_ok=True)
    cfg = {
        "version": __version__,
        "created": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "source_db": str(config.source_db()),
        "store": str(config.store_dir()),
        "embedding": "all-MiniLM-L6-v2",
        "retrieval": "hybrid (vector + FTS5 BM25, RRF)",
    }
    (home / "config.json").write_text(json.dumps(cfg, indent=2))
    print(f"initialised {home}")
    print(f"  source: {cfg['source_db']}")
    print(f"  store:  {cfg['store']}")
    print("next: logbook index")
    return 0


def cmd_index(args) -> int:
    from . import index as idx

    try:
        res = idx.run(rebuild=args.rebuild, limit=args.limit, quiet=args.quiet)
    except FileNotFoundError as exc:
        print(exc, file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(res, ensure_ascii=False))
    else:
        print(
            f"messages {res['messages']} → chunks {res['chunks']} · notes {res.get('notes', 0)}"
            f"{(' · ' + str(res['seconds']) + 's') if 'seconds' in res else ''}"
            f" · total {res['total']} · last_msg_id {res['last_msg_id']}"
        )
    return 0


def cmd_recall(args) -> int:
    from . import hybrid

    q = " ".join(args.query).strip()
    if not q:
        print("empty query", file=sys.stderr)
        return 2
    where = {}
    if args.session:
        where["session"] = args.session
    if args.role:
        where["role"] = args.role
    if args.since:
        where["since"] = time.mktime(time.strptime(args.since, "%Y-%m-%d"))
    hits = hybrid.search(q, k=args.k, where=where or None, mode=args.mode)
    _print_hits(hits, snippet=args.snippet, as_json=args.json)
    return 0 if hits else 1


def cmd_remember(args) -> int:
    text = " ".join(args.text).strip()
    if not text:
        print("nothing to remember", file=sys.stderr)
        return 2
    path = notes.write(text, tag=args.tag)
    print(f"remembered → {path} (index on the next `logbook index`)")
    return 0


def cmd_install_hermes(args) -> int:
    """Symlink the adapter into ~/.hermes/plugins/logbook."""
    repo = Path(__file__).resolve().parent.parent
    src = repo / "integration" / "hermes" / "logbook"
    dst = Path(os.environ.get("HERMES_HOME", "~/.hermes")).expanduser() / "plugins" / "logbook"
    if not src.exists():
        print(f"adapter missing: {src}", file=sys.stderr)
        return 2
    (dst.parent).mkdir(parents=True, exist_ok=True)
    if dst.is_symlink() or dst.exists():
        if dst.resolve() == src.resolve():
            print(f"already installed: {dst} -> {src}")
        else:
            print(f"refusing: {dst} already exists (not ours)", file=sys.stderr)
            return 1
    else:
        dst.symlink_to(src)
        print(f"linked {dst} -> {src}")
    print("next:")
    print("  hermes plugins enable logbook")
    print("  hermes memory setup logbook")
    print("  logbook serve   # or install the launchd unit from integration/launchd/")
    return 0


def cmd_eval(args) -> int:
    from . import eval as ev

    argv = ["--k", str(args.k), "--n", str(args.n)]
    return ev.main(argv + (["--refresh"] if args.refresh else []))


def cmd_serve(args) -> int:
    from . import server

    return server.main(["--host", args.host, "--port", str(args.port)])


def cmd_status(args) -> int:
    home = config.mem_home()
    print(f"home:   {home}{'' if home.exists() else '  (missing — run logbook init)'}")
    print(f"source: {config.source_db()} {'ok' if config.source_db().exists() else 'MISSING'}")
    st = config.state_file()
    if st.exists():
        try:
            data = json.loads(st.read_text())
            print(f"state:  last_msg_id={data.get('last_msg_id')} chunks={data.get('indexed_chunks')}")
        except Exception:
            print("state:  unreadable")
    else:
        print("state:  none yet")
    try:
        import chromadb

        col = chromadb.PersistentClient(path=str(config.store_dir())).get_collection(config.COLLECTION)
        print(f"index:  {col.count()} chunks at {config.store_dir()}")
    except Exception:
        print("index:  none yet")
    print(f"notes:  {len(list((home / 'notes').glob('*.md')))} files")
    return 0


def cmd_doctor(args) -> int:
    problems = 0

    def check(label: str, ok: bool, detail: str = "") -> None:
        nonlocal problems
        print(f"{'✓' if ok else '✗'} {label}{(' — ' + detail) if detail else ''}")
        if not ok:
            problems += 1

    print(f"logbook {__version__}")
    check("MEM_HOME writable", os.access(config.mem_home(), os.W_OK) if config.mem_home().exists() else False, str(config.mem_home()))
    check("source db readable", config.source_db().exists(), str(config.source_db()))
    try:
        import chromadb  # noqa: F401
        check("chromadb importable", True)
    except Exception as exc:  # noqa: BLE001
        check("chromadb importable", False, str(exc))
    try:
        from . import hybrid

        check("fts5 keyword index", hybrid.fts_available(), "messages_fts" if hybrid.fts_available() else "vector-only")
    except Exception as exc:  # noqa: BLE001
        check("fts5 keyword index", False, str(exc))
    try:
        import chromadb

        n = chromadb.PersistentClient(path=str(config.store_dir())).get_collection(config.COLLECTION).count()
        check("collection populated", n > 0, f"{n} chunks")
    except Exception as exc:  # noqa: BLE001
        check("collection populated", False, str(exc))
    return 1 if problems else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="logbook", description="Local memory distro for coding agents.")
    ap.add_argument("--version", action="version", version=f"logbook {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("init", help="create $MEM_HOME and record the source db")
    p.set_defaults(fn=cmd_init)

    p = sub.add_parser("index", help="mine new transcript turns (+ changed notes)")
    p.add_argument("--rebuild", action="store_true")
    p.add_argument("--limit", type=int)
    p.add_argument("--quiet", action="store_true")
    p.add_argument("--json", action="store_true")
    p.set_defaults(fn=cmd_index)

    p = sub.add_parser("recall", help="hybrid search over conversations and notes")
    p.add_argument("query", nargs="+")
    p.add_argument("-k", "--k", type=int, default=6)
    p.add_argument("--mode", choices=["hybrid", "vector", "fts"], default="hybrid")
    p.add_argument("--session")
    p.add_argument("--role", choices=["user", "assistant", "tool", "note"])
    p.add_argument("--since")
    p.add_argument("--snippet", type=int, default=700)
    p.add_argument("--json", action="store_true")
    p.set_defaults(fn=cmd_recall)

    p = sub.add_parser("remember", help="write a durable note")
    p.add_argument("text", nargs="+")
    p.add_argument("--tag", default="general")
    p.set_defaults(fn=cmd_remember)

    p = sub.add_parser("install-hermes", help="link this checkout into ~/.hermes/plugins/logbook")
    p.set_defaults(fn=cmd_install_hermes)

    p = sub.add_parser("eval", help="frozen acceptance harness (session recall + needle)")
    p.add_argument("-k", "--k", type=int, default=5)
    p.add_argument("--n", type=int, default=20, help="cases per test (20 -> 40 total)")
    p.add_argument("--refresh", action="store_true", help="rebuild the frozen case set (deliberate)")
    p.set_defaults(fn=cmd_eval)

    p = sub.add_parser("serve", help="localhost sidecar for tool-calling agents")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=int(os.environ.get("MEM_PORT", "7799")))
    p.set_defaults(fn=cmd_serve)

    p = sub.add_parser("status", help="what state exists")
    p.set_defaults(fn=cmd_status)

    p = sub.add_parser("doctor", help="check environment")
    p.set_defaults(fn=cmd_doctor)

    args = ap.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    raise SystemExit(main())
