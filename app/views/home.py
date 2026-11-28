import pandas as pd
import streamlit as st

import common
from portal import config, rubric


def render():
    s = common.state()
    common.header(f"{config.APP_NAME}", config.TAGLINE)
    st.markdown(
        f"**{config.APP_EXPANSION}.** A working prototype of the portal proposed in the Re-Entry Action Project: "
        "the agency drafts its Agency Asset Management Plan (AAMP) from its NARS data, the DBCC TWG-AM reviews it "
        "under Annex D of JMC 2023-1, approved AAMPs feed the National Asset Management Plan (NAMP), and every step "
        "feeds the PGAMP monitoring and evaluation framework.")
    st.info("Each module runs in two modes: **code only** (rules and templates, no AI) and **AI** (Claude). "
            "Run both on the same input to compare them. All data in this demo is made up; real agency files "
            "uploaded in a session stay in that session and are never stored in the code repository.")

    c = st.columns(4)
    subs = s["submissions"]
    c[0].metric("Covered agencies (demo)", len(s["agencies"]))
    c[1].metric("AAMPs received", len(subs))
    c[2].metric("Reviews completed", sum(1 for x in subs if x.get("letter")))
    c[3].metric("Cleared for implementation", sum(1 for x in subs if x.get("letter") == "D.3"))

    st.subheader("How the four modules connect")
    st.markdown("""
| Module | Who uses it | What it does | Modes |
|---|---|---|---|
| **1. AAMP drafting** | Agency WG-AM | Checks the NARS template against Annex D item 5.2.6.3, fills data-driven sections, drafts narrative | Code only / AI |
| **2. Review and assessment** | SPIB-AMD and member-agency WGs (DBM, NEDA, BTr, OP) | Completeness check (D.1), section assignment (Annex E), D.2 scoring, radar chart, D.3/D.4 letters, Annex D timelines | Code pre-screen / AI pre-screen; scores always by reviewers |
| **3. NAMP consolidation** | DBCC TWG-AM, SPIB-AMD | Aggregates assets, condition, insurance, compliance and maturity across agencies; maps them to NAMP chapters | Code tables / AI chapter drafts |
| **4. PGAMP M&E** | SPIB-AMD as Secretariat | Results chain and indicators computed from the portal's own records | Code only |
""")
    st.subheader("Demo review round")
    rows = []
    for x in subs:
        a = next(a for a in s["agencies"] if a["id"] == x["agency_id"])
        res = rubric.result(x.get("scores", {}))
        rows.append({"Agency": a["name"], "Received": x["received"],
                     "Status": ("Letter sent (" + x["letter"] + ")") if x.get("letter") else ("Under review" if x["events"].get("assigned") else "Completeness check"),
                     "Overall (%)": None if res["overall_pct"] is None else round(res["overall_pct"], 1)})
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    st.caption("Use the 'View as' menu in the sidebar to switch roles. Agencies see only their own drafting "
               "workspace and results; the review, NAMP and M&E modules are for the DBCC TWG-AM and SPIB-AMD.")
