import time
from datetime import date

import pandas as pd
import streamlit as st

import common
from portal import aamp_text, drafting, nars, review_code, rubric, saved_runs, store
from portal.config import SAMPLE
from portal.docs import markdown_to_docx


def _key(aid, name):
    return f"draft::{aid}::{name}"


def _indicative_pct(n, md):
    """Score a draft section with the code pre-screen (Module 2) for a like-for-like quality signal."""
    import re
    body = re.sub(r"^>.*$", "", md, flags=re.M)              # writing guides are not content
    body = re.sub(r"\[WG-AM TO [^\]]*\]", "", body)
    res = review_code.prescreen({n: body})
    scores = {k: v["score"] for k, v in res.items() if k.startswith(f"{n}.")}
    return rubric.section_pct(rubric.section(n), scores) or 0.0


def render():
    s = common.state()
    common.header("1. AAMP drafting", "Agency WG-AM workspace · Annex B NARS template → Annex C AAMP template")
    if common.role_info()["agency"]:
        aid = common.user_agency() or s["agencies"][0]["id"]
    else:
        names = {a["id"]: a["name"] for a in s["agencies"]}
        aid = st.selectbox("Agency (SPIB-AMD can open any agency's workspace in the demo)", list(names), format_func=names.get)
    a = store.agency(s, aid)
    ss = st.session_state

    t1, t2, t3, t4 = st.tabs(["① NARS data", "② Draft", "③ Compare code vs AI", "④ Edit, approve, submit"])

    # ------------------------------------------------------------- 1 NARS
    with t1:
        st.markdown("Upload the agency's accomplished **NARS template (Annex B)** as CSV or Excel, or use the made-up sample. "
                    "The portal checks it against the minimum information the BTr uses in its review (Annex D item 5.2.6.3).")
        c = st.columns([2, 1])
        up = c[0].file_uploader("NARS template", type=["csv", "xlsx", "xls"], key=f"nars_up_{aid}")
        c[1].download_button("Blank template (CSV)", nars.template_csv(), "nars_template_annex_b.csv", "text/csv")
        if up is not None:
            ss[_key(aid, "nars")] = nars.read(up, up.name)
            ss[_key(aid, "nars_name")] = up.name
        elif _key(aid, "nars") not in ss and a.get("nars_file") and (SAMPLE / a["nars_file"]).exists():
            ss[_key(aid, "nars")] = nars.read(SAMPLE / a["nars_file"])
            ss[_key(aid, "nars_name")] = a["nars_file"] + " (sample)"
        df = ss.get(_key(aid, "nars"))
        if df is None:
            st.stop()
        st.caption(f"Loaded: {ss.get(_key(aid, 'nars_name'))} · {len(df)} assets")
        rows, gaps = nars.check_minimum(df)
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
        if len(gaps):
            with st.expander(f"{len(gaps)} assets with missing minimum fields (to complete before submitting to the BTr)"):
                st.dataframe(gaps, hide_index=True, width="stretch")
                st.download_button("Download gap list", gaps.to_csv(index=False), f"nars_gaps_{aid}.csv")
        f = nars.facts(df, a["name"])
        m = st.columns(4)
        m[0].metric("Assets", f["asset_count"])
        m[1].metric("Reported value", f"PHP {f['total_value_php']/1e9:,.2f} B")
        m[2].metric("In poor condition", f"{f.get('poor_condition_pct', 0)}%")
        m[3].metric("Insured", f"{f.get('insured_pct', 0)}%")
        with st.expander("Inventory data"):
            st.dataframe(df, width="stretch")
        st.markdown("**Agency documents for the AI (optional):** strategic plan, budget proposal, risk register, MAQ results.")
        docs_up = st.file_uploader("Agency documents", type=["pdf", "docx", "txt", "md"], accept_multiple_files=True, key=f"docs_{aid}")
        docs = {}
        for d in docs_up or []:
            docs[d.name] = aamp_text.extract_text(d, d.name)[:200000]
        ss[_key(aid, "docs")] = docs
        if docs:
            st.caption(f"{len(docs)} document(s) will be given to the AI as context; code-only mode does not read them.")

    df = ss.get(_key(aid, "nars"))
    docs = ss.get(_key(aid, "docs"), {})
    f = nars.facts(df, a["name"])

    # ------------------------------------------------------------- 2 Draft
    with t2:
        mode = common.mode_picker(f"draft_mode_{aid}")
        period = st.text_input("AAMP period", "2027-2028", key=f"period_{aid}")
        secs = st.multiselect("Sections for the AI to draft", list(range(1, 12)), default=list(range(1, 12)),
                              format_func=lambda n: f"{n}.0 {drafting.template_section(n)['title']}",
                              disabled=mode == "Code only", key=f"aisecs_{aid}")
        if st.button("Generate draft", type="primary", key=f"gen_{aid}"):
            if mode in ("Code only", "Both, to compare"):
                t0 = time.time()
                code_md, _ = drafting.draft_code(df, a["name"], period)
                ss[_key(aid, "code")] = code_md
                ss[_key(aid, "code_secs")] = round(time.time() - t0, 2)
            if mode in ("AI (Claude)", "Both, to compare"):
                code_md = ss.get(_key(aid, "code")) or drafting.draft_code(df, a["name"], period)[0]
                ai, metas = dict(ss.get(_key(aid, "ai"), {})), dict(ss.get(_key(aid, "ai_meta"), {}))
                prog = st.progress(0.0, "Drafting with Claude…")
                for i, n in enumerate(secs):
                    prog.progress(i / len(secs), f"Drafting Section {n}.0 …")
                    try:
                        parsed, meta = drafting.draft_ai_section(n, a["name"], f, docs, code_md.get(n, ""))
                        tables = "\n\n".join(l for l in code_md.get(n, "").split("\n\n") if l.startswith("|"))
                        ai[n] = parsed.markdown + (("\n\n**Tables computed from the NARS template:**\n\n" + tables) if tables else "")
                        meta["information_needed"] = parsed.information_needed
                        meta["sources"] = parsed.sources_used
                        metas[n] = meta
                    except Exception as e:  # keep going with the other sections
                        st.error(f"Section {n}.0: {e}")
                prog.empty()
                ss[_key(aid, "ai")], ss[_key(aid, "ai_meta")] = ai, metas
                ss[_key(aid, "ai_src")] = "live Claude API run"
        saved = saved_runs.find("draft", saved_runs.nars_fingerprint(df))
        def _load_run(run):
            d, m = saved_runs.draft_results(run, df)
            ss[_key(aid, "ai")], ss[_key(aid, "ai_meta")] = d, m
            ss[_key(aid, "ai_src")] = run.get("prepared_by", "") + f", {run.get('created', '')[:10]}"
            if _key(aid, "code") not in ss:
                ss[_key(aid, "code")], _ = drafting.draft_code(df, a["name"], period)
                ss[_key(aid, "code_secs")] = 0.1
        if saved and _key(aid, "ai") not in ss:
            _load_run(saved)
        with st.expander("Upload a Claude run file (AI drafts prepared under a Claude subscription)"):
            rf = st.file_uploader("Run file (.json)", type=["json"], key=f"drun_{aid}")
            if rf is not None and st.button("Load run file", key=f"dload_{aid}"):
                try:
                    _load_run(saved_runs.parse_upload(rf.getvalue()))
                    st.success("Loaded.")
                except Exception as e:
                    st.error(str(e))
        if ss.get(_key(aid, "ai_src")):
            st.caption("AI drafts shown: " + ss[_key(aid, "ai_src")])
        code_md, ai = ss.get(_key(aid, "code"), {}), ss.get(_key(aid, "ai"), {})
        if code_md or ai:
            which = st.radio("Show", [x for x, v in (("Code-only draft", code_md), ("AI draft", ai)) if v], horizontal=True, key=f"show_{aid}")
            src = code_md if which == "Code-only draft" else ai
            for n, md in src.items():
                with st.expander(f"{n}.0 {drafting.template_section(n)['title']}", expanded=n == 4):
                    if which == "AI draft":
                        st.markdown(common.ai_badge())
                        need = ss.get(_key(aid, "ai_meta"), {}).get(n, {}).get("information_needed")
                        if need:
                            st.caption("Information the WG-AM must supply: " + "; ".join(need))
                    st.markdown(md)

    # ------------------------------------------------------------- 3 Compare
    with t3:
        code_md, ai, metas = ss.get(_key(aid, "code"), {}), ss.get(_key(aid, "ai"), {}), ss.get(_key(aid, "ai_meta"), {})
        if not code_md:
            st.info("Generate a draft first (tab ②). Choose 'Both, to compare' to fill both columns.")
        else:
            rows = []
            for n in range(1, 12):
                r = {"Section": n}
                if n in code_md:
                    mc = drafting.section_metrics(code_md[n], f, docs)
                    r.update({"Code words": mc["Words"], "Code placeholders": mc["Placeholders"],
                              "Code indicative D.2 %": round(_indicative_pct(n, code_md[n]), 1)})
                if n in ai:
                    ma = drafting.section_metrics(ai[n], f, docs, code_md.get(n, ""))
                    r.update({"AI words": ma["Words"], "AI placeholders": ma["Placeholders"],
                              "AI unsupported numbers": ma["Unsupported numbers"],
                              "AI indicative D.2 %": round(_indicative_pct(n, ai[n]), 1),
                              "AI seconds": metas.get(n, {}).get("seconds"), "AI cost (USD)": metas.get(n, {}).get("cost_usd")})
                rows.append(r)
            st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
            st.caption("Indicative D.2 % applies the Module 2 code pre-screen to each draft: it measures coverage of the "
                       "requirements' key terms, not quality. Placeholders count the gaps left for the WG-AM. "
                       f"Code-only drafting took {ss.get(_key(aid, 'code_secs'), 0)} seconds for all sections at no cost.")
            n = st.selectbox("Side by side", list(range(1, 12)), format_func=lambda n: f"{n}.0 {drafting.template_section(n)['title']}", key=f"cmp_{aid}")
            c1, c2 = st.columns(2)
            c1.markdown("#### Code only")
            c1.markdown(code_md.get(n, "_Not drafted._"))
            c2.markdown("#### AI (Claude)")
            if n in ai:
                bad = drafting.unsupported_numbers(ai[n], f, docs, code_md.get(n, ""))
                if bad:
                    c2.warning("Numbers not found in the NARS figures or documents: " + ", ".join(bad))
                c2.markdown(ai[n])
            else:
                c2.markdown("_Not drafted with AI._")

    # ------------------------------------------------------------- 4 Edit / approve / submit
    with t4:
        code_md, ai = ss.get(_key(aid, "code"), {}), ss.get(_key(aid, "ai"), {})
        if not (code_md or ai):
            st.info("Generate a draft first.")
            return
        base = st.radio("Start each section from", ["AI draft where available", "Code-only draft"], horizontal=True, key=f"base_{aid}")
        final = ss.setdefault(_key(aid, "final"), {})
        for n in range(1, 12):
            start = ai.get(n) if (base.startswith("AI") and n in ai) else code_md.get(n, f"## {n}.0 {drafting.template_section(n)['title']}\n\n")
            with st.expander(f"{n}.0 {drafting.template_section(n)['title']}"):
                txt = st.text_area("Section text (Markdown)", final.get(n, start), height=300, key=f"edit_{aid}_{n}_{base[:2]}")
                final[n] = txt
                if base.startswith("AI") and n in ai and txt.strip() == ai[n].strip():
                    st.markdown(common.ai_badge())
                left = txt.count("[WG-AM TO")
                if left:
                    st.caption(f"{left} placeholder(s) still to fill.")
        full = "\n\n".join(final[n] for n in range(1, 12) if n in final)
        unedited_ai = [n for n in range(1, 12) if n in ai and final.get(n, "").strip() == ai[n].strip()]
        remaining = full.count("[WG-AM TO")
        st.divider()
        c = st.columns(3)
        c[0].metric("Placeholders left", remaining)
        c[1].metric("AI sections not yet edited", len(unedited_ai))
        d1, _ = aamp_text.completeness(full)
        c[2].metric("D.1 items found", f"{sum(r['Found'] for r in d1)} of {len(d1)}")
        st.download_button("Download AAMP draft (Word)", markdown_to_docx(full, title=f"{a['name']} Agency Asset Management Plan"),
                           f"AAMP_{aid}.docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
        head = common.role() in ("Agency WG-AM head", "SPIB-AMD Secretariat")
        ok = st.checkbox("I approve this AAMP for submission (WG-AM head)", disabled=not head, key=f"appr_{aid}")
        if not head:
            st.caption("Only the WG-AM head can approve and submit (Annex D item 1.2.1).")
        if st.button("Submit to the DBCC TWG-AM through DBM", disabled=not (ok and head), key=f"sub_{aid}"):
            sub = store.new_submission(s, aid, date.today().isoformat())
            sub["aamp_text"] = full
            sub["source"] = "drafted in portal"
            common.save()
            st.success(f"Submitted as {sub['id']}. During the pilot, also email the signed AAMP to DBM-CRD (Annex D item 4.1.1).")
