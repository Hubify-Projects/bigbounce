// Public columns only. ID keysets also work when PostgREST caps a page below the requested limit.
type Paper = {
  id: number;
  slug: string;
  number: string;
  short_title: string;
  status: string;
  site_pdf_path: string | null;
  focus_areas: string[] | null;
  houston_sign_off: string | null;
  novelty: "N1" | "N2" | "N3" | null;
  readiness_cap: number | null;
};
type Version = {
  id: number;
  paper_slug: string;
  version: string;
  datestamp: string;
  created_at: number | null;
};
type Finding = {
  id: number;
  paper_slug: string;
  classification: string;
  closure_status: string;
};
type Caveat = { id: number; paper_slug: string; status: string };

export function derivePaperStates(
  papers: Paper[],
  versions: Version[],
  findings: Finding[],
  caveats: Caveat[],
) {
  return papers
    .map((paper) => {
      const history = versions.filter((row) => row.paper_slug === paper.slug);
      history.sort((a, b) => {
        const ta = Date.parse(a.datestamp),
          tb = Date.parse(b.datestamp);
        if (Number.isFinite(ta) && Number.isFinite(tb) && ta !== tb)
          return tb - ta;
        if (!Number.isFinite(ta) || !Number.isFinite(tb)) {
          const comparison = b.datestamp.localeCompare(a.datestamp);
          if (comparison) return comparison;
        }
        return (b.created_at ?? 0) - (a.created_at ?? 0);
      });
      const open = findings.filter(
        (row) =>
          row.paper_slug === paper.slug &&
          ["open", "in-progress"].includes(row.closure_status),
      );
      const count = (severity: string) =>
        open.filter((row) => row.classification === severity).length;
      const openBlockers = count("BLOCKER"),
        openMajors = count("MAJOR"),
        openMinors = count("MINOR");
      const openCaveats = caveats.filter(
        (row) =>
          row.paper_slug === paper.slug &&
          ["open", "deferred"].includes(row.status),
      ).length;
      const cap = paper.readiness_cap ?? 96;
      const readinessComputed = paper.houston_sign_off
        ? 100
        : Math.round(
            Math.max(
              0,
              cap -
                2 * openBlockers -
                openMajors -
                0.2 * openMinors -
                openCaveats,
            ),
          );
      return {
        slug: paper.slug,
        number: paper.number,
        shortTitle: paper.short_title,
        status: paper.status,
        currentVersion: history[0]?.version ?? null,
        lastUpdated: history[0]?.datestamp ?? null,
        readinessComputed,
        openBlockers,
        openMajors,
        openMinors,
        openCaveats,
        houstonSignOff: paper.houston_sign_off ?? null,
        sitePdfPath: paper.site_pdf_path ?? null,
        focusAreas: paper.focus_areas ?? [],
        novelty: paper.novelty ?? null,
        source: "supabase" as const,
      };
    })
    .sort((a, b) =>
      a.number.localeCompare(b.number, undefined, { numeric: true }),
    );
}

export async function readSqlPaperStates(
  rest: string,
  anon: string,
  request: typeof fetch = fetch,
) {
  if (!anon || !rest) throw new Error("Missing public Supabase configuration");
  async function read<T extends { id: number }>(
    table: string,
    select: string,
  ): Promise<T[]> {
    const rows: T[] = [];
    let last: number | undefined, total: number | undefined;
    do {
      const url = new URL(rest.replace(/\/$/, "") + "/" + table);
      url.search = new URLSearchParams({
        select,
        order: "id.asc",
        limit: "500",
        ...(last === undefined ? {} : { id: "gt." + last }),
      }).toString();
      const res = await request(url, {
        headers: { apikey: anon, Prefer: "count=exact" },
        cache: "no-store",
      });
      if (!res.ok)
        throw new Error(
          "Public paper state query failed on " + table + ": " + res.status,
        );
      const count = /\/(\d+)$/.exec(res.headers.get("content-range") ?? "");
      const page: T[] = await res.json();
      if (!count || !Array.isArray(page))
        throw new Error("Incomplete public paper state on " + table);
      total ??= Number(count[1]);
      if (
        Number(count[1]) !== total - rows.length ||
        (!page.length && rows.length < total)
      )
        throw new Error("Paper state row count changed on " + table);
      for (const row of page) {
        if (
          !Number.isSafeInteger(row.id) ||
          (last !== undefined && row.id <= last)
        )
          throw new Error("Invalid paper state cursor on " + table);
        rows.push(row);
        last = row.id;
      }
      if (rows.length > total)
        throw new Error("Excess paper state rows on " + table);
    } while (rows.length < total);
    return rows;
  }
  const [papers, versions, findings, caveats] = await Promise.all([
    read<Paper>(
      "papers",
      "id,slug,number,short_title,status,site_pdf_path,focus_areas,houston_sign_off,novelty,readiness_cap",
    ),
    read<Version>(
      "paper_versions",
      "id,paper_slug,version,datestamp,created_at",
    ),
    read<Finding>("findings", "id,paper_slug,closure_status,classification"),
    read<Caveat>("pathc_caveats", "id,paper_slug,status"),
  ]);
  return derivePaperStates(papers, versions, findings, caveats);
}
