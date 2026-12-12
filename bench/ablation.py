#!/usr/bin/env python3
"""Ablation driver — runs retrieval variants, each in its own process, and refuses to lie.

Why this exists: a shell `for` loop once launched four cells, had all four die at argument
parsing because IFS was empty in the launcher environment (`set -- $cfg` did not split), and
still reported exit 0 because the pipeline ended in `tail`. Fifteen minutes were spent waiting
on a process that had already finished. Nothing here relies on shell word-splitting, and a cell
that produces no result is a hard failure.

Usage
  python bench/ablation.py --list
  python bench/ablation.py --cells c500_hdr,c500_nohdr
  python bench/ablation.py --all --resume
  python bench/ablation.py --self-test          # proves a broken cell is rejected

Each cell: a separate subprocess -> per-cell log under logs/, one JSON row appended to
results.jsonl, and a nonzero exit from this driver if any cell fails or produces no row.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = ROOT / ".venv" / "bin" / "python"
CELL_RUNNER = Path(os.environ.get(
    "ABLATE_CELL_RUNNER",
    Path.home() / ".hermes" / "cache" / "scratch" / "ablate" / "one.py",
))
WORK = Path.home() / ".hermes" / "cache" / "scratch" / "ablate"
RESULTS = WORK / "results.jsonl"
LOGS = WORK / "logs"

# name -> (chunk_chars, overlap, header)
CELLS: dict[str, tuple[int, int, bool]] = {
    "c1200_hdr": (1200, 200, True),
    "c1200_nohdr": (1200, 200, False),
    "c500_hdr": (500, 100, True),
    "c500_nohdr": (500, 100, False),
    "c800_hdr": (800, 120, True),
}


def done_names() -> set[str]:
    if not RESULTS.exists():
        return set()
    out = set()
    for line in RESULTS.read_text().splitlines():
        line = line.strip()
        if line:
            try:
                out.add(json.loads(line)["name"])
            except (ValueError, KeyError):
                print(f"[warn] corrupt results line ignored (repair by hand): {line[:80]}", file=sys.stderr)
    return out


def run_cell(name: str, args: tuple[int, int, bool], timeout: int = 1800, quiet: bool = False) -> dict:
    chunk, overlap, header = args
    LOGS.mkdir(parents=True, exist_ok=True)
    log = LOGS / f"{name}.log"
    before = RESULTS.stat().st_size if RESULTS.exists() else 0
    cmd = [str(PY), str(CELL_RUNNER), name, str(chunk), str(overlap), "1" if header else "0"]
    t0 = time.time()
    with log.open("w") as fh:
        fh.write(" ".join(cmd) + "\n\n")
        fh.flush()
        proc = subprocess.run(cmd, stdout=fh, stderr=subprocess.STDOUT, timeout=timeout)
    elapsed = round(time.time() - t0, 1)

    # A cell must PROVE it worked: a new results row, not merely exit 0.
    grew = RESULTS.exists() and RESULTS.stat().st_size > before
    row = None
    if grew:
        for line in RESULTS.read_text().splitlines()[::-1]:
            try:
                candidate = json.loads(line)
            except ValueError:
                continue
            if candidate.get("name") == name:
                row = candidate
                break

    ok = proc.returncode == 0 and row is not None
    if quiet:
        return {"name": name, "ok": ok, "row": row, "log": str(log), "seconds": elapsed}
    if not ok:
        tail = log.read_text()[-600:].strip()
        print(f"[FAIL] {name}: exit {proc.returncode}, result row {'present' if row else 'MISSING'} "
              f"after {elapsed}s · log {log}\n{tail}", file=sys.stderr)
    else:
        print(f"[ ok ] {name}: {row['session']} session · {row['needle']} needle · "
              f"{row['chunks']} chunks · {elapsed}s")
    return {"name": name, "ok": ok, "row": row, "log": str(log), "seconds": elapsed}


def self_test() -> int:
    """A hardening you cannot see fail is not hardening. Three broken cells, all rejected."""
    global CELL_RUNNER
    WORK.mkdir(parents=True, exist_ok=True)
    stub = WORK / "selftest_stub.py"
    stub.write_text("import sys\nsys.exit(0)  # exits clean, does nothing, records nothing\n")
    bad_cases = {
        "selftest_empty_args": [str(PY), str(CELL_RUNNER)],
        "selftest_bad_int": [str(PY), str(CELL_RUNNER), "selftest_bad_int", "", "100", "1"],
    }
    failures = 0
    for name, cmd in bad_cases.items():
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        rejected = proc.returncode != 0
        print(f"{'[ ok ]' if rejected else '[FAIL]'} {name}: exit {proc.returncode} "
              f"({'rejected' if rejected else 'ACCEPTED A BROKEN CELL'})")
        failures += 0 if rejected else 1

    # The dangerous case: a cell that exits 0 and records nothing. Exit status alone cannot
    # catch it — this is exactly what the original incident looked like from the driver's seat.
    saved = CELL_RUNNER
    CELL_RUNNER = stub
    try:
        res = run_cell("selftest_noop", (100, 10, True), timeout=60, quiet=True)
    finally:
        CELL_RUNNER = saved
    rejected = not res["ok"]
    print(f"{'[ ok ]' if rejected else '[FAIL]'} selftest_noop: exit 0, no record "
          f"({'rejected' if rejected else 'ACCEPTED A SILENT NO-OP'})")
    failures += 0 if rejected else 1
    return 1 if failures else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="run retrieval ablation cells, honestly")
    ap.add_argument("--cells", help="comma-separated names (default: all)")
    ap.add_argument("--all", action="store_true", help="run every cell")
    ap.add_argument("--list", action="store_true", help="list cell names and exit")
    ap.add_argument("--resume", action="store_true", help="skip cells already in results.jsonl")
    ap.add_argument("--self-test", action="store_true", help="prove a broken cell is rejected")
    ap.add_argument("--timeout", type=int, default=1800, help="per-cell seconds")
    args = ap.parse_args(argv)

    if args.list:
        for name, (chunk, overlap, header) in CELLS.items():
            print(f"{name:14s} chunk={chunk} overlap={overlap} header={header}")
        return 0
    if args.self_test:
        return self_test()

    names = list(CELLS) if args.all or not args.cells else [c.strip() for c in args.cells.split(",")]
    unknown = [n for n in names if n not in CELLS]
    if unknown:
        print(f"unknown cell(s): {', '.join(unknown)}; see --list", file=sys.stderr)
        return 2
    if args.resume:
        skip = done_names()
        names = [n for n in names if n not in skip]
        if not names:
            print("nothing to do — all requested cells already recorded")
            return 0

    print(f"running {len(names)} cell(s): {', '.join(names)}")
    results = [run_cell(n, CELLS[n], timeout=args.timeout) for n in names]
    failed = [r for r in results if not r["ok"]]
    print(f"\n{len(results) - len(failed)}/{len(results)} cells ok · results {RESULTS}")
    if failed:
        print(f"FAILED: {', '.join(r['name'] for r in failed)} — see logs", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
