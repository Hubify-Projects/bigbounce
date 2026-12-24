export type PublicationOwner = "houston" | "agent" | "done";

export type PublicationPaper = {
  paperId: string;
  paperSlug: string;
  shortTitle: string;
  sitePdfPath: string | null;
  currentVersion: string | null;
  versionDateISO: string | null;
  versionCreatedAtMs: number;
  openBlockers: number;
  openMajors: number;
  openMinors: number;
  openCaveats: number;
  houstonSignOff: string | null;
  boardDateISO: string | null;
  boardWrittenMs: number;
  boardVersions: string[];
  boardCoversCurrentVersion: boolean;
  evidenceMs: number;
  owner: PublicationOwner;
  remaining: string;
};

export type PublicationStatus = {
  generatedAtMs: number;
  newestEvidenceMs: number;
  staleAfterDays: number;
  isStaleAtQueryTime: boolean;
  papersTotal: number;
  papersSignedOff: number;
  papersAwaitingHouston: number;
  papersAwaitingAgent: number;
  perPaper: PublicationPaper[];
  composition: string;
};

export function shortDate(iso: string | null): string {
  if (!iso) return "—";
  const d = new Date(`${iso}T12:00:00Z`);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleDateString("en-US", {
    timeZone: "UTC",
    month: "short",
    day: "numeric",
    year: "numeric",
  });
}
