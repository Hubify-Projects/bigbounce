import budget from "@/data/dhost-retarded-budget.json";

const pinned =
  "https://github.com/houstongolden/bigbounce/blob/39eba763b236360f6f747d36cc8735df595d7589/research/stewards_validation/bianchi-dhost-axial/";
const figure = "/images/dhost-retarded-budget.png";

const peakCases = budget.cases.filter(({ incoming_phase_over_pi }) => incoming_phase_over_pi !== 0);
export const retardedWindows = peakCases[0].windows;
const standardWindow = retardedWindows.find(({ fraction_of_each_clock_leg }) => fraction_of_each_clock_leg === .10)!;
const shares = standardWindow.intervals.map(({ weighted_source }) => weighted_source);
const afterShare = 100 * shares[2] / shares.reduce((total, value) => total + value, 0);

function millionths(value: number) {
  return (1e6 * value).toFixed(3);
}

export const retardedEvidence = {
  id: "dhost-retarded-curvature",
  title: "When is the curvature harmonic sourced?",
  result: `At the phase that maximizes the third curvature harmonic with zero incoming cubic momentum, ${afterShare.toFixed(1)}% of the sourced contribution arrives after the default near-bounce window.`,
  scope: "The window covers the closest 10% of each scalar-clock leg to the bounce by default. The two preparations share the same incoming linear wave and sourced contribution. They start with different cubic momenta, which lead to different outgoing amplitudes. This finite-time calculation uses K / |H| = 0.50 on the Case 1 background.",
  figure: {
    src: figure,
    width: 1872,
    height: 792,
    alt: "Changing the incoming cubic preparation changes the propagated term and the outgoing sum. The three sourced intervals are the same. The after-window share stays above 60% across three window widths.",
  },
  table: {
    caption: "Outgoing curvature contributions in millionths at the 10% cut.",
    columns: ["Cubic preparation", "Incoming", "Before", "Near", "After", "Outgoing"],
    rows: peakCases.map((item) => [
      item.incoming_cubic_boundary === "zero_canonical_momentum" ? "Zero canonical momentum" : "Zero coordinate velocity",
      millionths(item.incoming_propagated),
      ...item.windows[1].intervals.map(({weighted_source}) => millionths(weighted_source)),
      millionths(item.direct_curvature),
    ]),
  },
  references: [
    { url: figure, label: "Full-size source figure" },
    { url: pinned + "TENSOR-RETARDED-BUDGET.md", label: "Derivation and checks" },
    { url: pinned + "tensor-retarded-budget.json", label: "Exact numerical records" },
    { url: pinned + "tensor_retarded_budget.py", label: "Replay code" },
    { url: "#dhost-preparation-slice", label: "How the preparation slice changes the result" },
  ],
};
