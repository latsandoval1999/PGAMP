"""Small helpers: markdown tables, and markdown -> Word (.docx) export."""
import io
import re


def md_table(rows, headers=None):
    """rows: list of dicts or list of lists. Returns a markdown table string."""
    if not rows:
        return "_No data._"
    if isinstance(rows[0], dict):
        headers = headers or list(rows[0].keys())
        rows = [[r.get(h, "") for h in headers] for r in rows]
    def fmt(v):
        if isinstance(v, float):
            return f"{v:,.2f}"
        if isinstance(v, int):
            return f"{v:,}"
        return str(v).replace("|", "/")
    out = ["| " + " | ".join(map(str, headers)) + " |", "|" + "---|" * len(headers)]
    out += ["| " + " | ".join(fmt(v) for v in r) + " |" for r in rows]
    return "\n".join(out)


def _add_runs(par, text):
    for part in re.split(r"(\*\*[^*]+\*\*)", text):
        if part.startswith("**") and part.endswith("**"):
            par.add_run(part[2:-2]).bold = True
        elif part:
            par.add_run(part)


def markdown_to_docx(md, title=None, font="Arial"):
    import docx
    from docx.shared import Pt
    d = docx.Document()
    st = d.styles["Normal"]
    st.font.name = font
    st.font.size = Pt(11)
    if title:
        d.add_heading(title, 0)
    lines = md.splitlines()
    i = 0
    while i < len(lines):
        ln = lines[i]
        if ln.startswith("|") and i + 1 < len(lines) and re.match(r"^\|\s*-", lines[i + 1]):
            hdr = [c.strip() for c in ln.strip("|").split("|")]
            body = []
            i += 2
            while i < len(lines) and lines[i].startswith("|"):
                body.append([c.strip() for c in lines[i].strip("|").split("|")])
                i += 1
            t = d.add_table(rows=1, cols=len(hdr))
            t.style = "Table Grid"
            for j, h in enumerate(hdr):
                t.rows[0].cells[j].text = h
            for r in body:
                cells = t.add_row().cells
                for j, v in enumerate(r[: len(hdr)]):
                    cells[j].text = v
            continue
        m = re.match(r"^(#{1,4})\s+(.*)", ln)
        if m:
            d.add_heading(m.group(2), min(len(m.group(1)), 4))
        elif re.match(r"^\s*[-*]\s+", ln):
            _add_runs(d.add_paragraph(style="List Bullet"), re.sub(r"^\s*[-*]\s+", "", ln))
        elif ln.strip():
            _add_runs(d.add_paragraph(), ln)
        i += 1
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()
