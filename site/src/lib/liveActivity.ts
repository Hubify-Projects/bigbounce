import { readSqlActivity } from "./sqlActivity";

/** Public paper and compute activity from the configured research backend. */
export type ActivityEvent = {
  id: string;
  kind: string;
  paperSlug: string | null;
  headline: string;
  detail: string;
  timestamp: number;
  colorHint: string;
};

export type ActivitySummary = {
  paperVersions: number;
  rRounds: number;
  findings: { total: number; closed: number; open: number };
  caveats: { total: number; closed: number; open: number };
  pods: { total: number; running: number };
};

export async function getRecentActivity(limit = 200): Promise<{
  events: ActivityEvent[];
  summary: ActivitySummary | null;
  source: "supabase" | "static-fallback";
  /** Epoch ms when the feed was fetched — used to clamp future-skewed event rows. */
  fetchedAt: number;
}> {
  const fetchedAt = Date.now();
  if (process.env.DATA_SOURCE !== "snapshot") {
    const origin = process.env.NEXT_PUBLIC_SUPABASE_URL;
    const rest = process.env.SUPABASE_REST_URL || (origin && origin.replace(/\/$/, "") + "/rest/v1");
    const anon = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;
    if (rest && anon) {
      try {
        const { events, summary } = await readSqlActivity(rest, anon, limit);
        return { events, summary, source: "supabase", fetchedAt };
      } catch (error) {
        console.warn("[liveActivity] Public SQL activity read failed:", error);
      }
    }
  }
  return { events: [], summary: null, source: "static-fallback", fetchedAt };
}
