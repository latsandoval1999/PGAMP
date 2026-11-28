import streamlit as st

import common
from portal import config, rubric


def render():
    common.header("How it works", "Roles, modes and safeguards")
    st.subheader("Two modes in every module")
    st.markdown("""
- **Code only** uses fixed rules and the official templates: the Annex B NARS fields, the Annex C AAMP outline,
  the Annex D.2 requirements and scoring rules, and the Annex D timelines. It is reproducible, free, and works
  without internet access to an AI service. It cannot judge the quality of writing.
- **AI (Claude)** drafts narrative text and suggests review scores with quotes from the AAMP. It reads like a
  person, but it can be wrong, so code checks every number it writes and every quote it gives.
- **Both, to compare** runs the two side by side and records time, cost and quality measures in the
  *AI vs code log*, so the pilot can show what AI adds and at what cost.
""")
    st.subheader("Safeguards")
    st.markdown("""
- Scores, findings and approvals stay with named officers. AI suggestions are never saved as scores until a reviewer accepts them.
- AI quotes are checked against the AAMP text; unverified quotes are flagged and their scores are not pre-filled.
- Numbers in AI drafts are checked against the NARS figures and agency documents; unsupported numbers are listed for the WG-AM.
- AI text is labeled as an AI draft until a person edits it.
- The portal reads the agency's NARS template; NARS stays the BTr's authoritative registry (JMC 2023-1 item 4.2.3).
- During the pilot, agencies still email the AAMP to DBM-CRD as Annex D item 4.1.1 requires; the portal runs in parallel.
- Real agency files uploaded in a session are kept only in that session (and in `data/local/` when run on a DBM computer), never in the code repository.
""")
    st.subheader("Who reviews what (Annex E)")
    rows = [{"Section": f"{s['number']}.0 {s['title']}", "Scored by": rubric.REVIEWERS[s["reviewer"]],
             "Inputs from": ", ".join(k for k, v in rubric.INPUTS_FROM.items() if s["number"] in v and k != s["reviewer"])}
            for s in rubric.sections()]
    st.dataframe(rows, hide_index=True, width="stretch")
    st.subheader("Roles in this prototype")
    st.dataframe([{"Role": r, "Sees": ", ".join(v["pages"])} for r, v in common.ROLES.items()], hide_index=True, width="stretch")
    st.subheader("Rating scale (Annex D.2)")
    st.dataframe(rubric.load()["rating_scale"], hide_index=True, width="stretch")
    st.caption(config.OWNER_NOTE)
