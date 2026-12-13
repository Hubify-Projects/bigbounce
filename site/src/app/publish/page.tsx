import styles from "./library.module.css";
import deposits from "@/data/paper-deposits.json";
import Link from "next/link";
import type { Metadata } from "next";
import { papers, researchPrograms } from "@/data/papers";
import { publicationArchitecture, publicationExecution, publicationMap } from "@/data/publish";
import { Band, PageHeader, RowList, DataTable } from "@/components/primitives";

export const metadata: Metadata = {
  title: "Papers and public records",
  description:
    "Read BigBounce research drafts, find archived papers on Zenodo and check the evidence behind each version.",
};

const review = "https://raw.githubusercontent.com/houstongolden/bigbounce/9e2734e9329b48cb8523b2963c099b71653bc20c/research/stewards_validation/manuscript-replay";
const kit = "https://raw.githubusercontent.com/houstongolden/bigbounce/ff9052fbdf77a00efde33e93df54cf2418512d20/research/stewards_validation/manuscript-replay/margin-pair.zip";
const draftRoot = "https://github.com/houstongolden/bigbounce/tree/7198aeb0a22228c76333c3e62c6cb852f2b0ba1c/papers";

export default function PublishPage() {
  return (
    <>
      <Band innerClassName={styles.library}>
        <PageHeader
          title="Papers and public records"
          lead="Read the drafts or cite a version archived on Zenodo. Journal review status is unverified."
          actions={[
            { label: "Data and code", href: "/reproduce#releases" },
            { label: "Review status", href: "/status#signoff" },
          ]}
        />
        <h2>Review proposals · December 13, 2026</h2>
        <RowList items={[
          { title: "Axial transfer and clock choice", purpose: "What survives a constraint crossing? · PDF", href: review + "/axial-margin.pdf", external: true },
          { title: "Cubic curvature harmonic", purpose: "How does preparation affect the result? · PDF", href: review + "/cubic-margin.pdf", external: true },
          { title: "Figure 7 · Tidal signs", purpose: "Cubic draft · Page 12", href: review + "/cubic-margin.pdf#page=12", external: true },
          { title: "Figure 8 · Phase loops", purpose: "Cubic draft · Page 14", href: review + "/cubic-margin.pdf#page=14", external: true },
          { title: "Download the review kit", purpose: "Both proposals and supporting files · ZIP", href: kit, external: true },
        ]} />
        <h2>Historical source folders · 7198aeb0</h2>
        <RowList items={[
          { title: "Axial constraint transfer", purpose: "How an incoming perturbation changes across a model bounce", href: draftRoot + "/axial-constraint-transfer", external: true },
          { title: "Cubic boundary response", purpose: "How the initial wave changes the outgoing curvature signal", href: draftRoot + "/cubic-boundary-response", external: true },
        ]} />
        <h2>July 2026 archive</h2>
        <RowList items={deposits.map((paper) => ({
          title: paper.work,
          purpose: `Zenodo · v${paper.version} · ${paper.link.replace("https://doi.org/", "")}`,
          href: paper.link,
          external: true,
        }))} />
      </Band>

      <Band tone="alt">
        <PageHeader level="h2" eyebrow="01" title="Research tracks" lead="Open a track to read its lead manuscript." />
        <RowList
          items={researchPrograms.map((program) => {
            const lead = program.leadSlug ? papers.find((paper) => paper.slug === program.leadSlug) : undefined;
            return {
              title: program.title,
              purpose: program.question,
              href: lead ? `/papers/${lead.slug}` : "/research",
            };
          })}
        />
        <details className={styles.notes}>
          <summary>Track results and review limits</summary>
          {researchPrograms.map(program => (
            <section key={program.id}>
              <h3>{program.title}</h3>
              <p>{program.result}</p>
              <p>{program.limitation}</p>
              <p>{program.status}</p>
            </section>
          ))}
        </details>
      </Band>

      <Band>
        <PageHeader level="h2"
          eyebrow="02"
          title="What we publish, and what supports it"
          lead="Manuscripts make scientific arguments. Data, checkpoints, and code make those arguments inspectable; they are tracked separately so no artifact is mistaken for a discovery claim."
        />
        {publicationMap.map((group) => (
          <div key={group.title} className="widget-row">
            <p className="row-title">{group.title}</p>
            <p className="row-purpose" style={{ marginBottom: 10 }}>{group.detail}</p>
            <RowList
              items={group.rows.map((row) => ({
                title: row.name,
                purpose: `${row.role} — ${row.status}`,
                href: row.href,
                external: row.external,
                right: <span className="mono">{row.destination}</span>,
              }))}
            />
          </div>
        ))}
      </Band>

      <Band tone="alt">
        <PageHeader level="h2"
          eyebrow="03"
          title="Portfolio decisions"
          lead={`The ${publicationArchitecture.lastUpdatedDisplay} plan listed ${publicationExecution.selectedOrder.join(" → ")}. This historical order may differ from current work.`}
        />
        <RowList
          items={publicationArchitecture.decisions.map((hold) => ({
            title: hold.title,
            purpose: hold.detail,
            href: "/research",
          }))}
        />
      </Band>

      <Band width="full">
        <div style={{ maxWidth: "var(--content-width)", margin: "0 auto", padding: "0 24px" }}>
          <PageHeader level="h2"
            eyebrow="04"
            title="Candidate package evidence"
            lead="Every candidate remains available with its exact PDF and artifact record. The evidence percentage is a packaging/review record, not a claim of journal acceptance."
          />
          <DataTable
            rows={papers}
            rowKey={(p) => p.slug}
            columns={[
              {
                key: "candidate",
                header: "Candidate",
                render: (p) => (
                  <>
                    <span className="mono">{p.number}</span> <span className="row-purpose">{p.title}</span>
                  </>
                ),
              },
              {
                key: "role",
                header: "Portfolio role",
                render: (p) => (
                  <>
                    {p.publicationRole}
                    <br />
                    <span className="row-purpose">
                      {p.standaloneSubmission ? "Selected standalone submission" : "Integrated support release"}
                    </span>
                  </>
                ),
              },
              { key: "evidence", header: "Evidence", mono: true, render: (p) => `${p.readiness}%` },
              {
                key: "artifact",
                header: "Artifact",
                render: (p) => {
                  const pdf = p.artifacts.find((a) => a.kind === "primary" && a.href.endsWith(".pdf"));
                  return pdf ? (
                    <a href={pdf.href} target="_blank" rel="noopener noreferrer">
                      Read PDF
                    </a>
                  ) : (
                    "—"
                  );
                },
              },
            ]}
          />
          <p className="row-purpose" style={{ marginTop: 12 }}>
            Detailed package paths and review state are retained in{" "}
            <Link href="/research">research tracks</Link> and <Link href="/reviews">the review record</Link>.
          </p>
        </div>
      </Band>
    </>
  );
}
