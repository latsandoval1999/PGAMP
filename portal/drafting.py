"""Module 1: AAMP drafting in two modes, so the results can be compared.

- Code-only: fills the data-driven parts straight from the NARS inventory
  (tables and fixed sentences built from computed figures) and leaves a marked
  placeholder, with the D.2 requirements as a writing guide, wherever the
  narrative needs the agency's own knowledge.
- AI: Claude drafts each section's narrative from the same inventory figures,
  the Annex C template, the D.2 requirements and any agency documents
  uploaded. Every number in the AI text is checked by code against the
  figures and documents it was given; unsupported numbers are flagged.

Either way, the WG-AM edits and approves every section before submission.
"""
import json
import re
import time
from typing import List

from pydantic import BaseModel, Field

from . import llm, nars, rubric
from .config import DATA
from .docs import md_table

TEMPLATE = json.loads((DATA / "aamp_template.json").read_text())["sections"]
PLACEHOLDER = "[WG-AM TO WRITE]"


def template_section(n):
    return next(s for s in TEMPLATE if s["number"] == n)


def requirements_for(n):
    return [r["text"] for c in rubric.section(n)["criteria"] for r in c["requirements"]]


def _guide(n, sub=None):
    reqs = requirements_for(n)
    lines = [f"> {PLACEHOLDER} The D.2 scoring tool will look for the following. Write from the agency's own records:"]
    lines += [f"> - {r}" for r in reqs]
    return "\n".join(lines)


def _php(x):
    return f"PHP {x:,.2f}"


# ---------------------------------------------------------------- code-only mode
def draft_code(df, agency, period="2027-2028"):
    """Return {section number: markdown}. Pure code: deterministic and reproducible."""
    f = nars.facts(df, agency)
    min_rows, gaps = nars.check_minimum(df)
    out = {}
    tname = lambda n: template_section(n)["title"].replace("[Agency]", agency)

    # 1 Executive summary: a skeleton that states the inventory facts
    by_type = ", ".join(f"{v} {k.lower()}" for k, v in list(f.get("by_type", {}).items())[:6])
    s = [f"## 1.0 {tname(1)}",
         f"This Agency Asset Management Plan (AAMP) of the {agency} covers {period}. It covers "
         f"{f['asset_count']:,} critical and strategically important assets recorded in the agency's National Asset "
         f"Registry System (NARS) template ({by_type}), with a combined reported value of {_php(f['total_value_php'])}."]
    if "by_condition" in f:
        s.append(f"Of these assets, {f['poor_condition_pct']}% are reported in poor condition.")
    if "insured_pct" in f:
        s.append(f"{f['insured_pct']}% of the assets are reported as insured, leaving {_php(f['uninsured_value_php'])} in reported value uninsured.")
    s.append(_guide(1))
    out[1] = "\n\n".join(s)

    # Narrative-only sections: headings + guides
    for n in (2, 3, 5, 7, 9, 11):
        parts = [f"## {n}.0 {tname(n)}"]
        for i, sub in enumerate(template_section(n)["subsections"], 1):
            parts.append(f"### {n}.{i} {sub.replace('[Agency]', agency)}")
        parts.append(_guide(n))
        if n == 3:
            parts.insert(5 if len(parts) > 5 else len(parts),
                         f"As of this plan, the agency's NARS template lists {f['asset_count']:,} assets, and "
                         f"{f['minimum_fields_complete_pct']}% of the minimum information the BTr checks "
                         f"(Annex D item 5.2.6.3) is filled in.")
        out[n] = "\n\n".join(parts)

    # 4 State of assets: fully data-driven tables
    p = [f"## 4.0 {tname(4)}", f"### 4.1 Assets Included in the AAMP",
         f"The AAMP covers {f['asset_count']:,} assets. The table below summarizes them by asset type.",
         md_table(nars.table_by(df, "asset_type").to_dict("records")),
         "By region:", md_table(nars.table_by(df, "region").to_dict("records")),
         "### 4.2 Managing Our Asset Data", _guide(4),
         "### 4.3 Our Asset Information",
         "Completeness of the minimum information required in the NARS template (Annex D item 5.2.6.3):",
         md_table(min_rows, ["Annex D item", "Requirement", "Assets complete", "Assets", "Complete (%)"])]
    if f["assets_with_minimum_field_gaps"]:
        p.append(f"{f['assets_with_minimum_field_gaps']} assets have at least one missing minimum field and are listed for completion in the NARS submission to the BTr.")
    p.append("### 4.4 Asset Condition")
    if "asset_condition" in df:
        p.append(md_table(nars.table_by(df, "asset_condition").to_dict("records")))
    if "assets_past_useful_life" in f:
        p.append(f"{f['assets_past_useful_life']} assets have reached or passed their estimated useful life, and "
                 f"{f['assets_within_3_years_of_end_of_life']} will reach it within three years. The average age of "
                 f"assets with a recorded age is {f['average_age_years']} years.")
    out[4] = "\n\n".join(p)

    # 6 Lifecycle: age / life table
    p = [f"## 6.0 {tname(6)}"]
    for i, sub in enumerate(template_section(6)["subsections"], 1):
        p.append(f"### 6.{i} {sub}")
        if i == 4 and {"useful_life_years", "years_used"} <= set(df.columns):
            t = df.assign(remaining=df["useful_life_years"] - df["years_used"], value=nars.best_value(df))
            t = t.sort_values("remaining").head(10)
            rows = [{"Asset": r.get("asset_name", ""), "Type": r.get("asset_type", ""), "Years used": r["years_used"],
                     "Useful life": r["useful_life_years"], "Remaining (years)": r["remaining"],
                     "Value (PHP)": r["value"]} for _, r in t.iterrows()]
            p.append("Assets closest to the end of their useful life (candidates for rehabilitation or replacement):")
            p.append(md_table(rows))
    p.append(_guide(6))
    out[6] = "\n\n".join(p)

    # 8 Natural hazard: insurance and mitigation from the inventory
    p = [f"## 8.0 {tname(8)}"]
    for i, sub in enumerate(template_section(8)["subsections"], 1):
        p.append(f"### 8.{i} {sub}")
    if "insured_pct" in f:
        p.append(f"Insurance status from the NARS template: {f['insured_count']} of {f['asset_count']} assets "
                 f"({f['insured_pct']}%) are insured; uninsured assets carry {_php(f['uninsured_value_php'])} in reported value. "
                 "Uninsured critical assets are candidates for the National Indemnity Insurance Program (NIIP).")
    if "assets_with_mitigation_measures" in f:
        p.append(f"{f['assets_with_mitigation_measures']} of {f['asset_count']} assets have mitigation measures recorded in the NARS template.")
    p.append(_guide(8))
    out[8] = "\n\n".join(p)

    # 10 Financial: values by type
    p = [f"## 10.0 {tname(10)}"]
    for i, sub in enumerate(template_section(10)["subsections"], 1):
        p.append(f"### 10.{i} {sub}")
        if i == 2:
            p.append("Reported value of assets by type (one valuation per asset, in the order replacement, appraised, "
                     "market, net book value, acquisition cost, assessed):")
            p.append(md_table(nars.table_by(df, "asset_type").to_dict("records")))
        if i == 3 and "insured_pct" in f:
            p.append(f"Reported value of uninsured assets: {_php(f['uninsured_value_php'])}.")
    p.append(_guide(10))
    out[10] = "\n\n".join(p)
    return dict(sorted(out.items())), f


