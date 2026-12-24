# BigBounce Supabase (Postgres + PostgREST)

Replaces Convex as the site's data store. Schema: `migrations/20261130000000_init.sql`
(translation of `convex/schema.ts`; snake_case tables, `convex_id` keeps the legacy id).
Anon may SELECT everything except `chat_messages` and `page_views`; writes need the service role.

## Local (no Docker)
```
site/scripts/supabase/local-up.sh     # Postgres :54329, PostgREST :3001, prints service key
site/scripts/supabase/export-convex.mjs   # refresh snapshot from Convex (read-only, optional)
SUPABASE_REST_URL=http://127.0.0.1:3001 SUPABASE_SERVICE_ROLE_KEY=... node site/scripts/supabase/import.mjs
site/scripts/supabase/local-down.sh
```

## Hosted project
The production site reads hosted Supabase. The public papers API identifies the source for each paper under `live.source`. For an explicitly authorized new deployment:
`supabase link --project-ref <ref> && supabase db push`,
then run `import.mjs` with `SUPABASE_URL` + `SUPABASE_SERVICE_ROLE_KEY`.

The local launcher uses `~/Code/.bigbounce-local/pg` unless BB_LOCAL_DIR is set.
It stages the review authority and generation on the throwaway database.
Full imports and selections containing papers, readiness metrics or external
reviews require exactly one readable authority row at Convex generation zero.
A rollback does not reopen this path. For an unrelated subset, select tables
explicitly with e.g. `IMPORT_ONLY=activity_feed`. This also skips lineup seeding.
A failed request stops the process with a nonzero exit. Completed batches are
durable, so reconcile them before retrying. Never overlap imports and cutover.
A checked-in snapshot is a bootstrap fixture and may lag live publications.

## Env vars
- `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_ANON_KEY` — site reads
- `SUPABASE_SERVICE_ROLE_KEY` — server-side/agent writes only; never ship to the browser
- `SUPABASE_REST_URL` — override REST base (e.g. `http://127.0.0.1:3001`); otherwise `SUPABASE_URL/rest/v1`

## Not snapshotted
`galaxies`, `spectral_results` (bulk), `chat_messages`, `page_views` (private). `activity_feed`
export is capped at 5000 rows. Empty in Convex: tasks, pipeline_state, reviews, models, checklist_items, mcmc_status.

## Figure index and writer migration

The two figure seeders still write to Convex. The default figure build therefore reads `figures:listAll`. The gallery, Explore count and site search use that same generated index. Candidate figures retain their status and retracted figures are omitted. The gallery reports the build source in `meta[name="bigbounce:figure-index-source"]`.

For a **guarded shadow build**, set `FIGURE_INDEX_SOURCE=supabase`. The build reads the authoritative Convex rows and all PostgREST pages, comparing logical identities, Convex IDs, status, version, timestamp, URLs, captions and labels. An exact match selects Supabase. Drift or a failed mirror read retains the current Convex result. An unavailable authoritative source uses the committed snapshot and labels it accordingly. Production figures stay on the legacy default while the seeders write there. `FIGURE_INDEX_SOURCE=convex` explicitly rolls back; `FIGURE_INDEX_SOURCE=snapshot` chooses the offline fixture. Each choice applies only to figures.

Run `node --test site/scripts/sync-figure-index.test.mjs` for paging, retraction, identity and fallback checks. Run `node site/scripts/plan-figure-sync.mjs` with the public Supabase URL and anonymous key (or local PostgREST override) for a **read-only** receipt. It returns 0 for equality and 2 for differences. The receipt records source/target SHA-256s, counts and keyed actions. An absent row requires review. A restored or re-seeded identity is distinguishable from an update. No database records are edited by either command.

On 2026-12-04 the hosted and Convex source digests matched at `4b5381462d585ae3de259351b46b931a6acb298b447b55f81229ad2208da712f` for 63 rows (37 in-paper, 26 candidate). The legacy, guarded Supabase and snapshot runs generated identical displayed sections under SHA-256 `f0520827e14db8b8de69c14410e7e7b49bb4de40672ff70d89addc6cc41ed6a8`. These receipts cover that capture only.

**Next writer steps.** The in-paper seeder `tools/seed_paper_figures.mjs` prunes one paper's in-paper rows before upsert. The independent `tools/seed_paper_figure_candidates.mjs` owns candidates. Capture each intended complete batch, explicitly binding paper, status class and expected previous checksum. Use a single source owner and a service-role transaction with a unique logical key (paper slug, ordinal), validation of the previous checksum, and explicit retraction of approved missing rows only inside that batch. Confirm a failed or repeated batch leaves the prior valid release intact. Exercise addition, edits, retraction, restoration and concurrent writer conflict in disposable Postgres; prove parity over actual subsequent reseeds before retiring the Convex guard. Source backups and the existing seeders remain available. The current Postgres schema has a unique Convex ID but only a non-unique paper/ordinal index.

**Other dependencies.** Paper versions and external reviews already have an independent Supabase adapter behind the public papers API. The activity, paper-state, readiness, publication-status and pod helpers still contain legacy readers or static fallbacks; the two figure write tools, other operations writers and archival exports require their own ownership review. The public explorer migration does not retire Convex.

### Opt-in transactional figure seeding

Install `20261204090000_figure_batches.sql` on a disposable database first. If existing (paper_slug, ordinal) duplicates block the unique index, inspect the originals before retrying. Both existing seeder entry points now accept `FIGURE_WRITE_SOURCE=supabase`, `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY`. Candidate generation on this path resolves the current version from PostgreSQL and requires the independent comparison described below. By default the Supabase path only plans. Each JSON receipt prints the paper, writer kind, source-input SHA-256, database-state checksum and all absent ordinals. The database checksum includes both figure classes and previously retracted records.

After reviewing the input and every absence, set `FIGURE_BATCH_APPROVAL` to a JSON file shaped like `{"candidate":{"paper-1b":{"input":"<input>","expected":"<expected>","retract":[]}}}`. Include every selected paper. Each paper commits separately. A changed input, stale checksum, different absence list, overlapping writer or implicit restoration aborts the affected paper. Exact retries after commit return the previous result while the resulting paper state still holds. Retractions retain rows. Existing legacy identifiers are preserved; new PostgreSQL-only figures get a pg-prefixed ID. The receipt table is service-role-only. Run the existing public read parity check before changing the reader.

