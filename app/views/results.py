import pandas as pd
import streamlit as st

import common
from portal import letters, rubric, store
from views.charts import radar


def render():
    s = common.state()
    aid = common.user_agency() or s["agencies"][0]["id"]
    a = store.agency(s, aid)
    common.header("My review results", a["name"])
    sub = store.submission_for(s, aid)
    if not sub:
        st.info("No AAMP has been submitted yet. Use the AAMP drafting module to prepare and submit one.")
        return
    if not sub.get("events", {}).get("signed"):
        st.info(f"Your AAMP received on {sub['received']} is still under review by the DBCC TWG-AM. "
                "Results appear here once the TWG-AM officials sign the consolidated scoring tool.")
        return
    res = rubric.result(sub["scores"])
    c = st.columns(3)
    c[0].metric("Overall average", f"{res['overall_pct']:.1f}%")
    c[1].metric("Sections below 50%", len(res["below_threshold"]))
    c[2].metric("Result", "Immediate implementation (D.3)" if res["letter"] == "D.3" else "Action plan required (D.4)")
    st.plotly_chart(radar({"Final score": sub["scores"]}), width="stretch")
    st.dataframe(pd.DataFrame(rubric.summary(sub["scores"])), hide_index=True, width="stretch")
    fr = letters.findings_rows(sub)
    if fr:
        st.subheader("Observations and recommendations")
        st.dataframe(pd.DataFrame(fr), hide_index=True, width="stretch")
    if sub.get("action_plan"):
        ap = sub["action_plan"]
        st.subheader("Action plan")
        st.write(f"Due on {ap['due']}. " + ("Received." if ap.get("received") else "Not yet received."))
        if not ap.get("received") and st.button("Mark action plan as submitted"):
            from datetime import date
            ap["received"] = date.today().isoformat()
            common.save()
            st.rerun()
