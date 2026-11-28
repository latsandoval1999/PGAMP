"""Thin wrapper around the Claude Messages API, with run logging.

The key is read, in order, from: a key pasted in the sidebar (kept for that
browser session only), Streamlit secrets (ANTHROPIC_API_KEY), or the
environment. Without a key the portal runs every module in code-only mode.
Every AI call is appended to data/local/runs.jsonl (git-ignored) so the
AI-versus-code comparison can be reported.
"""
import json
import os
import time
from datetime import datetime, timezone

from .config import DEFAULT_MODEL, LOCAL, PRICES

LOG = LOCAL / "runs.jsonl"
LOG_MAX_BYTES = 1_000_000
LOG_KEEP_LINES = 500


def api_key():
    try:
        import streamlit as st
        k = st.session_state.get("user_api_key")
        if k:
            return k
        try:
            k = st.secrets.get("ANTHROPIC_API_KEY")
        except Exception:
            k = None
        if k:
            return k
    except Exception:
        pass
    return os.environ.get("ANTHROPIC_API_KEY")


def current_model():
    try:
        import streamlit as st
        return st.session_state.get("model") or DEFAULT_MODEL
    except Exception:
        return DEFAULT_MODEL


def available():
    return bool(api_key())


def cost_usd(model, usage):
    pin, pout = PRICES.get(model, (4.0, 20.0))
    cache_read = getattr(usage, "cache_read_input_tokens", 0) or 0
    cache_write = getattr(usage, "cache_creation_input_tokens", 0) or 0
    return (usage.input_tokens * pin + cache_write * pin * 1.25 + cache_read * pin * 0.1
            + usage.output_tokens * pout) / 1e6


def _log(rec):
    try:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        with LOG.open("a") as f:
            f.write(json.dumps(rec) + "\n")
        if LOG.stat().st_size > LOG_MAX_BYTES:  # keep the log small on Streamlit Cloud's disk
            lines = LOG.read_text().splitlines()[-LOG_KEEP_LINES:]
            LOG.write_text("\n".join(lines) + "\n")
    except Exception:
        pass


def parse(task, system, content, output_model, model=None, max_tokens=16000, effort="medium", client=None):
    """One structured-output request. `content` is a list of user content blocks
    (put long, repeated material first with cache_control so it is cached).
    Returns (parsed pydantic object, meta dict). Raises RuntimeError on no key
    or refusal."""
    model = model or current_model()
    if client is None:
        key = api_key()
        if not key:
            raise RuntimeError("No ANTHROPIC_API_KEY: AI mode is off, use code-only mode.")
        import anthropic
        client = anthropic.Anthropic(api_key=key)
    t0 = time.time()
    resp = client.messages.parse(
        model=model,
        max_tokens=max_tokens,
        system=system,
        messages=[{"role": "user", "content": content}],
        output_config={"effort": effort},
        output_format=output_model,
    )
    secs = time.time() - t0
    usage = resp.usage
    meta = {"task": task, "model": model, "seconds": round(secs, 1),
            "input_tokens": usage.input_tokens, "output_tokens": usage.output_tokens,
            "cache_read_tokens": getattr(usage, "cache_read_input_tokens", 0) or 0,
            "cache_write_tokens": getattr(usage, "cache_creation_input_tokens", 0) or 0,
            "cost_usd": round(cost_usd(model, usage), 4), "stop_reason": resp.stop_reason,
            "time": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    _log(meta)
    if resp.stop_reason == "refusal":
        raise RuntimeError("The model declined this request. Try code-only mode or another model.")
    if resp.stop_reason == "max_tokens" or resp.parsed_output is None:
        raise RuntimeError("The AI answer was cut off or could not be read. Try again or score this section manually.")
    return resp.parsed_output, meta


def read_log():
    if not LOG.exists():
        return []
    return [json.loads(l) for l in LOG.read_text().splitlines() if l.strip()]
