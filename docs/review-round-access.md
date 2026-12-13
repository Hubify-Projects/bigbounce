# BigBounce review round access

The public query results for `rRounds:listForPaper`, `rRounds:getByLabel` and the `lastRRound` field in `papers:getPaperState` omit stored prompts. A missing round still returns null. The public activity feed keeps its existing response format.

When selecting SQL review rounds as an anonymous or signed-in reader, name the metadata columns you need. For example, request `paper_slug,dispatched_at,completed_at`. A wildcard includes the private prompt column and fails. Private database exports preserve prompts for authorized reconciliation.

Before a release, run `python3 site/scripts/test-public-activity.py` with PostgreSQL tools on PATH and POSTGREST pointing to the local executable. In an isolated Convex deployment, seed a round with a synthetic prompt. Compare the list, label lookup and latest round to the original record with only the prompt omitted. Confirm a private export still contains the original. Verify these checks again when restoring older data. Keep the protected readers in place during a writer rollback.
