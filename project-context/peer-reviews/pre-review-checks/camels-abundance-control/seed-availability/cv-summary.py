"""Recompute paired CAMELS CV statistics from archived catalog counts."""
import json
from math import isclose
from pathlib import Path
from statistics import covariance, mean, stdev

root = Path(__file__).resolve().parent
result = json.loads((root / "cv-fiducial-receipt.json").read_text())
pilot = json.loads((root / "cv-pilot-receipt.json").read_text())
records = result["records"]
by_key = {(row["suite"], row["seed"]): row for row in records}
assert len(records) == len(by_key) == 54 and result["sigma8"] == pilot["sigma8"] == 0.8
assert all(by_key[row["suite"], row["seed"]] == row for row in pilot["records"])
tng_seeds = {seed for suite, seed in by_key if suite == "IllustrisTNG"}
simba_seeds = {seed for suite, seed in by_key if suite == "SIMBA"}
assert tng_seeds == simba_seeds and len(tng_seeds) == 27
assert sum(row["payload_bytes"] for row in records) == result["payload_bytes"]

for index, published in enumerate(result["paired_seed_summary"]):
    tng = [by_key["IllustrisTNG", seed]["counts"][index] for seed in sorted(tng_seeds)]
    simba = [by_key["SIMBA", seed]["counts"][index] for seed in sorted(tng_seeds)]
    delta = [right - left for left, right in zip(tng, simba, strict=True)]
    computed = {
        "cut": 10 ** (9 + index),
        "n_seeds": len(delta),
        "tng_mean": mean(tng),
        "simba_mean": mean(simba),
        "tng_sd": stdev(tng),
        "simba_sd": stdev(simba),
        "delta_mean": mean(delta),
        "delta_sd": stdev(delta),
        "covariance": covariance(tng, simba),
        "tng_below_20": sum(value < 20 for value in tng),
        "simba_below_20": sum(value < 20 for value in simba),
    }
    for key, value in computed.items():
        assert isclose(value, published[key], rel_tol=1e-12, abs_tol=1e-12), key
    print(f"{computed['cut']:.0e}: means {mean(tng):.2f}, {mean(simba):.2f}; "
          f"paired difference {mean(delta):.2f} ± {stdev(delta):.2f} sample SD")
