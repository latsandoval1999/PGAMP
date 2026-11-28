"""Annex D.5 procedure and timeline: deadlines and status for one submission."""
from datetime import date

from .config import TIMELINES
from .store import add_workdays, workdays_between

STEPS = [
    # key, label, starts from event, working days, responsible
    ("completeness_checked", "Completeness check (Annex D.1)", "received", TIMELINES["completeness_check"], "DBM-SPIB"),
    ("assigned", "Sections assigned to member-agency WGs (Annex E)", "completeness_checked", TIMELINES["assignment"], "DBM-SPIB"),
    ("wg_final", "Technical review by member-agency WGs (D.2)", "assigned", TIMELINES["wg_review"], "DBM, NEDA, BTr, OP WGs"),
    ("signed", "Consolidated tool signed by TWG-AM officials", "wg_final", TIMELINES["signoff"], "TWG-AM officials"),
    ("letter_sent", "D.3 / D.4 letter for the Chairperson's signature", "signed", TIMELINES["letter"], "DBM-SPIB"),
]


def rows(sub, today=None):
    today = today or date.today()
    ev = sub.get("events", {})
    out = []
    for key, label, start_key, days, who in STEPS:
        start = sub["received"] if start_key == "received" else ev.get(start_key)
        due = add_workdays(start, days) if start else None
        done = ev.get(key)
        if done:
            used = workdays_between(start, done) if start else None
            status = "Done on time" if used is not None and used <= days else "Done late"
        elif due:
            left = workdays_between(today, due)
            status = "Overdue" if left < 0 else f"Due in {left} working days"
        else:
            status = "Waiting for previous step"
        out.append({"Step": label, "Responsible": who, "Allowed (working days)": days,
                    "Due": due.isoformat() if due else "", "Done": done or "", "Status": status,
                    "Took (working days)": (workdays_between(start, done) if (done and start) else None)})
    total_due = add_workdays(ev["completeness_checked"], TIMELINES["review_total"]) if ev.get("completeness_checked") else None
    return out, total_due
