import type { Metadata } from "next";
import Image from "next/image";
import Link from "next/link";
import { PhaseExplorer } from "./phase-explorer";
import exactTensorMaps from "./exact-tensor-phase-maps.json";
import phaseMaps from "./phase-maps.json";
import styles from "./phase-explorer.module.css";

export const metadata: Metadata = {
  title: "DHOST boundary-state phase explorer",
  description: "Compare the measured start-time sensitivity of the dressed tensor seed at two wavelengths.",
};

const revision = "c5cb6bdc99032517f807ef526ecf3c3b1ea24b80";
const exactRevision = "12173dce156fb2c77fda49480c35508aae4f58c5";
const archive = "research/stewards_validation/bianchi-dhost-axial/";
const science = `https://github.com/houstongolden/bigbounce/blob/${revision}/${archive}`;
const exactScience = `https://github.com/houstongolden/bigbounce/blob/${exactRevision}/${archive}`;
const picture = "/images/dhost-dressed-phase-maps.png";
const exactPicture = "/images/dhost-exact-tensor-convergence.png";

export default function DressedPhasePage() {
  return (
    <article className="bb">
      <div className="bb-wrap bb-section" style={{ display: "grid", gridTemplateColumns: "minmax(0, 1fr)", gap: "2rem", paddingInline: "clamp(16px, 3vw, 32px)" }}>
        <header style={{ display: "grid", gap: ".75rem" }}>
          <Link href="/research#dhost-cubic-boundary" className="bb-small">Back to DHOST Research</Link>
          <h1 className="bb-h2">Does the tensor response depend on when we start?</h1>
          <p className="bb-lede" style={{ maxWidth: "64ch" }}>
            A dressed incoming tensor state substantially reduces start-time sensitivity across phase at two wavelengths in this modeled exterior.
          </p>
        </header>
        <figure style={{ margin: 0 }}>
          <a href={picture} aria-label="Open the full-size phase comparison figure">
            <Image src={picture} alt="Phase curves at wavenumber ratios 0.80 and 0.82. The dressed curves nearly overlap at the two start clocks. Lower panels resolve their signed differences."
              width={1836} height={1020} priority unoptimized style={{ display: "block", width: "100%", height: "auto", borderRadius: 12 }} />
          </a>
          <figcaption className="bb-small" style={{ marginTop: ".75rem" }}>Diamonds mark held-out integrations. Solid points mark the fitted zero at the earlier start.</figcaption>
        </figure>
        <PhaseExplorer />
        <section aria-labelledby="phase-measurements">
          <h2 id="phase-measurements" className={`bb-h3 ${styles.heading}`}>Maximum exit change between starts</h2>
          <div style={{ overflowX: "auto" }}>
            <table className={styles.measurements}>
              <thead><tr><th scope="col" aria-label="Wavenumber ratio">Ratio</th><th scope="col">Earlier scalar</th><th scope="col">Truncated tensor</th><th scope="col">Exact kinetic</th></tr></thead>
              <tbody>{phaseMaps.map((row, index) => (
                <tr key={row.factor}>
                  <th scope="row">{row.factor.toFixed(2)}</th>
                  <td>{row.earlier_scalar_maximum_between_start_change.toFixed(2)}</td>
                  <td>{row.maximum_between_start_change.toFixed(5)}</td>
                  <td>{exactTensorMaps[index].exact_seed_between_start_gap.toFixed(5)}</td>
                </tr>
              ))}</tbody>
            </table>
          </div>
          <p className="bb-small" style={{ marginTop: ".75rem", maxWidth: "72ch" }}>
            The full phase maps use starts −6.5 and −8. The third start, −8.25, was checked at two held-out phases.
          </p>
        </section>
        <nav aria-label="Reproduce the analysis" style={{ display: "flex", flexWrap: "wrap", gap: ".6rem 1.2rem" }}>
          <a href={science + "CUBIC_EXTERIOR_BOUNDARY.md"}>Methods and replay</a>
          <a href={science + "cubic-dressed-phase-summary-080.json"}>Phase data 0.80</a>
          <a href={science + "cubic-dressed-phase-summary-082.json"}>Phase data 0.82</a>
        </nav>
        <section id="exact-kinetic-tensor" className={styles.exactSection} aria-labelledby="exact-tensor-heading">
          <h2 id="exact-tensor-heading" className={`bb-h3 ${styles.heading}`}>An exact seed checks the tensor dressing</h2>
          <p>
            The exact kinetic solution removes the leading free third harmonic by adding a fixed Bessel correction
            to the tensor particular solution. It checks the earlier truncated dressing under the same classical incoming prescription.
          </p>
          <figure style={{ margin: 0 }}>
            <a href={exactPicture} aria-label="Open the full-size tensor convergence figure">
              <Image src={exactPicture} alt="Log-log graph showing that the normalized difference falls approximately as the inverse square of the kinetic phase argument."
                width={1116} height={720} unoptimized className={styles.tensorFigure} />
            </a>
            <figcaption className="bb-small" style={{ marginTop: ".65rem" }}>
              Across 64 phases at each sampled argument, the maximum normalized difference falls from 0.0000107 to 0.0000000105.
            </figcaption>
          </figure>
          <p>
            Each of the four fitted phase maps retains one zero. Replacing the seed changes the direct exit coefficient
            by at most 0.000316 across the two held-out phases and three starts. The exact solution is derived in the kinetic exterior
            and tested here on one modeled background at two wavenumbers.
          </p>
          <nav aria-label="Reproduce the exact tensor comparison" className={styles.artifactLinks}>
            <a href={exactScience + "CUBIC_EXTERIOR_BOUNDARY.md#exact-kinetic-tensor-subtraction"}>Derivation and replay</a>
            <a href={exactScience + "cubic-dressed-bessel-tensor-phase-080.json"}>Exact phase data 0.80</a>
            <a href={exactScience + "cubic-dressed-bessel-tensor-phase-082.json"}>Exact phase data 0.82</a>
            <a href={exactScience + "cubic-exact-kinetic-tensor-check.json"}>Convergence data</a>
          </nav>
        </section>
      </div>
    </article>
  );
}
