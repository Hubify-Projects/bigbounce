"""Compute the existing readiness cap from authenticated review metadata."""
import sys, json
rows=json.load(sys.stdin)
# score map per reviewer recommendation
SCORE={"accept":16.7,"minor-revisions":12.0,"major-revisions":6.0,"reject":0.0,"pending":0.0}
def canon(label):
    l=(label or "").lower()
    if "chatgpt" in l or "gpt" in l: return "chatgpt"
    if "grok" in l: return "grok"
    if "gemini" in l: return "gemini"
    return None
# BUG-1 ROOT FIX (2026-07-13): latest-per-reviewer MUST be selected by
# Convex `_creationTime` DESCENDING — never by list order and never by the
# `receivedAt` datestamp string. The list handler is NOT reliably creationTime
# sorted, and multiple rows for the same (paper,reviewer) frequently share a
# datestamp, so "take first seen" / datestamp-string ties picked an OLDER
# verdict and produced wrong caps (observed P5 80->74 x2, P1U 68->62, P4 80->74).
# `_creationTime` is a float ms epoch returned on every Convex row and is the
# only monotonic write-order signal — use it, tie-break nothing else.
latest={}   # who -> (creationTime, recommendation)
for r in rows:
    who=canon(r.get("reviewerLabel"))
    if not who:
        continue
    ct=r.get("_creationTime")
    ct=float(ct) if ct is not None else -1.0
    if who not in latest or ct > latest[who][0]:
        latest[who]=(ct, r.get("recommendation","pending"))
score=50.0
for who in ("grok","chatgpt","gemini"):
    if who in latest:
        score+=SCORE.get(latest[who][1],0.0)
cap=int(round(score))
if cap>100: cap=100
if cap<0: cap=0
sys.stderr.write("    latest-per-reviewer (by _creationTime desc): %s\n"
                 % json.dumps({k:v[1] for k,v in latest.items()}))
print(cap)
