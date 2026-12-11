"""Repeat the original C14 orientation calculation with all legs smeared."""

import argparse
import hashlib
from inspect import getsource
import json
from pathlib import Path
import sys
from time import perf_counter
from types import ModuleType

C13 = "c13_independent_bounce_fisher.py"
C14 = "c14_rsd_multipole_fisher.py"
SOURCE_DIGESTS = {
    C13: "9d618de6a30735a505dae10396bc8b58f76ab7c71cd08f13f0f9681f87c04c00",
    C14: "c9864db420d5a5380ebd04eb1410ff7aedff94cec9cc91116134e3548a5d59d4",
    "data/galaxy_density_v28_base_cbe.txt": "0e793dd9e47fa9b9760f3e21b774e4623eb40bb4943c36c15fb170b472e669b1",
}


def windowed_variant(baseline, kernel_name, aggregate_name, before, after):
    # Only the selected per-bin loop and its caller are rebound.
    code = getsource(getattr(baseline, kernel_name))
    if code.count(before) != 1:
        raise ValueError("Unexpected differentiated response block")
    windowed = ModuleType(f"windowed_{baseline.__name__}")
    windowed.__dict__.update(vars(baseline))
    exec(compile(code.replace(before, after, 1), baseline.__file__, "exec"), windowed.__dict__)
    aggregate = getsource(getattr(baseline, aggregate_name))
    exec(compile(aggregate, baseline.__file__, "exec"), windowed.__dict__)
    return getattr(windowed, aggregate_name)


def replay(source):
    for item, digest in SOURCE_DIGESTS.items():
        if hashlib.sha256((source / item).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Pinned input differs: {item}")

    sys.path.insert(0, str(source))
    import c13_independent_bounce_fisher as real_space
    import c14_rsd_multipole_fisher as baseline

    before = "            dZ1A = dbA0\n            dZ1B = dbB0\n            dZ1C = dbC0"
    after = "            dZ1A = dbA0 * WA\n            dZ1B = dbB0 * WB\n            dZ1C = dbC0 * WC"
    windowed = windowed_variant(
        baseline, "multitracer_rsd_fisher_zbin", "total_rsd_fisher", before, after
    )
    marker = "    def Pgg_matrix(ik):"
    real_windowed = windowed_variant(
        real_space, "multitracer_fisher_zbin", "total_multitracer_fisher",
        marker, "    dbp *= Wk\n\n" + marker,
    )
    if (baseline.N_MU, baseline.N_PHI) != (8, 8):
        raise ValueError("Archived orientation grid differs")
    started = perf_counter()
    original = baseline.total_rsd_fisher("bounce")
    print("Archived C14 bounce template replay complete.", flush=True)
    smeared = windowed("bounce")
    real_original = real_space.total_multitracer_fisher("bounce")
    real_smeared = real_windowed("bounce")
    assert original["n_triangles_total"] == smeared["n_triangles_total"] == 2330
    assert real_original["n_triangles_total"] == real_smeared["n_triangles_total"] == 2330
    return {
        "real_space_original": real_original,
        "real_space_windowed_differentiated_leg": real_smeared,
        "source_sha256": SOURCE_DIGESTS,
        "orientation_grid": [8, 8],
        "original": original,
        "windowed_differentiated_leg": smeared,
        "four_replays_wall_seconds_after_import": perf_counter() - started,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.write_text(json.dumps(replay(args.source.resolve()), indent=2, allow_nan=False) + "\n")
