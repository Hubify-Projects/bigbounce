"""Resolve the post-recombination time envelope for the maximizing histories."""
import json

import numpy as np

from solve import K, metric, trajectory

with np.load("baseline.npz") as baseline, np.load("draws.npz") as draws:
    assert np.array_equal(baseline["ids"], draws["ids"])
    winning_rows = np.unique(np.argmax(baseline["max_rho"],axis=0))
    x0 = -np.log(3.e6)
    log_e, cdm = metric(x0,6401,1.4)
    x = np.linspace(-np.log1p(1088.8),0.,30001)
    dense = np.zeros_like(K)
    for row in winning_rows:
        _, _, rho, _, _ = trajectory(draws["angle"][row],draws["log_mass"][row],
                                     x0,x,log_e,cdm,"derivative")
        dense = np.maximum(dense,np.max(abs(rho),axis=1))
    original = np.max(baseline["max_rho"],axis=0)
    print(json.dumps({"draw_ids":baseline["ids"][winning_rows].tolist(),
                      "samples":len(x),"maximum_density_ratios":dense.tolist(),
                      "ratio_to_original_envelope":(dense/original).tolist()}, indent=2))
