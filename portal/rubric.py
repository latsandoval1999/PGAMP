"""Annex D.2 scoring rules: requirement scores -> criteria averages -> section %.

Rules reproduced from the tool (checked against a real scored AAMP):
- each requirement is scored 0 to 5;
- a criterion's score is the average of its requirement scores;
- a section's percentage is the sum of criterion scores over 5 x number of criteria;
- rating equivalence bands: 0% non-compliant, 1-24 minimal, 25-49 partial,
  50-74 basic, 75-99 high, 100 full;
- 50% is the threshold: all sections at or above it -> Annex D.3 letter
  (immediate implementation); any section below it -> Annex D.4 letter with an
  action plan request.
"""
import json
from functools import lru_cache

from .config import DATA

REVIEWERS = {
    "OP": "Office of the President (OP-ODESGA)",
    "DBM": "Department of Budget and Management (SPIB)",
    "NEDA": "National Economic and Development Authority (Infrastructure Staff)",
    "BTr": "Bureau of the Treasury",
}
# Annex E: inputs (not scoring) from other member agencies.
INPUTS_FROM = {"BTr": [3, 5, 6, 8, 9, 10], "NEDA": [2]}


@lru_cache(maxsize=1)
def load():
    return json.loads((DATA / "rubric_d2.json").read_text())


def sections():
    return load()["sections"]


def section(n):
    return next(s for s in sections() if s["number"] == int(n))


def all_requirements():
    for s in sections():
        for c in s["criteria"]:
            for r in c["requirements"]:
                yield s, c, r


def rating_label(pct):
    if pct is None:
        return "Not scored"
    pct = round(pct, 2)
    if pct <= 0:
        return "Non-compliant"
    if pct < 25:
        return "Minimal Compliance"
    if pct < 50:
        return "Partial Compliance"
    if pct < 75:
        return "Basic Compliance"
    if pct < 100:
        return "High Compliance"
    return "Full Compliance"


def criterion_score(crit, scores):
    vals = [scores.get(r["id"]) for r in crit["requirements"]]
    vals = [v for v in vals if v is not None]
    if not vals:
        return None
    return sum(vals) / len(crit["requirements"])  # unscored requirements count as 0


def section_pct(sec, scores):
    """Return the section percentage, or None if nothing in the section is scored."""
    crit_scores = [criterion_score(c, scores) for c in sec["criteria"]]
    if all(v is None for v in crit_scores):
        return None
    total = sum(v or 0 for v in crit_scores)
    return 100 * total / (5 * len(sec["criteria"]))


def summary(scores):
    """Per-section table rows plus overall result."""
    rows = []
    for s in sections():
        pct = section_pct(s, scores)
        rows.append({"Section": s["number"], "Title": s["title"], "Reviewer": s["reviewer"],
                     "Average (%)": None if pct is None else round(pct, 2),
                     "Rating": rating_label(pct),
                     "Meets 50%": None if pct is None else pct >= load()["threshold_pct"]})
    return rows


def result(scores):
    rows = summary(scores)
    scored = [r for r in rows if r["Average (%)"] is not None]
    complete = len(scored) == len(rows)
    below = [r["Section"] for r in scored if not r["Meets 50%"]]
    overall = sum(r["Average (%)"] for r in scored) / len(scored) if scored else None
    letter = None
    if complete:
        letter = "D.3" if not below else "D.4"
    return {"complete": complete, "below_threshold": below, "overall_pct": overall, "letter": letter}
