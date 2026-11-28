# PGAMP Portal

**A Digital Portal for AAMP Development, Review and PGAMP Monitoring and Evaluation.** *Draft the AAMP. Review it. Consolidate the NAMP. Monitor the PGAMP.*

A working prototype of the portal proposed in a Re-Entry Action Project (REAP) on the monitoring and evaluation of the Philippine Government Asset Management Policy (PGAMP). It digitizes the AAMP process that DOF-DBM-NEDA Joint Memorandum Circular (JMC) 2023-1 already prescribes, and runs each module in two modes, **code only** and **AI (Claude)**, so the results can be compared.

A prototype by Louise Antonette T. Sandoval (DBM Systems and Productivity Improvement Bureau, Asset Management Division). Not an official government website. All data in this repository is made up.

| Module | Users | What it does | Modes |
|---|---|---|---|
| **1. AAMP drafting** | Agency WG-AM | Checks the NARS template (Annex B) against the BTr minimum fields (Annex D item 5.2.6.3), fills data-driven parts of the Annex C template, drafts narrative, compares the two drafts, WG-AM head approves and submits | Code only / AI |
| **2. Review and assessment** | DBM-SPIB and member-agency WGs (DBM, NEDA, BTr, OP) | Completeness check (D.1), section assignment (Annex E), Annex D.5 timelines, D.2 scoring with section averages and rating equivalence, radar chart, 50% threshold, D.3/D.4 letter drafts | Code pre-screen / AI pre-screen with verified quotes; official scores by reviewers |
| **3. NAMP consolidation** | DBCC TWG-AM, SPIB-AMD | Assets, value, condition, insurance, compliance and maturity across agencies, mapped to NAMP 2022-2023 chapters; Excel export | Code tables / AI chapter drafts |
| **4. PGAMP M&E** | SPIB-AMD as Secretariat | Results chain, process indicators computed from portal records, outcome indicators, report draft | Code only |

## Code only versus AI

| | Code only | AI (Claude) |
|---|---|---|
| Drafting | Tables and fixed sentences from NARS figures; placeholders with the D.2 requirements as writing guides | Narrative per section from the same figures and any agency documents; placeholders for missing facts |
| Review | Key-term coverage of each D.2 requirement in the matching section, turned into an indicative 0-5 score | Suggested score, quote, finding and recommendation per requirement |
| Safeguards | Reproducible; every figure from the data | Every number checked against the data; every quote checked against the AAMP; nothing saved until a person accepts it |
| Cost | Free | Logged per run (time, tokens, USD) in *AI vs code log* |

Test finding so far: on one real AAMP (kept off this repository), the code pre-screen scored every section higher than the TWG-AM reviewers did, by about 25 points on average, though it ranked the strongest and weakest sections similarly. Key-term coverage shows where to look, not quality, which is the gap the AI mode is meant to close. Compare the AI mode on the same AAMP with an API key.

## Run it on your computer

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pytest -q                                               # offline checks, no key needed
streamlit run app/streamlit_app.py                      # opens http://localhost:8501
```

For the AI mode, paste a Claude API key in the sidebar (kept for that browser session only), or create `.streamlit/secrets.toml` from `.streamlit/secrets.toml.example`. Never commit a key.

## Deploy on Streamlit Community Cloud

1. Go to [share.streamlit.io](https://share.streamlit.io), sign in with GitHub, **Create app**.
2. Repository `latsandoval1999/PGAMP`, branch `main`, main file `app/streamlit_app.py`.
3. Under **Advanced settings → Secrets**, add `ANTHROPIC_API_KEY = "sk-ant-..."` if the AI mode should work for visitors without their own key.

## Real agency data

Agency AAMPs, NARS templates and review results are sensitive. In the portal they are uploaded during a session and kept in that session; the optional local copy goes to `data/local/`, which is git-ignored, as are all PDF and Word files. Do not commit real agency files to this public repository.

## Renaming the portal

The display name and subtitle live in `portal/config.py` (`APP_NAME`, `APP_EXPANSION`), or can be set as Streamlit secrets with the same names.

## Repository layout

```
app/streamlit_app.py      entry point, sidebar, role-based navigation
app/views/                one file per page
portal/rubric.py          Annex D.2 scoring rules (criteria averages, section %, bands, 50% threshold)
portal/nars.py            Annex B NARS template reading and Annex D 5.2.6.3 minimum-field check
portal/aamp_text.py       PDF/Word text extraction, section splitting, D.1 completeness, quote checks
portal/review_code.py     code-only pre-screen
portal/review_ai.py       AI pre-screen (structured output, cached document, quote verification)
portal/drafting.py        code-only and AI drafting, number checks
portal/letters.py         Annex D.3 / D.4 letter drafts (Word)
portal/timeline.py        Annex D.5 working-day deadlines
portal/consolidate.py     NAMP tables and M&E indicators
portal/llm.py             Claude API wrapper and run log
data/rubric_d2.json       the 11 sections, 51 criteria and 109 scored requirements of Annex D.2
data/aamp_template.json   Annex C section and subsection outline
data/sample/              made-up NARS templates, a made-up AAMP and a demo review round
scripts/make_sample_data.py  regenerates the sample data
tests/                    offline tests (the AI paths run against a fake client)
```

## Sources

DOF-DBM-NEDA JMC 2020-1 (PGAMP), JMC 2022-1 (NAMP 2022-2023), JMC 2023-1 and its Annexes A to E (NARS manual and template, AAMP template, AAMP review guidelines and scoring tool, roles of the DBCC TWG-AM).
