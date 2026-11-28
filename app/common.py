"""Shared UI helpers: session state, roles, header."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st  # noqa: E402

from portal import config, llm, store  # noqa: E402

ROLES = {
    "Agency WG-AM member": {"agency": True, "pages": ["home", "drafting", "results", "about"]},
    "Agency WG-AM head": {"agency": True, "pages": ["home", "drafting", "results", "about"]},
    "SPIB-AMD Secretariat": {"agency": False, "reviewer": None, "pages": ["home", "drafting", "review", "namp", "me", "compare", "about"]},
    "Member-agency reviewer: DBM": {"agency": False, "reviewer": "DBM", "pages": ["home", "review", "compare", "about"]},
    "Member-agency reviewer: NEDA": {"agency": False, "reviewer": "NEDA", "pages": ["home", "review", "compare", "about"]},
    "Member-agency reviewer: BTr": {"agency": False, "reviewer": "BTr", "pages": ["home", "review", "compare", "about"]},
    "Member-agency reviewer: OP": {"agency": False, "reviewer": "OP", "pages": ["home", "review", "compare", "about"]},
    "TWG-AM official": {"agency": False, "reviewer": None, "pages": ["home", "review", "namp", "me", "about"]},
}


PAGES = {}  # pages this role may open, filled by streamlit_app.py


def link(key, label, icon=None):
    if key in PAGES:
        st.page_link(PAGES[key], label=label, icon=icon)


def state():
    if "portal" not in st.session_state:
        st.session_state.portal = store.load()
    return st.session_state.portal


def save():
    store.save(st.session_state.portal)


def role():
    return st.session_state.get("role", "SPIB-AMD Secretariat")


def role_info():
    return ROLES[role()]


def reviewer_agency():
    """DBM / NEDA / BTr / OP for member-agency reviewers; 'DBM' for SPIB (it is the DBM WG); None otherwise."""
    r = role()
    if r.startswith("Member-agency reviewer"):
        return role_info()["reviewer"]
    return None


def user_agency():
    return st.session_state.get("user_agency")


def ai_on():
    return llm.available()


CSS = """
<style>
.block-container {padding-top: 3.2rem; max-width: 1240px;}
h1 {letter-spacing: -0.02em;}
.pg-eyebrow {font-size: .78rem; font-weight: 600; color: #1D4ED8; letter-spacing: .08em; text-transform: uppercase; margin-bottom: .2rem;}
.pg-sub {color: #475569; font-size: 1.02rem; margin-top: -.6rem; margin-bottom: 1rem;}
.pg-hero {background: linear-gradient(135deg, #0F2A4A 0%, #1D4ED8 100%); color: #F8FAFC; border-radius: 1rem;
          padding: 1.8rem 2rem; margin-bottom: 1.2rem;}
.pg-hero h2 {color: #FFFFFF; margin: 0 0 .4rem 0; font-size: 1.9rem; letter-spacing: -0.02em;}
.pg-hero p {color: #DBEAFE; margin: 0; font-size: 1.02rem; max-width: 60rem;}
.pg-pill {display: inline-block; font-size: .75rem; font-weight: 600; padding: .15rem .6rem; border-radius: 999px;
          background: #DBEAFE; color: #1E3A8A; margin-right: .35rem;}
.pg-pill.ai {background: #FEF3C7; color: #92400E;}
.pg-pill.code {background: #DCFCE7; color: #166534;}
.pg-card {background: #FFFFFF; border: 1px solid #E2E8F0; border-radius: .9rem; padding: 1.1rem 1.2rem; height: 100%;
          box-shadow: 0 1px 2px rgba(15, 23, 42, .04);}
.pg-card h4 {margin: .1rem 0 .35rem 0; font-size: 1.05rem;}
.pg-card p {color: #475569; font-size: .92rem; margin: 0 0 .5rem 0;}
.pg-num {display: inline-flex; align-items: center; justify-content: center; width: 1.7rem; height: 1.7rem;
         border-radius: 999px; background: #1D4ED8; color: #fff; font-weight: 700; font-size: .85rem; margin-right: .5rem;}
[data-testid="stMetric"] {background: #FFFFFF; border: 1px solid #E2E8F0; border-radius: .9rem; padding: .8rem 1rem;}
[data-testid="stSidebar"] .pg-side-title {color: #FFFFFF; font-weight: 700; font-size: 1.15rem; margin-bottom: .1rem;}
[data-testid="stSidebar"] .pg-side-sub {color: #BFD3EE; font-size: .8rem; line-height: 1.35;}
</style>
"""


def style():
    st.markdown(CSS, unsafe_allow_html=True)


def header(title, subtitle=None, eyebrow=None):
    st.markdown(f"<div class='pg-eyebrow'>{eyebrow or config.APP_NAME}</div>", unsafe_allow_html=True)
    st.title(title)
    if subtitle:
        st.markdown(f"<div class='pg-sub'>{subtitle}</div>", unsafe_allow_html=True)


def card(title, body, pills=(), num=None):
    """A static info card (HTML). pills: list of (text, kind) with kind in '', 'ai', 'code'."""
    p = "".join(f"<span class='pg-pill {k}'>{t}</span>" for t, k in pills)
    n = f"<span class='pg-num'>{num}</span>" if num is not None else ""
    st.markdown(f"<div class='pg-card'><h4>{n}{title}</h4><p>{body}</p>{p}</div>", unsafe_allow_html=True)


def mode_picker(key, label="Mode"):
    """Code-only / AI selector. AI is disabled without a key."""
    opts = ["Code only", "AI (Claude)", "Both, to compare"]
    if not ai_on():
        st.caption("Live AI is off (no Claude API key), so this runs in code-only mode. AI results prepared in a Claude "
                   "session under the owner's subscription are loaded below when available, or can be uploaded as a run file.")
        return "Code only"
    return st.segmented_control(label, opts, default="Both, to compare", key=key) or "Code only"


def ai_badge():
    return ":orange-badge[AI draft, not yet reviewed]"
