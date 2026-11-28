"""Names and settings in one place, so the portal can be renamed in a minute.

Change APP_NAME / APP_EXPANSION here (or set APP_NAME / APP_EXPANSION in
Streamlit secrets or the environment) and every page picks it up.
"""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
SAMPLE = DATA / "sample"
LOCAL = DATA / "local"          # git-ignored: uploads, saved state, real agency files


def _setting(key, default):
    try:
        import streamlit as st
        v = st.secrets.get(key)
        if v:
            return v
    except Exception:
        pass
    return os.environ.get(key, default)


APP_NAME = _setting("APP_NAME", "PGAMP Portal")
APP_EXPANSION = _setting("APP_EXPANSION", "A Digital Portal for AAMP Development, Review and PGAMP Monitoring and Evaluation")
TAGLINE = "Draft the AAMP. Review it. Consolidate the NAMP. Monitor the PGAMP."
OWNER_NOTE = ("A prototype by Louise Antonette T. Sandoval for her Re-Entry Action Project "
              "(DBM Systems and Productivity Improvement Bureau, Asset Management Division). "
              "Not an official government website.")

# Latest Claude models offered in the sidebar (first = default).
MODELS = {
    "claude-opus-5-5": "Claude Opus 5.5 (best quality)",
    "claude-sonnet-5-5": "Claude Sonnet 5.5 (faster, lower cost)",
    "claude-haiku-5-5": "Claude Haiku 5.5 (cheapest)",
}
DEFAULT_MODEL = next(iter(MODELS))
# USD per million tokens (input, output), for the cost estimate shown after AI runs.
PRICES = {"claude-opus-5-5": (4.0, 20.0), "claude-sonnet-5-5": (2.0, 10.0), "claude-haiku-5-5": (0.10, 0.50)}

# Annex D timelines, in working days.
TIMELINES = {
    "completeness_check": 7,     # SPIB initial completeness check from receipt (item 4.2)
    "return_incomplete": 3,      # return an incomplete AAMP
    "resubmission": 10,          # agency resubmits
    "assignment": 3,             # assign sections to member-agency WGs
    "review_total": 45,          # whole review from receipt by WGs
    "wg_review": 38,             # member-agency WG technical review
    "signoff": 7,                # TWG-AM officials sign the consolidated tool
    "letter": 7,                 # SPIB prepares D.3/D.4 letter for the Chairperson
}
