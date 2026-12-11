const revision = "3875963f1d91df2bbcb36107c1bdc08677c8cab3";
const archive = "research/stewards_validation/bridge-scale-hierarchy";
const source = `https://github.com/houstongolden/bigbounce/blob/${revision}/${archive}`;
const data = `https://raw.githubusercontent.com/houstongolden/bigbounce/${revision}/${archive}/receipt.json`;

export const bridgeScaleEvidence = {
  id: "dhost-bridge-scales",
  title: "Where scale separation fails",
  result: "The fundamental tensor frequency drops from about 980 times the background curvature scale early in contraction to 0.0004005 times it at the bounce.",
  scope: "On the fixed metric, the scalar scattering estimate falls below the curvature scale before the oscillatory branch ends. Both numerical solvers reproduce the crossings. The cutoff for the coupled scalar and metric remains open.",
  figure: {
    src: "/images/dhost-bridge-scales.png",
    width: 1408,
    height: 1304,
    alt: "The two tensor frequencies fall below the curvature scale near the bounce. In a separate fixed-metric calculation, scalar tree energy crosses below the curvature scale near each oscillation boundary.",
  },
  table: {
    caption: "Where scalar tree energy equals the curvature scale. Momentum ratios compare the third harmonic with the threshold.",
    columns: ["Scalar branch", "Field value", "Momentum ratio"],
    rows: [
      ["Before the gap", "−0.0202867", "0.00330"],
      ["After the gap", "0.0927256", "0.00214"],
    ],
  },
  report: source + "/README.md",
  data,
  followUp: { url: source + "/audit.py", label: "Replay code" },
};