To resume Convex seeding, unset the writer and approval variables. After an actual PostgreSQL write, reconcile any changed rows and retractions before resuming Convex as authority. Switching the environment alone cannot replay those changes. This migration ships the capability; hosted installation, writer activation and public read-source cutover are separate operations.

### Candidate paper-version preflight

Before any candidate plan or apply, supply a trusted read-only comparison through `FIGURE_VERSION_COMPARISON`. Its JSON fields are `source` (exactly `papers:listAllPaperStates`), `observedAt` (UTC time of the authoritative read) and `papers` (its returned array with slug, currentVersion, lastUpdated and sitePdfPath). Capture that response separately from the writer in a trusted process. A witness is usable for fifteen minutes, including during apply; never renew its timestamp without a new read. This clock and file are the operator trust boundary. Version authority remains external during migration; the opt-in seeder itself requires no Convex client, URL or request. This verifies a bounded observation, not transactional synchronization with subsequent publication.

Postgres has no papers.current_version column. Compare the entire per-paper history by publication datestamp then source created_at (epoch milliseconds), against the unique paper row's PDF and independent comparison. This differs from sorting by mirror insertion time or lexicographic version. Unparseable datestamps, top ties, truncated history, absent papers, expired evidence and any mismatch stop all candidate preflight before any batch RPC. Legacy Convex selection retains its existing fallbacks.

Hosted read-only comparison on 2026-12-04 covered all six manifest slugs and 823 total version rows. Four matched. PostgreSQL identified paper-1b as v2B.0.23 (authority v2B.0.25) and paper-2 as v1.7.130 (authority v1.7.131). The full candidate run must therefore refuse to plan or apply until the version histories and paper release pointers have been reconciled. No figure or version rows were changed by this check. Run `node --test tools/candidate-versions.test.mjs` locally.

### Serving the existing release with Supabase as figure authority

The normal prebuild and predev generator accepts `FIGURE_AUTHORITY=supabase`. In that mode PostgREST alone supplies figure records. A missing or incomplete authoritative read fails the build before the generated module is replaced. The prior successful static deployment continues to serve. An unavailable Convex source has no effect. With the authority setting unset, `FIGURE_INDEX_SOURCE=supabase` still performs the original two-provider shadow check and the default remains Convex.

The same authority setting selects Supabase in both seeders and rejects an explicit legacy writer. Set it on the **Convex server** to fence all three existing mutation entry points (upsert by ordinal, removal by paper, and individual removal), including calls from older clients. Deployment of the guards and setting their values are separate operations. Both seeders can still prepare Supabase plans without approval. A new approval is necessary for content changes.

Before activation, stage the reviewed seeder for each operator, deploy the Convex guard code with its default unchanged, allow in-flight legacy paper batches to finish, then coordinate the legacy server fence and operator settings. Recheck exact stored parity and the published figure projection after fencing. Promote a verified static release built with Supabase authority; retain the previous deployment for rollback. Do not reopen old writes after a Supabase content change until both sides are reconciled. Operator bulk imports with database administrative privileges are outside the application guards. Existing raw snapshots, backup tools and the other paper metadata sources have separate ownership.

On December 4, a live read compared all 63 normalized rows, including identities and timestamps, SHA-256 `4b5381462d585ae3de259351b46b931a6acb298b447b55f81229ad2208da712f`. The exact sections serialized in the production gallery HTML matched the independent Supabase build under SHA-256 `7264602d31219076eb7da4121a2ab14b9dba4371551716473a89c1ff12e32567` with an unreachable Convex URL and zero calls to it. A disposable PostgreSQL replay of these same 63 records across ten scopes changed zero rows or row versions and every exact retry succeeded. No candidate or in-paper reseed was applied to production.

### Operator handoff for the December 4 figure release

The [deployment and private replay receipt](receipts/figure-authority-2026-12-04.json) pins both backend module hashes, the rollback source and the public projection. The provider classifies the site-serving `brilliant-panther-471` as **dev**. The provider-default production deployment, `diligent-wolverine-324`, is a different target. Always specify the verified site-serving deployment by name.

| Caller | Behavior and owner boundary |
|---|---|
| `tools/seed_paper_figures.mjs` | The legacy in-paper flow calls `figures:removeByPaper` before its `figures:upsertByOrdinal` loop. An invocation partway through that sequence must finish before fencing. |
| `tools/seed_paper_figure_candidates.mjs` | The candidate flow calls `figures:upsertByOrdinal`. No direct BigBounce caller of the single-row `figures:remove` mutation appeared in the audited code. All three deployed mutation handlers consult the server-side authority. |
| BigBounce CI, site builds, CLI and maintenance scripts | The source audit found no checked-in workflow launching either legacy seeder. The gallery build, historical HTML extractor, export and read-parity scripts do not call the three writes. Schema comments, release-history strings and command examples are not executions. |
| Hubify CLI, web and reproduction operations | The installed Hubify CLI 0.1.0 uses `functions/figures:listByLab` and `listByExperiment`. The Hubify web figure editor really calls `api.functions.figures.remove`, on the separate Hubify backend. It is not a caller of BigBounce's `figures:remove`. The Hubify CLI/repro source scan found no invocation of either BigBounce seeder. |

The scan matched literal mutation and seeder references in 1,616 canonical BigBounce and 645 Hubify code/config files, plus the visible code in the Pro's BigBounce, BigBounce lab, three repro, validation and two Hubify checkouts. Sparse checkouts establish only the files present. Manually entered Convex commands, private wrappers, deployed binaries on other machines, generated names and privileged bulk imports require operator confirmation. Zero figure mutations among 36 sampled legacy events and zero Supabase batch approval receipts are observations, not proof of a drained queue.

