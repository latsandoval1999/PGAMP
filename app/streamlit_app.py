"""Entry point: streamlit run app/streamlit_app.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import streamlit as st  # noqa: E402

from portal import config, store  # noqa: E402

st.set_page_config(page_title=config.APP_NAME, page_icon=":material/account_balance:", layout="wide")

import common  # noqa: E402
from views import about, compare, drafting, home, me, namp, results, review  # noqa: E402

state = common.state()
common.style()

with st.sidebar:
    st.markdown(f"<div class='pg-side-title'>{config.APP_NAME}</div><div class='pg-side-sub'>{config.APP_EXPANSION}</div>",
                unsafe_allow_html=True)
    st.write("")
    st.selectbox("View as (demo, no password)", list(common.ROLES), index=2, key="role",
                 help="Each role sees only the modules it may use (see How it works).")
    if common.role_info()["agency"]:
        names = {a["id"]: a["name"] for a in state["agencies"]}
        st.selectbox("Your agency", list(names), format_func=names.get, key="user_agency")
    st.caption(":material/smart_toy: Live AI on" if common.ai_on() else ":material/smart_toy: AI results from saved Claude runs")
    with st.expander("AI settings", icon=":material/tune:"):
        st.selectbox("Claude model", list(config.MODELS), format_func=config.MODELS.get, key="model")
        st.text_input("Claude API key (this browser session only)", type="password", key="user_api_key",
                      help="Optional. Without a key, modules run in code-only mode and AI results come from saved "
                           "Claude runs prepared under the owner's subscription.")
    if st.button("Reset demo data", icon=":material/restart_alt:", help="Restore the made-up demo review round"):
        store.reset()
        st.session_state.pop("portal", None)
        st.rerun()
    st.caption(config.OWNER_NOTE)

PAGES = {
    "home": st.Page(home.render, title="Overview", icon=":material/home:", url_path="overview", default=True),
    "drafting": st.Page(drafting.render, title="AAMP drafting", icon=":material/edit_document:", url_path="drafting"),
    "results": st.Page(results.render, title="My review results", icon=":material/inbox:", url_path="results"),
    "review": st.Page(review.render, title="Review and assessment", icon=":material/fact_check:", url_path="review"),
    "namp": st.Page(namp.render, title="NAMP consolidation", icon=":material/stacks:", url_path="namp"),
    "me": st.Page(me.render, title="PGAMP M&E", icon=":material/monitoring:", url_path="me"),
    "compare": st.Page(compare.render, title="AI vs code log", icon=":material/compare_arrows:", url_path="compare"),
    "about": st.Page(about.render, title="How it works", icon=":material/route:", url_path="how-it-works"),
}
GROUPS = {"Start": ["home"], "Modules": ["drafting", "results", "review", "namp", "me"], "Reference": ["compare", "about"]}
allowed = set(common.role_info()["pages"])
common.PAGES.update({k: v for k, v in PAGES.items() if k in allowed})
nav = {g: [PAGES[p] for p in ps if p in allowed] for g, ps in GROUPS.items()}
st.navigation({g: v for g, v in nav.items() if v}).run()
