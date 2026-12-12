const revision = "3875963f1d91df2bbcb36107c1bdc08677c8cab3";
const archive = "research/stewards_validation/bridge-scale-hierarchy";
const source = `https://github.com/houstongolden/bigbounce/blob/${revision}/${archive}`;
const data = `https://raw.githubusercontent.com/houstongolden/bigbounce/${revision}/${archive}/receipt.json`;

export const bridgeScaleEvidence = {
  id: "dhost-bridge-scales",
  title: "Where scale separation fails",
  result: "The fundamental tensor frequency drops from about 980 times the background curvature scale early in contraction to 0.0004005 times it at the bounce.",
  scope: "For the scalar’s quadrupole scattering channel on the fixed metric, the estimated energy limit falls below the curvature scale before oscillations stop. Both numerical solvers reproduce the crossings. The cutoff for the coupled scalar and metric remains open.",
  figure: {
    src: "/images/dhost-bridge-scales.png",
    width: 1408,
    height: 1304,
    alt: "The two tensor frequencies fall below the curvature scale near the bounce. In a separate fixed-metric calculation, the scalar quadrupole energy limit crosses below the curvature scale near each oscillation boundary.",
  },
  table: {
    caption: "Where the scalar quadrupole energy limit equals the curvature scale. Momentum ratios compare the third harmonic with the threshold.",
    columns: ["Scalar branch", "Field clock", "Momentum ratio"],
    rows: [
      ["Before the gap", "−0.0202867", "0.00330"],
      ["After the gap", "0.0927256", "0.00214"],
    ],
  },
  report: source + "/README.md",
  data,
  followUp: { url: source + "/audit.py", label: "Replay code" },
};

const coupledRevision = "1a6fc3d7ccf0065e92c34f8d4b080b0d9263cffe";
const shearRevision = "df45099ccd74a2c7c1643be994245e4d928d62ec";
export const bridgeScaleFigures = {
  bounce: {
    label: "Full bounce",
    figure: bridgeScaleEvidence.figure,
  },
  crossings: {
    label: "Crossing detail",
    figure: {
      src: "/images/dhost-bridge-coupled-window.png",
      width: 1408,
      height: 784,
      alt: "The fastest sampled coupled principal frequency at the third harmonic stays below the curvature scale near both isolated scalar crossings.",
    },
    caption: "The fastest sampled coupled mode at the third harmonic stayed below 0.336 times the curvature scale in both scans. This comparison uses the principal frequencies, which come from the gradient terms.",
    report: `https://github.com/houstongolden/bigbounce/blob/${coupledRevision}/${archive}/COUPLED.md`,
    data: `https://raw.githubusercontent.com/houstongolden/bigbounce/${coupledRevision}/${archive}/local-scattering-window-receipt.json`,
  },
  shear: {
    label: "Shear",
    figure: {
      src: "/images/dhost-bridge-crossing-shear.png",
      width: 1280,
      height: 1152,
      alt: "The shear term dominates the local scalar response near both roots. The lapse partly offsets the shear near the outgoing root.",
    },
    caption: "At the two roots of the isolated scalar gradient, the measured field-clock response is dominated by shear. The lapse contribution partially offsets it. The full coupled cutoff remains open.",
    report: `https://github.com/houstongolden/bigbounce/blob/${shearRevision}/${archive}/COUPLED.md`,
    data: `https://raw.githubusercontent.com/houstongolden/bigbounce/${shearRevision}/${archive}/crossing-shear-receipt.json`,
  },
};
