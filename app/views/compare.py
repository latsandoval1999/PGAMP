import pandas as pd
import streamlit as st

import common
from portal import llm


def render():
    common.header("AI vs code log", "Every AI run, with time and cost, to compare against the code-only mode")
    st.markdown("""
**What to compare**

| Measure | Code only | AI (Claude) |
|---|---|---|
| Time | Seconds for the whole AAMP | Shown per section below |
| Cost | Free | Shown per section below (USD, Claude API list prices) |
| Drafting coverage | Data sections filled, narrative left as placeholders | Narrative drafted; placeholders where data is missing |
| Accuracy safeguards | Figures come straight from the NARS template | Unsupported numbers flagged; quotes verified against the AAMP |
| Review agreement | Keyword coverage, tends to over-score long sections | Reads like a reviewer; compare with the official scores in the Review module |

The section-level comparison for a submission is in **Review → ③ Pre-screen** and **Drafting → ③ Compare**.
""")
    log = llm.read_log()
    if not log:
        st.info("No AI runs yet on this server.")
        return
    df = pd.DataFrame(log)
    c = st.columns(3)
    c[0].metric("AI runs", len(df))
    c[1].metric("Total cost (USD)", f"{df['cost_usd'].sum():.2f}")
    c[2].metric("Median seconds per run", f"{df['seconds'].median():.0f}")
    st.dataframe(df.sort_values("time", ascending=False), hide_index=True, width="stretch")
    st.download_button("Download log (CSV)", df.to_csv(index=False), "ai_runs.csv")
