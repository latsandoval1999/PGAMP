"""Run the portal's AI prompts in a Claude session under a Claude subscription (no API key).

A Claude session (for example a thread in the REAP project) uses this script to
1) write the exact prompt the AI mode would send, 2) answer it with JSON, and
3) check and save the answer. Nothing is saved unless it passes the same checks
as the live AI mode: requirement ids must exist and every quote must be found
in the AAMP (review), or every number must be found in the NARS figures
(drafting). Failed quotes are reported; use --strict to refuse them.

Commands
  python scripts/claude_batch.py prompt review AAMP_FILE SECTION      write the review prompt for one section
  python scripts/claude_batch.py save   review AAMP_FILE SECTION ANSWER.json [--agency NAME] [--local] [--strict]
  python scripts/claude_batch.py prompt draft  NARS_FILE SECTION --agency NAME [--docs FILE ...]
  python scripts/claude_batch.py save   draft  NARS_FILE SECTION ANSWER.json --agency NAME [--local]
  python scripts/claude_batch.py status review AAMP_FILE | status draft NARS_FILE

--local saves to data/local/ai_runs/ (git-ignored) for real agency data.
Without it, runs go to data/ai_runs/ (committed): use that only for made-up sample data.
Prompts are written to runs_tmp/ (git-ignored).
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from portal import aamp_text, drafting, nars, review_ai, saved_runs  # noqa: E402

TMP = ROOT / "runs_tmp"


def _schema(model):
    return json.dumps(model.model_json_schema(), indent=1)


def _aamp(path):
    return aamp_text.extract_text(open(path, "rb"), str(path))


def _load_run(kind, fp, agency, source, local):
    p = saved_runs.path_for(kind, fp, local)
    if p.exists():
        return json.loads(p.read_text()), p
    return saved_runs.new_run(kind, fp, agency, source), p


def prompt_review(a):
    text = _aamp(a.file)
    secs = aamp_text.split_sections(text)
    n = int(a.section)
    from portal import rubric
    body = secs.get(n, "(Section heading not found in the AAMP.)")
    out = [f"# SYSTEM PROMPT\n\n{review_ai.system_prompt()}",
           f"# AAMP TEXT (Section {n} only)\n\n<aamp agency=\"{a.agency or ''}\">\n{body}\n</aamp>",
           f"# REQUEST\n\n{review_ai.section_request(rubric.section(n))}",
           f"# ANSWER FORMAT\n\nReply with JSON only, matching this schema:\n{_schema(review_ai.SectionSuggestion)}"]
    TMP.mkdir(exist_ok=True)
    p = TMP / f"review_{saved_runs.text_fingerprint(text)}_s{n}.prompt.md"
    p.write_text("\n\n".join(out))
    print(p)


def save_review(a):
    text = _aamp(a.file)
    n = int(a.section)
    ans = json.loads(Path(a.answer).read_text())
    reqs = ans.get("requirements", [])
    out, missing = review_ai.check(n, reqs, text)
    unverified = [k for k, v in out.items() if v["verified"] is False]
    print(f"Section {n}: {len(out)} requirements, missing {missing or 'none'}, unverified quotes {unverified or 'none'}")
    if missing or (a.strict and unverified):
        sys.exit("Not saved: fix the answer and run save again.")
    fp = saved_runs.text_fingerprint(text)
    run, p = _load_run("review", fp, a.agency or "", Path(a.file).name, a.local)
    run["sections"][str(n)] = {"requirements": reqs, "overall_observation": ans.get("overall_observation", "")}
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(run, indent=1, ensure_ascii=False))
    print("saved", p)


def _nars(a):
    df = nars.read(a.file)
    return df, nars.facts(df, a.agency)


def _docs(a):
    return {Path(d).name: aamp_text.extract_text(open(d, "rb"), d)[:200000] for d in (a.docs or [])}


def prompt_draft(a):
    df, f = _nars(a)
    n = int(a.section)
    code_md, _ = drafting.draft_code(df, a.agency)
    ctx = drafting._context_block(a.agency, f, _docs(a))["text"]
    out = [f"# SYSTEM PROMPT\n\n{drafting.SYSTEM}", f"# CONTEXT\n\n{ctx}",
           f"# REQUEST\n\n{drafting._section_ask(n, a.agency, code_md.get(n, ''))}",
           f"# ANSWER FORMAT\n\nReply with JSON only, matching this schema:\n{_schema(drafting.DraftSection)}"]
    TMP.mkdir(exist_ok=True)
    p = TMP / f"draft_{saved_runs.nars_fingerprint(df)}_s{n}.prompt.md"
    p.write_text("\n\n".join(out))
    print(p)


def save_draft(a):
    df, f = _nars(a)
    n = int(a.section)
    ans = json.loads(Path(a.answer).read_text())
    code_md, _ = drafting.draft_code(df, a.agency)
    bad = drafting.unsupported_numbers(ans["markdown"], f, _docs(a), code_md.get(n, ""))
    print(f"Section {n}: unsupported numbers {bad or 'none'}")
    if bad and a.strict:
        sys.exit("Not saved: remove or source the numbers above.")
    tables = "\n\n".join(l for l in code_md.get(n, "").split("\n\n") if l.startswith("|"))
    md = ans["markdown"] + (("\n\n**Tables computed from the NARS template:**\n\n" + tables) if tables else "")
    fp = saved_runs.nars_fingerprint(df)
    run, p = _load_run("draft", fp, a.agency, Path(a.file).name, a.local)
    run["sections"][str(n)] = {"markdown": md, "sources_used": ans.get("sources_used", []),
                               "information_needed": ans.get("information_needed", [])}
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(run, indent=1, ensure_ascii=False))
    print("saved", p)


def status(a):
    if a.kind == "review":
        fp = saved_runs.text_fingerprint(_aamp(a.file))
    else:
        fp = saved_runs.nars_fingerprint(nars.read(a.file))
    run = saved_runs.find(a.kind, fp)
    done = sorted(int(k) for k in (run or {}).get("sections", {}))
    print(f"{a.kind} {fp}: done {done}; pending {[n for n in range(1, 12) if n not in done]}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["prompt", "save", "status"])
    ap.add_argument("kind", choices=["review", "draft"])
    ap.add_argument("file")
    ap.add_argument("section", nargs="?")
    ap.add_argument("answer", nargs="?")
    ap.add_argument("--agency", default="")
    ap.add_argument("--docs", nargs="*")
    ap.add_argument("--local", action="store_true")
    ap.add_argument("--strict", action="store_true")
    a = ap.parse_args()
    if a.command == "status":
        return status(a)
    {("prompt", "review"): prompt_review, ("save", "review"): save_review,
     ("prompt", "draft"): prompt_draft, ("save", "draft"): save_draft}[(a.command, a.kind)](a)


if __name__ == "__main__":
    main()
