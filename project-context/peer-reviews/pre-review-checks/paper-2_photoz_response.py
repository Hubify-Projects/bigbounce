"""Compare the archived C15 response with smearing applied on every leg."""

import argparse
import hashlib
import json
from pathlib import Path
import sys
from time import perf_counter
from types import ModuleType

import numpy as np

FROZEN = {
    "c13_independent_bounce_fisher.py": "9d618de6a30735a505dae10396bc8b58f76ab7c71cd08f13f0f9681f87c04c00",
    "c15_channel_native_fisher.py": "5125b2c65820eda18262ccb7a9d8a038989f63185a0d272df15cb75f595b27b8",
    "data/galaxy_density_v28_base_cbe.txt": "0e793dd9e47fa9b9760f3e21b774e4623eb40bb4943c36c15fb170b472e669b1",
}


def ladder(matrix, amplitude):
    submatrix = matrix[np.ix_([0, 2], [0, 2])]
    with_prior = matrix.copy()
    with_prior[1, 1] += 1 / 0.30**2
    uncertainty = [
        1 / np.sqrt(matrix[0, 0]),
        np.sqrt(np.linalg.inv(submatrix)[0, 0]),
        np.sqrt(np.linalg.inv(with_prior)[0, 0]),
        np.sqrt(np.linalg.inv(matrix)[0, 0]),
    ]
    return {
        "matrix": matrix.tolist(),
        "sigma": uncertainty,
        "absolute_fiducial_over_sigma": [abs(amplitude) / value for value in uncertainty],
    }


def integrate(module):
    matrix = np.zeros((3, 3))
    count = 0
    for index in range(module.c13.N_ZBINS):
        block, bins = module.joint_fisher_zbin(index, "bounce")
        matrix += block
        count += bins
    assert count == 2330
    return ladder(matrix, module.F_NL_BOUNCE)


def replay(source):
    for relative, digest in FROZEN.items():
        if hashlib.sha256((source / relative).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Pinned input differs: {relative}")

    sys.path.insert(0, str(source))
    import c15_channel_native_fisher as baseline

    path = source / "c15_channel_native_fisher.py"
    code = path.read_text()
    marker = "    # 3x3 Fisher accumulators"
    if code.count(marker) != 1:
        raise ValueError("Unexpected derivative insertion point")
    # This produces a second in-memory C15 module with a one-line change.
    qualified = ModuleType("windowed_c15")
    qualified.__file__ = str(path)
    variant = code.replace(marker, "    dbp *= Wk\n\n" + marker, 1)
    exec(compile(variant, str(path), "exec"), qualified.__dict__)
    started = perf_counter()
    original = integrate(baseline)
    smeared = integrate(qualified)
    return {
        "rows": ["fixed_both", "free_projection", "free_projection_30pct_response_prior", "free_both"],
        "source_sha256": FROZEN,
        "triangle_bins_per_variant": 2330,
        "original": original,
        "windowed_differentiated_leg": smeared,
        "two_replays_wall_seconds_after_import": perf_counter() - started,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.write_text(json.dumps(replay(args.source.resolve()), indent=2, allow_nan=False) + "\n")
