"""Claude runs prepared under a Claude subscription, saved as files (no API key).

How it works (the same approach as ActCheck): a Claude session working for the
portal owner reads the exact prompt the AI mode would send, writes the JSON
answer, and scripts/claude_batch.py checks it with the same code the AI mode
uses (quotes verified against the AAMP, numbers checked against the NARS
figures) before saving it to a run file. The portal shows a saved run as the
AI result, labeled with who prepared it and when.

Where run files live:
- data/ai_runs/        runs on made-up sample data (committed, shown online)
- data/local/ai_runs/  runs on real agency data (git-ignored); or upload the
                       run file in the portal for one session only
A run file is tied to one document by a fingerprint of its text, so it cannot
be shown against a different AAMP or NARS file.
"""
import hashlib
import json
from datetime import datetime, timezone

from .aamp_text import normalize
from .config import DATA, LOCAL

DIRS = [DATA / "ai_runs", LOCAL / "ai_runs"]
PREPARED_BY = "Claude (run in a Claude session under the portal owner's subscription; no API key)"


def text_fingerprint(text):
    return hashlib.sha1(normalize(text).encode()).hexdigest()[:16]


def nars_fingerprint(df):
    return hashlib.sha1(df.to_csv(index=False).encode()).hexdigest()[:16]


def new_run(kind, fingerprint, agency, source_name=""):
    return {"kind": kind, "fingerprint": fingerprint, "agency": agency, "source": source_name,
            "prepared_by": PREPARED_BY, "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "context": "section only" if kind == "review" else "NARS figures and template", "sections": {}}


def path_for(kind, fingerprint, local=False):
    d = DIRS[1] if local else DIRS[0]
    return d / f"{kind}_{fingerprint}.json"


def find(kind, fingerprint):
    for d in DIRS:
        p = d / f"{kind}_{fingerprint}.json"
        if p.exists():
            return json.loads(p.read_text())
    return None


def parse_upload(data):
    run = json.loads(data if isinstance(data, str) else data.decode("utf-8"))
    if run.get("kind") not in ("review", "draft") or "sections" not in run or "fingerprint" not in run:
        raise ValueError("This is not a portal run file.")
    return run


def review_results(run, aamp_text):
    """Turn a saved review run into the same structure the live AI pre-screen returns."""
    from . import review_ai
    if run["fingerprint"] != text_fingerprint(aamp_text):
        raise ValueError("This run file was made for a different AAMP text.")
    res, metas = {}, {}
    for n, sec in run["sections"].items():
        out, missing = review_ai.check(int(n), sec["requirements"], aamp_text)
        res.update(out)
        metas[int(n)] = {"observation": sec.get("overall_observation", ""), "missing": missing,
                         "seconds": None, "cost_usd": 0.0, "source": f"saved run, {run['created'][:10]}"}
    return res, metas


def draft_results(run, df):
    if run["fingerprint"] != nars_fingerprint(df):
        raise ValueError("This run file was made for a different NARS template.")
    drafts, metas = {}, {}
    for n, sec in run["sections"].items():
        drafts[int(n)] = sec["markdown"]
        metas[int(n)] = {"information_needed": sec.get("information_needed", []), "sources": sec.get("sources_used", []),
                         "seconds": None, "cost_usd": 0.0, "source": f"saved run, {run['created'][:10]}"}
    return drafts, metas
