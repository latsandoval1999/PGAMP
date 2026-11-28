import io
import time
from datetime import date

import pandas as pd
import streamlit as st

import common
from portal import aamp_text, letters, review_ai, review_code, rubric, saved_runs, store, timeline
from portal.config import LOCAL, SAMPLE
from views.charts import radar


def _text_for(sub):
    """AAMP text: kept in the session for uploads (never in the repo); sample text for demo agencies."""
    k = f"aamp_text::{sub['id']}"
    if k in st.session_state:
        return st.session_state[k]
    if sub.get("aamp_text"):
        return sub["aamp_text"]
    p = LOCAL / f"aamp_{sub['id']}.txt"
    if p.exists():
        return p.read_text()
    if sub["agency_id"] == "SAMPLE-INFRA":
        return (SAMPLE / "sample_aamp_infra.md").read_text()
    return ""


def _can_score(sec_no):
    """Member-agency reviewers score only their Annex E sections. SPIB cannot change member-agency scores,
    but it is also DBM's working group, so in the demo it may score DBM sections."""
    r = common.role()
    owner = rubric.section(sec_no)["reviewer"]
    if r.startswith("Member-agency reviewer"):
        return common.reviewer_agency() == owner
    if r == "SPIB-AMD Secretariat":
        return owner == "DBM"
    return False


