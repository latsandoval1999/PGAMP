"""Portal state: agencies, submissions, review scores, timelines.

Prototype storage is one JSON file in data/local/ (git-ignored), seeded from
the made-up demo round in data/sample/demo_state.json. On Streamlit Community
Cloud the file resets when the app restarts; a real deployment would use the
DBM database chosen with ICTSS.
"""
import json
from datetime import date, timedelta

from .config import LOCAL, SAMPLE

STATE = LOCAL / "state.json"


def load():
    if STATE.exists():
        return json.loads(STATE.read_text())
    return json.loads((SAMPLE / "demo_state.json").read_text())


def save(state):
    LOCAL.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(state, indent=1, default=str))


def reset():
    if STATE.exists():
        STATE.unlink()


def agency(state, aid):
    return next((a for a in state["agencies"] if a["id"] == aid), None)


def submission(state, sid):
    return next((s for s in state["submissions"] if s["id"] == sid), None)


def submission_for(state, aid):
    subs = [s for s in state["submissions"] if s["agency_id"] == aid]
    return subs[-1] if subs else None


def new_submission(state, aid, received=None):
    received = received or date.today().isoformat()
    sid = f"{aid}-{received[:4]}"
    n = 1
    while submission(state, sid):
        n += 1
        sid = f"{aid}-{received[:4]}-{n}"
    sub = {"id": sid, "agency_id": aid, "received": received, "events": {}, "scores": {}, "findings": {}, "final": {}}
    state["submissions"].append(sub)
    return sub


# ------------------------------------------------------------ working days
def add_workdays(d, n, holidays=()):
    d = date.fromisoformat(d) if isinstance(d, str) else d
    hol = {date.fromisoformat(h) if isinstance(h, str) else h for h in holidays}
    while n > 0:
        d += timedelta(days=1)
        if d.weekday() < 5 and d not in hol:
            n -= 1
    return d


def workdays_between(a, b, holidays=()):
    a = date.fromisoformat(a) if isinstance(a, str) else a
    b = date.fromisoformat(b) if isinstance(b, str) else b
    hol = {date.fromisoformat(h) if isinstance(h, str) else h for h in holidays}
    sign = 1 if b >= a else -1
    lo, hi = (a, b) if b >= a else (b, a)
    n = 0
    d = lo
    while d < hi:
        d += timedelta(days=1)
        if d.weekday() < 5 and d not in hol:
            n += 1
    return sign * n
