import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { works, getWork, ROLE_LABEL } from "@/data/lineup";
import { getPaperLive } from "@/lib/data";
import { ScrollFx, TocSpy } from "@/components/bb/ScrollFx";
import { FnlExplorer } from "@/components/bb/FnlExplorer";

export function generateStaticParams() {
  return works.map((w) => ({ slug: w.slug }));
}

type Params = Promise<{ slug: string }>;

export async function generateMetadata({ params }: { params: Params }): Promise<Metadata> {
  const { slug } = await params;
  const w = getWork(slug);
  if (!w) return { title: "Not found" };
  return {
    title: `${w.code}: ${w.plainTitle}`,
    description: w.oneLiner,
    alternates: {
      types: {
        "text/markdown": `/papers/${w.slug}.md`,
        "application/json": `/papers/${w.slug}.json`,
      },
    },
  };
}

const P2_PHOTOZ_SOURCE =
  "https://github.com/Hubify-Projects/bigbounce/blob/4b1f05ea52bf518dd418c5f21aa421c2afe0cf0d/project-context/peer-reviews/pre-review-checks/paper-2_photoz_response";
const P2_PHOTOZ_FIGURE = "/research/paper-2/photoz-response.png";
const P2_CALIBRATION_SOURCE =
  "https://github.com/Hubify-Projects/bigbounce/blob/398923bfea8f1a472851dde0db3817b73774b3a0/project-context/peer-reviews/pre-review-checks/paper-2_response_calibration";
const P2_CALIBRATION_FIGURE = "/research/paper-2/response-calibration.png";
const P2_CAMELS_SOURCE =
  "https://github.com/Hubify-Projects/bigbounce/blob/17181f915bc7a1d36b67b562c664e938a757ab48/project-context/peer-reviews/pre-review-checks/camels-abundance-control/README.md";
const P2_CAMELS_FIGURE = "/research/paper-2/camels-step-sensitivity.png";
const P2_SPHEREX_SOURCE =
  "https://github.com/Hubify-Projects/bigbounce/blob/78ffa897214bcc07a008105e12f9a8b8852b905b/project-context/peer-reviews/pre-review-checks/spherex-dr1-overlap";
const P2_SPHEREX_FIGURE = "/research/paper-2/spherex-mask-audit.png";
const P2_SPHEREX_YIELD_SOURCE =
  "https://github.com/Hubify-Projects/bigbounce/blob/cfc461993a7e26fed4d05f0d649772fa44755617/project-context/peer-reviews/pre-review-checks/spherex-dr1-overlap/fresh-field";
const P2_SPHEREX_YIELD_FIGURE = "/research/paper-2/spherex-dr1-wide-yield.png";
const P2_SPHEREX_NEIGHBOR_SOURCE =
  "https://github.com/Hubify-Projects/bigbounce/blob/5d5834b7eacc054007d43c607beaeb7cd262528a/project-context/peer-reviews/pre-review-checks/spherex-dr1-overlap/neighbor-response/README.md#six-detector-extension";
const P2_SPHEREX_NEIGHBOR_FIGURE = "/research/paper-2/spherex-neighbor-response.png";
const P2_SPHEREX_OVERLAP_SOURCE =
  "https://github.com/Hubify-Projects/bigbounce/blob/db2e54356886462ccc6cd806326c0e18f7fb9f83/project-context/peer-reviews/pre-review-checks/spherex-dr1-overlap/fresh-field/README.md#detector-coverage-of-the-overlap-comparison";
const P2_SPHEREX_OVERLAP_FIGURE = "/research/paper-2/spherex-detector-overlap.png";

const SOURCE_LABEL = { supabase: "Supabase", convex: "Convex (legacy)", snapshot: "Snapshot" } as const;

