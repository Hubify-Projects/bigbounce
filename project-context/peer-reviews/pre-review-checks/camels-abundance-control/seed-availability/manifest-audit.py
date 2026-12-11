"""Inventory phase-matched amplitude variations in the public CAMELS manifests."""
from collections import defaultdict
from decimal import Decimal
from hashlib import sha256
import json
from urllib.request import urlopen

AMPLITUDES = {Decimal("0.6"), Decimal("0.7"), Decimal("0.8"), Decimal("0.9"), Decimal("1.0")}
BASE = "https://users.flatironinstitute.org/~camels/Parameters"

def summarize(url):
    with urlopen(url, timeout=30) as response:
        payload = response.read()
    lines = payload.decode().splitlines()
    header = lines[0].lstrip("#").split()
    amplitude_index = 2
    assert header[amplitude_index] in {"sigma8", "sigma_8"}
    blocks = defaultdict(set)
    seeds = set()
    amplitudes = set()
    count = 0
    for line in lines[1:]:
        if not line.strip() or line.startswith("#"):
            continue
        values = line.split()
        if not values[0].startswith(("1P", "CV", "LH")):
            continue
        number_values = [Decimal(value) for value in values[1:]]
        seed = int(number_values[-1])
        sigma8 = number_values.pop(amplitude_index - 1)
        blocks[tuple(number_values)].add(sigma8)
        seeds.add(seed)
        amplitudes.add(sigma8)
        count += 1
    return {
        "sha256": sha256(payload).hexdigest(),
        "bytes": len(payload),
        "rows": count,
        "distinct_seeds": len(seeds),
        "distinct_amplitudes": len(amplitudes),
        "fixed_parameter_seed_blocks_with_amplitude_variation": sum(len(items) >= 2 for items in blocks.values()),
        "full_matched_five_amplitude_seeds": sorted({int(key[-1]) for key, items in blocks.items() if AMPLITUDES <= items}),
    }, seeds

result = {}
cv_seeds = {}
for model in ("IllustrisTNG", "SIMBA"):
    result[model] = {}
    for set_name in ("1P", "CV", "LH"):
        url = f"{BASE}/{model}/CosmoAstroSeed_{model}_L25n256_{set_name}.txt"
        measurement, seeds = summarize(url)
        result[model][set_name] = measurement
        if set_name == "CV":
            cv_seeds[model] = seeds
result["common_cv_seed_count"] = len(set.intersection(*cv_seeds.values()))
print(json.dumps(result, indent=2))
