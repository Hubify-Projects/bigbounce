"""Validate Hoyt's corrected Pantheon+ table against the archived public baseline."""
from hashlib import sha256
import json
from pathlib import Path

def load(path):
    lines = path.read_text().splitlines()
    header = lines[0].split()
    return [dict(zip(header,line.split(),strict=True)) for line in lines[1:] if line.strip()]

original = Path("../alp-supernova-prediction/data/pantheon.dat")
corrected = Path("data/pantheon.dat")
assert original.read_bytes() == Path("data/author-original.dat").read_bytes()
before, after = load(original), load(corrected)
assert len(before) == len(after) == 1701
aliases = {"1994DRichmond":"1994D","2005df_ANU":"2005df","2008fv_comb":"2008fv"}
adjustments = []
seen_aliases = set()
for old, new in zip(before,after,strict=True):
    cid = old["CID"]
    assert all(old[key] == new[key] for key in ("IDSURVEY","zHD","zHEL"))
    if cid != new["CID"]:
        assert aliases[cid] == new["CID"]
        seen_aliases.add(cid)
    diff = float(new["m_b_corr"]) - float(old["m_b_corr"])
    if abs(diff) > 1e-4:
        z = float(old["zHD"])
        assert z < .15
        adjustments.append((z,diff))
assert seen_aliases == aliases.keys() and len(adjustments)==114
print(json.dumps({"baseline_sha256":sha256(original.read_bytes()).hexdigest(),
    "corrected_sha256":sha256(corrected.read_bytes()).hexdigest(),
    "baseline_bytes_match_author": True,
    "order_survey_and_redshifts_match":True,
    "known_label_aliases":len(seen_aliases),
    "altered_rows":len(adjustments),
    "altered_rows_in_one_percent_cut":sum(z>.01 for z,_ in adjustments)},indent=2))
