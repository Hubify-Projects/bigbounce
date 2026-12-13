/**
 * Live paper state. Supabase (PostgREST) is the default source; Convex is a
 * legacy source behind DATA_SOURCE=convex; the committed Convex snapshot
 * (scripts/supabase/snapshot, the same rows imported into Supabase) is the
 * build-time fallback when neither is configured or reachable.
 *
 * Env:
 *   DATA_SOURCE                  "supabase" (default) | "convex" | "snapshot"
 *   NEXT_PUBLIC_SUPABASE_URL     hosted project URL (REST at /rest/v1)
 *   NEXT_PUBLIC_SUPABASE_ANON_KEY
 *   SUPABASE_REST_URL            direct PostgREST URL override (local dev)
 */
import publishedVersions from "./publishedVersions.json";
import versionsSnap from "../../../scripts/supabase/snapshot/paper_versions.json";
import reviewsSnap from "../../../scripts/supabase/snapshot/papers_external_reviews.json";

export type Source = "supabase" | "convex" | "snapshot";

export type VersionRow = {
  version: string;
  date: string;
  pages: number | null;
  changelog: string;
  createdAt: number;
};

export type ReviewRow = {
  label: string;
  date: string;
  recommendation: string;
  majors: number;
  minors: number;
  version: string | null;
};

export type PaperLive = {
  source: Source;
  versions: VersionRow[];
  reviews: ReviewRow[];
};

const REST = (
  process.env.SUPABASE_REST_URL ||
  (process.env.NEXT_PUBLIC_SUPABASE_URL
    ? `${process.env.NEXT_PUBLIC_SUPABASE_URL.replace(/\/$/, "")}/rest/v1`
    : "")
).replace(/\/$/, "");
const ANON = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY || "";
const CONVEX_URL = process.env.NEXT_PUBLIC_CONVEX_URL || process.env.CONVEX_URL || "";

export function configuredSource(): Source {
  const flag = process.env.DATA_SOURCE;
  if (flag === "convex" && CONVEX_URL) return "convex";
  if (flag === "snapshot") return "snapshot";
  return REST ? "supabase" : "snapshot";
}

type Raw = Record<string, unknown>;
const AUTOMATED_REVIEW_SOURCE = "internal-stage3";
const REVIEW_FIELDS = "reviewer_label,received_at,recommendation,major_count,minor_count,paper_version_reviewed";

const str = (v: unknown) => (v == null ? "" : String(v));
const num = (v: unknown) => (typeof v === "number" ? v : Number(v) || 0);

function toVersion(r: Raw): VersionRow {
  return {
    version: str(r.version),
    date: str(r.datestamp),
    pages: r.pdf_pages != null || r.pdfPages != null ? num(r.pdf_pages ?? r.pdfPages) : null,
    changelog: str(r.changelog),
    createdAt: num(r.created_at ?? r.createdAt ?? r._creationTime),
  };
}

function toReview(r: Raw): ReviewRow {
  return {
    label: str(r.reviewer_label ?? r.reviewerLabel),
    date: str(r.received_at ?? r.receivedAt),
    recommendation: str(r.recommendation),
    majors: num(r.major_count ?? r.majorCount),
    minors: num(r.minor_count ?? r.minorCount),
    version: (r.paper_version_reviewed ?? r.paperVersionReviewed ?? null) as string | null,
  };
}

// Archived dates mix ISO days, UTC instants and English dates with notes.
// Rank the complete public projection before truncation, with stable ties.
function reviewTime(date: string): number {
  const raw = date.split(" · ")[0].trim();
  const english = /^([A-Za-z]+) (\d{1,2}), (\d{4})$/.exec(raw);
  if (english) {
    const month = "January February March April May June July August September October November December".split(" ").indexOf(english[1]);
    if (month < 0) return -Infinity;
    const ms = Date.UTC(+english[3], month, +english[2]);
    return new Date(ms).getUTCMonth() === month ? ms : -Infinity;
  }
  if (!/^\d{4}-\d{2}-\d{2}(?:T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z)?$/.test(raw)) return -Infinity;
  const ms = Date.parse(raw);
  return Number.isFinite(ms) && new Date(ms).toISOString().startsWith(raw.slice(0, 10)) ? ms : -Infinity;
}

