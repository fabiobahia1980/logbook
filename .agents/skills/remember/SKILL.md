---
name: remember
description: Decide what to write into the logbook, and in what shape.
metadata:
  internal: true
---

# remember

The logbook has two halves: **mined** (every transcript turn, automatic) and **written**
(durable facts you choose). Writing the wrong things is how memory becomes noise.

## Write it when it is durable

- A decision with a reason ("chose X over Y because Z").
- A correction ("the port is 7799, not 7788" — and say what was wrong).
- A preference with a scope ("for Python repos only").
- An environment fact that changes how future work is done.
- A standing rule the captain set, quoted.

## Do not write it when it is recoverable

- What happened in a session (the log has it, verbatim).
- Tool output, file listings, command results (the log has them).
- Transient state ("currently running a build").
- Anything you would have to guess at. An unverified note is a landmine with a date stamp.

## Shape

```bash
logbook remember "Port is 7799 (sidecar). 7788 was wrong — that is the adb bridge." --tag correction
logbook remember "Captain wants no per-profile skill drift: one skill set across profiles." --tag rule
logbook remember "Chose RRF fusion over reranking: rerank needs an API key, RRF is free and +21pp vs vectors." --tag decision
```

Rules for the text:

1. **State the fact, then the consequence.** "X is Y" first, "therefore do Z" second.
2. **Include the reason** for decisions — the reason is what prevents relitigating.
3. **Name the scope** when it is not global ("for this repo", "for Portuguese queries").
4. **One fact per note.** Three facts in one note come back as one blob.

## After writing

```bash
logbook index --quiet     # notes are indexed on the next pass
logbook recall "<the note's key term>" --role note -k 2   # prove it is findable
```

A note that cannot be found again was not written; it was typed.
