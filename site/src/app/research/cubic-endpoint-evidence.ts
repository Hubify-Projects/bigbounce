import matching from "@/data/dhost-cubic-endpoint-mixing.json";

const commit = "f51119db151e0bf52758243611beff346e1c1084";
const path = "research/stewards_validation/cubic-incoming-matching";
const source = `https://github.com/houstongolden/bigbounce/blob/${commit}/${path}/`;
const format = new Intl.NumberFormat("en-US", { notation: "scientific", maximumSignificantDigits: 3 });
const range = (values: number[] | null) =>
  values ? values.map((value) => format.format(value)).join("–") : "Invalid at entry";

export const cubicEndpointEvidence = {
  id: "dhost-cubic-endpoint-mixing",
  title: "How much does the tensor result depend on the endpoint choice?",
  result: "At 43.51 times the paper’s reference wavenumber, the two local mode prescriptions gave projections that differed by about 80-fold across the same three starting slices.",
  scope: "This test evolves one linear tensor oscillator on the fixed Case 1 background. Both choices gave small projections at 128.03 times the reference wavenumber, where the sampled interval spans 0.305 phase cycles. The physical exterior state and effective-theory cutoff remain open.",
  figure: {
    src: "/images/dhost-cubic-endpoint-mixing.png",
    width: 1512,
    height: 990,
    alt: "Logarithmic scatter plot of order-zero and order-two endpoint projections. They differ by about 80-fold near 43.51 times the reference wavenumber, and both decrease at higher sampled wavenumbers.",
  },
  table: {
    caption: "Ranges of the squared mode projection across three starting slices.",
    columns: ["Formal wavenumber", "Order-zero projection", "Order-two projection"],
    rows: matching.map((row) => [row.label, range(row.order0), range(row.order2)]),
  },
  report: source + "README.md",
  data: `https://raw.githubusercontent.com/houstongolden/bigbounce/${commit}/${path}/receipt.json`,
  followUp: { url: source + "audit.py", label: "Replay code" },
};
