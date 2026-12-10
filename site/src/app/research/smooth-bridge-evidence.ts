import bridge from "@/data/dhost-smooth-exterior-bridge.json";

const source =
  "https://github.com/houstongolden/bigbounce/blob/969bac56f2826c3beeb8d5d05943435ff7edccca/research/stewards_validation/bianchi-dhost-axial/";
const widths = bridge.results.DOP853;
const minimumSpeed = Math.min(...widths.map((row) => row.min_directional_speed_squared));

export const smoothBridgeEvidence = {
  id: "dhost-smooth-exterior",
  title: "Can a smooth exterior feed the Case 1 bounce?",
  result: `Four reconstructed ADM transitions passed the principal stability screen. The minimum squared speed on the numerical grid was ${minimumSpeed.toFixed(4)}. An axial tensor mode crossed all four transitions, and one coupled 45° mode evolved through the bounce's constraint-coordinate zero.`,
  scope: "The principal gradient determinant was checked across all directions at each sampled time. The transfer uses the stated linear inputs in one family of models. A covariant completion, the strong-coupling scale, and the higher-order incoming state remain open.",
  figure: {
    src: "/images/dhost-smooth-exterior-bridge.png",
    width: 1890,
    height: 648,
    alt: "The four transition widths keep the sampled principal speeds positive. Across those widths the axial amplitude changes by about two parts per million.",
  },
  table: {
    caption: "Sampled principal speed and classical axial tensor transfer.",
    columns: ["Transition half-width", "Minimum squared speed", "Axial amplitude ratio"],
    rows: widths.map((row) => [
      row.half_width.toFixed(3),
      row.min_directional_speed_squared.toFixed(5),
      row.tensor.instantaneous_input_amplitude_ratio.toFixed(6),
    ]),
  },
  report: source + "SMOOTH-EXTERIOR-BRIDGE.md",
  data: source + "smooth-exterior-bridge.json",
  followUp: { url: source + "smooth_exterior_bridge.py", label: "Replay code" },
};