1. **Prepare without writing.** Pin release `7feb3c31067c1e710e1afc31ea30dc657168b71c` or an independently verified successor. Keep `FIGURE_BATCH_APPROVAL` unset. Distribute the versioned tools through the normal operator channel and obtain acknowledgement from owners of both seeders and any direct or bulk writer before selecting an activation window. The private replay used the existing snapshot, 63 rows over ten paper/status batches, with zero edits and unchanged row versions on retry.
2. **Drain and fence.** Operators suspend new legacy and Supabase batches and let every prior paper finish, including any prune-and-upsert loop. Record the current known-good static release. Re-run `node site/scripts/plan-figure-sync.mjs` against the named stores. If ownership or full parity is uncertain, stop here with Convex active. During the agreed window, set `FIGURE_AUTHORITY=supabase` on **brilliant-panther-471** first. The legacy server fence must precede enabling any Supabase writes. Verify the named server setting and deployed module hash. Run both updated seeders in plan-only mode and recheck source/target counts, digests, and the published sections. A differing candidate plan is not approval to apply it.
3. **Promote the reader, then resume operators.** Build the canonical site with `FIGURE_AUTHORITY=supabase`; leave conflicting legacy overrides unset. Compare the new release's actual serialized sections against the known-good release and confirm its source marker is Supabase. Promote that exact release and recheck the public page. Only then resume reviewed Supabase batches with a per-paper input digest, expected checksum and explicit retraction list.
4. **Abort or roll back.** Keep both writer paths quiescent after any failed check. Before a Supabase content write, restore the known-good website deployment, verify its Convex marker and rows, then unset the server fence on the same named backend and resume legacy operators. After a Supabase content write, first reconcile approved additions, edits and tombstones into the intended rollback store and verify complete parity; retain the last good static release until reconciliation succeeds. Never reopen competing writers. Rolling back the dormant guard code itself is independent: the pinned rollback source reproduced all 27 prior deployed bundle hashes.

The server fence and public cutover were not activated during this handoff.

### Verify the deployed gallery read mode

Run `python3 tools/figure-catchup/check_release.py supabase-verified-mirror` against the production gallery. Normal Vercel production builds read the current Convex writer and the Supabase projection. Only exact row parity selects Supabase for the published artifact. Drift or SQL outage serves the fresh Convex result; if the legacy read itself fails, the checked production build stops before publishing. A deliberate `FIGURE_INDEX_SOURCE=convex` build restores the direct reader. Intentional snapshot builds remain explicit. After a coordinated writer cutover, expect `supabase-primary`. The checker reads the existing gallery HTML anonymously and exits nonzero on fallback, missing metadata, a duplicate tag, or a mode other than the requested one. It reports build-time provenance. Detecting writes since that build still requires comparing the live stores.

The legacy source tag stays available. The new `bigbounce:figure-index-read-mode` tag also distinguishes explicit snapshot selection, a snapshot after a failed legacy read, and Convex after Supabase mirror drift or read error. Supabase authority continues to abort the build on an incomplete read.

### Exercise both figure seeders before transferring write authority

Both seeders accept `--paper SLUG`. Selecting the Supabase writer uses the same reviewed `sync_figure_batch` RPC for in-paper figures and candidates. Candidates also require the matching release witness. The default writer remains Convex. Deploy the additive figure batch generations migration after the existing figure identity migration, before accepting new SQL writes. It preserves existing checksums until the first mutation in each paper and advances the checksum even when deleting a row restores earlier content. Treat returned checksums as opaque. Removing a figure from an approved batch retracts it. Physical deletion invalidates outstanding approvals, and recreating a deleted SQL-native figure requires a fresh plan and receives a new identity.

Run `POSTGREST=/path/to/postgrest python3 supabase/tests/figure_seeder_entrypoints.py` with PostgreSQL server tools on PATH, Node supporting TypeScript imports, and a writable local temporary directory. This uses real PostgREST, both CLI entry points and a disposable PostgreSQL cluster. It exercises edits, retractions, retries, deletion, stale approval refusal, identity allocation and the existing concurrent retry tests. Production promotion and rollback still require the coordinated writer drain and final reconciliation above.

### Public Activity page

Migration `20261205201500_public_activity_snapshot.sql` adds the anonymous
`POST /rest/v1/rpc/public_activity_snapshot` read. The optional integer
`p_limit` defaults to 200 and is clamped to 0–300. The response contains
ordered milestone events and aggregate counts from the same database snapshot.
Paper events are limited to canonical paper slugs present in the papers table.
Milestone labels exclude prompts, claims and text notes, provider identities,
backup locations, and compute costs. Compute counts reflect recorded pod status.

With the normal Supabase configuration, the static site build reads that
projection for `/activity`. Each deployment reflects the records available at
its build time, ordered by their original event timestamps. An unavailable RPC produces an offline state. A valid empty
snapshot reports an empty timeline. The existing explicit `DATA_SOURCE=convex`
and `DATA_SOURCE=snapshot` options remain available.

Rehearse the migration with local PostgreSQL tools on PATH and
`POSTGREST=/path/to/postgrest python3 scripts/test-public-activity.py` from
`site/`. Add `VERIFY_ACTIVITY_PAGE=1` to verify the actual Next.js route
against the disposable gateway. Add `VERIFY_ACTIVITY_EXPORT=1` with
`VERIFY_ACTIVITY_PAGE=1` to exercise the production static export. The hosted
deployment order is migration,
anonymous API readback, then site release verification at `/activity`.

### Git-backed paper release imports

The private recovery table `paper_version_ops.source_snapshots` retains
complete Convex `paper_versions` exports as UTF-8 JSON arrays ordered by
source ID. Key each capture by the SHA-256 of its exact payload. Use the
named serving deployment and include every slug. A per-paper query misses
historical spellings. Keep original IDs, creation clocks and conflicting
versions unchanged. Never insert these aliases into the publication list
or use an archive to select a current PDF. The three application roles
have no privileges on this table. Keep exports and operator SQL private.

Three public paper releases were registered from the canonical Git bundles. Their
release PDFs matched the pinned source commits, the deployed repository revision,
and the served files byte for byte.

