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


def header(title, subtitle=None):
    st.markdown(f"<div style='font-size:0.85rem;color:#6b6b6b;letter-spacing:.04em;text-transform:uppercase'>"
                f"{config.APP_NAME} · {config.APP_EXPANSION}</div>", unsafe_allow_html=True)
    st.title(title)
    if subtitle:
        st.caption(subtitle)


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
