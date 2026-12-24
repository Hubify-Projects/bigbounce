#!/usr/bin/env node
/**
 * Seed `paper_figures` rows with status="candidate" from the
 * project-context/figure-candidates.json manifest.
 *
 * Complements tools/seed_paper_figures.mjs which seeds status="in-paper"
 * by parsing each paper's current .tex \includegraphics blocks.
 *
 * Candidates are figures that exist on disk + are scientifically valid
 * (not retracted) but are NOT yet \includegraphics-ed in the .tex.
 * Houston uses these on the paper detail page gallery to pick which
 * to re-add.
 *
 * Idempotent — re-running upserts by (paperSlug, ordinal). Candidate
 * ordinals start at 100 to avoid colliding with in-paper figures (1..N).
 *
 * Usage:  node tools/seed_paper_figure_candidates.mjs
 */
import { readFileSync, existsSync } from "node:fs";
import { resolve, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { writeFigureBatch } from "./figure-batch-writer.mjs";
import { candidateVersions, assertFresh } from "./candidate-versions.mjs";


const __filename = fileURLToPath(import.meta.url);
const __dirname = dirname(__filename);
const REPO = resolve(__dirname, "..");

async function main() {
  const manifestPath = resolve(
    REPO,
    "project-context/figure-candidates.json",
  );
  const manifest = JSON.parse(readFileSync(manifestPath, "utf8"));

  const args = process.argv.slice(2);
  if (args.length && (args.length !== 2 || args[0] !== "--paper" ||
      !Object.hasOwn(manifest.candidates, args[1]))) {
    throw new Error("Use --paper with a paper slug present in the candidate manifest");
  }
  const selected = args.length ? [[args[1], manifest.candidates[args[1]]]] : Object.entries(manifest.candidates);

  const {versions:liveVersions,witness:comparison} = await candidateVersions(selected.map(([slug])=>slug));
  let total = 0;
  for (const [slug, candidates] of selected) {
    const batch = [];
    const version = liveVersions[slug];
    console.log(`\n${slug} (${version}): ${candidates.length} candidates`);
    for (const c of candidates) {
      // Sanity: confirm the asset exists under site/public.
      const assetPath = resolve(
        REPO,
        "site/public" + c.src,
      );
      if (!existsSync(assetPath)) {
        throw new Error("Missing asset: " + c.src);
      }
      const row = {
        paperSlug: slug,
        ordinal: c.ordinal,
        src: c.src,
        alt: c.alt,
        title: c.title,
        desc: c.desc,
        paperVersion: version,
        status: "candidate",
      };
      batch.push(row);
      total++;
    }
    assertFresh(comparison);
    await writeFigureBatch(slug, "candidate", batch);
  }

  console.log(`\nProcessed ${total} candidate figures across ${selected.length} papers.`);
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
