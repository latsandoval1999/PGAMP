import streamlit as st

import common
from portal import config, rubric


PHASES = [
    ("1", "Prepare data", "Agency WG-AM, BTr", "NARS template (Annex B) checked against the minimum fields", "Module 1", ""),
    ("2", "Draft and submit", "Agency WG-AM", "Draft the AAMP in code or AI mode, edit, approve, submit to DBM", "Module 1", ""),
    ("3", "Check completeness", "SPIB-AMD", "D.1 checklist. Incomplete AAMPs go back (return 3 days, resubmit 10)", "Module 2", "7 days"),
    ("4", "Review and score", "DBM, NEDA, BTr, OP", "Sections assigned per Annex E; code or AI pre-screen; reviewers decide every D.2 score", "Module 2", "3 + 38 days"),
    ("5", "Decide", "SPIB-AMD, TWG-AM", "Consolidate and sign; 50% or more gets a D.3 letter, below 50% a D.4 letter", "Module 2", "7 + 7 days"),
    ("6", "Consolidate and monitor", "DBCC TWG-AM, SPIB-AMD", "Approved AAMPs feed the NAMP; portal records feed the PGAMP indicators", "Modules 3 and 4", "Continuous"),
]

FLOW_CSS = """
<style>
.pg-flow {display:grid; grid-template-columns:repeat(3, minmax(0, 1fr)); gap:.75rem; margin:.4rem 0 1rem 0;}
.pg-step {background:#FFFFFF; border:1px solid #E2E8F0; border-radius:.9rem; padding:.85rem .9rem;
          box-shadow:0 1px 2px rgba(15,23,42,.04); position:relative;}
.pg-step .t {font-weight:700; font-size:.98rem; margin:.35rem 0 .15rem 0; color:#0F172A;}
.pg-step .w {font-size:.78rem; color:#1D4ED8; font-weight:600; margin-bottom:.35rem;}
.pg-step .d {font-size:.84rem; color:#475569; line-height:1.35;}
.pg-step .f {margin-top:.5rem; display:flex; gap:.3rem; flex-wrap:wrap;}
.pg-arrow {display:flex; align-items:center; color:#94A3B8; font-size:1.3rem;}
.pg-loop {font-size:.82rem; color:#92400E; background:#FEF3C7; border-radius:.6rem; padding:.45rem .7rem; display:inline-block;}
.pg-step .n2 {position:absolute; right:.8rem; top:.9rem; color:#94A3B8; font-size:1.1rem;}
@media (max-width: 1000px) { .pg-flow {grid-template-columns:repeat(2, minmax(0, 1fr));} }
@media (max-width: 640px) { .pg-flow {grid-template-columns:1fr;} }
</style>
"""


def flow_html():
    parts = []
    for i, (n, t, who, d, mod, days) in enumerate(PHASES):
        pills = f"<span class='pg-pill'>{mod}</span>" + (f"<span class='pg-pill code'>{days}</span>" if days else "")
        nxt = "<span class='n2'>&#8594;</span>" if i < len(PHASES) - 1 else ""
        parts.append(f"<div class='pg-step'>{nxt}<span class='pg-num'>{n}</span><div class='t'>{t}</div><div class='w'>{who}</div>"
                     f"<div class='d'>{d}</div><div class='f'>{pills}</div></div>")
    return FLOW_CSS + "<div class='pg-flow'>" + "".join(parts) + "</div>"


STEPS = [
    {"Step": "1. NARS data", "Who": "Agency, BTr", "Portal": "Module 1 reads the agency's Annex B template and checks the minimum fields", "Time limit": "Before drafting"},
    {"Step": "2. Draft and approve the AAMP", "Who": "Agency WG-AM, head of agency", "Portal": "Module 1 drafts sections in code or AI mode; the WG-AM edits and approves", "Time limit": "Per NAMP schedule"},
    {"Step": "3. Completeness check (D.1)", "Who": "SPIB-AMD", "Portal": "Module 2 checks the 12 sections; incomplete AAMPs go back", "Time limit": "7 working days (return 3, resubmit 10)"},
    {"Step": "4. Assign sections (Annex E)", "Who": "SPIB-AMD", "Portal": "Module 2 assigns sections to DBM, NEDA, BTr and OP and starts the clock", "Time limit": "3 working days"},
    {"Step": "5. Pre-screen and score (D.2)", "Who": "Member-agency WGs", "Portal": "Module 2 code or AI pre-screen; reviewers decide every score", "Time limit": "38 working days"},
    {"Step": "6. Consolidate and sign", "Who": "SPIB-AMD, TWG-AM", "Portal": "Module 2 radar chart and consolidated scoring tool", "Time limit": "7 working days"},
    {"Step": "7. Letter to the agency", "Who": "DBM", "Portal": "Module 2 drafts the D.3 (50% or more) or D.4 (below 50%) letter", "Time limit": "7 working days"},
    {"Step": "8. NAMP consolidation", "Who": "DBCC TWG-AM", "Portal": "Module 3 aggregates approved AAMPs into NAMP chapters", "Time limit": "Per NAMP cycle"},
    {"Step": "9. Monitoring and evaluation", "Who": "SPIB-AMD as Secretariat", "Portal": "Module 4 computes PGAMP indicators from portal records", "Time limit": "Continuous"},
]


def render():
    common.header("How it works", "The workflow, the two modes, the safeguards and who does what")
    st.subheader("Workflow")
    st.caption("One AAMP cycle, from NARS data to monitoring. Day counts are working days under Annex D.5 of JMC 2023-1.")
    st.markdown(flow_html(), unsafe_allow_html=True)
    st.markdown("<span class='pg-loop'>Loop: an incomplete AAMP returns to the agency at step 3. A D.4 letter asks the "
                "agency for an action plan, and the next AAMP cycle starts again at step 1.</span>", unsafe_allow_html=True)
    with st.expander("Step by step, with time limits", icon=":material/list:"):
        st.markdown("| Step | Who | In the portal | Time limit |\n|---|---|---|---|\n" +
                    "\n".join(f"| {r['Step']} | {r['Who']} | {r['Portal']} | {r['Time limit']} |" for r in STEPS))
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
