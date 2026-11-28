"""Read an AAMP (PDF, Word or text) and split it into the Annex C sections.

No AI. Used by the completeness check (Annex D.1), by both pre-screen modes in
the review module, and to check that quotes given by the AI really appear in
the document.
"""
import io
import re

from . import rubric

TEMPLATE_SECTIONS = {s["number"]: s["title"] for s in rubric.sections()}
TEMPLATE_SECTIONS.update({12: "Annexes", 13: "Glossary of Terms"})
# Words that identify each main heading even when agencies rename it
# (e.g. "State of [Agency] Assets" with the agency name filled in).
HEADING_KEYS = {
    1: ["executive summary"], 2: ["introduction"], 3: ["asset management practice"],
    4: ["state of", "assets"], 5: ["levels of service", "level of service"],
    6: ["lifecycle", "life cycle"], 7: ["sustainab"], 8: ["natural hazard", "resilience"],
    9: ["infrastructure risk", "risk management"], 10: ["financial planning"],
    11: ["performance planning", "continual improvement"], 12: ["annex"], 13: ["glossary"],
}


MAX_PAGES = 400  # an AAMP is about 80 pages; the cap protects the app's memory


def extract_text(file_or_path, name=""):
    name = (name or getattr(file_or_path, "name", str(file_or_path))).lower()
    data = file_or_path.read() if hasattr(file_or_path, "read") else open(file_or_path, "rb").read()
    if name.endswith(".pdf"):
        import pdfplumber
        pages = []
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            for p in pdf.pages[:MAX_PAGES]:
                pages.append(p.extract_text() or "")
                p.flush_cache()  # free each page's parsed objects; keeps memory flat on Streamlit Cloud
        return "\n".join(f"{t}\n[[page {i+1}]]" for i, t in enumerate(pages))
    if name.endswith(".docx"):
        import docx
        d = docx.Document(io.BytesIO(data))
        parts = [p.text for p in d.paragraphs]
        for t in d.tables:
            for row in t.rows:
                parts.append(" | ".join(c.text for c in row.cells))
        return "\n".join(parts)
    return data.decode("utf-8", errors="ignore")


_MAIN = re.compile(r"^\s*(?:#+\s*)?(?:section\s+)?(1[0-3]|[1-9])\.0\.?\s+([A-Za-z][^\n]{2,90})$", re.I | re.M)
_SUB = re.compile(r"^\s*(?:#+\s*)?(1[0-3]|[1-9])\.([1-9])\.?\s+([A-Z][^\n]{2,90})$", re.M)


def _looks_like_toc(line):
    return bool(re.search(r"(\.{4,}|\s\d{1,3}\s*$)", line))


def split_sections(text):
    """Return {section number: text}. Takes the last body occurrence of each heading
    after the table of contents (headings followed by dotted leaders/page numbers are skipped)."""
    hits = []
    for m in _MAIN.finditer(text):
        n, title = int(m.group(1)), m.group(2).strip()
        if _looks_like_toc(m.group(0)):
            continue
        keys = HEADING_KEYS.get(n, [])
        if keys and not any(k in title.lower() for k in keys):
            continue
        hits.append((m.start(), n, title))
    # Use the last occurrence of each heading: a table of contents comes first,
    # the body later. Then drop headings that break the 1..13 order.
    last = {}
    for pos, n, title in hits:
        last[n] = (pos, title)
    chosen = {}
    prev = -1
    for n in sorted(last):
        pos, title = last[n]
        if pos > prev:
            chosen[n] = (pos, title)
            prev = pos
    order = sorted((pos, n) for n, (pos, _) in chosen.items())
    out = {}
    for i, (pos, n) in enumerate(order):
        end = order[i + 1][0] if i + 1 < len(order) else len(text)
        out[n] = text[pos:end].strip()
    return out


def subsections(section_text, n):
    return [(f"{a}.{b}", t.strip()) for a, b, t in _SUB.findall(section_text) if int(a) == int(n) and not _looks_like_toc(t)]


def has_toc(text):
    head = text[:15000].lower()
    return "table of contents" in head or "contents" in head[:3000]


def completeness(text, nars_in_aamp=None):
    """Annex D.1 general checklist, pre-screened by code. SPIB decides; this only flags."""
    secs = split_sections(text)
    rows = [{"Item": "Table of Contents", "Found": has_toc(text), "Words": None,
             "Remarks": "" if has_toc(text) else "No table of contents found in the first pages"}]
    for n in range(1, 14):
        body = secs.get(n, "")
        words = len(body.split())
        justified = bool(re.search(r"not applicable|n/a|excluded|justif", body[:1500], re.I))
        remark = ""
        if not body:
            remark = "Section heading not found; check whether it is missing or renamed, and whether a justification for exclusion was given (Annex D item 4.1)"
        elif words < 80 and not justified:
            remark = "Very short section; check for content or a justification"
        if n == 12 and body and "risk register" not in body.lower() and "risk register" not in text.lower():
            remark = "No risk register found (Section 12.1 template)"
        rows.append({"Item": f"{n}.0 {TEMPLATE_SECTIONS[n]}", "Found": bool(body), "Words": words or None, "Remarks": remark})
    return rows, secs


def normalize(s):
    s = re.sub(r"\[\[page \d+\]\]", " ", s)
    s = s.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    s = s.replace("–", "-").replace("—", "-")
    return re.sub(r"[^a-z0-9%]+", " ", s.lower()).strip()


def quote_found(quote, text_norm):
    """True if the quote (normalized) appears in the document text (normalized).
    Long quotes pass if any 12-word window matches, to tolerate PDF line breaks."""
    q = normalize(quote)
    if not q:
        return False
    if q in text_norm:
        return True
    words = q.split()
    if len(words) < 12:
        return False
    return any(" ".join(words[i:i + 12]) in text_norm for i in range(0, len(words) - 11, 4))
