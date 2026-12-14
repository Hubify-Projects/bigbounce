"""Check the anchored C15 derivative contractions on the equal-shell subspace."""

import argparse
from itertools import permutations
import json
from pathlib import Path
import sys

import numpy as np


def permutations_preserving_power(powers):
    return tuple(
        order for order in permutations(range(3))
        if all(np.array_equal(powers[i], powers[j]) for i, j in enumerate(order))
    )


def dense_check(powers_inv, tensors, group, expected):
    shape = tensors[0].shape
    labels = np.arange(np.prod(shape)).reshape(shape)
    eye = np.eye(labels.size)
    projector = sum(eye[labels.transpose(order).ravel()] for order in group) / len(group)
    power = [np.linalg.inv(block) for block in powers_inv]
    kron = np.kron(np.kron(power[0], power[1]), power[2])
    wick = len(group) * kron @ projector
    projected_inverse = np.linalg.pinv(wick, hermitian=True)
    vectors = [value.ravel() for value in tensors]
    actual = vectors[0] @ projected_inverse @ vectors[1]
    normalization = np.sqrt(np.prod([value @ projected_inverse @ value for value in vectors]))
    return {
        "projector_rank": int(np.rint(np.trace(projector))),
        "dense_cross_error_in_geometric_norm_units": float(abs(actual - expected) / normalization),
    }


def audit(source):
    sys.path.insert(0, str(source))
    import c15_channel_native_fisher as c15

    original = c15.c13._cross_form_kron
    by_group = {}

    def checked(left, right, p1, p2, p3):
        powers = p1, p2, p3
        group = permutations_preserving_power(powers)
        result = original(left, right, *powers)
        stats = by_group.setdefault(len(group), {
            "cross_contractions": 0,
            "max_relative_derivative_asymmetry": 0.0,
        })
        stats["cross_contractions"] += 1
        for derivative in (left, right):
            norm = np.max(np.abs(derivative))
            if norm:
                for order in group:
                    error = np.max(np.abs(derivative - derivative.transpose(order))) / norm
                    stats["max_relative_derivative_asymmetry"] = max(
                        stats["max_relative_derivative_asymmetry"], float(error))
        if "projector_rank" not in stats:
            stats.update(dense_check(powers, (left, right), group, result / len(group)))
        return result

    c15.c13._cross_form_kron = checked
    try:
        matrix = np.zeros((3, 3))
        triangle_count = 0
        for index in range(c15.c13.N_ZBINS):
            block, count = c15.joint_fisher_zbin(index, "bounce")
            matrix += block
            triangle_count += count
    finally:
        c15.c13._cross_form_kron = original
    assert triangle_count == 2330
    assert sum(stats["cross_contractions"] for stats in by_group.values()) == 6 * triangle_count
    assert {group: stats["projector_rank"] for group, stats in by_group.items()} == {1: 125, 2: 75, 6: 35}
    for stats in by_group.values():
        assert stats["max_relative_derivative_asymmetry"] < 1e-14
        assert stats["dense_cross_error_in_geometric_norm_units"] < 1e-7
    return {"triangle_bins": triangle_count, "group_order": by_group, "fisher": matrix.tolist()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Pinned Paper 2 scripts directory")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = audit(args.source.resolve())
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