export default async function PaperReader({ params }: { params: Params }) {
  const { slug } = await params;
  const w = getWork(slug);
  if (!w) notFound();
  const live = await getPaperLive(w.slug);
  const parent = w.foldedInto ? getWork(w.foldedInto) : undefined;
  const isMain = w.role !== "retired" && w.role !== "folded";

  const showCalibration = w.slug === "paper-2";

  const toc: [string, string][] = [
    ["overview", "Overview"],
    ...(w.plain.length > 1 ? ([["understand", "Understand it"]] as [string, string][]) : []),
    ...(w.figures.length ? ([["figures", "Figures"]] as [string, string][]) : []),
    ...(w.slug === "paper-a3m" ? ([["explore", "Explore the numbers"]] as [string, string][]) : []),
    ...(showCalibration ? ([["calibration", "Calibration"], ["spherex-mask", "SPHEREx pixel audit"], ["spherex-yield", "SPHEREx extraction"], ["spherex-neighbors", "Neighbor contamination"]] as [string, string][]) : []),
    ["paper", "Read the paper"],
    ...(w.package.length ? ([["package", "Research package"]] as [string, string][]) : []),
    ["progress", "Live progress"],
    ...(w.glossary.length ? ([["glossary", "Glossary"]] as [string, string][]) : []),
    ["agents", "For agents"],
  ];

  return (
    <ScrollFx className="bb">
      <div className="bb-wrap bb-reader">
        <nav className="bb-toc" aria-label="On this page">
          <Link href="/papers" className="bb-small" style={{ marginBottom: 10 }}>
            ← All works
          </Link>
          {toc.map(([id, label]) => (
            <a key={id} href={`#${id}`}>
              {label}
            </a>
          ))}
        </nav>
        <TocSpy ids={toc.map(([id]) => id)} />

        <article className="bb-article">
          <section id="overview">
            <div className="bb-row">
              <span className="bb-chip">{w.code}</span>
              <span className="bb-chip" data-tone={isMain ? undefined : "muted"}>
                {ROLE_LABEL[w.role]}
                {w.rank ? ` · #${w.rank}` : ""}
              </span>
              <span className="bb-chip" data-tone="muted">
                Catalogue edition {w.version} · {w.pages} pp
              </span>
            </div>
            <h1 className="bb-h2" style={{ marginTop: 24 }}>
              {w.plainTitle}
            </h1>
            <p className="bb-small" style={{ marginTop: 14, fontSize: 15 }}>
              {w.title}
            </p>
            <p className="bb-lede" style={{ marginTop: 24 }}>
              {w.oneLiner}
            </p>
            {parent && (
              <p className="bb-banner" style={{ marginTop: 24 }}>
                {ROLE_LABEL[w.role]} in the 2026-11-30 lineup. Its content now lives in{" "}
                <Link href={`/papers/${parent.slug}`}>
                  {parent.code}: {parent.plainTitle}
                </Link>
                . Nothing was deleted.
              </p>
            )}
            <div className="bb-row" style={{ marginTop: 28 }}>
              <a className="bb-btn" href="#paper">
                Read the paper
              </a>
              <a className="bb-btn" data-variant="ghost" href={w.pdf} download>
                Download PDF
              </a>
            </div>
            {w.keyNumbers.length > 0 && (
              <div className="bb-grid-2" style={{ marginTop: 40 }}>
                {w.keyNumbers.map((k) => (
                  <div className="bb-card bb-reveal" key={k.label}>
                    <div className="bb-stat-value">{k.value}</div>
                    <div className="bb-stat-label">{k.label}</div>
                  </div>
                ))}
              </div>
            )}
            <dl className="bb-dl" style={{ marginTop: 36 }}>
              <dt>Venue</dt>
              <dd>{w.venue}</dd>
              <dt>Decision</dt>
              <dd>{w.verdict}</dd>
            </dl>
          </section>

          {w.plain.length > 1 && (
            <section id="understand">
              <div className="bb-eyebrow">In plain English</div>
              <div className="bb-body" style={{ marginTop: 18 }}>
                {w.plain.map((p) => (
                  <p key={p.slice(0, 32)}>{p}</p>
                ))}
              </div>
              <div className="bb-card bb-reveal" style={{ marginTop: 12 }}>
                <div className="bb-eyebrow">Why it matters</div>
                <p className="bb-body" style={{ margin: "12px 0 0" }}>
                  {w.whyItMatters}
                </p>
              </div>
              {(w.known.length > 0 || w.unknown.length > 0) && (
                <div className="bb-grid-2" style={{ marginTop: 16 }}>
                  <div className="bb-card bb-reveal">
                    <h3 className="bb-h3">What is known</h3>
                    <ul className="bb-list" style={{ marginTop: 16 }}>
                      {w.known.map((k) => (
                        <li key={k}>{k}</li>
                      ))}
                    </ul>
                  </div>
                  <div className="bb-card bb-reveal">
                    <h3 className="bb-h3">What is not known yet</h3>
                    <ul className="bb-list" data-tone="open" style={{ marginTop: 16 }}>
                      {w.unknown.map((k) => (
                        <li key={k}>{k}</li>
                      ))}
                    </ul>
                  </div>
                </div>
              )}
              {w.nextScience.length > 0 && (
                <div style={{ marginTop: 32 }}>
                  <h3 className="bb-h3">Next science</h3>
                  <ul className="bb-list" style={{ marginTop: 14 }}>
                    {w.nextScience.map((k) => (
                      <li key={k}>{k}</li>
                    ))}
                  </ul>
                </div>
              )}
            </section>
          )}

          {w.figures.length > 0 && (
            <section id="figures">
              <div className="bb-eyebrow">Figures from the paper</div>
              <div style={{ display: "grid", gap: 40, marginTop: 20 }}>
                {w.figures.map((f) => (
                  <figure className="bb-figure bb-reveal" key={f.src}>
                    <a className="bb-plate" href={f.src} target="_blank" rel="noreferrer">
                      {/* eslint-disable-next-line @next/next/no-img-element */}
                      <img src={f.src} alt={f.alt} loading="lazy" />
                    </a>
                    <figcaption>{f.caption}</figcaption>
                  </figure>
                ))}
              </div>
            </section>
          )}

          {w.slug === "paper-a3m" && (
            <section id="explore">
              <div className="bb-night" style={{ borderRadius: 18, padding: "32px 28px" }}>
                <div className="bb-eyebrow">Explore the numbers</div>
                <h2 className="bb-h3" style={{ marginTop: 10, fontSize: 24 }}>
                  Where the fingerprint goes
                </h2>
                <div style={{ marginTop: 24 }}>
                  <FnlExplorer />
                </div>
              </div>
            </section>
          )}

          {showCalibration && (
            <section id="calibration" aria-labelledby="calibration-heading">
              <h2 id="calibration-heading" className="bb-h3" style={{ display: "block", marginBottom: 8 }}>
                How survey assumptions change the signal
              </h2>
              <h3 id="photoz-response" className="bb-h3"
                  style={{ marginTop: 28, scrollMarginTop: "calc(var(--topbar-h) + 24px)" }}>
                Photometric-redshift smearing weakens the modeled signal
              </h3>
              <p className="bb-body">
                With a 30% prior on the shared galaxy response, the real-space Fisher sensitivity falls
                from 2.324σ to 0.879σ when the same photometric-redshift window is applied to
                the differentiated bias-response leg. Both companion legs already carry the window.
                The covariance and other inputs stay fixed.
              </p>
              <figure className="bb-figure" style={{ marginTop: 20, maxWidth: 730 }}>
                <a className="bb-plate" href={P2_PHOTOZ_FIGURE} target="_blank" rel="noreferrer"
                   aria-label="Open full-size photo-z response comparison">
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img src={P2_PHOTOZ_FIGURE}
                       alt="Archived to windowed sensitivities: both nuisances fixed, 3.468 to 1.151 sigma; projection free, 3.137 to 0.893; projection free with 30 percent response prior, 2.324 to 0.879; both free, 0.423 to 0.398."
                       width={1344} height={720} loading="lazy" />
                </a>
                <figcaption>
                  Four comparisons in the real-space Gaussian model, assuming a transmitted
                  amplitude of −35/16. The dotted guide marks 1σ. The comparison isolates
                  the effect of the window within this model.
                </figcaption>
              </figure>
              <p className="bb-body" style={{ marginTop: 16 }}>
                With the same window in the real- and redshift-space calculations, the
                bias-marginalized uncertainty falls from 2.289 to 1.649. The relative reduction
                is 28.0%, versus 34.8% in the archived comparison.
              </p>
              <div className="bb-row" style={{ marginTop: 16 }}>
                <a className="bb-btn" data-variant="ghost" href={`${P2_PHOTOZ_SOURCE}.md`}>
                  Assumptions and reproducible comparison
                </a>
                <a className="bb-btn" data-variant="ghost" href={`${P2_PHOTOZ_SOURCE}.json`}>
                  Figure data
                </a>
              </div>
              <h3 id="response-calibration" className="bb-h3"
                  style={{ marginTop: 36, scrollMarginTop: "calc(var(--topbar-h) + 24px)" }}>
                How galaxy calibration changes the signal
              </h3>
              <p className="bb-body">
                This separate Fisher test starts at the same 2.324σ archived case, with the projection
                amplitude free and 30% uncertainty on the mean response. Keeping the archived
                window convention and freeing the 29 relative tracer–redshift responses brings
                sensitivity to 1.277σ.
              </p>
              <figure className="bb-figure" style={{ marginTop: 20 }}>
                <a className="bb-plate" href={P2_CALIBRATION_FIGURE} target="_blank" rel="noreferrer"
                   aria-label="Open full-size calibration chart">
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img
                    src={P2_CALIBRATION_FIGURE}
                    alt="Two model curves drop below two sigma as uncertainty in relative calibration grows."
                    width={1360}
                    height={765}
                    loading="lazy"
                  />
                </a>
                <figcaption>
                  Dashed for five tracer responses, solid for 29 tracer–redshift responses.
                  Both curves marginalize the modeled relativistic projection.
                </figcaption>
              </figure>
              <dl className="bb-dl" aria-label="Sensitivity for 29 active responses" style={{ marginTop: 20 }}>
                <dt>Relative responses fixed</dt><dd>2.324σ</dd>
                <dt>30% relative uncertainty</dt><dd>2.269σ</dd>
                <dt>Relative responses free</dt><dd>1.277σ</dd>
              </dl>
              <div className="bb-row" style={{ marginTop: 16 }}>
                <a className="bb-btn" data-variant="ghost" href={`${P2_CALIBRATION_SOURCE}.md`}>
                  Methods and independent checks
                </a>
                <a className="bb-btn" data-variant="ghost" href={`${P2_CALIBRATION_SOURCE}.json`}>
                  Figure data
                </a>
              </div>
              <h3 id="camels" className="bb-h3"
                  style={{ marginTop: 36, scrollMarginTop: "calc(var(--topbar-h) + 24px)" }}>
                Galaxy response changes with the simulation and the step
              </h3>
              <p className="bb-body">
                In a fixed-seed CAMELS comparison at redshift zero, widening the amplitude step
                raised the IllustrisTNG response by 81% and 56% at the two usable stellar-mass cuts.
                SIMBA rose by 13% and 57%. Each estimate uses one simulation box per amplitude and
                model.
              </p>
              <figure className="bb-figure" style={{ marginTop: 20 }}>
                <a className="bb-plate" href={P2_CAMELS_FIGURE} target="_blank" rel="noreferrer"
                   aria-label="Open full-size CAMELS response chart">
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img
                    src={P2_CAMELS_FIGURE}
                    alt="Galaxy counts across five amplitudes and the narrow-to-wide response at two stellar-mass cuts, comparing IllustrisTNG with SIMBA."
                    width={1980}
                    height={810}
                    loading="lazy"
                  />
                  <span style={{ display: "block", paddingTop: 8, color: "#154958", fontSize: 14 }}>
                    Open full-size chart ↗
                  </span>
                </a>
                <figcaption>
                  Left, counts relative to the σ<sub>8</sub> = 0.8 catalog. Right, response
                  b<sub>φ</sub> from the 0.7–0.9 amplitude pair (open) and the 0.6–1.0 pair (filled).
                  The 10<sup>11</sup> M<sub>☉</sub>/h selection had fewer than 20 objects at the
                  endpoints in both suites and is excluded.
                </figcaption>
              </figure>
              <dl className="bb-dl" aria-label="CAMELS response from narrow to wide amplitude step"
                  style={{ marginTop: 20 }}>
                <dt>IllustrisTNG · 10<sup>9</sup> M<sub>☉</sub>/h</dt><dd>0.713 → 1.288</dd>
                <dt>SIMBA · 10<sup>9</sup> M<sub>☉</sub>/h</dt><dd>0.816 → 0.926</dd>
                <dt>IllustrisTNG · 10<sup>10</sup> M<sub>☉</sub>/h</dt><dd>1.847 → 2.884</dd>
                <dt>SIMBA · 10<sup>10</sup> M<sub>☉</sub>/h</dt><dd>0.955 → 1.500</dd>
              </dl>
              <p className="bb-body" style={{ marginTop: 16 }}>
                Independent seeds, survey-matched galaxy selections and a covariance estimate are
                still needed to calibrate the Paper 2 forecast.
              </p>
              <div className="bb-row" style={{ marginTop: 16 }}>
                <a className="bb-btn" data-variant="ghost" href={P2_CAMELS_SOURCE}>
                  CAMELS methods, counts and replay
                </a>
              </div>
              <h3 id="spherex-mask" className="bb-h3"
                  style={{ marginTop: 36, scrollMarginTop: "calc(var(--topbar-h) + 24px)" }}>
                Which SPHEREx pixels did the fit exclude?
              </h3>
              <p className="bb-body">
                We replayed the masks on 13 SPHEREx DR1 cutouts from one field. Nine of the 257
                pixels within 2.5 pixels of a target carried exclusion flags. The fitted samples
                already excluded all nine.
              </p>
              <figure className="bb-figure" style={{ marginTop: 20, maxWidth: 730 }}>
                <a className="bb-plate" href={P2_SPHEREX_FIGURE} target="_blank" rel="noreferrer"
                   aria-label="Open full-size SPHEREx pixel audit">
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img
                    src={P2_SPHEREX_FIGURE}
                    alt="Four cutouts show the first target aperture with zero excluded pixels and three affected apertures with four, one, and four excluded pixels."
                    width={1368}
                    height={1476}
                    loading="lazy"
                  />
                  <span style={{ display: "block", paddingTop: 8, color: "#154958", fontSize: 14 }}>
                    Open full-size audit ↗
                  </span>
                </a>
                <figcaption>
                  Circles mark the diagnostic aperture. The fit used the full cutout and rejected
                  non-SOURCE flags. The two transient pixels also carried halo flags.
                </figcaption>
              </figure>
              <dl className="bb-dl" aria-label="SPHEREx pixel audit counts" style={{ marginTop: 20 }}>
                <dt>Apertures with excluded pixels</dt><dd>3 of 13</dd>
                <dt>Excluded pixels within apertures</dt><dd>9 of 257</dd>
                <dt>Full-cutout fit pixel counts reproduced</dt><dd>13 of 13</dd>
              </dl>
              <p className="bb-body" style={{ marginTop: 16 }}>
                Calibrated fluxes, galaxy redshifts, and correlated errors across exposures still
                need independent validation before this archive sample can inform the forecast.
              </p>
              <div className="bb-row" style={{ marginTop: 16 }}>
                <a className="bb-btn" data-variant="ghost" href={`${P2_SPHEREX_SOURCE}/README.md#pixel-mask-audit`}>
                  Mask audit methods and replay
                </a>
                <a className="bb-btn" data-variant="ghost" href={`${P2_SPHEREX_SOURCE}/flag-audit-receipt.json`}>
                  Pixel counts and FITS checksums
                </a>
              </div>
              <h3 id="spherex-yield" className="bb-h3"
                  style={{ marginTop: 36, scrollMarginTop: "calc(var(--topbar-h) + 24px)" }}>
                How much of a SPHEREx spectrum survives the mask?
              </h3>
              <p className="bb-body">
                IRSA returned spectra for four DESI galaxies across two sky fields. All four
                retained usable measurements in every detector. The quality screen accepted
                592 of 894 DR1 exposure rows, with the usable share ranging from 35.7% to 79.8% by target.
              </p>
              <figure className="bb-figure" style={{ marginTop: 20, maxWidth: 730 }}>
                <a className="bb-plate" href={P2_SPHEREX_YIELD_FIGURE} target="_blank" rel="noreferrer"
                   aria-label="Open full-size SPHEREx extraction chart">
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img
                    src={P2_SPHEREX_YIELD_FIGURE}
                    alt="Four target panels compare total and mask-passing exposure rows for each of the six SPHEREx detectors."
                    width={1360}
                    height={1222}
                    loading="lazy"
                  />
                  <span style={{ display: "block", paddingTop: 8, color: "#154958", fontSize: 14 }}>
                    Open full-size chart ↗
                  </span>
                </a>
                <figcaption>
                  The four targets retained 161 of 226, 174 of 230, 182 of 228, and 75 of
                  210 DR1 rows. IRSA also returned 250 QR3 measurements, excluded by release
                  before the quality screen.
                </figcaption>
              </figure>
              <p className="bb-body" style={{ marginTop: 16 }}>
                The test measures extraction yield. The 24-target validation field remains sealed
                for a separate redshift accuracy test.
              </p>
              <div className="bb-row" style={{ marginTop: 16 }}>
                <a className="bb-btn" data-variant="ghost" href={`${P2_SPHEREX_YIELD_SOURCE}/README.md`}>
                  Extraction methods, spectra and replay
                </a>
              </div>
              <h3 id="spherex-overlap" className="bb-h3"
                  style={{ marginTop: 36, scrollMarginTop: "calc(var(--topbar-h) + 24px)" }}>
                Does matching wavelengths reduce repeat scatter?
              </h3>
              <p className="bb-body">
                In the four-target development sample, pairs at or above the 90% overlap threshold
                had lower pooled scatter. Only two detectors supplied pairs in both overlap
                ranges. With those detectors weighted the same way in each group, scatter was
                0.816 at or above 90% overlap and 0.803 below 90%, in combined reported errors.
              </p>
              <figure className="bb-figure" style={{ marginTop: 20, maxWidth: 730 }}>
                <a className="bb-plate" href={P2_SPHEREX_OVERLAP_FIGURE} target="_blank" rel="noreferrer"
                   aria-label="Open full-size SPHEREx overlap and detector comparison">
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img src={P2_SPHEREX_OVERLAP_FIGURE}
                       alt="Only detectors 5 and 6 contribute pairs to both overlap groups. The higher-overlap group has lower pooled scatter but similar scatter once detector weights are matched."
                       width={1768} height={799} loading="lazy" />
                  <span style={{ display: "block", paddingTop: 8, color: "#154958", fontSize: 14 }}>
                    Open full-size chart ↗
                  </span>
                </a>
                <figcaption>
                  The pooled comparison uses 68 pairs. Matching detectors leaves 26 pairs.
                  Matching both target and detector leaves nine. The next validation sample needs
                  both overlap ranges represented within each detector.
                </figcaption>
              </figure>
              <div className="bb-row" style={{ marginTop: 16 }}>
                <a className="bb-btn" data-variant="ghost" href={P2_SPHEREX_OVERLAP_SOURCE}>
                  Detector counts and reproducible comparison
                </a>
              </div>
              <h3 id="spherex-neighbors" className="bb-h3"
                  style={{ marginTop: 36, scrollMarginTop: "calc(var(--topbar-h) + 24px)" }}>
                Does moving a neighbor farther away always help?
              </h3>
              <p className="bb-body">
                We injected an offset point source into six archived DR1 cutouts of one
                development galaxy. We counted directions where a neighbor ten times the
                nominal fit error biased the target by less than a quarter of that error.
              </p>
              <figure className="bb-figure" style={{ marginTop: 20, maxWidth: 730 }}>
                <a className="bb-plate" href={P2_SPHEREX_NEIGHBOR_FIGURE} target="_blank" rel="noreferrer"
                   aria-label="Open full-size six-detector neighbor contamination chart">
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img
                    src={P2_SPHEREX_NEIGHBOR_FIGURE}
                    alt="In the six tested cutouts, both background models passed eight of eight directions at 2.5 pixels. Detector 5 passed zero of eight at 2 pixels."
                    width={1360}
                    height={782}
                    loading="lazy"
                  />
                  <span style={{ display: "block", paddingTop: 8, color: "#154958", fontSize: 14 }}>
                    Open full-size chart ↗
                  </span>
                </a>
                <figcaption>
                  Both background models passed 28 of 48 cases at 2 pixels and 48 of 48
                  at 2.5 pixels. At 3 pixels, 42 of 48 passed with a constant background
                  and 41 of 48 with a plane.
                </figcaption>
              </figure>
              <p className="bb-body" style={{ marginTop: 16 }}>
                The six cutouts came from four pointings. The failures at larger offsets show why
                the blank-field control needs a check at each detector and position. The
                validation field remains sealed.
              </p>
              <div className="bb-row" style={{ marginTop: 16 }}>
                <a className="bb-btn" data-variant="ghost" href={P2_SPHEREX_NEIGHBOR_SOURCE}>
                  Injection protocol, counts and replay
                </a>
              </div>
            </section>
          )}

          <section id="paper">
            <div className="bb-eyebrow">The paper</div>
            <iframe className="bb-pdf" src={`${w.pdf}#view=FitH`} title={`${w.code} PDF`} style={{ marginTop: 18 }} />
            <div className="bb-row" style={{ marginTop: 16 }}>
              <a className="bb-btn" href={w.pdf} target="_blank" rel="noreferrer">
                Open full screen
              </a>
              <a className="bb-btn" data-variant="ghost" href={w.pdf} download>
                Download PDF
              </a>
            </div>
          </section>

          {w.package.length > 0 && (
            <section id="package">
              <div className="bb-eyebrow">Research package</div>
              <div className="bb-grid-2" style={{ marginTop: 18 }}>
                {[...w.package, ...(w.models ?? [])].map((p) => (
                  <a className="bb-card bb-mini" key={p.href} href={p.href} target="_blank" rel="noreferrer">
                    <span className="bb-h3">{p.label}</span>
                    <span className="bb-small">{new URL(p.href).hostname.replace("www.", "")}</span>
                  </a>
                ))}
              </div>
            </section>
          )}

          <section id="progress">
            <div className="bb-row" style={{ justifyContent: "space-between" }}>
              <div className="bb-eyebrow">Live progress</div>
              <span className="bb-chip" data-tone="muted">
                Source: {SOURCE_LABEL[live.source]}
              </span>
            </div>
            {live.reviews.length > 0 && (
              <>
                <h3 className="bb-h3" style={{ marginTop: 22 }}>
                  Latest referee verdicts
                </h3>
                <div className="bb-timeline" style={{ marginTop: 14 }}>
                  {live.reviews.slice(0, 6).map((r) => (
                    <div className="bb-tl-row" key={r.label + r.date}>
                      <span className="bb-small">{r.date}</span>
                      <div>
                        <div className="bb-row" style={{ justifyContent: "space-between" }}>
                          <strong style={{ fontSize: 15, fontWeight: 500 }}>{r.label}</strong>
                          <span className="bb-verdict" data-v={r.recommendation}>
                            {r.recommendation.replace("-", " ")}
                          </span>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              </>
            )}
            {live.versions.length > 0 && (
              <>
                <h3 className="bb-h3" style={{ marginTop: 32 }}>
                  Recorded version history
                </h3>
                <div className="bb-timeline" style={{ marginTop: 14 }}>
                  {live.versions.slice(0, 6).map((v) => (
                    <div className="bb-tl-row" key={v.version + v.createdAt}>
                      <span className="bb-small">{v.date}</span>
                      <div>
                        <strong style={{ fontSize: 15, fontWeight: 500 }}>{v.version}</strong>
                        <p>{v.changelog}</p>
                      </div>
                    </div>
                  ))}
                </div>
              </>
            )}
            {live.reviews.length === 0 && live.versions.length === 0 && (
              <p className="bb-small" style={{ marginTop: 16 }}>
                No version or review records for this work in the data store.
              </p>
            )}
          </section>

          {w.glossary.length > 0 && (
            <section id="glossary">
              <div className="bb-eyebrow">Glossary</div>
              <dl className="bb-dl" style={{ marginTop: 20 }}>
                {w.glossary.map((g) => (
                  <div key={g.term} style={{ display: "contents" }}>
                    <dt>{g.term}</dt>
                    <dd>{g.meaning}</dd>
                  </div>
                ))}
              </dl>
            </section>
          )}

          <section id="agents" className="bb-agent">
            <div className="bb-eyebrow">For agents</div>
            <p className="bb-body" style={{ marginTop: 14 }}>
              This page is also available as <a href={`/papers/${w.slug}.md`}>Markdown</a> and{" "}
              <a href={`/papers/${w.slug}.json`}>JSON</a>. The whole site is indexed at <a href="/llms.txt">/llms.txt</a>.
            </p>
            <p className="bb-small">
              <code>{`curl https://bigbounce.hubify.app/papers/${w.slug}.md`}</code>
            </p>
          </section>
        </article>
      </div>
    </ScrollFx>
  );
}
