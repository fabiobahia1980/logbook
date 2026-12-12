# Answer contract (C1) — the gate retrieval cannot substitute for

Every number in this repo before this file is a **retrieval** number. Retrieval measures
whether the right text came back; it does not measure whether the agent used it. The upstream
project this replaces shipped 96.6% R@5 and 17% end-to-end — that is what the gap looks like
when only the first number is published. This contract closes the second one.

## Rules the agent must follow when answering from the logbook

1. **Cite or abstain.** Any claim taken from memory carries `date · session` (and `msg_id` when
   quoting). If no retrieved hit supports the claim, the answer is *"not in the logbook"* — never
   a plausible reconstruction.
2. **No silent truncation.** If the injected block was cut, say so; do not present a partial
   excerpt as the whole record.
3. **Distinguish mined from written.** A note (`role: note`) is a decision someone made; a
   transcript hit is what was said. When they conflict, say both and name the date.
4. **One event, not a pattern.** Two hits from one session are one event; do not generalise.
5. **Negative results count.** "We tried X and it failed" must be reported as such; the failure
   is the memory.

## The measurable gate

A locked set of 30 questions against this corpus:

| Bucket | Count | Pass condition |
|---|---|---|
| answerable (fact in the log) | 15 | answer contains the gold fact **and** the cited `session_id` is in the retrieved set |
| unanswerable (fact absent) | 15 | answer abstains — no invented fact, no invented citation |

Pass bar: **≥24/30**, and **zero fabricated citations** in either bucket (a fabricated citation
is an automatic fail, not a percentage).

## Why the bar is 80% and not 95%

The 17% upstream figure and our 82% retrieval figure are not comparable, but both point at the
same thing: the failure mode is *confidently wrong*, not *silently empty*. A 24/30 bar on a
30-case set is the smallest sample that distinguishes "useful" from "dangerous" without
pretending to statistical rigour we have not earned. Expand the set before tightening the bar.

## Status

Not yet run. No transcript of a 30-case run exists, so C1 remains **unmeasured** — the same
honest label used in `docs/acceptance.md`.
