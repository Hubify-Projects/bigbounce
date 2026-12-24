# Review rollback comparison

Keep both writer paths fenced during the final comparison. Run in a private directory outside the repository. Keep exports, credentials, and SQL row fingerprints out of version control.

1. Capture complete Convex JSON arrays as findings.json, r_rounds.json and pathc_caveats.json with an explicit limit of 1000 from the intended deployment. Preserve export order.
2. Execute review_parity.sql once against the intended Supabase project. Save the complete result array as sql.json.
3. Repeat the Convex reads into findings.after, r_rounds.after and pathc_caveats.after. Run python3 -B /path/to/tests/review_parity.py from that directory. Run test_review_parity.py separately for synthetic rejection cases.

The check compares the Convex ID and every mapped application field, treating absent optional fields as SQL null. Creation metadata, SQL surrogate IDs and insertion timestamps are excluded. JSONB serialization here assumes the present scalar and string-array fields. Recheck schema changes. Empty or potentially capped exports require separate investigation.

A mismatch, including any SQL-only identity, blocks reopening the old writer. Preserve both sides, reconcile records and references with an explicit identity map and repeat the comparison. The check does not transfer data, verify the deployment identity or enforce a writer fence. A passing sample while writes remain possible only describes the sampled state. Paper releases and external reviews have separate checks.
