"""Cross fixed-field smearing with relative tracer-redshift calibration freedom."""

import argparse
import hashlib
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path

import numpy as np


def sidecar(name):
    spec = spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Pinned Paper 2 source root")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    calibration = sidecar("paper-2_response_calibration")
    response = sidecar("paper-2_photoz_response")
    source = args.source.resolve()

    for item, digest in response.FROZEN.items():
        if hashlib.sha256((source / "scripts" / item).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Pinned input differs: {item}")
    model = calibration.load_pinned_model(source)
    tracers = model.c13.N_TR
    bins = model.c13.N_ZBINS
    amplitude = model.F_NL_BOUNCE
    reference = json.loads(Path(__file__).with_name("paper-2_photoz_response.json").read_text())
    results = {}

    for label, use_window in (("original", False), ("windowed_differentiated_leg", True)):
        per_bin = [calibration.derivatives_by_bin(model, index, use_window) for index in range(bins)]
        cell = np.zeros((2 + tracers * bins,) * 2)
        for index, block in enumerate(per_bin):
            ids = [0, 1, *range(2 + index * tracers, 2 + (index + 1) * tracers)]
            cell[np.ix_(ids, ids)] += block
        active = calibration.active_calibration(cell)
        projection = np.zeros((len(active), 3))
        projection[0, 0] = projection[1, 1] = 1
        projection[2:, 2] = 1
        shared = projection.T @ active @ projection
        order = [0, 2, 1]
        expected = np.array(reference[label]["matrix"])[np.ix_(order, order)]
        np.testing.assert_allclose(shared, expected, rtol=2e-10, atol=1e-12)
        prior = shared.copy()
        prior[2, 2] += 1 / 0.30**2
        fixed = calibration.information_snr(prior, amplitude)
        np.testing.assert_allclose(fixed, reference[label]["absolute_fiducial_over_sigma"][2], rtol=2e-10)
        values = calibration.fixed_coherent_prior(active, fixed, amplitude)
        results[label] = {
            "active_responses": len(active) - 2,
            "common_mean_prior_width": 0.30,
            **{name: value for name, value in values.items() if name != "curve"},
        }

    args.output.write_text(json.dumps(results, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
