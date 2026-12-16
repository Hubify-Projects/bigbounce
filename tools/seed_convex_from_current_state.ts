// Fail before accessing the filesystem, loading a client or sending writes.
// Older runbooks still invoke this path. Preserve it as a migration notice.
throw new Error(
  "Retired Convex publication command. Verify the approved paper, parent version and PDF first. " +
  "Use the authorized bigbounce_bump_paper_version MCP workflow for individual version records. " +
  "See supabase/README.md for migration and authority checks.",
);
