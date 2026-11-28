"""Generate the made-up sample data in data/sample/ (no real agency data).

Run: python scripts/make_sample_data.py
"""
import json
import random
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from portal import rubric  # noqa: E402

OUT = ROOT / "data" / "sample"
REGIONS = ["NCR", "CAR", "Region I", "Region II", "Region III", "Region IV-A", "Region V", "Region VI",
           "Region VII", "Region VIII", "Region X", "Region XI", "BARMM"]
AGENCIES = {
    "SAMPLE-INFRA": ("Sample Infrastructure Agency", [("Roads", 40, 9e8), ("Bridges", 25, 4e8), ("Flood control structures", 20, 3e8), ("Buildings", 15, 6e7)]),
    "SAMPLE-HEALTH": ("Sample Health Agency", [("Hospitals", 18, 1.2e9), ("Health centers", 30, 4e7), ("Buildings", 10, 8e7), ("Land", 12, 5e7)]),
    "SAMPLE-EDUC": ("Sample Education Agency", [("School buildings", 45, 2.5e7), ("Classrooms", 30, 4e6), ("Land", 15, 3e7), ("Buildings", 10, 6e7)]),
}


def nars_rows(code, name, kinds, rng):
    rows = []
    for kind, n, base in kinds:
        for i in range(n):
            region = rng.choice(REGIONS)
            life = {"Land": None}.get(kind, rng.choice([20, 25, 30, 40, 50]))
            used = None if life is None else rng.randint(1, life + 8)
            cost = round(base * rng.uniform(0.3, 2.2), 2)
            dep = None if life is None else round(cost * min(used / life, 1) * 0.9, 2)
            insured = rng.random() < (0.55 if kind in ("Hospitals", "Buildings", "School buildings") else 0.15)
            cond = rng.choices(["Good", "Fair", "Poor"], [5, 3, 2])[0]
            r = {
                "Organization code / UACS (A.1)": f"{code}",
                "Asset account code (A.2)": {"Land": "10601010", "Roads": "10603010", "Bridges": "10603020",
                                             "Flood control structures": "10603040"}.get(kind, "10604010"),
                "Asset type (A.3)": kind,
                "Asset name (A.4)": f"{kind[:-1] if kind.endswith('s') else kind} {region} {i+1:03d}",
                "Asset description (A.5)": f"{kind} asset in {region} (sample record)",
                "Region (B.1)": region,
                "Province (B.2)": "Sample Province",
                "City / municipality (B.3)": "Sample City",
                "Owner of the asset (C.1)": name,
                "Mode of acquisition / conveyance (C.3)": rng.choice(["Constructed", "Purchased", "Donated", "Usufruct"]),
                "Acquisition cost (D.1.2)": cost,
                "Accumulated depreciation (D.1.3)": dep,
                "Net book value (D.1.4)": None if dep is None else round(cost - dep, 2),
                "Estimated useful life (years) (D.1.5)": life,
                "Number of years used (D.1.6)": used,
                "Replacement / sound value (D.2)": round(cost * rng.uniform(1.1, 1.6), 2) if rng.random() < 0.4 else None,
                "Is the property insured? (Yes/No) (E.1)": "Yes" if insured else "No",
                "Insurer (E.7)": "GSIS" if insured else "",
                "Total coverage (E.3)": round(cost * 0.8, 2) if insured else None,
                "Asset condition (Good/Fair/Poor) (F.1)": cond,
                "Structural condition (F.2)": {"Good": "Sound", "Fair": "Minor defects", "Poor": "Major defects"}[cond],
                "Average number of occupants / users (F.3)": rng.randint(50, 20000),
                "Mitigation measures (F.5)": rng.choice(["Slope protection", "Elevated foundation", "Drainage improvement", "", "", ""]),
            }
            # deliberate gaps so the completeness check has something to find
            if rng.random() < 0.08:
                r["Region (B.1)"] = ""
            if rng.random() < 0.10:
                r["Structural condition (F.2)"] = ""
            if rng.random() < 0.05:
                r["Owner of the asset (C.1)"] = ""
            rows.append(r)
    return rows


def write_csv(path, rows):
    import csv
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        for r in rows:
            w.writerow({k: ("" if v is None else v) for k, v in r.items()})


def add_wd(d, n):
    while n > 0:
        d += timedelta(days=1)
        if d.weekday() < 5:
            n -= 1
    return d


def main():
    rng = random.Random(2027)
    for code, (name, kinds) in AGENCIES.items():
        write_csv(OUT / f"nars_{code.lower()}.csv", nars_rows(code, name, kinds, rng))

    # A demo review round. Scores are made up; one agency is still under review.
    profile = {"SAMPLE-INFRA": 2.6, "SAMPLE-HEALTH": 3.9, "SAMPLE-EDUC": None}
    state = {"round": "2027-2028", "agencies": [], "submissions": []}
    for k, (code, (name, _)) in enumerate(AGENCIES.items()):
        state["agencies"].append({
            "id": code, "name": name, "pilot": True, "wg_am": code != "SAMPLE-EDUC",
            "wg_members": [{"name": "Juan dela Cruz (sample)", "position": "Director, Planning Service", "role": "WG-AM Head"},
                           {"name": "Maria Santos (sample)", "position": "Accountant III", "role": "WG-AM Member"}],
            "nars_file": f"nars_{code.lower()}.csv", "maq_previous": round(1.6 + 0.4 * k, 1), "maq_current": round(2.1 + 0.4 * k, 1),
        })
        received = date(2027, 7, 1) + timedelta(days=9 * k)
        sub = {"id": f"{code}-2027", "agency_id": code, "received": received.isoformat(), "events": {}, "scores": {}, "findings": {}, "final": {}}
        ev = sub["events"]
        ev["completeness_checked"] = add_wd(received, 5).isoformat()
        ev["assigned"] = add_wd(received, 7).isoformat()
        mean = profile[code]
        if mean is not None:
            for s, c, r in rubric.all_requirements():
                base = mean + (0.6 if s["number"] in (3, 10) else 0) - (0.9 if s["number"] in (2, 7, 8) else 0)
                sub["scores"][r["id"]] = max(0, min(5, round(rng.gauss(base, 0.9))))
            sub["final"] = {rv: True for rv in rubric.REVIEWERS}
            ev["wg_final"] = add_wd(received, 7 + 33 + 4 * k).isoformat()
            ev["signed"] = add_wd(received, 7 + 33 + 4 * k + 5).isoformat()
            ev["letter_sent"] = add_wd(received, 7 + 33 + 4 * k + 11).isoformat()
            res = rubric.result(sub["scores"])
            sub["letter"] = res["letter"]
            if res["letter"] == "D.4":
                sub["action_plan"] = {"due": add_wd(date.fromisoformat(ev["letter_sent"]), 15).isoformat(), "received": None}
        state["submissions"].append(sub)
    (OUT / "demo_state.json").write_text(json.dumps(state, indent=1))
    print("wrote", sorted(p.name for p in OUT.iterdir()))


if __name__ == "__main__":
    main()
