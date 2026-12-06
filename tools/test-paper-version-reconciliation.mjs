// Local Convex-test rehearsal using an operator-supplied release fixture.
// This script contains no network operation and cannot change a hosted deployment.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { anyApi as api } from "convex/server";
import { convexTest } from "convex-test";
import schema from "../convex/schema.ts";
import * as papers from "../convex/papers.ts";
import * as versions from "../convex/paperVersions.ts";

const fixturePath = process.argv[2];
assert.ok(fixturePath, "Pass the local release fixture JSON as the first argument");
const fixture = JSON.parse(readFileSync(fixturePath, "utf8"));
assert.ok(fixture.targets.length > 0, "At least one release is required");
assert.equal(new Set(fixture.targets.map(t => t.expected.slug)).size, fixture.targets.length,
  "Pass at most one release per paper");
const lab = convexTest(schema, {
  "./_generated/server.js": async () => ({}),
  "./papers.ts": async () => papers,
  "./paperVersions.ts": async () => versions,
});
const stripSystemFields = ({ _id, _creationTime, ...row }) => row;
const paperLookup = (ctx, slug) =>
  ctx.db.query("papers").withIndex("by_slug", q => q.eq("slug", slug)).unique();
const versionLookup = (ctx, slug) =>
  ctx.db.query("paper_versions").withIndex("by_paper", q => q.eq("paperSlug", slug)).collect();

function nativeVersion(row) {
  const value = {
    paperSlug: row.paper_slug, version: row.version, datestamp: row.datestamp,
    texCommit: row.tex_commit, pdfMd5: row.pdf_md5, pdfPages: row.pdf_pages,
    pdfSizeBytes: row.pdf_size_bytes, changelog: row.changelog, createdAt: row.created_at,
  };
  if (row.arxiv_tarball_path !== null) value.arxivTarballPath = row.arxiv_tarball_path;
  if (row.arxiv_tarball_size_bytes !== null) value.arxivTarballSizeBytes = row.arxiv_tarball_size_bytes;
  return value;
}

const expectedProjection = (slug, version, stamp, pdf) =>
  ({ slug, currentVersion: version, lastUpdated: stamp, sitePdfPath: pdf });
async function publicState() {
  return (await lab.query(api.papers.listAllPaperStates, {})).map(
    row => expectedProjection(row.slug, row.currentVersion, row.lastUpdated, row.sitePdfPath),
  );
}

const targets = fixture.targets.map(target => ({
  ...target, slug: target.expected.slug, next: nativeVersion(target.source),
}));
const normalizedHistory = history => history.map(stripSystemFields)
  .sort((a, b) => JSON.stringify(a).localeCompare(JSON.stringify(b)));

await lab.run(async ctx => {
  for (const target of targets) {
    assert.equal(target.slug, target.next.paperSlug);
    assert.equal(target.slug, target.paper.slug);
    assert.match(target.pdf_sha256, /^[0-9a-f]{64}$/);
    await ctx.db.insert("papers", stripSystemFields(target.paper));
    for (const row of target.history) await ctx.db.insert("paper_versions", stripSystemFields(row));
  }
});
const order = new Map((await publicState()).map((x, i) => [x.slug, i]));
assert.deepEqual(await publicState(), targets.map(t => t.expected)
  .sort((a, b) => order.get(a.slug) - order.get(b.slug)));

