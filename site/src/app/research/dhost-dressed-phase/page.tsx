import type { Metadata } from "next";
import Image from "next/image";
import Link from "next/link";
import { PhaseExplorer } from "./phase-explorer";
import phaseMaps from "./phase-maps.json";
import styles from "./phase-explorer.module.css";

export const metadata: Metadata = {
  title: "DHOST boundary-state phase explorer",
  description: "Compare the measured start-time sensitivity of the dressed tensor seed at two wavelengths.",
};

const revision = "c5cb6bdc99032517f807ef526ecf3c3b1ea24b80";
const science = `https://github.com/houstongolden/bigbounce/blob/${revision}/research/stewards_validation/bianchi-dhost-axial/`;
const picture = "/images/dhost-dressed-phase-maps.png";

export default function DressedPhasePage() {
  return (
    <article className="bb">
      <div className="bb-wrap bb-section" style={{ display: "grid", gap: "2rem", paddingInline: "clamp(16px, 3vw, 32px)" }}>
        <header style={{ display: "grid", gap: ".75rem" }}>
          <Link href="/research#dhost-cubic-boundary" className="bb-small">Back to DHOST Research</Link>
          <h1 className="bb-h2">Does the tensor response depend on when we start?</h1>
          <p className="bb-lede" style={{ maxWidth: "64ch" }}>
            A dressed incoming tensor state substantially reduces start-time sensitivity across phase at two wavelengths in this modeled exterior.
          </p>
        </header>
        <figure style={{ margin: 0 }}>
          <a href={picture} aria-label="Open the full-size phase comparison figure">
            <Image src={picture} alt="Phase curves at wavelength ratios 0.80 and 0.82. The dressed curves nearly overlap at the two start clocks. Lower panels resolve their signed differences."
              width={1836} height={1020} priority unoptimized style={{ display: "block", width: "100%", height: "auto", borderRadius: 12 }} />
          </a>
          <figcaption className="bb-small" style={{ marginTop: ".75rem" }}>Diamonds mark held-out integrations. Solid points mark the fitted zero at the earlier start.</figcaption>
        </figure>
        <PhaseExplorer />
        <section aria-labelledby="phase-measurements">
          <h2 id="phase-measurements" className={`bb-h3 ${styles.heading}`}>Maximum exit change between starts</h2>
          <div style={{ overflowX: "auto" }}>
            <table className={styles.measurements}>
              <thead><tr><th scope="col">Wavenumber ratio</th><th scope="col">Earlier scalar state</th><th scope="col">Dressed tensor state</th></tr></thead>
              <tbody>{phaseMaps.map((row) => (
                <tr key={row.factor}>
                  <th scope="row">{row.factor.toFixed(2)}</th>
                  <td>{row.earlier_scalar_maximum_between_start_change.toFixed(2)}</td>
                  <td>{row.maximum_between_start_change.toFixed(5)}</td>
                </tr>
              ))}</tbody>
            </table>
          </div>
          <p className="bb-small" style={{ marginTop: ".75rem", maxWidth: "72ch" }}>
            The full phase maps use starts −6.5 and −8. The third start, −8.25, was checked at two held-out phases.
            Remote-past convergence and sensitivity to free incoming modes remain open.
          </p>
        </section>
        <nav aria-label="Reproduce the analysis" style={{ display: "flex", flexWrap: "wrap", gap: ".6rem 1.2rem" }}>
          <a href={science + "CUBIC_EXTERIOR_BOUNDARY.md"}>Methods and replay</a>
          <a href={science + "cubic-dressed-phase-summary-080.json"}>Phase data 0.80</a>
          <a href={science + "cubic-dressed-phase-summary-082.json"}>Phase data 0.82</a>
        </nav>
      </div>
    </article>
  );
}
