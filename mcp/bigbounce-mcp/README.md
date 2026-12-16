# bigbounce-mcp

Local MCP server exposing Bigbounce paper-orchestration state to Claude Code, Codex, Cursor, or any other MCP-aware agent. Phase 2 of the data-model rebuild ([DATA_MODEL_ARCHITECTURE.md](../../project-context/DATA_MODEL_ARCHITECTURE.md)).

## What it does

The 11 baseline tools use Convex by default. Four additional tools appear only when both review and version writes select Supabase. The version writer has a separately staged SQL provider. The public portfolio site reads SQL working state.

| Tool | Purpose |
|---|---|
| `bigbounce_list_papers` | Cross-paper dashboard with computed-readiness state |
| `bigbounce_get_paper` | Full state for one paper |
| `bigbounce_list_open_findings` | R-round work queue |
| `bigbounce_truth_audit_finding` | Apply truth-audit verdict (VERIFIED/FALSIFIED/STALE/OUT-OF-SCOPE/OPINION) — required before close |
| `bigbounce_close_finding` | Atomic finding closure with explicit closureStatus enum |
| `bigbounce_bump_paper_version` | Record working version metadata and optional PDF pointer |
| `bigbounce_list_pathc_caveats` | Per-paper deferral list |
| `bigbounce_close_pathc_caveat` | Close a caveat with explicit closureMethod enum (⚠️ flags caveat-as-closure anti-pattern) |
| `bigbounce_create_round` | Record a review round for an existing version, without sending prompts or launching compute |
| `bigbounce_complete_round` | Finish intake for a round while preserving the first completion time |
| `bigbounce_create_finding` | Attach an open finding to its paper and round |
| `bigbounce_upsert_caveat` | Open or defer a caveat with revision protection |
| `bigbounce_list_pods` | RunPod lifecycle + cost accounting |
| `bigbounce_get_external_review_prompt` | Dynamic copy/paste prompt for Houston's external review |
| `bigbounce_list_tasks` | Cross-paper open work queue |

## Install

```bash
cd mcp/bigbounce-mcp
npm install
npm run build
```

## Configure

The repo root has `.claude/mcp_servers.json` already wired. Set `CONVEX_URL` to your Convex deployment URL (after Phase 1 deploy lands):

```bash
export CONVEX_URL="https://your-deployment.convex.cloud"
```

(or put it in `bigbounce/.env.local` — the existing keys file).

## Tool catalog

See `src/index.ts` `TOOLS` array. Each entry has name, description, JSON-schema input, and handler. Tool descriptions are pulled into Claude Code's tool-discovery UI.

## Why MCP and not direct Convex calls

Three reasons:
1. **Tool-discovery for any agent.** Claude Code, Codex, Cursor all consume MCP. One server, multiple front-ends.
2. **Auth + transport boundary.** Agents call `bigbounce_close_finding` not raw Convex; server enforces the closureStatus enum + verdict-first ordering centrally.
3. **Future-proof.** Adding a new tool = one entry in `TOOLS` array. No agent-side schema synchronization.

## Phase 3 follow-up

Once this is deployed and tested, Phase 3 of the rebuild wraps these tools in higher-level skills (`/bigbounce-status`, `/bigbounce-r-round`, `/bigbounce-close`, etc.) in `bigbounce/.claude/skills/`. The skills auto-load with the project.

## Staged SQL version writer

The bump tool, paper list/detail, external-review prompt and caveat list share `PAPER_VERSION_WRITE_SOURCE`. It defaults to `convex`. With `supabase`, the server calls `public.bump_working_paper_version` using its trusted, server-only `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY` (service-role JWT). The other six tools and server startup still use `CONVEX_URL`. Failed SQL requests do not fall through to Convex. The RPC accepts only the service role. The caller must already be authorized to operate that local MCP. Never put its key in public client config.

For SQL, call `bigbounce_get_paper` and pass its `currentVersion.workingVersionId` as `expectedParentId`, or explicit null for an empty history. The dashboard preserves its version-string field. Detail preserves the full sorted history and imported Convex IDs; each SQL-native record uses a namespaced ID. Original Convex system creation times were not imported, so the SQL projection omits `_creationTime`. The manuscript timestamp `createdAt` is preserved. The detailed read uses one service-only MVCC snapshot and a scalar JSON response to avoid REST row caps. No caller pagination is required; very large histories still consume memory and may exceed client transport limits. Match the latest parsed datestamp, then descending created_at and ascending id. A mismatch fails closed. Re-read and review the release intent before changing a stale parent. New equal-date entries sort after their predecessor by creation time. Unsupported historical datestamps require explicit reconciliation. A successful RPC returns a JSON string with the same SQL handle format. Migrated rows retain their original convex_id; SQL-native rows leave it NULL and use database identity. A namespaced SQL handle cannot be passed to Convex APIs expecting Id<paper_versions>.

Each successful SQL call appends the row and a private request receipt in the same transaction, updating papers.site_pdf_path only if supplied. Repeat the original request unchanged after a lost response, including its original parent: the same ID returns without rewriting the pointer, even after a subsequent release. Different payloads for an existing label are rejected. Existing historical versions without receipts cannot be adopted by replay. The RPC cannot edit historical versions. Direct privileged SQL remains outside this guarantee. A pointer is working metadata. Editorial lineup downloads, manuscript files and PDF bytes have separate owners.

### Before switching writers

MCP provider selection does not fence legacy mutations. Historical tools/p*_convex_bump*.mjs scripts and other direct callers still dispatch paperVersions:bump; one-time Convex repair/seed tools and trusted SQL reconciliation/import paths can bypass the paper lock. The other six MCP tools remain on Convex, including finding audit/closure and caveat closure. SQL caveat reads can lag legacy closures until reconciled. Inventory and fence active writers, settle the remaining cross-provider and returned-ID consumers, and reconcile both histories and pointers before enabling this provider in a real client. Independent concurrent SQL writers must take the same parent lock. Verify the identity sequence will allocate above existing IDs; sequence collisions abort without changing history or pointers. Reconcile new SQL-only work before returning to legacy writes. Run the portfolio comparison in site/scripts/compare-public-paper-states.mjs after releases. This staged migration and test do not authorize a production bump.

Build with `npm install && npm run build` in this package. Run `python3 tests/bump.py` with local PostgreSQL binaries available. The test uses a disposable database and a loopback HTTP fixture with the real MCP stdio entry point.

### Staged review inputs

The two review reads are service-only. The prompt combines the working PDF pointer, the latest chronologically recorded version and its PDF metadata, focus areas, and open/deferred caveats in one database snapshot. It prepares text without sending it or reading PDF bytes. The standalone caveat list includes closed items and retains imported IDs and source ordering; SQL-native caveats use sql-paper-caveat:<id>. Original Convex system creation times are unavailable. The existing label-based closure tool still writes to Convex and cannot close a SQL-only caveat.

Legacy prompt selection sorts mixed date strings lexically. In the 12-paper acceptance sample that selected older versions for 8 papers, including P1B v2B.0.18 instead of the working v2B.0.25. The staged prompt uses the working history order used by paper detail. The catalogue edition and pinned download remain independent. All 10 imported caveat records matched available source fields. Using each legacy version's metadata reproduced all 12 reference prompt strings exactly.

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