function latestReviews(rows: Raw[]): ReviewRow[] {
  return rows.map(toReview).sort((a, b) => {
    const delta = reviewTime(b.date) - reviewTime(a.date);
    if (delta) return delta;
    const x = JSON.stringify(a), y = JSON.stringify(b);
    return x < y ? -1 : x > y ? 1 : 0;
  }).slice(0, 12);
}

async function rest<T>(path: string, complete = false): Promise<T> {
  const res = await fetch(`${REST}/${path}`, {
    headers: {
      ...(complete ? { Prefer: "count=exact" } : {}),
      ...(ANON ? {
        apikey: ANON,
        ...(ANON.startsWith("sb_publishable_") ? {} : { authorization: `Bearer ${ANON}` }),
      } : {}),
    },
    cache: "force-cache",
  });
  if (!res.ok) throw new Error(`supabase ${res.status} on ${path}`);
  const data = await res.json();
  if (complete) {
    const total = res.headers.get("content-range")?.split("/").pop();
    if (!Array.isArray(data) || !total || !/^\d+$/.test(total) || data.length !== Number(total))
      throw new Error("Incomplete review projection");
  }
  return data as T;
}

async function fromSupabase(slug: string): Promise<PaperLive> {
  const s = encodeURIComponent(slug);
  const [v, r] = await Promise.all([
    rest<Raw[]>(`paper_versions?paper_slug=eq.${s}&order=created_at.desc&limit=12`),
    rest<Raw[]>(`papers_external_reviews?select=${REVIEW_FIELDS}&paper_slug=eq.${s}&source=eq.${AUTOMATED_REVIEW_SOURCE}`, true),
  ]);
  return { source: "supabase", versions: v.map(toVersion), reviews: latestReviews(r) };
}

async function fromConvex(slug: string): Promise<PaperLive> {
  const { ConvexHttpClient } = await import("convex/browser");
  const client = new ConvexHttpClient(CONVEX_URL);
  type Q = Parameters<typeof client.query>[0];
  const [v, r] = await Promise.all([
    client.query("paperVersions:listForPaper" as unknown as Q, { paperSlug: slug }) as Promise<Raw[]>,
    client.query("externalReviews:list" as unknown as Q, { paperSlug: slug }) as Promise<Raw[]>,
  ]);
  return {
    source: "convex",
    versions: v.map(toVersion).sort((a, b) => b.createdAt - a.createdAt).slice(0, 12),
    reviews: latestReviews(r.filter((row) => row.source === AUTOMATED_REVIEW_SOURCE)),
  };
}

function fromSnapshot(slug: string): PaperLive {
  const v = (versionsSnap as Raw[]).filter((x) => x.paperSlug === slug).map(toVersion);
  // Releases absent from the snapshot from /api/papers. Keep these public display fields
  // separate from the Convex import. A refreshed source row takes precedence.
  const additions: Record<string, VersionRow[]> = publishedVersions;
  if (Object.prototype.hasOwnProperty.call(additions, slug)) {
    for (const row of additions[slug]) {
      if (!v.some((existing) => existing.version === row.version)) v.push(row);
    }
  }
  const r = (reviewsSnap as Raw[]).filter((row) => row.paperSlug === slug && row.source === AUTOMATED_REVIEW_SOURCE);
  return {
    source: "snapshot",
    versions: v.sort((a, b) => b.createdAt - a.createdAt).slice(0, 12),
    reviews: latestReviews(r),
  };
}

export async function getPaperLive(slug: string): Promise<PaperLive> {
  const source = configuredSource();
  try {
    if (source === "supabase") return await fromSupabase(slug);
    if (source === "convex") return await fromConvex(slug);
  } catch {
    // fall through to the committed snapshot; the page labels its source
  }
  return fromSnapshot(slug);
}
