"""Code-only pre-screen of an AAMP against the D.2 requirements (no AI).

For each requirement it looks for the requirement's key terms in the matching
AAMP section and turns term coverage into an indicative 0-5 score. It is a
transparent, reproducible baseline: it shows *where* to look and what seems
missing, but it cannot judge quality. Scores always stay with the reviewer.
"""
import re

from . import rubric
from .aamp_text import normalize

STOP = set("""a an and or the of to in on for with by as at from its their his her this that these those is are be been
which who whom whose what when where how why than then also any all each other such into over under about between
agency agencys agency's provides provide presents present discusses discuss documents document describes describe
outlines outline includes include identifies identify defines define summarizes summarize states state shows show
lays down features considers consider illustrates illustrate demonstrates demonstrate reviews review records record
indicates indicate adequately key relevant regard regarding related same said within through e g etc ones one which
will can may should must make makes made well current existing based using use used""".split())

SYNONYMS = {
    "ams": ["asset management system", "amis", "information system"],
    "nars": ["national asset registry", "nars"],
    "los": ["level of service", "levels of service", "los"],
    "wg": ["working group", "wg am", "wg-am"],
    "maq": ["maturity assessment", "maq"],
    "niip": ["national indemnity insurance", "niip", "insurance"],
    "pgamp": ["pgamp", "philippine government asset management policy"],
    "namp": ["namp", "national asset management plan"],
    "decommissioning": ["decommission", "disposal", "dispos"],
    "risk": ["risk"],
}


def stem(w):
    for suf in ("ations", "ation", "ments", "ment", "ities", "ity", "ings", "ing", "ies", "es", "ed", "s"):
        if w.endswith(suf) and len(w) - len(suf) >= 4:
            return w[: -len(suf)]
    return w


def key_terms(req_text):
    words = re.findall(r"[a-z][a-z\-']+", req_text.lower().replace("/", " "))
    terms = []
    for w in words:
        w = w.strip("-'")
        if w in STOP or len(w) < 3:
            continue
        st = stem(w)
        if st not in terms:
            terms.append(st)
    for abbr in re.findall(r"\(([A-Za-z\-]{2,6})\)", req_text):
        a = abbr.lower().replace("-", "")
        if a in SYNONYMS and a not in terms:
            terms.append(a)
    return terms


def _found(term, text_norm):
    if term in SYNONYMS:
        return any(normalize(s) in text_norm for s in SYNONYMS[term])
    return re.search(r"\b" + re.escape(term), text_norm) is not None


def score_requirement(req_text, section_text_norm, words):
    terms = key_terms(req_text)
    if not section_text_norm or not terms:
        return 0, 0.0, [], terms
    hits = [t for t in terms if _found(t, section_text_norm)]
    cov = len(hits) / len(terms)
    # coverage -> indicative score; very short sections are capped
    if cov == 0:
        s = 0
    elif cov < 0.25:
        s = 1
    elif cov < 0.5:
        s = 2
    elif cov < 0.75:
        s = 3
    elif cov < 0.95:
        s = 4
    else:
        s = 5
    if words < 150:
        s = min(s, 2)
    elif words < 400:
        s = min(s, 3)
    missing = [t for t in terms if t not in hits]
    return s, cov, missing, terms


def prescreen(sections_text):
    """sections_text: {section number: text}. Returns {req_id: result dict}."""
    out = {}
    norm = {n: normalize(t) for n, t in sections_text.items()}
    for s, c, r in rubric.all_requirements():
        body = norm.get(s["number"], "")
        words = len(body.split())
        score, cov, missing, terms = score_requirement(r["text"], body, words)
        if not body:
            finding = f"Section {s['number']}.0 was not found in the document."
        elif missing:
            finding = f"Key terms not found in Section {s['number']}.0: {', '.join(missing[:8])}."
        else:
            finding = f"All key terms of the requirement appear in Section {s['number']}.0."
        out[r["id"]] = {"score": score, "coverage": round(cov, 2), "finding": finding,
                        "recommendation": "" if not missing else "Check whether the AAMP addresses: " + r["text"].rstrip(".") + ".",
                        "evidence": "", "verified": None, "mode": "code"}
    return out
