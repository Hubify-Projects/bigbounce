#!/usr/bin/env node
// Import the Convex snapshot (./snapshot/*.json) into Postgres via PostgREST, and
// seed paper_lineup. Idempotent: upserts on convex_id (or slug for paper_lineup).
//
// Env:
//   SUPABASE_REST_URL            e.g. http://127.0.0.1:3001 (local) — or
//   SUPABASE_URL                 hosted project URL; '/rest/v1' is appended
//   SUPABASE_SERVICE_ROLE_KEY    bearer/apikey for writes (required for hosted)
//   IMPORT_ONLY=a,b              limit to these tables
//   BIGBOUNCE_REVIEW_ARCHIVE     private operator archive filename, under ~/Code/.bigbounce-private
import { open, readdir, readFile, lstat, realpath } from "node:fs/promises";
import { constants } from "node:fs";
import { homedir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const REST = (process.env.SUPABASE_REST_URL ||
  (process.env.SUPABASE_URL ? `${process.env.SUPABASE_URL.replace(/\/$/, "")}/rest/v1` : "")).replace(/\/$/, "");
if (!REST) { console.error("Set SUPABASE_REST_URL or SUPABASE_URL"); process.exit(1); }
const KEY = process.env.SUPABASE_SERVICE_ROLE_KEY;
const H = { "content-type": "application/json", ...(KEY ? { apikey: KEY, authorization: `Bearer ${KEY}` } : {}) };
const SNAP = join(dirname(fileURLToPath(import.meta.url)), "snapshot");
const only = process.env.IMPORT_ONLY?.split(",").map(t => t.trim());
if (only?.some(t => !/^[a-z][a-z0-9_]*$/.test(t))) throw new Error("Invalid IMPORT_ONLY table list.");
// The historical public export contains addresses held separately after import.
if ((!only || only.includes("activity_feed")) &&
    !["localhost", "127.0.0.1", "[::1]"].includes(new URL(REST).hostname)) {
  throw new Error("Hosted activity imports require the private contact review process.");
}
if (only?.includes("rigor_events")) {
  console.error("Rigor events require a reconciled migration snapshot or the fenced event writer.");
  process.exit(1);
}
const reviewArchive = process.env.BIGBOUNCE_REVIEW_ARCHIVE;
let reviewRows;
if (only?.includes("papers_external_reviews") && !reviewArchive) {
  console.error("A private BigBounce review archive is required for this import.");
  process.exit(1);
}
if (reviewArchive && (!only || only.includes("papers_external_reviews"))) {
  if (!/^[A-Za-z0-9][A-Za-z0-9._-]*\.json$/.test(reviewArchive)) throw new Error("Use an archive filename without a directory.");
  const archiveRoot = join(homedir(), "Code/.bigbounce-private");
  const directory = await lstat(archiveRoot);
  if (!directory.isDirectory() || directory.uid !== process.getuid() ||
      (directory.mode & 0o077) || await realpath(archiveRoot) !== archiveRoot) {
    throw new Error("The review archive directory must be owner-only and under Code.");
  }
  const archive = await open(join(archiveRoot, reviewArchive), constants.O_RDONLY | constants.O_NOFOLLOW);
  try {
    const info = await archive.stat();
    if (!info.isFile() || info.uid !== process.getuid() || (info.mode & 0o077) || info.size > 16 * 1024 * 1024) {
      throw new Error("The private review archive file did not pass validation.");
    }
    const data = JSON.parse(await archive.readFile("utf8"));
    if (data.schema !== "bigbounce/reviews-archive/v1" ||
        data.deployment !== "brilliant-panther-471" || !Array.isArray(data.rows) ||
        data.rows.some((row) => typeof row?._id !== "string" || !row._id ||
          !Number.isFinite(row._creationTime) || row._creationTime < 0) ||
        new Set(data.rows.map((row) => row._id)).size !== data.rows.length) {
      throw new Error("Expected an intact operator review archive from the site-serving deployment.");
    }
    reviewRows = data.rows;
  } finally {
    await archive.close();
  }
}


// Direct snapshot upserts are bootstrap-only. Check the entire selection
// before any POST, even for mixed imports or a switch back to Convex.
const scoped = ["papers", "paper_versions", "readiness_metrics", "papers_external_reviews"];
if (!only || only.some(table => scoped.includes(table))) {
  const response = await fetch(`${REST}/review_write_authority?select=singleton,backend,generation`, { headers: H });
  if (!response.ok) throw new Error(`Cannot verify review authority (HTTP ${response.status}).`);
  const state = await response.json();
  if (!Array.isArray(state) || state.length !== 1 || state[0]?.singleton !== true ||
      state[0].backend !== "convex" || state[0].generation !== 0) {
    throw new Error("Snapshot import requires initial Convex authority at generation zero. Exclude review and version tables with IMPORT_ONLY.");
  }
}

// Generation zero can already contain Git-only releases. A legacy papers
// upsert would silently rewind their site_pdf_path despite the review gate.
if (!only || only.includes("papers")) {
  const response = await fetch(`${REST}/paper_versions?select=id&convex_id=is.null&limit=1`,
    { headers: H, redirect: "error" });
  if (!response.ok) throw new Error(`Cannot check native paper versions (HTTP ${response.status}).`);
  const native = await response.json();
  if (!Array.isArray(native) || native.length !== 0) {
    throw new Error("Reconcile native paper versions before importing papers. Exclude papers with IMPORT_ONLY.");
  }
}

const snake = (k) => k.replace(/([a-z0-9])([A-Z])/g, "$1_$2").toLowerCase();

// Real column sets from PostgREST's OpenAPI document (so unknown fields are dropped, not fatal).
const schema = await fetch(`${REST}/`, { headers: { ...H, accept: "application/openapi+json" } });
if (!schema.ok) throw new Error(`Schema read failed (HTTP ${schema.status}).`);
const spec = await schema.json();
const cols = (t) => new Set(Object.keys(spec.definitions?.[t]?.properties ?? {}));

async function upsert(table, rows, onConflict) {
  for (let i = 0; i < rows.length; i += 500) {
    const chunk = rows.slice(i, i + 500);
    const keys = [...new Set(chunk.flatMap((r) => Object.keys(r)))];
    const body = chunk.map((r) => Object.fromEntries(keys.map((k) => [k, r[k] ?? null])));
    const res = await fetch(`${REST}/${table}?on_conflict=${onConflict}`, {
      method: "POST",
      headers: { ...H, prefer: "resolution=merge-duplicates,return=minimal" },
      body: JSON.stringify(body),
    });
    if (!res.ok) throw new Error(`${table} [${i}]: ${res.status}`);
  }
}

const counts = {};
const files = (await readdir(SNAP)).filter((f) => f.endsWith(".json") && !f.startsWith("_"));
const selected = only ?? files.map(f => f.slice(0, -5)).filter(t =>
  t !== "rigor_events" && (t !== "papers_external_reviews" || reviewRows));
for (const table of selected) {
  if (table !== "paper_lineup" && !files.includes(`${table}.json`)) throw new Error(`Missing snapshot for ${table}`);
  if (!cols(table).size) throw new Error(`Missing schema for ${table}`);
}
for (const f of files) {
  const table = f.replace(/\.json$/, "");
  if (only && !only.includes(table)) continue;
  if (table === "rigor_events") continue;
  if (table === "papers_external_reviews" && !reviewRows) {
    console.log("SKIP papers_external_reviews: no private source supplied.");
    continue;
  }
  const rows = table === "papers_external_reviews" ? reviewRows : JSON.parse(await readFile(join(SNAP, f), "utf8"));
  if (!rows.length) { counts[table] = 0; continue; }
  const allowed = cols(table);
  const dropped = new Set();
  const mapped = rows.map((r) => {
    const o = {};
    for (const [k, v] of Object.entries(r)) {
      if (k === "_creationTime") {
        if (table === "papers_external_reviews" && allowed.has("source_created_at_ms")) {
          o.source_created_at_ms = v;
        }
        continue;
      }
      const c = k === "_id" ? "convex_id" : snake(k);
      if (!allowed.has(c)) { dropped.add(k); continue; }
      o[c] = v;
    }
    return o;
  });
  await upsert(table, mapped, "convex_id");
  counts[table] = mapped.length;
  if (dropped.size) console.warn(`  ${table}: dropped unknown fields ${[...dropped].join(",")}`);
}

// ── paper_lineup seed (approved 2026-11-30) ──
const SRC = "Houston approved lineup 2026-11-30";
const D = "2026-11-30";
const lineup = [
  { slug: "paper-a3m", rank: 1, role: "lead", venue: "JCAP (alt: PRD); P2 folded in", verdict: "approved", next_step: "strengthen then submit" },
  { slug: "paper-4p", rank: 2, role: "second", venue: "MNRAS or OJAp", verdict: "approved", next_step: "prepare submission" },
  { slug: "paper-su", rank: 3, role: "conditional", venue: "JCAP", verdict: "conditional", next_step: "only if an independent numerical check reproduces -5 vs -35/16" },
  { slug: "paper-1n", rank: 4, role: "note", venue: "arXiv note", verdict: "approved", next_step: "post arXiv note" },
  { slug: "paper-1b", rank: 5, role: "software", venue: "software DOI (namaster-proof)", verdict: "approved", next_step: "mint software DOI" },
  { slug: "paper-af", rank: 6, role: "data release", venue: "data release", verdict: "approved", next_step: "prepare data release" },
  { slug: "paper-2", rank: null, role: "folded", venue: "folded into paper-a3m", verdict: "retired as standalone", next_step: "content lives in paper-a3m" },
  { slug: "paper-1a", rank: null, role: "retired", venue: null, verdict: "retired as standalone", next_step: "content lives in the lineup above" },
  { slug: "paper-4", rank: null, role: "retired", venue: null, verdict: "retired as standalone", next_step: "content lives in paper-4p" },
  { slug: "paper-5", rank: null, role: "retired", venue: null, verdict: "retired as standalone", next_step: "content lives in the lineup above" },
  { slug: "paper-3", rank: null, role: "retired", venue: null, verdict: "retired as standalone", next_step: "content lives in the lineup above" },
].map((r) => ({ decided_at: D, decision_source: SRC, updated_at: new Date().toISOString(), ...r }));
if (!only || only.includes("paper_lineup")) {
  await upsert("paper_lineup", lineup, "slug");
  counts.paper_lineup = lineup.length;
}
console.log(counts);
