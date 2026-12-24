# Historical Convex version identifiers

The one-off scripts and initial seed are archived under
`historical-review-recipes/`. Some wrote to obsolete short keys.
Use the registered paper slug and verify the current parent through the
[authorized version workflow](../mcp/bigbounce-mcp/README.md).
Consult [migration controls](../supabase/README.md) before any import.

## Why this matters

`convex/papers.ts:249` `listAllPaperStates` (the query that feeds the homepage
"Paper state — live from Convex" table) looks up paper_versions by
`paper.slug = "paper-X"`:

```typescript
const versions = await ctx.db
  .query("paper_versions")
  .withIndex("by_paper", (q) => q.eq("paperSlug", paper.slug))  // "paper-X"
  .collect();
```

Rows inserted with `paperSlug: "pX"` are never read by this query. They still
get stored, but they're invisible to the homepage table — which means the
"Current versions" displayed publicly drift behind reality.

## How it was found (2026-06-08)

Houston pushed back: "the website and all the papers on the website don't seem
to be updated." The papers.ts version cards + the per-paper pages were current,
but the live-Convex Paper State table at the top of the homepage was stuck
showing P1B v1B.0.40 / P3 v3.1.72 / P4 v1.0.149 / P5 v0.1.43 (versions from
weeks earlier).

Direct query of `api.paperVersions.current` with the short-form slug returned
the latest versions, but `api.papers.listAllPaperStates` returned all-stale.
The mismatch was the slug form.
