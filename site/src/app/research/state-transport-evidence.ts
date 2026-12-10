import transport from "@/data/dhost-state-transport.json";

const source =
  "https://github.com/houstongolden/bigbounce/blob/f30845d5bb1c9c5309428f4bb851b02ff5b6abeb/research/stewards_validation/bianchi-dhost-axial/";
const { DOP853, Radau } = transport.methods;
const restartError = Math.max(...[...DOP853.cuts, ...Radau.cuts].map((cut) => cut.error));
const cancellationError = Math.max(Math.abs(DOP853.cancelled_curvature), Math.abs(Radau.cancelled_curvature));

export const stateTransportEvidence = {
  id: "dhost-state-transport",
  title: "Does moving the restart slice change the curvature harmonic?",
  result: `In each solver, restarting with the full 14-variable state changed the outgoing harmonic by at most ${restartError.toExponential(2)}. Adjusting one incoming cubic tensor coordinate cancelled the harmonic within ${cancellationError.toExponential(2)}.`,
  scope: "The cancellation is a test of one observable on the reconstructed Case 1 background. The contracting exterior still has to determine which higher-order incoming data are physically available.",
  figure: {
    src: "/images/dhost-state-transport.png",
    width: 1872,
    height: 702,
    alt: "The full-state result stays constant across both restarts. Resetting higher orders lowers the outgoing harmonic. A tested incoming tensor coordinate takes the outgoing harmonic to zero within integration error.",
  },
  table: {
    caption: "Outgoing normalized third harmonic for the same linear wave, using DOP853.",
    columns: ["Preparation", "Curvature third harmonic"],
    rows: [
      ["Continuous evolution", DOP853.curvature.toExponential(4)],
      ...DOP853.cuts.map(({ phi, curvature }) => [`Carry full state at φ = ${phi.toFixed(5)}`, curvature.toExponential(4)]),
      ["Reset higher orders at the reference slice", DOP853.reset_curvature.toExponential(4)],
      ["Tune the incoming cubic tensor coordinate", DOP853.cancelled_curvature.toExponential(4)],
    ],
  },
  report: source + "TENSOR-STATE-TRANSPORT.md",
  data: source + "tensor-state-transport.json",
  followUp: { url: source + "tensor_state_transport.py", label: "Replay code" },
};
