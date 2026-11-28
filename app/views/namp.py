import io
import json
from typing import List

import pandas as pd
import streamlit as st
from pydantic import BaseModel, Field

import common
from portal import consolidate, drafting, llm
from portal.docs import md_table


class ChapterDraft(BaseModel):
    markdown: str = Field(description="Chapter summary in Markdown, 200 to 500 words, citing agencies in brackets")
    information_needed: List[str]


def render():
    s = common.state()
    common.header("3. NAMP consolidation", "DBCC TWG-AM · aggregates reviewed AAMPs and NARS data into NAMP chapters")
    only_reviewed = st.toggle("Only agencies whose AAMP review is complete", value=False)
    ags = s["agencies"]
    if only_reviewed:
        done = {x["agency_id"] for x in s["submissions"] if x.get("letter")}
        s = {**s, "agencies": [a for a in ags if a["id"] in done]}
    nf = consolidate.nars_frame(s)
    if nf.empty:
        st.info("No NARS data for the selected agencies.")
        return
    c = st.columns(4)
    c[0].metric("Agencies", nf["agency"].nunique())
    c[1].metric("Critical assets", len(nf))
    c[2].metric("Reported value", f"PHP {nf['value_php'].sum()/1e9:,.1f} B")
    ins = nf["insured"].astype(str).str.lower().str.startswith("y") if "insured" in nf else pd.Series(False, index=nf.index)
    c[3].metric("Uninsured value", f"PHP {nf.loc[~ins, 'value_php'].sum()/1e9:,.1f} B")

    t1, t2, t3, t4 = st.tabs(["Assets", "Compliance and maturity", "NAMP chapter tables", "AI chapter drafts"])
    with t1:
        st.markdown("**Assets by type and agency**")
        st.bar_chart(nf.pivot_table(index="asset_type", columns="agency", values="asset_name", aggfunc="count").fillna(0))
        st.markdown("**Assets by region**")
        st.bar_chart(nf.pivot_table(index="region", columns="agency", values="asset_name", aggfunc="count").fillna(0))
        st.markdown("**Condition**")
        cond = nf.pivot_table(index="agency", columns="asset_condition", values="asset_name", aggfunc="count").fillna(0)
        st.dataframe(cond, width="stretch")
    with t2:
        comp = consolidate.compliance_frame(s)
        if comp.empty:
            st.info("No scored AAMPs yet.")
        else:
            piv = comp.pivot_table(index="Agency", columns="Section", values="Average (%)")
            st.dataframe(piv.style.background_gradient(cmap="RdYlGn", vmin=0, vmax=100).format("{:.0f}"), width="stretch")
            st.caption("Section averages from the D.2 scoring tool. Below 50% fails the threshold.")
        st.dataframe(pd.DataFrame([{"Agency": a["name"], "WG-AM created": a.get("wg_am"), "MAQ previous": a.get("maq_previous"),
                                    "MAQ current": a.get("maq_current")} for a in s["agencies"]]), hide_index=True, width="stretch")
    tables = {}
    with t3:
        by_agency = nf.groupby("agency").agg(Assets=("asset_name", "count"), Value_PHP=("value_php", "sum")).reset_index()
        tables["Assets and value by agency (Ch. 10)"] = by_agency
        tables["Assets by type (Ch. 5, 10)"] = nf.groupby("asset_type").agg(Assets=("asset_name", "count"), Value_PHP=("value_php", "sum")).reset_index()
        tables["Insurance by agency (Ch. 8)"] = nf.assign(insured=ins).groupby("agency").agg(Insured=("insured", "sum"), Assets=("asset_name", "count")).reset_index()
        tables["Poor-condition assets by agency (Ch. 9)"] = nf.assign(poor=nf["asset_condition"].astype(str).str.title().eq("Poor")).groupby("agency").agg(Poor=("poor", "sum"), Assets=("asset_name", "count")).reset_index()
        st.dataframe(pd.DataFrame(consolidate.NAMP_CHAPTERS, columns=["NAMP chapter", "Fed by", "Portal data"]), hide_index=True, width="stretch")
        for k, v in tables.items():
            st.markdown(f"**{k}**")
            st.dataframe(v, hide_index=True, width="stretch")
        buf = io.BytesIO()
        with pd.ExcelWriter(buf, engine="openpyxl") as xw:
            for k, v in tables.items():
                v.to_excel(xw, sheet_name=k[:31].replace("/", "-"), index=False)
        st.download_button("Download NAMP tables (Excel)", buf.getvalue(), "namp_tables.xlsx")
    with t4:
        st.markdown("Claude drafts a short chapter summary from the consolidated tables only. The TWG-AM WG deliberates, "
                    "edits and decides on priorities; approval and issuance through a JMC stay outside the portal.")
        if not common.ai_on():
            st.info("AI is off. Code-only mode gives the tables in the previous tab.")
            return
        ch = st.selectbox("Chapter", [c[0] for c in consolidate.NAMP_CHAPTERS[1:]])
        if st.button("Draft chapter summary", type="primary"):
            facts = {k: v.to_dict("records") for k, v in tables.items()}
            facts["compliance"] = consolidate.compliance_frame(s).to_dict("records")
            content = [{"type": "text", "text": "<consolidated_data>\n" + json.dumps(facts, default=str) + "\n</consolidated_data>", "cache_control": {"type": "ephemeral"}},
                       {"type": "text", "text": f"Draft a summary for NAMP chapter '{ch}' from the consolidated data. Use only these figures."}]
            system = ("You help the DBM-SPIB Secretariat of the DBCC TWG-AM draft the National Asset Management Plan (NAMP) of the "
                      "Philippines from consolidated Agency Asset Management Plans. Use only the data given; never invent figures. "
                      "Mark missing information as [TWG-AM TO SUPPLY: ...]. Formal government English. This is a draft for deliberation.")
            try:
                parsed, meta = llm.parse("namp_chapter", system, content, ChapterDraft)
                st.markdown(common.ai_badge())
                bad = drafting.unsupported_numbers(parsed.markdown, facts)
                if bad:
                    st.warning("Numbers not found in the consolidated data: " + ", ".join(bad))
                st.markdown(parsed.markdown)
                st.caption(f"{meta['seconds']} s · USD {meta['cost_usd']}")
            except Exception as e:
                st.error(str(e))
