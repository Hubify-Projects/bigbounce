import { readSqlPaperStates } from "./sqlPaperStates";
import { papers as staticPapers, type Paper } from "@/data/papers";
import { liveStatus } from "@/data/live-status";

export type LivePaperState = {
  slug: string;
  number: string;
  shortTitle: string;
  status: string;
  currentVersion: string | null;
  lastUpdated: string | null;
  readinessComputed: number;
  openBlockers: number;
  openMajors: number;
  openMinors: number;
  openCaveats: number;
  houstonSignOff: string | null;
  sitePdfPath: string | null;
  // Canonical 4–6 focus bullets per paper (used by the detail page so it
  // can stop hardcoding them). Supabase inventory — fallback is empty.
  focusAreas: string[];
  // /never-claim-n4 novelty tier (N1/N2/N3). null when Houston hasn't picked yet.
  novelty: "N1" | "N2" | "N3" | null;
  source: "supabase" | "static-fallback";
};

function staticFallback(): LivePaperState[] {
  // Merge static papers.ts (richer schema) + live-status.ts (per-paper readiness)
  // into the unified LivePaperState shape.
  const liveByVersion = new Map(liveStatus.papers.map((p) => [p.version, p]));
  return staticPapers.map((p: Paper): LivePaperState => {
    const live = liveByVersion.get(p.version);
    void live;
    return {
      slug: p.slug,
      number: p.number,
      shortTitle: p.title.slice(0, 80),
      status: p.statusVariant === "green" ? "active-drive-to-100" : p.statusVariant,
      currentVersion: p.version,
      lastUpdated: p.lastUpdated,
      readinessComputed: p.readiness,
      openBlockers: 0, // static papers.ts doesn't track these counts
      openMajors: 0,
      openMinors: 0,
      openCaveats: p.path.filter((s) => s.state !== "done").length,
      houstonSignOff: null,
      sitePdfPath: null,
      focusAreas: [],
      novelty: null,
      source: "static-fallback",
    };
  });
}

/**
 * Server-side entry point used by app routes. Uses the configured reader and
 * falls back to static if unavailable.
 */
export async function getLivePapers(): Promise<LivePaperState[]> {
  if (process.env.DATA_SOURCE !== "snapshot") {
    const origin = process.env.NEXT_PUBLIC_SUPABASE_URL;
    const rest = process.env.SUPABASE_REST_URL || (origin && origin.replace(/\/$/, "") + "/rest/v1");
    const anon = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;
    if (!rest || !anon) return staticFallback();
    try {
      const states = await readSqlPaperStates(rest, anon);
      if (states.length) return states;
    } catch (error) {
      console.warn("[livePapers] Public SQL read failed, using static fallback:", error);
    }
  }
  return staticFallback();
}

export function isLive(states: LivePaperState[]): boolean {
  return states.length > 0 && states[0].source !== "static-fallback";
}

/**
 * Display form of a version string. Some archived rows carry a date-suffixed
 * version (e.g. "v0.1.62-2026-06-10"); every display surface shows plain
 * semver and keeps the date in the Updated column (P1-13, 2026-06-10 QA sweep).
 */
export function displayVersion(v: string | null | undefined): string {
  if (!v) return "—";
  return v.replace(/-\d{4}-\d{2}-\d{2}$/, "");
}

