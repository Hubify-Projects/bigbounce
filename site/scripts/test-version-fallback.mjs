import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { stripTypeScriptTypes } from 'node:module';
import { test } from 'node:test';

// Load the production reader with Node's JSON import attributes.
const source = new URL('../src/lib/data/index.ts', import.meta.url);
const js = stripTypeScriptTypes(readFileSync(source, 'utf8')).replace(
  /from "([^"]+\.json)";/g,
  (_, file) => 'from "' + new URL(file, source).href + '" with { type: "json" };',
);
process.env.SUPABASE_REST_URL = 'https://example.invalid/rest/v1';
const { getPaperLive } = await import('data:text/javascript;base64,' + Buffer.from(js).toString('base64'));
const rows = JSON.parse(readFileSync(new URL('./publishedVersions.json', source)));
for (const [slug, version] of Object.entries({
  'paper-a3m': 'v3M.1.2', 'paper-2': 'v1.7.131', 'paper-su': 'v1S.0.13', 'paper-1b': 'v2B.0.25',
  'paper-1n': 'v1N.0.9', 'paper-4p': 'v4P.0.12', 'paper-af': 'vAF.0.8',
})) {
  test(slug + ' preserves the published version on read failure', async (t) => {
    process.env.DATA_SOURCE = 'supabase';
    const fetch = t.mock.method(globalThis, 'fetch', async () => { throw Error('offline'); });
    const result = await getPaperLive(slug);
    assert.equal(result.source, 'snapshot');
    assert.equal(result.versions.filter(v => v.version === version).length, 1);
    assert.deepEqual(result.versions.slice(0, rows[slug].length), rows[slug]);
    if (slug === 'paper-a3m') assert.equal(result.versions[1].version, 'v3M.1.1');
    assert.ok(result.versions.length <= 12);
    assert.deepEqual(Object.keys(rows[slug][0]).sort(), ['changelog','createdAt','date','pages','version']);
    fetch.mock.mockImplementation(async () => Response.json([], {headers: {"content-range":"*/0"}}));
    assert.deepEqual(await getPaperLive(slug), { source: 'supabase', versions: [], reviews: [] });
    process.env.DATA_SOURCE = 'snapshot';
    assert.deepEqual(await getPaperLive(slug), result);
    assert.deepEqual((await getPaperLive('__proto__')).versions, []);
  });
}

test('rank mixed review dates before limiting and reject partial reads', async (t) => {
  process.env.DATA_SOURCE = 'supabase';
  const rows = Array.from({length: 16}, (_, i) => ({
    received_at: 'July 13, 2026 · FR2b', reviewer_label: String(i),
  }));
  rows.push({received_at:'2026-12-03', reviewer_label:'day'},
    {received_at:'2026-12-03T01:00:00Z', reviewer_label:'instant'},
    {received_at:'unknown', reviewer_label:'missing'});
  let total = rows.length;
  t.mock.method(globalThis, 'fetch', async (url, init) => {
    if (!url.includes('papers_external_reviews')) return Response.json([]);
    assert.equal(init.headers.Prefer, 'count=exact');
    assert.ok(!url.includes('limit=12'));
    return Response.json(rows,{headers:{'content-range':'0-18/'+total}});
  });
  const a = await getPaperLive('paper-1n');
  assert.equal(a.source,'supabase');
  assert.equal(a.reviews.length,12);
  assert.deepEqual(a.reviews.slice(0,2).map(x=>x.label),['instant','day']);
  rows.reverse();
  assert.deepEqual(await getPaperLive('paper-1n'),a);
  total++;
  assert.equal((await getPaperLive('paper-1n')).source,'snapshot');
});
