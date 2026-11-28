"""Module 3 (NAMP consolidation) and Module 4 (PGAMP M&E) calculations. No AI."""
import statistics

import pandas as pd

from . import nars, rubric
from .config import SAMPLE, LOCAL, TIMELINES
from .store import workdays_between

# NAMP 2022-2023 chapters and the AAMP sections / data that feed them.
NAMP_CHAPTERS = [
    ("1.0 Executive Summary", "All AAMP sections", "Headline figures below"),
    ("2.0 Introduction", "AAMP 2.0", "Agencies covered, review round"),
    ("3.0 Strategic Alignments", "AAMP 2.1, 5.1", "Section 2 and 5 compliance"),
    ("4.0 AM Structure and Mechanisms in the Government", "AAMP 2.2, 3.5", "WG-AM status per agency"),
    ("5.0 Asset Management Information System (AMIS)", "AAMP 3.3, 3.4, 4.2, 4.3", "NARS completeness per agency"),
    ("6.0 Levels of Service", "AAMP 5.0", "Section 5 compliance"),
    ("7.0 Sustainable Planning", "AAMP 7.0", "Section 7 compliance"),
    ("8.0 Natural Hazard Resilience Planning", "AAMP 8.0", "Insurance coverage, uninsured value, regions"),
    ("9.0 Infrastructure Risk Management Planning", "AAMP 9.0", "Assets in poor condition"),
    ("10.0 Financial Planning", "AAMP 10.0", "Asset value by type and agency"),
    ("11.0 Performance Planning and Continual Improvement", "AAMP 11.0", "Maturity (MAQ) change, action plans"),
]


def nars_frame(state):
    frames = []
    for a in state["agencies"]:
        f = a.get("nars_file")
        if not f:
            continue
        path = (LOCAL / f) if (LOCAL / f).exists() else (SAMPLE / f)
        if not path.exists():
            continue
        df = nars.read(path)
        df["agency"] = a["name"]
        df["value_php"] = nars.best_value(df)
        frames.append(df)
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def compliance_frame(state, reviewed_only=True):
    rows = []
    for s in state["submissions"]:
        if not s.get("scores"):
            continue
        a = next(x for x in state["agencies"] if x["id"] == s["agency_id"])
        for r in rubric.summary(s["scores"]):
            rows.append({"Agency": a["name"], "Section": r["Section"], "Title": r["Title"], "Average (%)": r["Average (%)"],
                         "Meets 50%": r["Meets 50%"]})
    return pd.DataFrame(rows)


def indicators(state):
    """Process indicators the portal supplies automatically (Module 4 step 2)."""
    ags = state["agencies"]
    subs = state["submissions"]
    n = len(ags) or 1
    nf = nars_frame(state)
    nars_pct = []
    for a in ags:
        part = nf[nf["agency"] == a["name"]] if len(nf) else nf
        if len(part):
            nars_pct.append(nars.completeness_pct(part))
    reviewed = [s for s in subs if s.get("letter")]
    on_time, took = [], []
    budget = TIMELINES["completeness_check"] + TIMELINES["review_total"] + TIMELINES["signoff"] + TIMELINES["letter"]
    for s in reviewed:
        d = workdays_between(s["received"], s["events"]["letter_sent"])
        took.append(d)
        on_time.append(d <= budget)
    comp = compliance_frame(state)
    maq = [a["maq_current"] - a["maq_previous"] for a in ags if a.get("maq_current") is not None and a.get("maq_previous") is not None]
    ap = [s["action_plan"] for s in subs if s.get("action_plan")]
    return [
        {"Indicator": "Covered agencies with a WG-AM", "Value": f"{100*sum(a.get('wg_am', False) for a in ags)/n:.0f}%", "Source": "Agency registry (Annex D item 1.3)"},
        {"Indicator": "Average NARS minimum-field completeness", "Value": f"{statistics.mean(nars_pct):.1f}%" if nars_pct else "n/a", "Source": "NARS templates vs Annex D item 5.2.6.3"},
        {"Indicator": "AAMP submission rate", "Value": f"{100*len({s['agency_id'] for s in subs})/n:.0f}%", "Source": "Submission log"},
        {"Indicator": "Reviewed AAMPs recommended for immediate implementation (D.3)", "Value": f"{sum(s['letter']=='D.3' for s in reviewed)} of {len(reviewed)}", "Source": "Review results"},
        {"Indicator": "Median review turnaround, receipt to letter (working days)", "Value": f"{statistics.median(took):.0f} (allowed {budget})" if took else "n/a", "Source": "Annex D timelines"},
        {"Indicator": "Reviews completed within Annex D timelines", "Value": f"{100*sum(on_time)/len(on_time):.0f}%" if on_time else "n/a", "Source": "Annex D timelines"},
        {"Indicator": "Average section compliance score", "Value": f"{comp['Average (%)'].mean():.1f}%" if len(comp) else "n/a", "Source": "D.2 scoring tool"},
        {"Indicator": "Sections meeting the 50% threshold", "Value": f"{100*comp['Meets 50%'].mean():.0f}%" if len(comp) else "n/a", "Source": "D.2 scoring tool"},
        {"Indicator": "Average change in AM maturity (MAQ) since last round", "Value": f"{statistics.mean(maq):+.2f}" if maq else "n/a", "Source": "Maturity Assessment Questionnaire"},
        {"Indicator": "D.4 action plans received", "Value": f"{sum(1 for x in ap if x.get('received'))} of {len(ap)}", "Source": "Action plan tracker"},
    ]


RESULTS_CHAIN = [
    ("Inputs", "JMC 2020-1 (PGAMP), NAMP, JMC 2023-1 guidelines; DBCC TWG-AM and agency WG-AMs; NARS (BTr); the portal"),
    ("Activities", "AAMP drafting with NARS data; completeness checks; D.2 technical review; letters and action plans; NAMP consolidation; capacity building"),
    ("Outputs", "AAMPs submitted and reviewed on time; signed scoring tools; D.3/D.4 letters; consolidated NAMP tables; M&E reports"),
    ("Outcomes", "Higher AAMP compliance and AM maturity; complete NARS data; maintenance and capital budgets based on AAMPs; more critical assets insured under the NIIP"),
    ("Impact", "Government assets that deliver services reliably and safely at the lowest lifecycle cost, resilient to natural hazards"),
]

OUTCOME_INDICATORS = [
    {"Indicator": "Maintenance and capital outlay budget utilization of covered agencies", "Source": "DBM budget execution reports", "Value": ""},
    {"Indicator": "Share of critical assets insured under the National Indemnity Insurance Program", "Source": "BTr / GSIS NIIP records", "Value": ""},
    {"Indicator": "COA audit findings on property, plant and equipment of covered agencies", "Source": "COA Annual Audit Reports", "Value": ""},
]