| Paper | Recorded release | Canonical bundle |
| --- | --- | --- |
| P1N | v1N.0.9 | [5ab0be6](https://github.com/Hubify-Projects/bigbounce/commit/5ab0be60857d4c63ed7fe8e9e973b5ec5fbd65bf) |
| P4′ | v4P.0.12 | [69e0080](https://github.com/Hubify-Projects/bigbounce/commit/69e00802167160645a73d6e4f0b096695a1c79fb) |
| AF | vAF.0.8 | [53b5039](https://github.com/Hubify-Projects/bigbounce/commit/53b50392d244298c6baf92aeeae597bac5c62ca2) |

The repair retains the original Git release dates, records the pinned
commits, updates the three PDF pointers, and leaves earlier versions in
history. These rows have no Convex ID. Even before the authority switch,
the bootstrap importer refuses any selection containing `papers` if such
rows exist. Otherwise the older snapshot could rewind the live PDF pointers.
Exclude `papers` from unrelated imports and reconcile metadata separately
with publishers stopped. This preflight does not lock concurrent publishers.
The publication board still requires
independent exact-version review and sign-off evidence. Research tracks
display the recorded release beside each paper. The Status page carries the
separate readiness estimates.

### Publication review evidence

The public Reviews page builds from the recorded Supabase paper versions and
`POST /rest/v1/rpc/public_publication_review_evidence`. The anonymous API
requires a publishable key. Pass `p_versions` as a map of registered paper
slugs to exact recorded version strings, or `null` for a paper with no known
version. The request accepts up to 40 slugs. The result contains the slug and
requested version, the number of imported automated review records, the number
with an explicit reviewed version, and the number that match the requested
version. Ineligible inputs yield no row. The page suppresses the table if the
response omits any requested paper or changes its selected version.

The projection excludes private colleague reviews, pasted reviews, reviewer
identities, notes, links and sign-off text. A version match records agreement
between the version strings. Exact PDF verification requires a separate
artifact receipt. Imported open-item counts and sign-off markers do not
establish publication readiness. The existing explicit Convex option still
opens the historical board. Snapshot mode reports that the evidence is
unavailable.

With PostgreSQL and PostgREST installed, run
`POSTGREST=/path/to/postgrest python3 scripts/test-public-publication-review-evidence.py`
from `site/`. Add `VERIFY_PUBLICATION_EXPORT=1` to verify the static Reviews
page during a Next.js build against the fixture gateway.

### Public paper review metadata

The site and paper API use automated-review history only. The PostgREST
reader requests the displayed columns explicitly, and the snapshot and
Convex rollback readers apply the same source filter. The public publication
counts continue to use the existing invoker RPC.

Deploy and verify the explicit-column site reader before applying
`20261206004127_limit_public_review_columns.sql`. On the released site,
check the paper and agent representations and the review evidence board.
After applying the migration, verify that the approved metadata query and
count RPC still work and that raw row reads, other review sources and
ungranted columns are inaccessible to both general reader roles. Confirm
service-role review operations retain access. A deployment that uses a
wildcard review query predates this database boundary and is not a
compatible rollback target.

Hosted verification after migration 20261206004127 preserved all twelve paper representations and the 212-record publication evidence response. The hosted anonymous reader excludes pasted review records and rejects wildcard and ungranted column requests.

The hosted activity-metadata grant migration is
`20261206004454_limit_public_activity_metadata.sql`. It preserves the public
portfolio and activity RPCs and limits direct general-reader access to the
columns those invoker functions need. Both hosted RPC responses matched the
pre-migration content exactly, and the dedicated service role retained its
operational access.

## Public compute observation

The default /status reader refreshes `compute_observation` from the browser and
only displays observations within 15 minutes. It displays the original observation timestamp. A missing, expired or malformed record is unavailable.
A valid record can establish zero registered running pods. Operator snapshots
and the Convex reader remain explicit rollback modes.

`node tools/pod_status_sync.mjs --supabase-observation` previews a fresh RunPod
read limited to the registered BigBounce IDs in `project-context/SSOT/compute-queue.json`.
The registry must be nonempty. Set `BIGBOUNCE_RUNPOD_ACCOUNT_ID` to the
verified owning account ID. A key for a different account is rejected.
An ambiguous or incomplete provider response aborts. Only the observation time,
running count and aggregate hourly rate reach the public role. Storage charges,
balance, pod IDs, job details and total spend are outside the projection.
Every registered pod must appear in the account inventory or have a recorded
stop time between its registered start and the observation. A missing pod with
unresolved lifecycle state makes the observation unavailable. A pod that
reappears is evaluated using its current provider state.
`--apply` explicitly publishes through the service-only
`record_compute_observation` RPC. The service role has no direct table write
grant. Older and exact-time writes cannot replace the
current observation. The preview has no database write. Review the roster and
verify a named account before enabling a publisher.

## Review authority transition

### Preparing the legacy review read switch

The Convex review module has two internal queries for operator workflows.
The verdict tool reads only the creation time, label and recommendation
needed by the existing readiness formula. It verifies the paper is registered
and the operator can read its scores before posting a verdict. The private archive command retains original Convex IDs
and all raw fields for an explicit import. Review writers stay on Convex in
this phase.

The review reader requires `BIGBOUNCE_REVIEW_OPERATOR_KEY` for the named
site-serving deployment. After authorizing an operator through existing
provider access, use `python3 tools/convex_review_reader.py score paper-4p`
to verify the read. Add `--require-registered` to exercise the verdict
preflight. The `archive` subcommand accepts a new JSON filename
and writes it under the owner-only `~/Code/.bigbounce-private` directory.
The operation is snapshot-sized and rejects incomplete responses or
responses larger than 16 MiB. It refuses an existing destination.

For a review import, pass that archive filename as
`BIGBOUNCE_REVIEW_ARCHIVE`. A review-only import requires it. A general
import without an explicit private archive skips reviews. The committed
site snapshot is for automated display metadata. It is unsuitable for
review-history recovery. Use the retained private archive for recovery.

Deploy the additive Convex module to the verified site-serving deployment
with `BIGBOUNCE_REVIEW_PUBLIC_METADATA` unset. Verify both internal queries,
the verdict operator and archive import before setting the flag to `1`.
Then verify the existing public list and grouped list return only the
automated display projection, and that anonymous calls to the internal
queries are rejected. The migration does not rewrite repository history.

The named backend dry run found a shared-bundle rebuild even though the
authored backend change is confined to `externalReviews.ts`. Compare the
actual bundle plan and retain the verified previous release before an
operator pushes it. The review exporter, verdict scorer and readiness
automation must be validated against the private paths before activation.

### Source ordering for readiness replay

The review importer preserves the original Convex creation time as epoch
milliseconds when the `source_created_at_ms` column is installed. The review
source timestamp stays private. Existing insert dates reflect import batches.

Migration `20261206013035_review_source_creation_time.sql` adds a nullable
column without populating existing rows. Supabase registered that exact
migration on the hosted BigBounce project. The guarded backfill compares a
checksum-pinned operator archive with the linked rows, including private
fields, and fills only missing timestamps. Identity, content, prior timestamp,
or public-access drift aborts the transaction. PostgreSQL-native rows without
a Convex ID are outside the backfill.

Point `PGHOST` and `PGDATABASE` at the intended database, with ordinary
libpq credentials such as an owner-only password file. Run
`python3 tools/backfill_review_source_time.py <archive-filename> --expect-sha256 <archive-sha256>`
for a rolled-back rehearsal. After coordinating the operator window, add
`--apply` to commit. An exact retry reports zero updates. Reconcile the source
and target again before transferring the writer.

### Staged external verdict writer

The service-only Supabase verdict function records the review, recomputes
the paper's readiness cap from the latest source times, and bootstraps an
empty wave in one transaction. A same-identity retry preserves its source
time. A populated adjudication stays intact. Read and write access to the
authority setting are independently granted.

For a disposable test, run `python3 supabase/tests/test_post_review_verdict.py`
with PostgreSQL and PostgREST on PATH. Both `tools/post_verdict.sh` and `tools/record_wave.sh` require
an explicit `BIGBOUNCE_REVIEW_WRITE_SOURCE` of `convex` or `supabase`.
If set, `PAPER_VERSION_WRITE_SOURCE` must agree. Missing, empty, invalid
or conflicting review settings stop the operation. These checks select a
client path. The database still enforces the actual authority.

`tools/directive_g.sh` is a legacy Convex mirror. Even verification reads
Convex, so set `PAPER_VERSION_WRITE_SOURCE=convex` explicitly only while
that registry holds authority. A conflicting review setting prevents any
local mirror changes. For Supabase version operations use the
[staged MCP workflow](../mcp/bigbounce-mcp/README.md) after activation.
The retired `tools/insert_arxiv_ids.sh` prints a checklist and rejects
execution because it targets superseded manuscripts. Check these paths
offline with `python3 tools/tests/test_review_shell_authority.py`.

`BIGBOUNCE_REVIEW_WRITE_SOURCE=supabase` selects the staged path
with `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY`; the database refuses it
while Convex holds authority. Activating the database path requires
coordinating the operators, fencing legacy review and readiness writes, and
reconciling fresh review ordering first.

### Review request generation

Install the generation fence while Convex owns writes, with review workers
stopped. The updated activation verifier requires the four new function
bodies. Keep each worker bound to the positive decimal
`BIGBOUNCE_REVIEW_GENERATION` returned by its approved activation. The Python
client sends it as `X-Review-Generation` on verdict, wave, bulk review and
rigor event requests. Preserve that header through the API gateway. Each RPC
checks it against the locked authority row before making changes.

Persist the original generation with queued work. Quarantine jobs missing that
value and drain old queues before restarting workers. Never assign the latest
generation to an older retry. A rollback consumes a generation. A subsequent
activation needs fresh clients. This check cannot detect out-of-order edits
within a single generation. Verify the hosted gateway separately before launch.

### Convex review write fence

Review additions, updates and removals, readiness-cap changes, wave
adjudication, and rigor events read the same Convex fence within their write transaction. The
fence is closed to writes until it has a record. For initial cutover, stop the clients first. Set
`BIGBOUNCE_REVIEW_WRITE_AUTHORITY=supabase` on the serving Convex instance
to disable legacy writes. This flag does not authorize Supabase writes.
After deploying the controls, call the internal `reviewWriteAuthority:bootstrap`
with `{"startFenced":true}`. Record the returned positive millisecond epoch
and confirm the closed snapshot at that exact epoch. Retrying preserves the
closed record. An existing open record requires an epoch-checked transition.

Only when intentionally retaining Convex writes, the empty argument form
requires explicit `convex` and creates an open fence at epoch 0 if absent.
It preserves an existing fence. A missing fence after restore
blocks mutations and state transitions until an operator reconciles
authority. A privileged transition to `fenced` advances the epoch. A review
transaction that read the old fence can commit
before the transition or retry against the closed fence. After the fence
commits, it cannot commit a review write from the old state. Repeating an
exact transition is safe. A stale epoch cannot change the current state.

The environment flag `BIGBOUNCE_REVIEW_WRITE_AUTHORITY` remains a separate
stop control. Unset or `convex` permits a write only when the transactional
fence is also open. Other flag values deny writes.
The same transaction check covers all paper upserts, status, novelty,
sign-off, readiness caps, version bumps (including PDF pointer changes)
and version date repairs. Missing fence state stops those writes too.
Initialize the fence on the scoped deployment before resuming publication.
During closure, independently compare paper metadata, version history and
PDF bytes. The closed snapshot includes every version, plus paper IDs, slugs, caps,
reviews, waves and rigor events. Before reopening Convex,
reconcile any Supabase changes to all these records, including versions.

After reopening, Convex `paperVersions:bump` rejects an existing exact
paper slug and version pair with `Version already recorded`, including
identical retries. Existing duplicate rows stay intact. A rejected bump
leaves history and the PDF pointer unchanged. After a lost response,
read `paperVersions:listForPaper` and `papers:getBySlug` and verify the
intended record and current PDF before proceeding. Resolve ambiguous
matches using record IDs and checksums. Supabase keeps its own receipt
semantics and returns the original handle for an exact replay.

During an approved operator window, stop legacy automation and confirm the
transactional fence on the named serving deployment. Reconcile the frozen
archive, readiness caps, wave history and rigor events before granting Supabase authority.
For rollback after Supabase has accepted a write, disable its writer first
and reconcile those new records before reopening Convex, including changes to
`rigorEvents` keyed by date and label. Preserve imported IDs, clocks and all
prior event content when reconciling the rollback snapshot. The normal
Convex mutation assigns a fresh clock, so it cannot perform that restore.
Rehearse exact snapshot replay on a disposable deployment before activation.
The generic Supabase importer skips rigor events and the service role has no
direct table-write grants. A rebuild needs an explicitly reconciled snapshot
restored by an administrator with both application writers closed. Disabling the
Supabase writer waits for accepted writes holding the authority row lock.
The disposable verdict test holds an in-flight write through PostgREST,
checks that disabling waits, then confirms that subsequent writes fail.
The fence epoch guards against stale operations. It does not attest to cross-provider
reconciliation or authorize a production transition.

#### Rehearse the Supabase restore

The disposable verdict test now requires matching PostgreSQL client tools
including pg_dump, pg_dumpall, createdb and pg_restore. After the in-flight verdict drains,
it restores a custom dump into a second disposable PostgreSQL cluster. The fixture restores roles and memberships from a roles-only dump without passwords.
The comparison checks binary row hashes, sequence state, table owners, RLS
flags and explicit or default table and sequence grants. The test changes a
review, a grant, a role attribute and a counter in the copy to verify detection. It checks the closed rigor writer under all three application roles on both clusters. Test hosted policy behavior and the separate
Convex reconciliation independently before reopening either production writer.

Keep the backup private. With all writers stopped, take a consistent database
backup including sequences, roles and permissions. Restore to an isolated
instance. Check the complete rows of `papers`, `paper_versions`,
`paper_version_ops.bump_receipts`, `papers_external_reviews`,
`readiness_metrics`, `rigor_events` and `review_write_authority`. Compare
each table in primary key order, including local IDs and insertion times.
For the same schema and compatible PostgreSQL versions, a per-row check is
`encode(sha256(record_send(t)), 'hex')` with `t` the table alias.

For a supplemental JSON extract, use `SET LOCAL extra_float_digits = 3`
inside the same read-only transaction before serializing. Transport the
aggregate as text and validate the restored binary values. A management
session with zero extra digits rounded review creation clocks even when
the JSON was transported as text. Reject a mismatch and recapture. Keep
the exact-byte review comparison below as an independent check.

For each identity column, resolve the sequence with
`pg_get_serial_sequence`. Record its increment, cache, cycle, `last_value`
and `is_called` during the write freeze. Sequence changes can outlive a
rolled-back transaction, so the largest row ID cannot reconstruct the
counter. Compare sequence state before testing inserts. Exercise the next
allocation only in the disposable restore. Check that activation closes
direct writes, rollback advances the generation, replay of the old activation
fails and the data hashes still match after a no-write round trip.

#### Verify the closed review scope

Keep the Supabase authority on `convex` and use the named Convex serving
deployment. After closing the initialized Convex fence, read its returned
epoch. Call `reviewWriteAuthority:snapshot` with that epoch using the
authorized Convex CLI. It reads reviews, readiness waves, rigor events, all versions and
paper caps in one transaction and rejects an open or different epoch.
Suspend administrative imports and Supabase paper registration through
the parity check and authority transition. Those operations use separate
permissions from the application writer fences.
Write the JSON under the owner-only `~/Code/.bigbounce-private` directory
using `umask 077`. The snapshot includes private review contents.

Confirm the newest private source archive matches the entire closed
version table, including historical aliases. The verifier checks unique
source IDs, original clocks and every field against the stored JSON.
If history changed, retain the old snapshot and insert a new verified
capture before retrying. The operator transaction locks the archive and
rechecks the selected digest. Preflight alone cannot authorize transfer.

Run `tools/verify_review_cutover.sql` as one SELECT against the independently
verified linked BigBounce Supabase project, using
`supabase --agent=no db query --linked --output json --file <path>`.
Save that JSON alongside the Convex snapshot. The SQL encodes the exact
PostgreSQL float bytes, including review creation clocks, and returns a
deterministically ordered scope as text. Normal JSON numeric output from
the management API can round these clocks during serialization.

Run `python3 -B tools/verify_review_cutover.py <convex.json> <supabase.json>
--expected-epoch <closed epoch>` from the repository root. An equal receipt
requires the same identities, mirrored fields, application clocks and paper
caps, with no duplicate review clocks or entity keys. The receipt contains
counts, field names and snapshot digests. It returns exit status 1 for
differences and 2 for an invalid snapshot or fence state.

During the coordinated activation window, use the same command with
`--activation-sql <new operator SQL file>` to prepare the transaction.
For this mode only, provide `BIGBOUNCE_REVIEW_OPERATOR_KEY` through the
private operator environment. The verifier re-reads the closed snapshot
from the pinned site-serving endpoint and compares it to the same target
before creating a file. A missing operator function, changed epoch, wrong
endpoint or mismatch stops preparation. Plain snapshot comparison remains
offline. A provider-default production selection points to a different
deployment. Never substitute it for the site-serving endpoint.

Preparation requires the staged Supabase authority-generation migration
and parity at the expected closed epoch. The script
binds the transaction to a digest of the exact scope text the verifier
compared and the captured Supabase authority generation. The operator SQL
contains both digests, generation and epoch, without review contents.
Immediately before executing it,
re-read the live Convex fence and confirm the same epoch is closed. The
single writer coordinator must keep it closed throughout the operation.
Execute the generated file with `psql --no-psqlrc --set=ON_ERROR_STOP=1
--file <operator SQL file>` on the independently verified BigBounce
database, using the authorized administrative connection.

Before activation, stop snapshot imports and inventory any other service-key
jobs that edit papers, external reviews or readiness metrics. In particular,
`site/scripts/supabase/import.mjs` upserts directly and can partially apply
a mixed snapshot. Keep those tables out of subsequent imports. Confirm a
separate operator path for paper metadata changes before switching.

Review the generated SQL as a privilege change. The four review writers,
`public.bump_working_paper_version(jsonb)` and its timestamp parser must match
the pinned signatures, owners, source digests, settings and execution grants.
Before changing an invoker version procedure, the transaction checks for the
existing service schema usage, PDF update and both insert grants. Missing
grants abort the switch. The five writer procedures run as their PostgreSQL
owner after activation.
The parser retains its existing execution mode. The service role loses direct
writes to the review tables, paper metadata, version history and version receipts.
Stop legacy PDF and version upserts before activation. Mixed snapshot imports
including `paper_versions` require generation zero and Convex authority.

Version publication remains independent of review authority. The version
procedure can still lock the paper, append a child, set its PDF pointer and
record the request atomically. Retrying an identical request returns the same
handle. The service role cannot update the PDF pointer separately. Audit all
existing versions, receipts and PDF pointers before activation. Use the v3
target query for that audit and discard earlier activation files. Reconcile
its publication fingerprint with the audited snapshot. The query hashes
complete binary rows of papers, paper_versions and bump_receipts in key order,
including local IDs and timestamps. This detects changes within Supabase
between capture and activation. Cross-provider parity still covers only the
reviews, waves, events and caps. Verify PDF bytes separately.
Any inherited residual direct grant aborts activation.
A later switch back to Convex leaves these restrictions in place. Recheck direct denials and procedure refusal before
reopening the source. This check does not inventory other privileged functions,
operator accounts or external workers.

The transaction locks the Supabase authority row, waits for writes to
drain, and holds write-conflicting locks on the four scoped tables and both version tables while
recomputing both digests. It checks that all four writer procedures are
available to the service role and that legacy direct rigor-event writes
are fenced. It changes authority only if both digests, generation and
previous authority still match. The database advances its generation on
each authority change, including rollback, so a saved activation file
expires after either transition. Check that the transaction committed and
read the live authority independently. If the connection drops or an
acknowledgment is lost, read both authorities before resuming any writer.
For a stale digest, leave the Convex fence closed and recapture parity.

For a non-fenced diagnostic, use `--preflight` with a manually assembled
Convex object with schema `bigbounce/review-cutover-preflight/v1` and
`reviews`, `waves`, `events`, and `caps` arrays from named-deployment table
reads. This marks the receipt as a preflight. Run the fenced procedure again
before using parity to authorize the transition.

### Staged wave adjudication and history import

`tools/record_wave.sh` uses the same review authority setting and
service connection as the verdict tool. Its Supabase path supports
registered paper slugs, records direct adjudications by paper and wave,
and preserves failed review legs, counters, notes and explicit ordering.
Identical requests leave the existing row unchanged.

`tools/backfill_readiness_metrics.py` accepts `--ext-rounds` and
`--int-verdicts` to point at reviewed source files. In Supabase mode it
fills missing wave identities and preserves every existing wave, including
audited rows. It also fills missing rigor-event identities keyed by date and
label while preserving every existing event. `tools/post_rigor_event.py`
uses the same service-only connection to record an event from a JSON envelope
with `args` containing `label`, `dateISO` (YYYY-MM-DD), `description`, and
`source`. The response contains `event_id`, `changed`, and `clock_ms`.
To correct an event, provide the current event clock as `expectedClockMs`
alongside `args`. The correction retains the row ID and advances its
clock. An exact retry leaves the row and clock unchanged. A stale correction
whose content differs from the current row fails.
The Supabase RPC reads the same authority row lock as verdicts and waves.
Run `python3 supabase/tests/test_post_review_verdict.py` to exercise both
commands against disposable PostgreSQL and PostgREST.

### Staged external review seed

`tools/seed_external_reviews.mjs --dry-run` builds candidates from the
current checkout. With `BIGBOUNCE_REVIEW_WRITE_SOURCE=supabase` the
service-only writer accepts one bounded transaction keyed by paper,
reviewer label and received date. It fills absent identities and preserves
existing rows by default. `--replace-existing` permits a reviewed update
for the same source and identity. That preserves the recorded paper
version and original creation time. Source conflicts and invalid rows
abort the batch. The seeder leaves stored readiness caps and wave records
as they were.

The hosted BigBounce project has installed the verdict, wave, and seed
functions. All three remain dormant under Convex write authority.

### Historical review replay recipes

The historical release scripts, initial Convex seed, bundle runner and
H17 retest are retained as source text in `tools/historical-review-recipes/`.
Old commands for the seed and bundled release exit with a migration notice.
They no longer send writes. The archive includes obsolete identifiers and
partial writes. Never replay it against a live deployment.

For a new version, verify the registered slug, parent and actual PDF
metadata. Follow [the MCP procedure](../mcp/bigbounce-mcp/README.md)
for each approved record. This does not migrate old history or activate a
writer. Before switching authority, verify every checkout and hosted
control, including `reviewWriteAuthority:read` and the epoch-bound snapshot.
Run `python3 tools/tests/test_retired_publication.py` to check the local
entry points. Older deployments and independent callers need separate checks.

Use the verdict, wave and bulk-seed commands above for current review work.
The scheduled review template calls the same operator entry points.

### Public review readers

Apply migration `20261212154900` in one transaction before the authority
switch. It removes browser mutation and table administration grants on
`papers` and `readiness_metrics`. On PostgreSQL 17 and later this includes
`MAINTAIN`, even when the role can only read rows under RLS. The migration
aborts if an inherited grant remains. Existing reads, row policies and service
writers are unchanged. No authority or generation change occurs.

If the effective privilege check fails, roll back the transaction and inspect
inherited roles and column grants. Keep the current writer active while
resolving the discrepancy. Run `supabase/tests/test_post_review_verdict.py`
on a disposable database to check both reader roles, repeated application,
an inherited grant refusal and the service writer flows.

Migration `20261212170300` applies the same browser restrictions to
`paper_versions` and `rigor_events`. It preserves trusted version updates
and the existing procedure-only path for rigor writes. Apply it in a
separate transaction. Compare the archived version hashes, event contents,
reader roles and service privileges before and after application.

### Legacy scheduler cutoff

The old `scripts/bigbounce-cron-tick.sh` bypassed the shared lease.
It now exits before starting an agent or writing a heartbeat. Check installed
copies separately, including launchd jobs that reference copied scripts.
Keep the job disabled throughout cutover. Verify the canonical
`tools/bigbounce_cron_tick.sh` revision and observer configuration on each
machine before enabling one designated scheduler.

### Delayed review jobs

For delayed delivery use the following commands from a private worker directory.
Provide the script path relative to your checkout. The input is the final RPC
argument object, including the original date, identity and any expected clock.
Keep the queue outside the repository. Review content may be private.

~~~sh
digest=$(python3 "$ROOT/tools/review_job.py" prepare record_rigor_event "$job" < "$args") || exit 1
~~~

Enqueue the file reference and printed digest in trusted durable job metadata
only after successful preparation. On delivery use that stored digest.

~~~sh
python3 "$ROOT/tools/review_job.py" deliver "$job" "$digest"
~~~

The digest detects changes only if the metadata is protected independently.
The file is created exclusively with owner permissions. The client stores the
origin and original generation and obtains credentials from the delivery
environment. Do not put credentials in the argument object. Quarantine
legacy files, changed files and mismatched activations. Never recalculate the
digest or regenerate arguments on retry. Direct commands remain synchronous.
Queue producers must explicitly use this interface. Serialize updates by review
identity and reconcile uncertain outcomes before retrying any replacement.

Queued delivery sends the original decimal generation with the suffix
`:queued` in the same header. Deploy the client and SQL together and retire
older consumers before activation. An identical queued verdict returns its
existing ID without recalculating the cap or filling a wave. A conflicting
verdict fails. Queued waves preserve existing adjudications and may return
`changed=false` even for different content. Queued bulk replacement is
refused. Rigor corrections still require the original expected clock.
A preserved row is not proof that a delayed payload was applied. Read back
the current record before closing a disputed job. These rules protect
recognized queued deliveries. They do not order direct operator edits or
detect a previously unseen identity submitted late.

### Check the gateway before enabling review workers

After the transport migration is installed, run
`python3 tools/check_review_transport.py` in a separate process using
the BigBounce service environment. The script sends four requests to a
service-only diagnostic function using a random decimal challenge. It
expects the direct and queued header forms to match only their corresponding
arguments. It never calls a writer or reads review records. The challenge
has no authority and must never be used as a worker generation.

Stop activation on any failure, including an unavailable diagnostic.
A pass verifies this route on the tested gateway. It does not establish
that workers use the queued client, hold the correct generation or have
drained prior work.

### Inventory after a review rollback

Save the single row from tools/verify_review_cutover.sql as a private JSON
object immediately before activation and again after draining and closing
Supabase while Convex remains fenced. Use the same installation for both.

    python3 tools/review_rollback.py before.json after.json

This offline comparison checks consecutive generations, imported identities,
logical keys and field encoding. It emits only counts, scope digests and flags.
Unmapped rows have no Convex ID. The private rollback_ids field pairs each
table's decimal primary keys with Convex IDs in scope order. Save both
snapshots using this query version. Only binding hashes leave the checker.
The native table and key identify a row within the installation, without
assigning any synthetic identifier on the destination.
Keep both writers closed until every change including publication drift is
reconciled independently. This cannot establish snapshot origin, recreate
Convex system timestamps or IDs, or authorize reopening. Preserve the full
database backup and test any reverse import on a disposable deployment first.

Both review insert paths serialize timestamp allocation across papers with
transaction advisory lock (16612, 1) after taking their paper locks. Under
PostgREST READ COMMITTED the following statement sees the last commit. The
clock tracks allocation order, not network arrival. Retries retain the first
clock. The activation verifier pins both staged function bodies.

### Disposable Convex import test

Set CONVEX_CLI and CONVEX_LOCAL_BACKEND to absolute executable paths and run
`python3 supabase/tests/test_local_review_import.py`. It starts a temporary
loopback backend with a fresh secret and synthetic documents. Tested with CLI
1.34.1 and backend precompiled-2026-11-30-e48d3c8. Fractional creation
times survived. A replacement without the newly assigned ID changed identity.
Before a retry, freeze writes, recover the destination readback and persist
each verified source table/key to destination ID binding privately. If the
first import outcome is unknown, reconcile before retrying. This fixture
does not validate the production schema or authorize any production import.

With both executable variables set, the PostgREST verdict fixture also
replays its synthetic PostgreSQL review projection through a local
papers_externalReviews table. It substitutes local IDs for placeholder legacy
IDs before testing the native additions. The fixture uses Python 3.11+.
The combined fixture loads convex/schema.ts into the temporary backend,
checks rejection of an invalid review and adds one local round link to the
synthetic projection before replay. The standalone clock probe stays schemaless.
Pass the trusted destination round documents as rounds to bind_review_readback.
Missing or duplicate round IDs and incompatible paper or version links fail
closed. Legacy linked reviews without a verified version need separate review.
This exercise does not import production records or execute application functions.

Use bind_review_readback only on a trusted complete readback from the intended
deployment. Keep its returned mapping private alongside the frozen snapshot,
deployment and generation. Supply that exact mapping as prior for retries.
Do not establish a new baseline from a repeated import. This helper performs
no persistence, network operations or authorization.

The combined test also imports synthetic readiness waves and rigor events.
It fills the required paper metadata with fixtures around the exported caps.
Replaying assigned IDs must reproduce every field and double precision value.
This does not verify other publication metadata or authorize a papers overwrite.

Run [the read-only lineage audit](../tools/audit_review_links.sql) before using historical review counts. See [AF input hashes and exclusions](REVIEW-LINEAGE.md).

Migration 20261216083131 keeps public_publication_review_evidence as an
anonymous security-invoker RPC. Counts retain the historical internal reviews
and version labels. versionMatches excludes broken round references, conflicting
paper or version labels, and blank versions. Unlinked labels remain simple
metadata matches. Never use this count as proof of PDF review or acceptance.
The private review_evidence schema must stay outside the exposed gateway
schemas. Its barrier view returns only IDs of qualifying internal records.
Run site/scripts/test-public-publication-review-evidence.py with disposable
PostgreSQL tools and POSTGREST to check the before/after and anonymous API.

### BigBounce staging check, December 16

Hosted migrations 20261216083355 and 20261216083357 installed the four
generation-aware entry points and header diagnostic under Convex ownership.
The migration service supplied its own transaction with a three-second lock
timeout. The four deployed function body hashes matched the activation pins.
All five functions allowed service_role and denied anon and authenticated.
The live gateway passed direct and queued challenges and both mismatches.
An anonymous diagnostic failed with HTTP 401. Authority remained convex,
generation zero. No activation, queue drain or source fence is implied.

### Convex deployment comparison

The current review fence depends on a transactionally read state row.
Installing the candidate before initializing that row denies existing review
writers. Coordinate worker drain before any deployment. The December 16
loopback baseline at 7f8bcf10 matched 31 hosted module hashes. The candidate
changes nine review, publication and schema modules plus galaxies.ts.
Restoring the old galaxy query alone reproduces TS2739 at line 68.
The full candidate passed the Convex type check. The loopback boundary
test exercises six synthetic galaxy selection cases, also verified with
the previous query. This does not fence galaxy imports or verify any
catalogue contents.

Run `python3 -B tools/tests/test_review_worker_cli.py` from a private
staging directory alongside the installed tools tree. This checks four
queue operations through separate processes and a loopback HTTP receiver.
It uses synthetic credentials and checks file permissions, exclusive
creation, digest tampering, authority drift and the queued header. A passing
staged bundle does not prove that a scheduler uses it.
