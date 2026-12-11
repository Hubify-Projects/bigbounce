import scan from "@/data/dhost-cubic-incoming-window.json";

const source =
  "https://github.com/houstongolden/bigbounce/blob/96ef1bb4bb8329231e7b5054614e06becf0e2439/research/stewards_validation/cubic-incoming-window/";
const result = scan.methods.DOP853;
const coefficient = new Intl.NumberFormat("en-US", { maximumSignificantDigits: 4 });
const scalar = new Intl.NumberFormat("en-US", { maximumFractionDigits: 6 });
const rows = result.preparations;
const turnaround = rows.find(({ cut }) => cut === result.turnaround.field);
const entry = rows.find(({ cut }) => cut === scan.entry);
if (!turnaround || !entry) throw new Error("The cubic receipt is missing a reference preparation.");
const earlier = scalar.format(result.turnaround.field);
const variation = result.contracting_samples;

export const cubicIncomingEvidence = {
  id: "dhost-cubic-incoming-window",
  title: "How much does the cubic signal depend on when it starts?",
  result: `The same incoming tensor wave gave ${(turnaround.r3 / entry.r3).toFixed(2)}× more outgoing cubic curvature when its higher-order evolution began at the earlier turnaround, φ = ${earlier}, than at the paper’s incoming slice.`,
  scope: `Two solvers tested this classical preparation on one Case 1 bounce branch at fixed wavenumber. The slow-variation diagnostic ranged from ${variation.min_abs_omega_rate_over_omega_squared.toFixed(2)} to ${variation.max_abs_omega_rate_over_omega_squared.toFixed(2)} across the sampled contracting window, so the usual adiabatic initialization fails that test. The reported curvature is a normalized simulation coefficient. An exterior match and observational predictions remain open.`,
  figure: {
    src: "/images/dhost-cubic-incoming-window.png",
    width: 1445,
    height: 782,
    alt: "Outgoing curvature falls from 0.00811 at the earlier turnaround to 0.001953 at the paper’s incoming slice, then to 0.000004373 at the reference reset.",
  },
  table: {
    caption: "Classical inputs with the same linear wave and zero initial higher-order data.",
    columns: ["Starting slice φ", "Outgoing R₃", "vs. reset"],
    rows: rows
      .filter(({ cut }) => cut >= result.turnaround.field)
      .map(({ cut, r3, r3_over_reset }) => {
        const label = cut === result.turnaround.field ? "Turnaround" :
          cut === scan.entry ? "Paper entry" :
          cut === scan.anchor ? "Reset" : "";
        const field = scalar.format(cut);
        return [label ? `${label} · ${field}` : field, coefficient.format(r3), `${coefficient.format(r3_over_reset)}×`];
      }),
  },
  report: source + "README.md",
  data: source.replace("github.com", "raw.githubusercontent.com").replace("/blob/", "/") + "receipt.json",
  followUp: { url: source + "audit.py", label: "Replay code" },
};
