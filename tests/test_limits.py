"""Keep the repository and app inside GitHub and Streamlit Community Cloud limits."""
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MB = 1024 * 1024


def _tracked():
    out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True).stdout.split()
    return [ROOT / f for f in out if (ROOT / f).is_file()]


def test_no_large_files():
    # GitHub warns at 50 MB and blocks at 100 MB; this repo keeps every file under 5 MB.
    big = [(str(p.relative_to(ROOT)), p.stat().st_size // MB) for p in _tracked() if p.stat().st_size > 5 * MB]
    assert not big, big


def test_repo_small():
    # GitHub recommends under 1 GB; the app should stay far below that so Streamlit Cloud clones fast.
    assert sum(p.stat().st_size for p in _tracked()) < 50 * MB


def test_no_agency_documents_or_secrets_tracked():
    bad = [p.name for p in _tracked() if p.suffix.lower() in {".pdf", ".docx", ".pptx", ".xlsx"}
           or p.name == "secrets.toml" or "data/local" in p.as_posix()]
    assert not bad, bad


def test_upload_cap_and_pins():
    cfg = (ROOT / ".streamlit/config.toml").read_text()
    assert "maxUploadSize = 25" in cfg
    req = (ROOT / "requirements.txt").read_text()
    assert "streamlit==" in req and "matplotlib" not in req
