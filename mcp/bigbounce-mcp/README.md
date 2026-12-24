# BigBounce MCP on Supabase

Run the server locally with Node over stdio. Install dependencies and run `npm run build` in this directory. Point the client at `node dist/index.js` from this package. Supply credentials through the operator process only. Keep secrets out of project settings.

The only runtime backend is Supabase. Use `SUPABASE_URL` and `SUPABASE_ANON_KEY` for inventory. The trusted publication process uses a separate server-side `SUPABASE_SERVICE_ROLE_KEY` for its paper procedures. A version bump requires the expected parent from the current record, or explicit null for empty history. Read back the revision after a timeout.

Set both `PAPER_VERSION_WRITE_SOURCE` and `REVIEW_OPERATION_SOURCE` to `supabase` for scoped intake. Review operations require an active operator session through `REVIEW_OPERATOR_JWT`, a matching GitHub identity and a grant for the exact action. These permissions are separate from Hubify membership. An unavailable operation is an access or configuration failure. Never infer zero open issues from a failed request.

Review workers have their own generation and queue protocol. See the transition procedure in [the database guide](../../supabase/README.md). The site reads public records on each build. An evidence review cannot substitute for author approval.

### Isolated review mutation rehearsal

The SQL in `staged/review-operations.sql` is a candidate for an isolated database, outside automatic production migrations. No hosted review mutation authority was installed. `REVIEW_OPERATION_SOURCE` defaults to `convex`. To exercise the staged path requires both provider switches set to `supabase`, the public gateway key in `SUPABASE_ANON_KEY`, and a separately authenticated `REVIEW_OPERATOR_JWT`. The function checks the gateway-verified JWT subject against a private, initially empty capability table. Read, truth audit, finding closure and caveat closure have distinct grants. No service-role credential is sent on this path; never grant arbitrary clients direct database sessions with permission to impersonate gateway JWT claims. Existing privileged database administrators remain trusted.

Migration 20261213011856 removes reader write and maintenance privileges on review rounds. Migration 20261213013830 grants anonymous and signed-in readers only the ten named metadata columns. Use explicit columns such as `paper_slug,dispatched_at,completed_at` for direct reads. Wildcard reads can fail. The service role retains access to stored prompts. The public activity snapshot keeps its previous response shape.

**Single-paper acceptance.** Set the immutable binding's `read_only_paper` to the exact paper slug and grant only `read`. Findings and caveats require the matching string `paperSlug`, including lookups by ID. This binding denies all mutations. A null or omitted binding scope retains the existing operator-wide capability model. Never omit the scope for a single-paper review. Delete the binding to revoke it and its grants before changing scope. This applies only to the isolated staged RPC. Public reads and separate service credentials have their own policies.

For isolated acceptance, an administrator executes `staged/enroll-paper-reader.sql` with bound parameters (verified subject UUID, selected session UUID, independently confirmed GitHub numeric ID as text, approved paper slug). Use an independently authorized paper and account. Never let a client select its own enrollment. The statement creates the binding and read grant atomically and refuses to replace any existing binding. A false result requires investigation. Check `staged/paper-reader-ready.sql` with the same parameters before the worker runs. It rejects unrestricted bindings, extra grants and inactive sessions. A passing check only describes that instant. The RPC rechecks session and scope on each call. Neither statement is a public endpoint.

**Staged authority.** Apply the review verdict and generation migrations before loading the isolated review SQL. A read grant has a null generation and permits comparison while Convex owns writes. Each write grant must name the current Supabase generation. The RPC takes shared locks on authority and grant rows until commit. Returning to Convex and then Supabase invalidates the earlier write grants. Revalidate the operator identity and each capability before issuing a fresh grant. Keep the operator list empty until the frozen workflow and the SQL copy reconcile.

