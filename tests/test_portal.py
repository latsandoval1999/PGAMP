"""Checks that run without an API key or any real agency data."""
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from portal import aamp_text, drafting, letters, nars, review_ai, review_code, rubric, store, timeline  # noqa: E402

SAMPLE = ROOT / "data" / "sample"


import pytest  # noqa: E402

from portal import llm  # noqa: E402


@pytest.fixture(autouse=True)
def _no_run_log(tmp_path, monkeypatch):
    monkeypatch.setattr(llm, "LOG", tmp_path / "runs.jsonl")


def test_rubric_shape():
    secs = rubric.sections()
    assert [s["number"] for s in secs] == list(range(1, 12))
    assert [len(s["criteria"]) for s in secs] == [7, 4, 5, 4, 2, 6, 4, 6, 3, 7, 3]


def test_section_math_matches_tool():
    # Section 1 has 7 criteria: criterion averages 1, 2.5, 1, 2, 3, 1, 1.5 -> 12/35 = 34.29%
    s1 = rubric.section(1)
    vals = [[1], [3, 2], [1, 1], [2], [3], [2, 0], [0, 3]]
    scores = {r["id"]: v for c, vs in zip(s1["criteria"], vals) for r, v in zip(c["requirements"], vs)}
    assert round(rubric.section_pct(s1, scores), 2) == 34.29
    assert rubric.rating_label(34.29) == "Partial Compliance"


def test_rating_bands_and_letter():
    assert rubric.rating_label(0) == "Non-compliant"
    assert rubric.rating_label(24.9) == "Minimal Compliance"
    assert rubric.rating_label(50) == "Basic Compliance"
    assert rubric.rating_label(100) == "Full Compliance"
    all3 = {r["id"]: 3 for _, _, r in rubric.all_requirements()}
    assert rubric.result(all3)["letter"] == "D.3"
    one_low = dict(all3, **{r["id"]: 1 for c in rubric.section(7)["criteria"] for r in c["requirements"]})
    res = rubric.result(one_low)
    assert res["letter"] == "D.4" and res["below_threshold"] == [7]
    assert rubric.result({})["letter"] is None


def test_nars_minimum_fields():
    df = nars.read(SAMPLE / "nars_sample-infra.csv")
    rows, gaps = nars.check_minimum(df)
    assert len(rows) == 6 and len(df) == 100
    assert 0 < len(gaps) < 100            # the sample has deliberate gaps
    f = nars.facts(df, "X")
    assert f["asset_count"] == 100 and f["total_value_php"] > 0


def test_nars_header_aliases():
    import pandas as pd
    df = nars.standardize(pd.DataFrame({"Asset Name (A.4.)": ["a"], "REGION": ["NCR"], "Net Book Value": ["1,000.50"]}))
    assert {"asset_name", "region", "net_book_value"} <= set(df.columns)
    assert df["net_book_value"].iloc[0] == 1000.5


def test_split_sample_aamp_skips_toc():
    text = (SAMPLE / "sample_aamp_infra.md").read_text()
    secs = aamp_text.split_sections(text)
    assert set(range(1, 14)) <= set(secs)
    assert "mandated to plan, construct" in secs[1]


def test_quote_check():
    norm = aamp_text.normalize("The Agency uses a Road and Bridge\nInformation System to record inventory.")
    assert aamp_text.quote_found("uses a Road and Bridge Information System", norm)
    assert not aamp_text.quote_found("uses a satellite system", norm)


def test_code_prescreen_scores_range():
    secs = aamp_text.split_sections((SAMPLE / "sample_aamp_infra.md").read_text())
    res = review_code.prescreen(secs)
    assert len(res) == sum(1 for _ in rubric.all_requirements())
    assert all(0 <= v["score"] <= 5 for v in res.values())


def test_code_draft_has_no_unsupported_numbers():
    df = nars.read(SAMPLE / "nars_sample-infra.csv")
    md, f = drafting.draft_code(df, "Sample Infrastructure Agency")
    assert set(md) == set(range(1, 12))
    for n, t in md.items():
        assert drafting.unsupported_numbers(t, f) == [], n


def test_unsupported_number_flagged():
    f = {"asset_count": 100}
    assert drafting.unsupported_numbers("The agency has 100 assets and 37 bridges.", f) == ["37"]


class FakeClient:
    """Stands in for anthropic.Anthropic to test the AI paths offline."""
    def __init__(self, parsed):
        self.messages = SimpleNamespace(parse=lambda **kw: SimpleNamespace(
            parsed_output=parsed, stop_reason="end_turn",
            usage=SimpleNamespace(input_tokens=1000, output_tokens=500, cache_read_input_tokens=0, cache_creation_input_tokens=0)))


def test_ai_review_verifies_quotes():
    text = (SAMPLE / "sample_aamp_infra.md").read_text()
    parsed = review_ai.SectionSuggestion(section=5, overall_observation="Thin.", requirements=[
        review_ai.RequirementSuggestion(requirement_id="5.1.a", score=2, evidence_quote="Road users expect safe and passable roads all year.", finding="f", recommendation="r"),
        review_ai.RequirementSuggestion(requirement_id="5.1.b", score=4, evidence_quote="An invented sentence not in the plan at all.", finding="f", recommendation="r"),
        review_ai.RequirementSuggestion(requirement_id="9.9.z", score=5, evidence_quote="", finding="", recommendation=""),
    ])
    out, obs, missing, meta = review_ai.prescreen_section(text, "Sample", 5, client=FakeClient(parsed))
    assert out["5.1.a"]["verified"] is True
    assert out["5.1.b"]["verified"] is False
    assert "9.9.z" not in out and "5.2.a" in missing
    assert meta["cost_usd"] > 0


def test_ai_draft_path():
    df = nars.read(SAMPLE / "nars_sample-infra.csv")
    f = nars.facts(df, "X")
    parsed = drafting.DraftSection(markdown="## 5.0 Levels of Service\n\nWe manage 100 assets [NARS template].", sources_used=["NARS template"], information_needed=[])
    out, meta = drafting.draft_ai_section(5, "X", f, {}, client=FakeClient(parsed))
    assert drafting.unsupported_numbers(out.markdown, f) == []


def test_letters_and_timeline():
    sub = {"id": "T", "agency_id": "X", "received": "2027-07-01", "events": {"completeness_checked": "2027-07-08"},
           "scores": {r["id"]: 3 for _, _, r in rubric.all_requirements()}, "findings": {}}
    text, docx_bytes = letters.build("D.3", "Sample Agency", letters.findings_rows(sub))
    assert "immediate implementation" in text and docx_bytes[:2] == b"PK"
    rows, due = timeline.rows(sub)
    assert rows[0]["Status"].startswith("Done")
    assert store.workdays_between("2027-07-02", "2027-07-05") == 1  # Fri -> Mon


def test_saved_review_run_matches_sample():
    from portal import saved_runs
    text = (ROOT / "data/sample/sample_aamp_infra.md").read_text()
    run = saved_runs.find("review", saved_runs.text_fingerprint(text))
    assert run is not None
    res, metas = saved_runs.review_results(run, text)
    assert len(res) == 109 and all(v["verified"] is not False for v in res.values())
    with pytest.raises(ValueError):
        saved_runs.review_results(run, text + " changed")


def test_saved_draft_run_matches_sample():
    from portal import saved_runs
    df = nars.read(str(ROOT / "data/sample/nars_sample-infra.csv"), "x")
    run = saved_runs.find("draft", saved_runs.nars_fingerprint(df))
    drafts, metas = saved_runs.draft_results(run, df)
    assert sorted(drafts) == list(range(1, 12))
