import controls from "@/data/dhost-cubic-preparation-controls.json";

const source =
  "https://github.com/houstongolden/bigbounce/blob/de3bfe81863319d61d4ba50fcec1d0a91a7954f1/research/stewards_validation/bianchi-dhost-axial/";
const format = new Intl.NumberFormat("en-US", { maximumFractionDigits: 1, signDisplay: "always" });

export const cubicPreparationEvidence = {
  id: "dhost-cubic-preparation",
  title: "What changes when the incoming wave is reset?",
  result: "Carrying the full state preserved the outgoing third harmonic at both restart points. Clearing only the higher-order state reversed the sign for both displacement inputs. Both velocity inputs kept a negative sign under that reset.",
  scope: "One smooth bridge, one wavenumber, two classical input phases and two restart clocks. Each control recomputes the constraints. The mixed replacements are diagnostic preparations. The coefficient is wavelength-normalized and does not predict an observed sky signal.",
  figure: {
    src: "/images/dhost-cubic-preparation-controls.png",
    width: 1955,
    height: 935,
    alt: "Signed exit coefficients for four reset controls. Clearing higher orders flips the displacement outcomes and leaves both velocity outcomes negative.",
  },
  table: {
    caption: "Signed third-harmonic coefficient at the same exit slice.",
    columns: ["Input", "Restart clock", "Carry full state", "Clear higher orders", "Replace linear wave", "Replace both"],
    rows: controls.DOP853.results.map((row) => [
      row.phase === "displacement" ? "Displacement" : "Velocity",
      row.restart_phi.toFixed(1),
      format.format(row.outgoing.full_carry),
      format.format(row.outgoing.clear_higher),
      format.format(row.outgoing.replace_linear),
      format.format(row.outgoing.fresh),
    ]),
  },
  report: source + "CUBIC_PREPARATION_CONTROLS.md",
  data: source + "cubic-preparation-controls.json",
  followUp: { url: source + "cubic_preparation_controls.py", label: "Replay code" },
};