# ---------------------------------------------------------------- AI mode
class DraftSection(BaseModel):
    markdown: str = Field(description="The section text in Markdown, starting with the '## N.0 Title' heading and using '### N.x' subheadings from the template")
    sources_used: List[str] = Field(description="Sources actually used, e.g. 'NARS template', 'Agency document: <file name>'")
    information_needed: List[str] = Field(description="Specific facts the WG-AM must supply or verify because they were not in the data given")


SYSTEM = (
    "You help a Philippine national government agency's Working Group on Asset Management (WG-AM) draft its Agency "
    "Asset Management Plan (AAMP), following the DBCC TWG-AM AAMP template (Annex C of DOF-DBM-NEDA JMC 2023-1) and "
    "the requirements of the AAMP Review and Technical Scoring Tool (Annex D.2). Your draft is a starting point "
    "that the WG-AM will edit and approve.\n\n"
    "Rules:\n"
    "- Use only the facts given: the inventory figures computed from the agency's NARS template and the agency "
    "documents provided. Never invent figures, dates, laws, issuance numbers, names, programs or survey results.\n"
    "- Where the plan needs information you were not given, write a clearly marked placeholder in square brackets, "
    "e.g. [WG-AM TO SUPPLY: number of road maintenance crews], and list it in information_needed.\n"
    "- After each paragraph that uses a fact, cite its source in brackets, e.g. [NARS template] or "
    "[Agency document: file name].\n"
    "- Cover every D.2 requirement listed for the section, in the template's subsection order.\n"
    "- Write in formal, plain government English, in the agency's voice ('the Department', 'we'). Keep each "
    "section focused: roughly 300 to 900 words.\n"
    "- Refer to national policy only in general terms (PGAMP, NAMP 2022-2023, Philippine Development Plan 2023-2028) "
    "unless an agency document gives specifics."
)


