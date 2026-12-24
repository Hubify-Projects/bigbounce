import { readFileSync, renameSync, writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const site = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const labels = new Map([
  ["paper-1a", "Paper 1A — ECH Channel-Level Closure (4 Dark-Energy Routes)"],
  [
    "paper-1b",
    "Paper 1B — namaster-proof Software Verification (Exact pseudo-Cℓ Windows)",
  ],
  ["paper-2", "Paper 2 — Matter-Bounce f_NL SPHEREx Forecast"],
  ["paper-3", "Paper 3 — Supporting Data Release · DESI Public-ID Recovery"],
  [
    "paper-4",
    "Paper 4 — Galaxy Chirality Catalog (8.47M Galaxies, 890,069 High-Confidence)",
  ],
  ["paper-5", "Paper 5 — DESI Chirality × Cosmic-Web Environment"],
]);
const select =
  "_id:convex_id,addedAt:added_at,paperSlug:paper_slug,ordinal,src,alt,title,desc,paperVersion:paper_version,citationLabel:citation_label,status";

export async function supabaseRows(rest, anon, request = fetch, { publishedOnly = false, figureId } = {}) {
  const url = new URL(rest.replace(/\/$/, "") + "/paper_figures");
  url.searchParams.set("select", select);
  url.searchParams.set("order", "paper_slug.asc,ordinal.asc,id.asc");
  if (publishedOnly) {
    url.searchParams.set("paper_slug", `in.(${[...labels.keys()].join(",")})`);
    url.searchParams.set("or", "(status.is.null,status.in.(in-paper,candidate))");
  }
  if (figureId !== undefined) {
    if (!publishedOnly || typeof figureId !== "string" || !figureId.length)
      throw new Error("Expected a nonempty public figure ID");
    url.searchParams.set("convex_id", "eq." + figureId);
  }
  const rows = [];
  let total;
  do {
    const start = rows.length;
    const response = await request(url, {
      headers: {
        ...(anon ? { apikey: anon } : {}),
        Range: `${start}-${start + 499}`,
        Prefer: "count=exact",
      },
      signal: AbortSignal.timeout(20000),
    });
    if (!response.ok) throw new Error(`PostgREST HTTP ${response.status}`);
    const range = response.headers.get("content-range");
    const page = await response.json();
    if (
      range === "*/0" &&
      start === 0 &&
      Array.isArray(page) &&
      page.length === 0
    )
      return [];
    const match = /^(\d+)-(\d+)\/(\d+)$/.exec(range || "");
    if (
      !Array.isArray(page) ||
      !match ||
      Number(match[1]) !== start ||
      Number(match[2]) !== start + page.length - 1 ||
      !page.length ||
      (total !== undefined && Number(match[3]) !== total)
    )
      throw new Error("Incomplete figure range");
    total = Number(match[3]);
    if (publishedOnly && page.some(row => !labels.has(row.paperSlug) ||
        ![null, "in-paper", "candidate"].includes(row.status)))
      throw new Error("Unexpected record in public figure page");
    rows.push(...page);
  } while (rows.length < total);
  if (rows.length !== total) throw new Error("Inconsistent figure count");
  if (figureId !== undefined && (rows.length > 1 || rows.some(row => row._id !== figureId)))
    throw new Error("Ambiguous or incorrect figure identity");
  return rows;
}

export function sectionsFromRows(rows) {
  const groups = new Map();
  for (const row of rows) {
    if (row.status === "retracted") continue;
    if (
      !Number.isFinite(row.ordinal) ||
      ["paperSlug", "src", "alt", "title", "desc", "paperVersion"].some(
        (k) => typeof row[k] !== "string",
      )
    )
      throw new Error("Invalid figure record");
    if (!groups.has(row.paperSlug)) groups.set(row.paperSlug, []);
    groups.get(row.paperSlug).push(row);
  }
  const sections = [];
  for (const [slug, title] of labels) {
    const data = groups.get(slug) || [];
    if (!data.length) continue;
    const items = data
      .sort((a, b) => a.ordinal - b.ordinal)
      .map((row) => ({
        src: row.src,
        alt: row.alt,
        number:
          row.status === "candidate"
            ? `Candidate #${row.ordinal - 100}`
            : row.citationLabel
              ? `Figure ${row.ordinal} (${row.citationLabel})`
              : `Figure ${row.ordinal}`,
        title: row.title,
        desc: row.desc,
        source: `${title.split("—")[0].trim()} · ${row.status === "candidate" ? "candidate pool" : row.paperVersion}`,
      }));
    sections.push({
      title,
      count: `${items.length} figure${items.length === 1 ? "" : "s"}`,
      items,
    });
  }
  return sections;
}

export function supabaseEndpoint(env) {
  return (
    env.SUPABASE_REST_URL ||
    (env.NEXT_PUBLIC_SUPABASE_URL &&
      env.NEXT_PUBLIC_SUPABASE_URL.replace(/\/$/, "") + "/rest/v1")
  );
}

export async function readFigureIndex(env = process.env, request = fetch) {
  const rest = supabaseEndpoint(env);
  const production = env.VERCEL_ENV === "production";
  if (env.FIGURE_AUTHORITY && env.FIGURE_AUTHORITY !== "supabase")
    throw new Error("Figure writer conflicts with Supabase authority");
  const source = env.FIGURE_INDEX_SOURCE ||
    (!production && (env.DATA_SOURCE === "snapshot" || !rest) ? "snapshot" : "supabase");
  if (source === "snapshot" && !production && !env.FIGURE_AUTHORITY) {
    const rows = JSON.parse(readFileSync(resolve(site, "scripts/supabase/snapshot/paper_figures.json"), "utf8"));
    return { source, readMode: "snapshot-selected", sections: sectionsFromRows(rows) };
  }
  if (source !== "supabase") throw new Error("Figure reader conflicts with Supabase authority");
  if (!rest) throw new Error("Missing authoritative PostgREST endpoint");
  const rows = await supabaseRows(rest, env.NEXT_PUBLIC_SUPABASE_ANON_KEY, request, { publishedOnly: true });
  const { indexFigureRows } = await import("./plan-figure-sync.mjs");
  indexFigureRows(rows);
  if (production && !rows.length) throw new Error("Refusing an empty production gallery");
  return { source, readMode: "supabase-primary", sections: sectionsFromRows(rows) };
}

export async function syncFigureIndex(env = process.env) {
  const { source, readMode, sections } = await readFigureIndex(env);
  const output = resolve(site, "src/data/figures.ts");
  const header =
    "// Generated by scripts/sync-figure-index.mjs.\n" +
    "export interface Figure { src: string; alt: string; number: string; title: string; desc: string; source: string }\n" +
    "export interface FigureSection { title: string; count: string; items: Figure[] }\n";
  const temp = output + "." + process.pid + ".tmp";
  writeFileSync(
    temp,
    header +
      `export const figureIndexSource = ${JSON.stringify(source)};\nexport const figureIndexReadMode = ${JSON.stringify(readMode)};\nexport const figureSections: FigureSection[] = ${JSON.stringify(sections, null, 2)};\n`,
  );
  renameSync(temp, output);
  console.log(
    `[figure-index] ${source}: ${sections.reduce((n, s) => n + s.items.length, 0)} public figures`,
  );
}

if (
  process.argv[1] &&
  import.meta.url === pathToFileURL(resolve(process.argv[1])).href
)
  await syncFigureIndex();
