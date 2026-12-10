---
name: recall
description: Search the logbook before answering about past work.
metadata:
  internal: true
---

# recall

## When to use

Before saying "I don't remember", "we never decided that", or answering any question about
previous sessions, earlier decisions, file paths, error messages, or the captain's preferences.

## Procedure

```bash
logbook recall "<terms>" -k 6                  # hybrid (default)
logbook recall "<terms>" --mode fts            # literal string: path, id, error, code
logbook recall "<terms>" --role note           # written notes only
logbook recall "<terms>" --since 2026-11-01    # recent only
logbook recall "<terms>" --json                # for parsing
```

## Reading the result

- `matched: fts` means a literal keyword match — trust it for identifiers, less for meaning.
- `matched: vector` means paraphrase proximity — good for "what did we decide about X".
- Report **date + session** for every claim you take from a hit. A memory without a date is a
  rumour.
- If the top hits are all from one session, that is one event; do not present it as a pattern.
- Zero hits → say so, then retry with: (a) the identifier instead of the description, (b) the
  other language, (c) `--mode fts`.

## Never

- Never quote a hit you have not read to the end of its snippet.
- Never fill a gap in a hit with plausible detail. "The logbook shows X, not Y" is the answer.
