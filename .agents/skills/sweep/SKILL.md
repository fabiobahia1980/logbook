---
name: sweep
description: End-of-session curation: capture, promote, archive.
metadata:
  internal: true
---

# sweep

Run at the end of a working session, before the captain resets. The goal: nothing durable is
lost, nothing trivial is promoted, and the index is current.

## Procedure (5 minutes, in order)

1. **Index what just happened.**
   ```bash
   logbook index --quiet && logbook status
   ```
   Verify `last_msg_id` advanced. If it did not, stop and investigate — a silent index is the
   worst failure mode.

2. **List candidate durables.** From this session, the candidates are: decisions, corrections,
   preferences, environment facts, standing rules. Everything else is already in the log.

3. **Test each candidate against three questions:**
   - Would a future session *fail* without it? (if no → skip)
   - Is it recoverable by search? (if yes → skip, the log has it)
   - Is it verified, not inferred? (if no → write it as a question, or do not write it)

4. **Write the survivors**, one fact per note:
   ```bash
   logbook remember "<fact>. <consequence>. <scope if any>" --tag decision|correction|rule|env
   ```

5. **Promote only with authority.** Moving a fact into the agent's durable memory
   (`MEMORY.md`-style, char-budgeted) is capped and captain-approved. Propose the exact diff and
   the entry it replaces; never silently grow the budget.

6. **Archive, do not delete.** Old notes stay; if a note is superseded, write the correction
   note and name the old one. Deleting memory is a captain action, not a keeper action.

7. **Report in one block:**
   ```
   swept: <n> candidates → <m> written (<tags>) · index +<k> chunks · <p> promotions proposed
   ```
   Nothing else. The captain does not need the deliberation.

## Anti-patterns

- Writing a session summary ("we discussed X, Y, Z") — that is the log's job, and a summary
  will outrank the verbatim turn it summarizes.
- Promoting a preference into durable memory on your own initiative.
- Sweeping a session that failed or was abandoned without noting the failure — the negative
  result is the durable fact there.
