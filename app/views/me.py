import pandas as pd
import streamlit as st

import common
from portal import consolidate, timeline
from portal.docs import markdown_to_docx, md_table


def render():
    s = common.state()
    common.header("4. PGAMP M&E", "SPIB-AMD as Secretariat · results chain and indicators from the portal's own records")
    st.subheader("Results chain")
    st.dataframe(pd.DataFrame(consolidate.RESULTS_CHAIN, columns=["Level", "Description"]), hide_index=True, width="stretch")
    st.subheader("Process indicators (computed automatically)")
    ind = consolidate.indicators(s)
    st.dataframe(pd.DataFrame(ind), hide_index=True, width="stretch")
    st.subheader("Outcome indicators (from external data)")
    out = st.data_editor(pd.DataFrame(consolidate.OUTCOME_INDICATORS), hide_index=True, width="stretch", disabled=["Indicator", "Source"])
    st.subheader("Review timeliness by submission")
    rows = []
    names = {a["id"]: a["name"] for a in s["agencies"]}
    for x in s["submissions"]:
        tr, _ = timeline.rows(x)
        for r in tr:
            rows.append({"Agency": names[x["agency_id"]], "Step": r["Step"], "Allowed": r["Allowed (working days)"],
                         "Took": r["Took (working days)"], "Status": r["Status"]})
    df = pd.DataFrame(rows)
    st.dataframe(df, hide_index=True, width="stretch")
    comp = consolidate.compliance_frame(s)
    if len(comp):
        st.subheader("Compliance by section across agencies")
        st.bar_chart(comp.groupby("Section")["Average (%)"].mean())
    md = "\n\n".join(["# PGAMP Monitoring and Evaluation Report (draft)",
                      "## Results chain", md_table([{"Level": a, "Description": b} for a, b in consolidate.RESULTS_CHAIN]),
                      "## Process indicators", md_table(ind),
                      "## Outcome indicators", md_table(out.to_dict("records")),
                      "Prepared by DBM-SPIB as DBCC TWG-AM Secretariat from portal records. Draft for TWG-AM deliberation."])
    st.download_button("Download M&E report draft (Word)", markdown_to_docx(md), "pgamp_me_report.docx")
