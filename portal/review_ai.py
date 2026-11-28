"""AI pre-screen of an AAMP against the D.2 requirements.

Claude suggests a score, a short quote from the AAMP as evidence, a finding and
a recommendation for each requirement of one section. Safeguards:
- every quote is checked against the document text by code; unverified quotes
  are flagged and their score is not pre-filled;
- suggestions are never saved as scores until a reviewer accepts them;
- the whole AAMP is sent once and cached, so scoring all 11 sections re-reads
  it from cache.
"""
from typing import List

from pydantic import BaseModel, Field

from . import llm, rubric
from .aamp_text import normalize, quote_found


class RequirementSuggestion(BaseModel):
    requirement_id: str = Field(description="The requirement id exactly as given, e.g. 4.1.b")
    score: int = Field(description="0 to 5 per the rating scale")
    evidence_quote: str = Field(description="A short verbatim quote (one or two sentences) from the AAMP that supports the score; empty if nothing in the AAMP addresses the requirement")
    finding: str = Field(description="What the AAMP does or does not do for this requirement, in one to three sentences")
    recommendation: str = Field(description="What the agency should add or improve, in one to two sentences; empty if fully compliant")


class SectionSuggestion(BaseModel):
    section: int
    requirements: List[RequirementSuggestion]
    overall_observation: str = Field(description="Two to four sentences summarizing the section's main gaps, in the style of a DBCC TWG-AM review")


def system_prompt():
    scale = "\n".join(f"{r['score']} = {r['label']}: {r['guide']}" for r in rubric.load()["rating_scale"])
    return (
        "You assist a DBCC Technical Working Group on Asset Management (TWG-AM) reviewer in the Philippines. "
        "You pre-screen an Agency Asset Management Plan (AAMP) against the AAMP Review and Technical Scoring Tool "
        "(Annex D.2 of DOF-DBM-NEDA Joint Memorandum Circular 2023-1). Your output is a suggestion for a human "
        "reviewer, who decides the official score.\n\n"
        f"Rating scale per requirement:\n{scale}\n\n"
        "Rules:\n"
        "- Judge only what is written in the AAMP. Do not assume content that is not there.\n"
        "- Look for content anywhere in the AAMP, but judge mainly the section under review.\n"
        "- Quote exactly, copying words from the AAMP. If nothing addresses a requirement, leave the quote empty and score 0.\n"
        "- Be as strict as an experienced reviewer: a requirement that is only mentioned, without analysis, data or "
        "linkage to the agency's AM objectives, scores 1 or 2. Reserve 4 and 5 for requirements that are clearly and "
        "specifically documented.\n"
        "- Write findings and recommendations in formal, concise government English, addressed to the agency.\n"
        "- Never state an official DBM or TWG-AM position, and never sign anything."
    )


def section_request(sec):
    lines = [f"Review Section {sec['number']}: {sec['title']} (reviewed by {sec['reviewer']}).",
             "Score each requirement below. Return one entry per requirement id.", ""]
    for c in sec["criteria"]:
        lines.append(f"Criterion {c['id']} {c['title']}")
        for r in c["requirements"]:
            lines.append(f"  {r['id']}: {r['text']}")
    return "\n".join(lines)


def doc_block(aamp_text, agency):
    return {"type": "text", "text": f"<aamp agency=\"{agency}\">\n{aamp_text}\n</aamp>",
            "cache_control": {"type": "ephemeral"}}


def prescreen_section(aamp_text, agency, section_number, model=None, client=None, section_only_text=None):
    sec = rubric.section(section_number)
    body = section_only_text if section_only_text is not None else aamp_text
    content = [doc_block(body, agency), {"type": "text", "text": section_request(sec)}]
    parsed, meta = llm.parse(f"review_s{section_number}", system_prompt(), content, SectionSuggestion,
                             model=model, client=client, max_tokens=16000)
    out, missing = check(section_number, [r.model_dump() for r in parsed.requirements], aamp_text)
    return out, parsed.overall_observation, missing, meta


def check(section_number, suggestions, aamp_text, mode="ai"):
    """Validate suggestions (dicts with requirement_id, score, evidence_quote, finding, recommendation)
    for one section: drop unknown ids, clamp scores, verify every quote against the AAMP text."""
    sec = rubric.section(section_number)
    text_norm = normalize(aamp_text)
    valid_ids = {r["id"] for c in sec["criteria"] for r in c["requirements"]}
    out = {}
    for s in suggestions:
        rid = str(s.get("requirement_id", "")).strip()
        if rid not in valid_ids:
            continue
        quote = (s.get("evidence_quote") or "").strip()
        verified = quote_found(quote, text_norm) if quote else None
        out[rid] = {"score": max(0, min(5, int(s.get("score", 0)))), "finding": s.get("finding", ""),
                    "recommendation": s.get("recommendation", ""), "evidence": quote, "verified": verified, "mode": mode}
    return out, sorted(valid_ids - set(out))
