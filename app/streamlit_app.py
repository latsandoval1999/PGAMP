"""Entry point: streamlit run app/streamlit_app.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import streamlit as st  # noqa: E402

from portal import config, store  # noqa: E402

st.set_page_config(page_title=config.APP_NAME, page_icon="🏛️", layout="wide")

import common  # noqa: E402
from views import about, compare, drafting, home, me, namp, results, review  # noqa: E402

state = common.state()

with st.sidebar:
    st.markdown(f"### {config.APP_NAME}")
    st.caption(config.APP_EXPANSION)
    st.selectbox("View as (demo, no password)", list(common.ROLES), index=2, key="role",
                 help="Each role sees only the modules it may use (see How it works).")
    if common.role_info()["agency"]:
        names = {a["id"]: a["name"] for a in state["agencies"]}
        st.selectbox("Your agency", list(names), format_func=names.get, key="user_agency")
    st.divider()
    st.markdown("**AI settings**")
    st.selectbox("Claude model", list(config.MODELS), format_func=config.MODELS.get, key="model")
    st.text_input("Claude API key (kept for this browser session only)", type="password", key="user_api_key",
                  help="Leave blank to use the key in the app's Streamlit secrets, if any.")
    st.caption("Live AI on (API key set)" if common.ai_on() else "No API key: modules run in code-only mode, and AI results come from saved Claude runs where available")
    st.divider()
    if st.button("Reset demo data", help="Restore the made-up demo review round"):
        store.reset()
        st.session_state.pop("portal", None)
        st.rerun()
    st.caption(config.OWNER_NOTE)

PAGES = {
    "home": st.Page(home.render, title="Overview", icon="🏠", url_path="overview", default=True),
    "drafting": st.Page(drafting.render, title="1. AAMP drafting", icon="✍️", url_path="drafting"),
    "results": st.Page(results.render, title="My review results", icon="📬", url_path="results"),
    "review": st.Page(review.render, title="2. Review and assessment", icon="🔎", url_path="review"),
    "namp": st.Page(namp.render, title="3. NAMP consolidation", icon="🗂️", url_path="namp"),
    "me": st.Page(me.render, title="4. PGAMP M&E", icon="📈", url_path="me"),
    "compare": st.Page(compare.render, title="AI vs code log", icon="⚖️", url_path="compare"),
    "about": st.Page(about.render, title="How it works", icon="ℹ️", url_path="how-it-works"),
}
allowed = [PAGES[p] for p in common.role_info()["pages"]]
st.navigation(allowed).run()