def render():
    s = common.state()
    common.header("2. Review and assessment", "DBCC TWG-AM and SPIB-AMD only · Annex D of JMC 2023-1")
    names = {a["id"]: a["name"] for a in s["agencies"]}

    with st.expander("Log a newly received AAMP", expanded=False):
        c = st.columns(3)
        aid = c[0].selectbox("Agency", list(names), format_func=names.get, key="new_aid")
        rec = c[1].date_input("Date received", date.today(), key="new_rec")
        up = c[2].file_uploader("AAMP file (PDF, Word or text)", type=["pdf", "docx", "txt", "md"], key="new_up")
        keep = st.checkbox("Also save the extracted text on this computer (data/local/, never committed)", value=False)
        if st.button("Log submission", disabled=up is None or common.role() != "SPIB-AMD Secretariat"):
            sub = store.new_submission(s, aid, rec.isoformat())
            text = aamp_text.extract_text(up, up.name)
            st.session_state[f"aamp_text::{sub['id']}"] = text
            sub["file_name"] = up.name
            if keep:
                LOCAL.mkdir(parents=True, exist_ok=True)
                (LOCAL / f"aamp_{sub['id']}.txt").write_text(text)
            common.save()
            st.session_state["rv_sid"] = sub["id"]
            st.success(f"Logged {sub['id']} ({len(text.split()):,} words extracted).")
        if common.role() != "SPIB-AMD Secretariat":
            st.caption("Only the SPIB-AMD Secretariat logs submissions.")

    subs = {x["id"]: f"{names[x['agency_id']]} · received {x['received']}" for x in s["submissions"]}
    if st.session_state.get("rv_sid") not in subs:
        st.session_state["rv_sid"] = next(iter(subs))
    sid = st.selectbox("Submission", list(subs), format_func=subs.get, key="rv_sid")
    sub = store.submission(s, sid)
    text = _text_for(sub)
    ev = sub.setdefault("events", {})

    t1, t2, t3, t4, t5 = st.tabs(["① Completeness (D.1)", "② Assignment and timeline", "③ Pre-screen: code vs AI", "④ Scoring (D.2)", "⑤ Results and letter"])

    # ---------------------------------------------------------- 1 completeness
    with t1:
        if not text:
            st.warning("No AAMP text is available for this submission in this session. Upload the file again in 'Log a newly received AAMP'.")
        else:
            rows, secs = aamp_text.completeness(text)
            st.markdown("Code pre-screen of the **Annex D.1 general checklist**. SPIB-AMD decides; flagged items need a look.")
            st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
            missing = [r["Item"] for r in rows if not r["Found"]]
            st.caption(f"{len(missing)} item(s) not found: {', '.join(missing) if missing else 'none'}")
            due = store.add_workdays(sub["received"], 7)
            st.write(f"Completeness check due by **{due.isoformat()}** (7 working days from receipt).")
            if ev.get("completeness_checked"):
                st.success(f"Marked complete on {ev['completeness_checked']}.")
            elif common.role() == "SPIB-AMD Secretariat":
                c = st.columns(2)
                if c[0].button("Mark complete", type="primary"):
                    ev["completeness_checked"] = date.today().isoformat()
                    common.save()
                    st.rerun()
                if c[1].button("Return as incomplete"):
                    ev["returned_incomplete"] = date.today().isoformat()
                    common.save()
                    st.info(f"Return within 3 working days; the agency resubmits within 10 working days (by {store.add_workdays(date.today(), 10)}).")

    # ---------------------------------------------------------- 2 assignment
    with t2:
        rows = [{"Section": f"{x['number']}.0 {x['title']}", "Scored by": x["reviewer"],
                 "Inputs from": ", ".join(k for k, v in rubric.INPUTS_FROM.items() if x["number"] in v and k != x["reviewer"]),
                 "Marked final": "Yes" if sub.get("final", {}).get(x["reviewer"]) else "No"} for x in rubric.sections()]
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
        if not ev.get("assigned") and ev.get("completeness_checked") and common.role() == "SPIB-AMD Secretariat":
            if st.button("Assign sections per Annex E and start the review clock", type="primary"):
                ev["assigned"] = date.today().isoformat()
                common.save()
                st.rerun()
        trows, total_due = timeline.rows(sub)
        st.subheader("Annex D.5 timeline")
        st.dataframe(pd.DataFrame(trows), hide_index=True, width="stretch")
        if total_due:
            st.caption(f"Whole technical review due by {total_due.isoformat()} (45 working days). Working days exclude weekends; add holidays in a full build.")

    # ---------------------------------------------------------- 3 pre-screen
    with t3:
        if not text:
            st.warning("No AAMP text available.")
        else:
            secs = aamp_text.split_sections(text)
            mode = common.mode_picker(f"rv_mode_{sid}")
            pick = st.multiselect("Sections", list(range(1, 12)), default=[x for x in range(1, 12) if _can_score(x)] if common.reviewer_agency() else list(range(1, 12)),
                                  format_func=lambda n: f"{n}.0 {rubric.section(n)['title']}", key=f"rv_secs_{sid}")
            ctx = st.radio("What the AI reads", ["Whole AAMP (sent once, then cached)", "Only the section being scored (cheaper)"],
                           horizontal=True, disabled=mode == "Code only", key=f"rv_ctx_{sid}")
            if st.button("Run pre-screen", type="primary", key=f"rv_run_{sid}"):
                if mode in ("Code only", "Both, to compare"):
                    t0 = time.time()
                    st.session_state[f"pre_code::{sid}"] = review_code.prescreen(secs)
                    st.session_state[f"pre_code_secs::{sid}"] = round(time.time() - t0, 2)
                if mode in ("AI (Claude)", "Both, to compare"):
                    res = dict(st.session_state.get(f"pre_ai::{sid}", {}))
                    metas = dict(st.session_state.get(f"pre_ai_meta::{sid}", {}))
                    prog = st.progress(0.0)
                    for i, n in enumerate(pick):
                        prog.progress(i / len(pick), f"Claude is reading Section {n}.0 …")
                        try:
                            only = secs.get(n, "") if ctx.startswith("Only") else None
                            out, obs, missing, meta = review_ai.prescreen_section(text, names[sub["agency_id"]], n, section_only_text=only)
                            res.update(out)
                            meta["observation"], meta["missing"] = obs, missing
                            metas[n] = meta
                        except Exception as e:
                            st.error(f"Section {n}.0: {e}")
                    prog.empty()
                    st.session_state[f"pre_ai::{sid}"], st.session_state[f"pre_ai_meta::{sid}"] = res, metas
                    st.session_state[f"pre_ai_src::{sid}"] = "live Claude API run"
            # Claude runs prepared under the subscription (no API key)
            def _load_run(run):
                res, m = saved_runs.review_results(run, text)
                st.session_state[f"pre_ai::{sid}"], st.session_state[f"pre_ai_meta::{sid}"] = res, m
                st.session_state[f"pre_ai_src::{sid}"] = run.get("prepared_by", "") + f", {run.get('created', '')[:10]}"
                if f"pre_code::{sid}" not in st.session_state:
                    st.session_state[f"pre_code::{sid}"] = review_code.prescreen(secs)
            saved = saved_runs.find("review", saved_runs.text_fingerprint(text))
            if saved and f"pre_ai::{sid}" not in st.session_state:
                _load_run(saved)
            with st.expander("Upload a Claude run file (AI results prepared under a Claude subscription)"):
                st.caption("For real agency AAMPs the run file is kept outside the public repository. Upload it here "
                           "together with the same AAMP; it is used for this session only.")
                rf = st.file_uploader("Run file (.json)", type=["json"], key=f"runfile_{sid}")
                if rf is not None and st.button("Load run file", key=f"loadrun_{sid}"):
                    try:
                        _load_run(saved_runs.parse_upload(rf.getvalue()))
                        st.success("Loaded.")
                    except Exception as e:
                        st.error(str(e))
            if st.session_state.get(f"pre_ai_src::{sid}"):
                st.caption("AI results shown: " + st.session_state[f"pre_ai_src::{sid}"])
            code_res = st.session_state.get(f"pre_code::{sid}", {})
            ai_res = st.session_state.get(f"pre_ai::{sid}", {})
            metas = st.session_state.get(f"pre_ai_meta::{sid}", {})
            human = sub.get("scores", {})
            if code_res or ai_res:
                # section comparison
                rows = []
                for x in rubric.sections():
                    n = x["number"]
                    ids = [r["id"] for c in x["criteria"] for r in c["requirements"]]
                    def pct(src):
                        sc = {k: src[k]["score"] for k in ids if k in src}
                        return None if not sc else round(rubric.section_pct(x, sc), 1)
                    hp = rubric.section_pct(x, {k: human[k] for k in ids if k in human}) if any(k in human for k in ids) else None
                    rows.append({"Section": n, "Title": x["title"], "Code %": pct(code_res), "AI %": pct(ai_res),
                                 "Reviewer %": None if hp is None else round(hp, 1),
                                 "AI quotes verified": (f"{sum(1 for k in ids if ai_res.get(k, {}).get('verified'))}/{sum(1 for k in ids if ai_res.get(k, {}).get('evidence'))}" if any(k in ai_res for k in ids) else ""),
                                 "AI seconds": metas.get(n, {}).get("seconds"), "AI cost (USD)": metas.get(n, {}).get("cost_usd")})
                cmp = pd.DataFrame(rows)
                st.dataframe(cmp, hide_index=True, width="stretch")
                agree = []
                for col in ("Code %", "AI %"):
                    pair = cmp[[col, "Reviewer %"]].dropna()
                    if len(pair):
                        agree.append(f"{col[:-2]} vs reviewer: mean gap {abs(pair[col] - pair['Reviewer %']).mean():.1f} points over {len(pair)} sections")
                if agree:
                    st.caption(" · ".join(agree))
                series = {}
                if code_res:
                    series["Code pre-screen"] = {k: v["score"] for k, v in code_res.items()}
                if ai_res:
                    series["AI pre-screen"] = {k: v["score"] for k, v in ai_res.items()}
                if human:
                    series["Reviewer scores"] = human
                st.plotly_chart(radar(series), width="stretch")
                n = st.selectbox("Requirement detail for section", list(range(1, 12)), format_func=lambda n: f"{n}.0 {rubric.section(n)['title']}", key=f"rv_det_{sid}")
                if metas.get(n, {}).get("observation"):
                    st.info("AI overall observation: " + metas[n]["observation"])
                det = []
                for c in rubric.section(n)["criteria"]:
                    for r in c["requirements"]:
                        cr, ar = code_res.get(r["id"], {}), ai_res.get(r["id"], {})
                        det.append({"Req": r["id"], "Requirement": r["text"], "Code": cr.get("score"), "AI": ar.get("score"),
                                    "Reviewer": human.get(r["id"]),
                                    "AI quote": ar.get("evidence", ""), "Quote found in AAMP": {True: "✓", False: "✗ not found", None: ""}.get(ar.get("verified")),
                                    "AI finding": ar.get("finding", ""), "Code finding": cr.get("finding", "")})
                st.dataframe(pd.DataFrame(det), hide_index=True, width="stretch")

    # ---------------------------------------------------------- 4 scoring
    with t4:
        st.markdown("Official scores are entered here by the member-agency working group for its Annex E sections. "
                    "Suggestions from the pre-screen can be loaded, then must be checked and edited.")
        n = st.selectbox("Section", list(range(1, 12)), format_func=lambda n: f"{n}.0 {rubric.section(n)['title']} ({rubric.section(n)['reviewer']})", key=f"sc_sec_{sid}")
        sec = rubric.section(n)
        editable = _can_score(n) and not ev.get("signed")
        if not editable:
            st.caption(f"View only: Section {n}.0 is scored by {rubric.REVIEWERS[sec['reviewer']]}" + (" and the tool is already signed." if ev.get("signed") else "."))
        code_res = st.session_state.get(f"pre_code::{sid}", {})
        ai_res = st.session_state.get(f"pre_ai::{sid}", {})
        c = st.columns(3)
        load = None
        if c[0].button("Load code suggestions", disabled=not (editable and code_res), key=f"lc_{sid}_{n}"):
            load = code_res
        if c[1].button("Load AI suggestions (verified quotes only)", disabled=not (editable and ai_res), key=f"la_{sid}_{n}"):
            load = {k: v for k, v in ai_res.items() if v.get("verified") or (not v.get("evidence") and v["score"] == 0)}
        rows = []
        for cr in sec["criteria"]:
            for r in cr["requirements"]:
                fnd = sub.setdefault("findings", {}).get(r["id"], {})
                sc = sub["scores"].get(r["id"])
                if load and r["id"] in load:
                    sc, fnd = load[r["id"]]["score"], {"finding": load[r["id"]].get("finding", ""), "recommendation": load[r["id"]].get("recommendation", "")}
                rows.append({"Req": r["id"], "Score (0-5)": sc, "Requirement": r["text"],
                             "Findings": fnd.get("finding", ""), "Recommendations": fnd.get("recommendation", "")})
        edited = st.data_editor(pd.DataFrame(rows), hide_index=True, width="stretch", disabled=not editable or ["Req", "Requirement"],
                                column_config={"Req": st.column_config.TextColumn(width="small"),
                                               "Score (0-5)": st.column_config.NumberColumn(min_value=0, max_value=5, step=1, width="small"),
                                               "Requirement": st.column_config.TextColumn(width="large"),
                                               "Findings": st.column_config.TextColumn(width="medium"),
                                               "Recommendations": st.column_config.TextColumn(width="medium")},
                                key=f"ed_{sid}_{n}_{bool(load)}")
        pct_now = rubric.section_pct(sec, {r["Req"]: int(r["Score (0-5)"]) for _, r in edited.iterrows() if pd.notna(r["Score (0-5)"])})
        st.metric("Section average", "not scored" if pct_now is None else f"{pct_now:.2f}% · {rubric.rating_label(pct_now)}")
        if editable and st.button("Save section scores", type="primary", key=f"save_{sid}_{n}"):
            for _, r in edited.iterrows():
                if pd.notna(r["Score (0-5)"]):
                    sub["scores"][r["Req"]] = int(r["Score (0-5)"])
                sub["findings"][r["Req"]] = {"finding": r["Findings"] or "", "recommendation": r["Recommendations"] or ""}
            common.save()
            st.success("Saved.")
        rv = common.reviewer_agency() or ("DBM" if common.role() == "SPIB-AMD Secretariat" else None)
        if rv and not ev.get("signed"):
            if st.button(f"Mark {rv}'s review as final and notify DBM-SPIB", key=f"fin_{sid}"):
                sub.setdefault("final", {})[rv] = True
                if all(sub["final"].get(k) for k in rubric.REVIEWERS):
                    ev["wg_final"] = date.today().isoformat()
                common.save()
                st.rerun()
        with st.expander("Import or export scores (CSV)"):
            st.caption("Columns: requirement_id, score, finding, recommendation. Use this to load scores from the Google Sheets "
                       "scoring tool, e.g. to compare the pre-screen with a review already done.")
            exp = pd.DataFrame([{"requirement_id": k, "score": v, **sub["findings"].get(k, {})} for k, v in sorted(sub["scores"].items())])
            st.download_button("Export scores", exp.to_csv(index=False), f"scores_{sid}.csv")
            imp = st.file_uploader("Import scores", type=["csv"], key=f"imp_{sid}")
            if imp is not None and st.button("Load imported scores", disabled=common.role() != "SPIB-AMD Secretariat"):
                d = pd.read_csv(imp)
                for _, r in d.iterrows():
                    if pd.notna(r.get("score")):
                        sub["scores"][str(r["requirement_id"])] = int(r["score"])
                    sub["findings"][str(r["requirement_id"])] = {"finding": str(r.get("finding", "") if pd.notna(r.get("finding")) else ""),
                                                                 "recommendation": str(r.get("recommendation", "") if pd.notna(r.get("recommendation")) else "")}
                common.save()
                st.success(f"Imported {len(d)} rows.")

    # ---------------------------------------------------------- 5 results
    with t5:
        res = rubric.result(sub["scores"])
        st.dataframe(pd.DataFrame(rubric.summary(sub["scores"])), hide_index=True, width="stretch")
        if sub["scores"]:
            st.plotly_chart(radar({"Scores": sub["scores"]}), width="stretch")
        if not res["complete"]:
            st.info("All 11 sections must be scored before the result and letter can be prepared.")
            return
        c = st.columns(3)
        c[0].metric("Overall average", f"{res['overall_pct']:.1f}%")
        c[1].metric("Sections below 50%", len(res["below_threshold"]))
        c[2].metric("Letter", res["letter"])
        st.write("All sections reached the 50% threshold: **Annex D.3**, recommended for immediate implementation."
                 if res["letter"] == "D.3" else
                 f"Sections {', '.join(map(str, res['below_threshold']))} are below 50%: **Annex D.4**, with an action plan request.")
        if common.role() == "TWG-AM official" and ev.get("wg_final") and not ev.get("signed"):
            if st.button("Sign the consolidated scoring tool", type="primary"):
                ev["signed"] = date.today().isoformat()
                common.save()
                st.rerun()
        if ev.get("signed"):
            st.success(f"Signed by TWG-AM officials on {ev['signed']}.")
        ap_due = store.add_workdays(date.today(), 15).isoformat()
        text_letter, docx_bytes = letters.build(res["letter"], names[sub["agency_id"]], letters.findings_rows(sub),
                                                submitted_on=sub["received"], action_plan_due=ap_due)
        st.download_button(f"Download draft {res['letter']} letter (Word)", docx_bytes, f"{res['letter']}_letter_{sid}.docx",
                           "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
        with st.expander("Preview letter"):
            st.markdown(text_letter)
        if common.role() == "SPIB-AMD Secretariat" and ev.get("signed") and not ev.get("letter_sent"):
            if st.button("Record letter as sent"):
                ev["letter_sent"] = date.today().isoformat()
                sub["letter"] = res["letter"]
                if res["letter"] == "D.4":
                    sub["action_plan"] = {"due": ap_due, "received": None}
                common.save()
                st.rerun()