**Source boundary.** Round creation and completion, finding creation, audit and closure, and caveat upsert and closure all use the review fence. After closing it, an administrator can read `reviewWriteAuthority:workflowSnapshot` with the closed `expectedEpoch`. Preserve this private export separately from public status and the publication snapshot. Verify all round, finding and caveat IDs, linked data and content against the target before changing authority. Before switching, migrate all direct clients including the Python seeder and prove reconciliation of new SQL identities back to the source. Keep legacy jobs stopped through reconciliation. On rollback drain SQL writes, reconcile new records back to the source, then reopen only with the expected epoch.

First read the row's opaque revision. Global open findings include in-progress rows; the legacy paper-scoped query returns only open rows. With the review flag enabled, pass `findingId` to the same list tool to retrieve a single row after audit or closure. Caveats are retrieved by paper. Submit `expectedRevision` with the desired mutation. An identical already-applied state is acknowledged without changing its timestamp. A differing stale request fails. Audits and finding closures require nonblank audit evidence. The legacy `closed-by-truth-audit-falsification` status groups four verdicts. Read `truthAuditVerdict` to distinguish `FALSIFIED`, `STALE`, `OPINION` and `OUT-OF-SCOPE`. Only the first counts as a falsification. Cite the earlier fix for stale findings. A `VERIFIED` finding cannot use this status. Artifact verification requires a nonblank `closureArtifact` for both findings and caveats. Real actions and computations require a commit, artifact or note describing the work. The operator remains responsible for checking the referenced content. Omit unused optional fields instead of sending whitespace. Finding closure requires an in-progress audited row; a historical closed finding cannot be reopened through the staged audit. Caveat closures retain the original method, artifact, commit and note and reject contradictory retries. The legacy numeric creation time is absent from the imported SQL records; the CAS revision is additional.

For rollback before any SQL write, remove the review override; remove the paper provider override as well to restore Convex review reads and writes together. After any real SQL write, fence the direct Convex and SQL writers, reconcile revision evidence, IDs and closure timestamps, and confirm readback before changing provider. Production adoption requires an explicit mapping from existing authenticated subjects to the individual authorized review capabilities and a source fence. No identities or grants are populated by the staged SQL.

### Staged review intake

Set both `REVIEW_OPERATION_SOURCE` and `PAPER_VERSION_WRITE_SOURCE` to `supabase` in an isolated rehearsal with the operator credentials described above. Each tool needs its own generation-bound capability named by removing `bigbounce_` from the tool name. Each requires `paperSlug`. The authenticated RPC serializes intake for the same paper. It rejects unknown fields and ambiguous keys.

1. Call `bigbounce_create_round` with `roundLabel`, `paperVersionReviewed`, `pdfSha256`, `source` and a nonempty `vendors` array. Use a registered version exactly. Never include prompt text. The round label must identify one round within the paper. Identical retries return the same ID.
2. Pass that ID as `roundId` with `reviewerName`, `findingId`, `classification`, `location`, `claim` and `proposedFix` to `bigbounce_create_finding`. Within one round and reviewer the finding label must be unique. Save the returned row ID for audit. A conflicting retry or duplicate historical label requires reconciliation by row ID.
3. Send `roundId` to `bigbounce_complete_round` after verifying all findings. It returns null. A completed round accepts only exact replays of existing findings. Completion says nothing about scientific validity.
4. Call `bigbounce_upsert_caveat` with `label`, `description` and `status` (open or deferred). It returns the row ID. To change an existing caveat include `expectedRevision` from the list tool. Use the separate closure tool for evidence and closure. Closed items stay closed.

Treat descriptions, claims, proposed fixes and reviewer names as public content. Keep private material outside these tables. Preserve unmatched historic versions and missing completion times until independent evidence resolves them.

### Import an explicitly reviewed round

With both SQL providers selected, run from the repository root using the same operator credentials as above.

```sh
python3 tools/seed_findings_from_round.py R2 paper-1b --reviewed v1 reviewed.json
```

Example fixture for a database with this version registered

