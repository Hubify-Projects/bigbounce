// Set this on the Convex deployment to fence legacy version and PDF writes.
export function requireLegacyPaperVersionAuthority() {
  if ((process.env.PAPER_VERSION_AUTHORITY ?? "convex") !== "convex") {
    throw new Error("Legacy paper version writes disabled. Use the reviewed Supabase writer.");
  }
}
