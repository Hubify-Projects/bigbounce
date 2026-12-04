## Public portfolio state

The portfolio reader uses public projections of papers, paper_versions, findings and pathc_caveats with the anonymous Supabase key. It follows ID keysets through server-limited pages. A missing or incomplete response falls back to the static portfolio and retains its source label. Each REST request has its own snapshot. Run comparisons against stable inputs or repeat after writers finish.

Use Node 22.18+ and the site's public backend configuration to run `node scripts/compare-public-paper-states.mjs` from site/. The exit status is nonzero for any ordered-slug or DTO-field disagreement with the live legacy query. A difference requires checking both records against the approved manuscript version, date, and release PDF. A higher version alone does not establish approval. This reader writes no release data.

Production opt-in is separate from deploying the reader. Set PAPER_STATE_SOURCE=supabase only after resolving public data differences. Removing the flag restores the prior behavior. DATA_SOURCE=convex and DATA_SOURCE=snapshot take precedence for explicit rollback. The paper detail version/review widget and figures have separate readers.

The status table and both research track surfaces identify recorded or snapshot manuscript versions. Reviews use only the computed readiness field from this reader. The public catalogue and the versioned download on the detail page are independently pinned by the editorial lineup. No caller selects a download from the working-state sitePdfPath.