```json
{
  "roundLabel": "R2", "paperSlug": "paper-1b", "paperVersionReviewed": "v1",
  "pdfSha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "source": "direct", "vendors": ["fixture"],
  "findings": [
    { "reviewerName": "fixture", "findingId": "F1", "classification": "MINOR",
      "location": "Figure 1", "claim": "Axis unit missing", "proposedFix": "Add the unit" }
  ]
}
```

The script checks the three identity arguments against the file and calls `stage_review_operation` with `import_round`. The RPC requires both create grants and accepts a nonempty array of findings from listed reviewers. The server supplies the common paper and round. It rejects repeated reviewer and finding labels within the file and rolls back the transaction on any rejected item. The receipt gives the round ID and the number of accepted inputs, including replays. After a lost response inspect the stored rows and retry the same manifest. Verify coverage before completing the round separately. The SQL path never scans Markdown or guesses the reviewed version. The two-argument Convex parser remains legacy only. Keep it paused during migration.

### Legacy round metadata

`rRounds:listForPaper`, `rRounds:getByLabel` and `papers:getPaperState.lastRRound` omit `promptText`. Existing IDs, timestamps, ordering, nulls and other metadata are preserved. This restriction applies to those queries even if called with administrator credentials. Use a private, authorized database export for reconciliation. The staged epoch-bound workflow snapshot also retains the original prompt. Never publish private exports or credentials.

### Private operator enrollment rehearsal

The staged review RPC requires an approved BigBounce Supabase Auth session. Hubify's own GitHub login establishes lab ownership in a different application. A Hubify cookie, a matching email or a GitHub handle cannot authorize review operations.

1. Independently verify the intended numeric GitHub account against the lab owner. Confirm the actual BigBounce [Auth identity](https://supabase.com/docs/guides/auth/identities) has provider `github` and the matching `provider_id`. Verify the [session](https://supabase.com/docs/guides/auth/sessions) belongs to that same subject. Enrollment requires a verified sign-in. Do not manufacture a user, link by email or mint a replacement token.
2. A trusted database administrator records that subject, numeric GitHub ID and approved session UUID in the private `review_bindings` table. Provision each authorized capability separately in `review_operators`. Keep both empty until reconciliation and authorization are complete.
3. The gateway validates the JWT. The RPC checks the subject and session against the private binding and current Auth records on each call. The account must be active and non-anonymous, and the GitHub identity must remain linked. This verifies a linked account and enrolled session. It does not independently attest which login method initiated the session.
4. Delete the private binding to revoke all its grants. A binding cannot be edited in place. A new session requires fresh enrollment and grants. A writer generation change still invalidates previous write grants. Test both approved and unapproved subjects through the actual gateway before enabling any hosted writer.


### PDF identity for staged review intake

Before intake a trusted archivist checks the actual attachment against the archived file and exact paper_versions row. Run staged/register-review-artifact.sql as the archivist inside a transaction with bound parameters (row ID, slug, version, binary PDF, independent archived SHA-256). Disable parameter logging and keep bytes out of command lines. Require exactly one matching returned ID and digest before commit. Roll back on zero rows or conflicts. A header check does not validate PDF contents. Legacy short MD5 values need separate provenance repair. Once a round references an artifact, preserve the binding. The repeated a characters in the example are a placeholder. Never use a label, prefix or MD5 alone. No client role can enroll artifacts.

Both create_round and import_round require pdfSha256. The slug, version and digest must identify exactly one registered row unless you also supply paperVersionId. For duplicate matches include the archivist-confirmed row ID as a positive decimal string in the tool arguments or import manifest. Keep it identical on retries. It narrows the match and cannot override the slug, version or digest. If provenance cannot distinguish records, leave the round uncreated. A new round and its private round_artifacts link commit together. Reusing a label with another PDF fails. Legacy unbound rounds remain readable but cannot take new findings or completion through this interface. Preserve historical evidence separately. This binding identifies a document and does not claim a reviewer received it. Capture delivery acknowledgements separately. The SQL remains isolated staging only.
