import { strict as assert } from "node:assert";
import { test } from "node:test";
import {
  derivePaperStates,
  readSqlPaperStates,
} from "../src/lib/sqlPaperStates.ts";

const paper = {
  id: 1,
  slug: "a",
  number: "10",
  short_title: "Example",
  status: "active",
  site_pdf_path: null,
  houston_sign_off: null,
  focus_areas: null,
  novelty: null,
  readiness_cap: 8,
};
const rows = {
  papers: [
    paper,
    {
      ...paper,
      id: 2,
      slug: "b",
      number: "2",
      houston_sign_off: "approved",
      readiness_cap: 0,
    },
  ],
  paper_versions: ["September 9, 2026", "2026-10-01", "October 1, 2026"].map(
    (datestamp, i) => ({
      id: i + 1,
      paper_slug: "a",
      datestamp,
      version: "v" + i,
      created_at: i,
    }),
  ),
  findings: ["BLOCKER", "MAJOR", "MINOR", "MINOR", "MINOR"].map(
    (classification, i) => ({
      id: i + 1,
      paper_slug: "a",
      classification,
      closure_status: i === 4 ? "closed" : "in-progress",
    }),
  ),
  pathc_caveats: [{ id: 1, paper_slug: "a", status: "deferred" }],
};
function mock(change = (page) => page) {
  return async (url, options) => {
    assert.deepEqual(options.headers, {
      apikey: "public-test",
      Prefer: "count=exact",
    });
    const table = url.pathname.split("/").at(-1);
    const cursor = Number((url.searchParams.get("id") || "gt.0").slice(3));
    const filtered = rows[table].filter((r) => r.id > cursor);
    const page = change(filtered.slice(0, 1), cursor, table);
    return Response.json(page, {
      headers: { "Content-Range": "0-0/" + filtered.length },
    });
  };
}
test("capped pages reconstruct mixed dates, ties, caps, penalties and sign-off", async () => {
  const [b, a] = await readSqlPaperStates(
    "https://example.org/rest/v1",
    "public-test",
    mock(),
  );
  assert.equal(b.slug, "b");
  assert.equal(b.currentVersion, null);
  assert.equal(b.readinessComputed, 100);
  assert.deepEqual(
    [a.openBlockers, a.openMajors, a.openMinors, a.openCaveats],
    [1, 1, 2, 1],
  );
  assert.equal(a.currentVersion, "v2");
  assert.equal(a.readinessComputed, 4);
  assert.equal(a.source, "supabase");
  assert.deepEqual(a.focusAreas, []);
  assert.equal(
    derivePaperStates([{ ...paper, readiness_cap: 0 }], [], [], [])[0]
      .readinessComputed,
    0,
  );
  assert.equal(
    derivePaperStates([{ ...paper, readiness_cap: null }], [], [], [])[0]
      .readinessComputed,
    96,
  );
});
test("incomplete and repeated pages fail closed", async () => {
  for (const bad of [
    () => [],
    (page, cursor) =>
      cursor && page.length ? [{ ...page[0], id: cursor }] : page,
  ]) {
    await assert.rejects(
      readSqlPaperStates(
        "https://example.org/rest/v1",
        "public-test",
        mock(bad),
      ),
    );
  }
});
