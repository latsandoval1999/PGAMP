import pandas as pd
import streamlit as st

import common
from portal import config, rubric

MODULES = [
    ("drafting", "AAMP drafting", "Agency WG-AM",
     "Check NARS data and draft the AAMP.",
     [("Code", "code"), ("AI", "ai")]),
    ("review", "Review and assessment", "SPIB-AMD and member WGs",
     "Check, assign, score and send the D.3 or D.4 letter.",
     [("Code pre-screen", "code"), ("AI pre-screen", "ai")]),
    ("namp", "NAMP consolidation", "DBCC TWG-AM",
     "Roll approved AAMPs up into the NAMP.",
     [("Code tables", "code"), ("AI chapters", "ai")]),
    ("me", "PGAMP M&E", "SPIB-AMD",
     "Track PGAMP indicators from portal records.",
     [("Code", "code")]),
]

NEXT = {
    "agency": ("drafting", "Start your AAMP draft", "Upload your NARS template and generate a draft."),
    "SPIB-AMD Secretariat": ("review", "Open the review round", "Log submissions, check completeness and assign sections."),
    "reviewer": ("review", "Score your sections", "Open the AAMP, run the pre-screen and score your assigned sections."),
    "TWG-AM official": ("namp", "See the consolidated picture", "Review the NAMP tables and the M&E indicators."),
}


def render():
    s = common.state()
    st.markdown(f"<div class='pg-hero'><h2>{config.APP_NAME}</h2><p>{config.APP_EXPANSION}. A working prototype for "
                "the Re-Entry Action Project: agencies draft their AAMP from NARS data, the DBCC TWG-AM reviews it under "
                "Annex D of JMC 2023-1, approved AAMPs feed the NAMP, and every step feeds PGAMP monitoring and evaluation."
                "</p></div>", unsafe_allow_html=True)

    info = common.role_info()
    key = "agency" if info["agency"] else ("reviewer" if common.reviewer_agency() else common.role())
    page, title, body = NEXT.get(key, NEXT["SPIB-AMD Secretariat"])
    with st.container(border=True):
        c = st.columns([3, 1], vertical_alignment="center")
        c[0].markdown(f"**Your next step as {common.role()}:** {title}. {body}")
        with c[1]:
            common.link(page, title, icon=":material/arrow_forward:")

    subs = s["submissions"]
    m = st.columns(4)
    m[0].metric("Covered agencies (demo)", len(s["agencies"]))
    m[1].metric("AAMPs received", len(subs))
    m[2].metric("Reviews completed", sum(1 for x in subs if x.get("letter")))
    m[3].metric("Cleared for implementation", sum(1 for x in subs if x.get("letter") == "D.3"))

    st.subheader("Four modules, one flow")
    cols = st.columns(4)
    for i, (k, t, who, desc, pills) in enumerate(MODULES):
        with cols[i]:
            common.card(t, f"<b>{who}</b><br>{desc}", pills, num=i + 1)
            common.link(k, "Open", icon=":material/open_in_new:")
    st.caption("Every module runs in two modes, code only and AI (Claude), so the pilot can compare them. "
               "See How it works for the full workflow.")

    st.subheader("Demo review round")
    rows = []
    for x in subs:
        a = next(a for a in s["agencies"] if a["id"] == x["agency_id"])
        res = rubric.result(x.get("scores", {}))
        rows.append({"Agency": a["name"], "Received": x["received"],
                     "Status": ("Letter sent (" + x["letter"] + ")") if x.get("letter") else ("Under review" if x["events"].get("assigned") else "Completeness check"),
                     "Overall (%)": None if res["overall_pct"] is None else round(res["overall_pct"], 1)})
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch",
                 column_config={"Overall (%)": st.column_config.ProgressColumn("Overall (%)", min_value=0, max_value=100, format="%.1f")})
    st.caption("All data in this demo is made up. Switch roles with 'View as' in the sidebar. Real agency files "
               "uploaded in a session stay in that session and are never stored in the code repository.")
