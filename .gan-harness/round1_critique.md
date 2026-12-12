The plan over-engineers a trivial shell quirk into a fragile Python orchestrator. Swapping `drive.py` for `set -euo pipefail` and `read -ra cfg_arr <<< "$cfg"` fixes all four causes instantly without touching `one.py`.

Your validation logic is brittle: requiring “exactly one new valid JSONL line” breaks on progress logs, retries, or schema drift. Counting output lines is a worse proxy than capturing `stderr` and asserting `returncode == 0`.

The rerun strategy ignores file-locking race conditions on append-only JSONL; crashes leave partial files that corrupt subsequent reads. Modifying `one.py` to self-log also couples the driver to the harness, destroying separation of concerns.

Admitting “eval schema and timeout are unverified” means your checks are guesses. If you persist with Python, validate strictly via `CompletedProcess` fields and captured streams, not heuristic line counts. The original shell driver only needs `pipefail`, explicit `IFS` reset, and direct stderr capture. This plan adds ceremony and new failure modes.

VERDICT: BLOCK