async function reconcile() {
  // Dedicated administrative fixture transaction. There is no callable repair handler.
  return lab.run(async ctx => {
    const mappings = [];
    for (const t of targets) {
      const paper = await paperLookup(ctx, t.slug);
      const history = await versionLookup(ctx, t.slug);
      const matching = history.filter(v => v.version === t.next.version);
      assert.ok(matching.length <= 1, "Ambiguous version label");
      if (matching.length) {
        assert.deepEqual(stripSystemFields(matching[0]), t.next, "Conflicting version");
        assert.equal(paper.sitePdfPath, t.source.site_pdf_path, "Stale PDF pointer on retry");
        assert.deepEqual(normalizedHistory(history.filter(row => row._id !== matching[0]._id)),
          normalizedHistory(t.history), "Additional history on retry");
        mappings.push({ sourceVersionId: t.source.id, convexVersionId: matching[0]._id });
        continue;
      }
      assert.equal(paper.sitePdfPath, t.expected.sitePdfPath, "Unexpected prior pointer");
      assert.deepEqual(normalizedHistory(history), normalizedHistory(t.history),
        "Unexpected prior history");
      const time = Date.parse(t.next.datestamp);
      assert.ok(Number.isFinite(time));
      for (const old of history) {
        const previous = Date.parse(old.datestamp);
        assert.ok(Number.isFinite(previous));
        assert.ok(time > previous || (time === previous && t.next.createdAt > old.createdAt),
          "Source revision fails to advance the tip");
      }
      const id = await ctx.db.insert("paper_versions", t.next);
      await ctx.db.patch(paper._id, { sitePdfPath: t.source.site_pdf_path });
      mappings.push({ sourceVersionId: t.source.id, convexVersionId: id });
    }
    return mappings;
  });
}

const env = process.env.PAPER_VERSION_AUTHORITY;
try {
  process.env.PAPER_VERSION_AUTHORITY = "supabase";
  for (const t of targets) {
    const { createdAt, ...args } = t.next;
    await assert.rejects(lab.mutation(api.paperVersions.bump, {
      ...args, sitePdfPath: t.source.site_pdf_path,
    }), /Legacy paper version writes disabled/);
  }

  const last = targets.at(-1);
  await lab.run(async ctx => {
    const paper = await paperLookup(ctx, last.slug);
    await ctx.db.patch(paper._id, { sitePdfPath: "/stale-local-fixture.pdf" });
  });
  const beforeFailed = await publicState();
  await assert.rejects(reconcile(), /Unexpected prior pointer/);
  assert.deepEqual(await publicState(), beforeFailed, "Partial reconciliation on stale input");
  for (const t of targets) {
    const rows = await lab.query(api.paperVersions.listForPaper, { paperSlug: t.slug });
    assert.deepEqual(normalizedHistory(rows), normalizedHistory(t.history));
  }
  await lab.run(async ctx => {
    const paper = await paperLookup(ctx, last.slug);
    await ctx.db.patch(paper._id, { sitePdfPath: last.expected.sitePdfPath });
  });

  const applied = await reconcile();
  assert.equal(applied.length, targets.length);
  assert.deepEqual(await reconcile(), applied, "Exact retry changed mapped IDs");
  const intended = last.next;
  last.next = { ...intended, changelog: "Different SQL source payload" };
  await assert.rejects(reconcile(), /Conflicting version/);
  last.next = intended;
  assert.deepEqual(await reconcile(), applied, "Rejected collision rewrote release state");

  const after = await publicState();
  for (const t of targets) {
    const current = await lab.query(api.paperVersions.current, { paperSlug: t.slug });
    assert.deepEqual(stripSystemFields(current), t.next);
    const rows = await lab.query(api.paperVersions.listForPaper, { paperSlug: t.slug });
    assert.equal(rows.length, t.history.length+1);
    assert.deepEqual(normalizedHistory(rows.filter(r => r._id !== current._id)),
                     normalizedHistory(t.history));
    assert.deepEqual(after.find(row => row.slug === t.slug),
      expectedProjection(t.slug, t.source.version, t.source.datestamp, t.source.site_pdf_path));
  }
  assert.equal(process.env.PAPER_VERSION_AUTHORITY, "supabase");
  console.log(JSON.stringify({ capturedAt:fixture.captured_at_utc, targets:targets.length,
    legacyHistoryRows:targets.reduce((n,t) => n+t.history.length, 0),
    paperVersionPointers:after, exactReleaseMetadata:true, retryPreservedIDs:true,
    staleBatchRejectedAtomically:true, conflictingPayloadRejected:true, fenceStillEnabled:true, hostedWrites:false }, null, 2));
} finally {
  if (env === undefined) delete process.env.PAPER_VERSION_AUTHORITY;
  else process.env.PAPER_VERSION_AUTHORITY = env;
}