def _context_block(agency, f, docs):
    parts = [f"<agency>{agency}</agency>",
             "<inventory_figures source=\"NARS template, computed by code\">\n" + json.dumps(f, indent=1, default=str) + "\n</inventory_figures>"]
    for name, text in docs.items():
        parts.append(f"<agency_document name=\"{name}\">\n{text}\n</agency_document>")
    return {"type": "text", "text": "\n\n".join(parts), "cache_control": {"type": "ephemeral"}}


def _section_ask(n, agency, code_md):
    t = template_section(n)
    subs = "\n".join(f"  {n}.{i} {s.replace('[Agency]', agency)}" for i, s in enumerate(t["subsections"], 1)) or "  (no subsections; one narrative)"
    reqs = "\n".join(f"  - {r}" for r in requirements_for(n))
    return (f"Draft Section {n}.0 {t['title'].replace('[Agency]', agency)}.\n\nTemplate subsections:\n{subs}\n\n"
            f"D.2 requirements the reviewers will score:\n{reqs}\n\n"
            "Tables computed by code for this section (you may refer to them; they will be inserted as-is, so do not "
            f"re-type them):\n{code_md if code_md else '(none)'}")


def draft_ai_section(n, agency, f, docs, code_md="", model=None, client=None):
    content = [_context_block(agency, f, docs), {"type": "text", "text": _section_ask(n, agency, code_md)}]
    parsed, meta = llm.parse(f"draft_s{n}", SYSTEM, content, DraftSection, model=model, client=client, max_tokens=16000)
    return parsed, meta


# ---------------------------------------------------------------- checks used by both modes
_NUM = re.compile(r"(?<![\w.])(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)(?![\w])")


def _variants(x):
    out = set()
    try:
        v = float(x)
    except (TypeError, ValueError):
        return out
    for d in (0, 1, 2):
        out.add(f"{v:.{d}f}")
        out.add(f"{v:,.{d}f}")
    if v >= 1e6:
        out.update({f"{v/1e6:.1f}", f"{v/1e6:.2f}", f"{v/1e6:.0f}"})
    if v >= 1e9:
        out.update({f"{v/1e9:.1f}", f"{v/1e9:.2f}", f"{v/1e9:.0f}"})
    return out


def _fact_numbers(obj, acc):
    if isinstance(obj, dict):
        for k, v in obj.items():
            _fact_numbers(k, acc)
            _fact_numbers(v, acc)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            _fact_numbers(v, acc)
    elif isinstance(obj, (int, float)):
        acc |= _variants(obj)
    elif isinstance(obj, str):
        for m in _NUM.findall(obj):
            acc |= _variants(m.replace(",", ""))
            acc.add(m)
    return acc


def unsupported_numbers(text, f, docs=None, extra=""):
    """Numbers in the text that are not in the inventory figures, the agency
    documents, the code tables, or obviously structural (years, section numbers, 1-12)."""
    allowed = _fact_numbers(f, set())
    for d in (docs or {}).values():
        _fact_numbers(d, allowed)
    _fact_numbers(extra, allowed)
    body = re.sub(r"^#+ .*$", "", text, flags=re.M)        # headings
    body = re.sub(r"^\|.*\|$", "", body, flags=re.M)        # tables inserted by code
    body = re.sub(r"\[[^\]]*\]", "", body)                  # citations and placeholders
    bad = []
    for m in _NUM.findall(body):
        raw = m
        v = m.replace(",", "")
        try:
            fv = float(v)
        except ValueError:
            continue
        if fv <= 12 or (1900 <= fv <= 2100 and "." not in v) or re.fullmatch(r"\d+\.\d", v) and fv < 14:
            continue
        if raw in allowed or v in allowed or any(x in allowed for x in _variants(v)):
            continue
        bad.append(raw)
    return sorted(set(bad))


def section_metrics(md, f, docs=None, extra=""):
    words = len(re.sub(r"^(\|.*\||>.*)$", "", md, flags=re.M).split())
    placeholders = len(re.findall(r"\[(?:WG-AM TO (?:WRITE|SUPPLY)[^\]]*)\]", md))
    return {"Words": words, "Placeholders": placeholders, "Unsupported numbers": len(unsupported_numbers(md, f, docs, extra))}
