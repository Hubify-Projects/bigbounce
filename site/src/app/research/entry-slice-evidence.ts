import entrySlice from "@/data/dhost-entry-slice-scan.json";

const source =
  "https://github.com/houstongolden/bigbounce/blob/468edd290917081f05b75f7e6dd448d8ed52fce2/research/stewards_validation/bianchi-dhost-axial/";
const figure = "/images/dhost-entry-slice-scan.png";
const cuts = entrySlice.cases.filter(({ reference_phase_over_pi }) => reference_phase_over_pi !== 0);
const reference = cuts[0];
const earliest = cuts.reduce((first, row) => row.cut_phi < first.cut_phi ? row : first);
const ratio = Math.abs(earliest.outgoing_ricci_cubic_coefficients[1] / reference.outgoing_ricci_cubic_coefficients[1]);

export const entrySliceEvidence = {
  id: "dhost-preparation-slice",
  title: "How much does the preparation slice change the result?",
  result: `At the reference peak phase, setting the higher-order data earlier increased the outgoing curvature third harmonic by ${ratio.toFixed(0)}×. The comoving mode and both linear quadratures were matched at the same reference slice.`,
  scope: "The calculation compares five finite-time preparations on one background. The linear wave agrees across the runs. A physical prediction still needs a prescription for the higher-order incoming state.",
  figure: {
    src: figure,
    width: 1404,
    height: 810,
    alt: "For two matched linear phases, the outgoing curvature harmonic grows as the higher-order initial data are set earlier in contraction.",
  },
  table: {
    caption: "Normalized outgoing third harmonic at the phase of the reference peak.",
    columns: ["Reset clock φ", "Contraction to bounce (e-folds)", "Curvature third harmonic"],
    rows: cuts.map((row) => [
      row.cut_phi.toFixed(5),
      row.contraction_efolds_until_bounce.toExponential(3),
      row.outgoing_ricci_cubic_coefficients[1].toExponential(3),
    ]),
  },
  references: [
    { url: figure, label: "Full-size preparation figure" },
    { url: source + "TENSOR-ENTRY-SLICE-SCAN.md", label: "Matched-wave derivation" },
    { url: source + "tensor-entry-slice-scan.json", label: "Exact preparation data" },
    { url: source + "tensor_entry_slice_scan.py", label: "Preparation replay code" },
  ],
};
