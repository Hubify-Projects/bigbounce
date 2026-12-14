import boundary from "@/data/dhost-cubic-boundary-summary.json";

const source =
  "https://github.com/houstongolden/bigbounce/blob/0e85ba70fef2cd851e9a3abd015694fa886f8238/research/stewards_validation/bianchi-dhost-axial/";
const amount = new Intl.NumberFormat("en-US", { maximumFractionDigits: 2, minimumFractionDigits: 2 });

export const cubicBoundaryEvidence = {
  id: "dhost-cubic-boundary",
  title: "How much does the incoming state change the result?",
  result: "A scalar resonance correction reduced the largest change in the cubic exit coefficient by about 30× and 50× compared with switching the source on gradually.",
  scope: "One modeled exterior, two nearby wavenumbers and start clocks −6.5 and −8. The corrected curve at 0.80 times the reference wavenumber still changed from one to three zero crossings. The test leaves the physical incoming state open.",
  figure: {
    src: "/images/dhost-cubic-boundary.png",
    width: 1890,
    height: 792,
    alt: "The scalar correction gives the smallest start-to-start change at both wavenumbers. Signed contributions to the leading seed differ between wavelengths.",
  },
  table: {
    caption: "Largest change over input phase when moving the start from −6.5 to −8.",
    columns: ["Wavenumber ratio", "Gradual onset", "Scalar correction"],
    rows: boundary.map(({ wavenumberRatio, gradual, corrected }) => [
      wavenumberRatio.toFixed(2), amount.format(gradual), amount.format(corrected),
    ]),
  },
  references: [
    { url: "/research/dhost-dressed-phase", label: "Explore the dressed phase maps" },
    { url: source + "CUBIC_EXTERIOR_BOUNDARY.md", label: "Scalar boundary methods and replay" },
    { url: source + "cubic-exterior-boundary.json", label: "Scalar boundary results" },
    { url: source + "check_cubic_exterior_boundary.py", label: "Direct replay code" },
  ],
};
