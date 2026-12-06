// Bundle with esbuild and run with convex-test. Uses no real deployment.
import assert from "node:assert/strict";
import { anyApi as api } from "convex/server";
import { convexTest } from "convex-test";
import schema from "../convex/schema.ts";
import * as papers from "../convex/papers.ts";
import * as versions from "../convex/paperVersions.ts";

const lab = convexTest(schema, {
  "./_generated/server.js": async () => ({}),
  "./papers.ts": async () => papers,
  "./paperVersions.ts": async () => versions,
});

const paper = {
  slug: "fence-check", number: "fixture", title: "Fixture", shortTitle: "Fixture",
  targetJournal: "other", status: "in-revision", texPath: "fixture.tex",
  sitePdfPath: "/papers/fixture-initial.pdf", focusAreas: [],
};
const version = {
  paperSlug: paper.slug, version: "v0.0.1", datestamp: "2026-06-11",
  texCommit: "fixture", pdfMd5: "fixture", pdfPages: 1, pdfSizeBytes: 100,
  changelog: "Fixture", sitePdfPath: "/papers/fixture-v1.pdf",
};
const bySlug = slug => lab.query(api.papers.getBySlug, { slug });
const history = () => lab.query(api.paperVersions.listForPaper, { paperSlug: paper.slug });
const forbidden = /Legacy paper version writes disabled/;
const original = process.env.PAPER_VERSION_AUTHORITY;

try {
  delete process.env.PAPER_VERSION_AUTHORITY;
  const id = await lab.mutation(api.papers.upsert, paper);
  await lab.mutation(api.paperVersions.bump, version);
  const baseline = await history();
  assert.equal(baseline.length, 1);
  assert.equal((await bySlug(paper.slug)).sitePdfPath, version.sitePdfPath);

  process.env.PAPER_VERSION_AUTHORITY = "supabase";
  await assert.rejects(lab.mutation(api.paperVersions.bump, {
    ...version, version: "v0.0.2", sitePdfPath: "/papers/fixture-v2.pdf",
  }), forbidden);
  await assert.rejects(lab.mutation(api.paperVersions.bump, {
    ...version, version: "v0.0.3", sitePdfPath: undefined,
  }), forbidden);
  await assert.rejects(lab.mutation(api.paperVersions.patchUtcLeakedDates, {}), forbidden);
  await assert.rejects(lab.mutation(api.papers.upsert, paper), forbidden);
  await assert.rejects(lab.mutation(api.papers.upsert, {
    ...paper, slug: "new-fixture",
  }), forbidden);
  assert.equal(await bySlug("new-fixture"), null);
  assert.deepEqual(await history(), baseline);
  assert.equal((await bySlug(paper.slug)).sitePdfPath, version.sitePdfPath);
  assert.equal(await lab.mutation(api.papers.upsert, {
    ...paper, title:"Updated metadata", sitePdfPath:version.sitePdfPath,
  }), id);
  assert.equal((await bySlug(paper.slug)).title, "Updated metadata");
  assert.deepEqual(await history(), baseline);

  for (const invalid of ["", "misspelled"]) {
    process.env.PAPER_VERSION_AUTHORITY = invalid;
    await assert.rejects(lab.mutation(api.paperVersions.bump, version), forbidden);
    await assert.rejects(lab.mutation(api.papers.upsert, paper), forbidden);
  }

  process.env.PAPER_VERSION_AUTHORITY = "convex";
  const repair = await lab.mutation(api.paperVersions.patchUtcLeakedDates, {});
  assert.equal(repair.patched, 1);
  assert.equal((await history())[0].datestamp, "2026-06-10");
  await lab.mutation(api.paperVersions.bump, {
    ...version, version:"v0.0.2", datestamp:"2026-06-12", sitePdfPath:"/papers/fixture-v2.pdf",
  });
  assert.equal((await history()).length, 2);
  assert.equal((await bySlug(paper.slug)).sitePdfPath, "/papers/fixture-v2.pdf");
  console.log("Registered Convex mutations passed version, pointer, repair, metadata and rollback fencing.");
} finally {
  if (original === undefined) delete process.env.PAPER_VERSION_AUTHORITY;
  else process.env.PAPER_VERSION_AUTHORITY = original;
}
