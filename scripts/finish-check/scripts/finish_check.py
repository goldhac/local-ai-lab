"""Goose hook (2026-11-24): before the model ends a turn in which it wrote a document, make it check that document once.
Research: checks at the moment of finishing work better than rules in the prompt (Claude Code / Goose Stop hooks).
Events: UserPromptSubmit resets, PostToolUse records the working folder, Stop blocks at most MAX_BLOCKS times a turn.
State lives in %TEMP%\\goose-finish-check\\<session>.json. Logs go to stderr only: stdout is Goose's decision channel."""
import glob, json, os, re, sys, tempfile, time

STATE_DIR = os.path.join(tempfile.gettempdir(), "goose-finish-check")
DOCS = (".pdf", ".docx", ".md", ".txt", ".html", ".tex")
MAX_BLOCKS = 5   # 1 checklist + up to 2 rounds of auditor flags + 2 rounds of claim-by-claim (CoVe) flags
COVE_BUDGET = 300   # seconds; hooks.json gives the Stop hook 400


def load(sid):
    try:
        with open(os.path.join(STATE_DIR, f"{sid}.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {"turn_start": time.time(), "dirs": [], "blocks": 0, "last_block": 0}


def save(sid, st):
    os.makedirs(STATE_DIR, exist_ok=True)
    with open(os.path.join(STATE_DIR, f"{sid}.json"), "w", encoding="utf-8") as f:
        json.dump(st, f)


def describe(path):
    """A fact the model cannot argue with: pages for a PDF, words otherwise."""
    try:
        if path.lower().endswith(".pdf"):
            from pypdf import PdfReader
            r = PdfReader(path)
            words = sum(len((p.extract_text() or "").split()) for p in r.pages)
            return f"{len(r.pages)} page(s), ~{words} words"
        if path.lower().endswith(".docx"):
            import zipfile, re
            xml = zipfile.ZipFile(path).read("word/document.xml").decode("utf-8", "replace")
            return f"~{len(re.sub(r'<[^>]+>', ' ', xml).split())} words"
        with open(path, encoding="utf-8", errors="replace") as f:
            return f"~{len(f.read().split())} words"
    except Exception as e:   # a locked or half-written file: say so rather than fail the hook
        return f"could not open ({type(e).__name__})"


def changed_docs(st):
    found = []
    for d in st["dirs"]:
        for p in glob.glob(os.path.join(d, "**", "*"), recursive=True)[:5000]:
            if p.lower().endswith(DOCS) and not os.path.basename(p).startswith("~$") and os.path.isfile(p) and os.path.getmtime(p) > max(st["turn_start"], st["last_block"]):
                found.append(p)
    return sorted(found, key=os.path.getmtime)[-6:]


WORD = re.compile(r"Word\.Application|docx2pdf|win32com\.client\.(Dispatch|DispatchEx|gencache\.EnsureDispatch)\(\s*['\"]Word|comtypes\.client\.CreateObject\(\s*['\"]Word", re.I)


def word_automation(ev):
    """A reason to block a shell call that drives Microsoft Word, or '' . On this PC Word opened without a window hangs
    on a hidden dialog: one H3 run lost ~15 of its 30 minutes to three ~300 s hangs (2026-11-24), and a direct test
    hung past 90 s. The script the command runs is read too, since the model writes convert.py and then runs it."""
    if not str(ev.get("tool_name", "")).endswith("shell"):
        return ""
    cmd = str((ev.get("tool_input") or {}).get("command", ""))
    text = cmd
    for m in re.finditer(r"\"([^\"]+\.(?:py|ps1))\"|'([^']+\.(?:py|ps1))'|(\S+\.(?:py|ps1))\b", cmd):
        f = next(g for g in m.groups() if g)
        path = f if os.path.isabs(f) else os.path.join(str(ev.get("working_dir") or ""), f)
        try:
            text += open(path, encoding="utf-8", errors="replace").read()
        except OSError:
            pass
    if not WORD.search(text):
        return ""
    return ("Blocked: Microsoft Word automation hangs on this PC (Word starts without a window and waits on a hidden dialog). "
            "Write the text as a Markdown file and turn it into the PDF with pc__make_pdf (Times New Roman, 1-inch margins, "
            "reports the page count). Keep a .docx from python-docx only if the task asks for one.")


def computed_numbers(sid):
    """Numbers printed by calculations the model ran this session (shell commands that run Python), from Goose's
    session database. Research: require each number to be in a source or a tool output of the same run."""
    import sqlite3
    root = os.environ.get("GOOSE_PATH_ROOT") or os.path.join(os.environ.get("APPDATA", ""), "Block", "goose")
    db = os.path.join(root, "data", "sessions", "sessions.db")
    if not sid or not os.path.exists(db):
        return set()
    c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    calc, nums = set(), set()
    for (cj,) in c.execute("select content_json from messages where session_id = ? order by id", (sid,)):
        for p in json.loads(cj):
            if p.get("type") == "toolRequest":
                args = json.dumps((p.get("toolCall") or {}).get("value", {}).get("arguments", {}))
                # shortcut: a calculation is a python command that doesn't build a document (which would echo the draft)
                if re.search(r"python", args, re.I) and not re.search(r"docx|reportlab|fpdf|Document\(|write\(", args):
                    calc.add(p.get("id"))
            elif p.get("type") == "toolResponse" and p.get("id") in calc:
                text = json.dumps(p.get("toolResult", {}))
                nums |= {m.replace(",", "") for m in re.findall(r"\d[\d,]*\.?\d*", text)}
    c.close()
    return {re.sub(r"\.0+$", "", n.rstrip(".")) for n in nums}


def audit_flags(out, st):
    """Claims in `out` that no source PDF in the working folders supports, as lines for the model; '' if none or on error."""
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import audit
        stem = re.sub(r"(_final|_updated|_v\d+)$", "", os.path.splitext(os.path.basename(out))[0])
        # shortcut: every other PDF counts as a source, earlier drafts included; lenient, never blames a true claim
        sources = sorted({p for d in st["dirs"] for p in glob.glob(os.path.join(d, "**", "*.pdf"), recursive=True)[:200]
                          if not os.path.basename(p).startswith(stem)})
        layout = []
        if out.lower().endswith(".pdf"):
            layout = [f"- LAYOUT: {p}. Rebuild the PDF from a Markdown file with pc__make_pdf." for p in audit.layout_problems(out)]
        if not sources:
            return "\n".join(layout)
        r = audit.audit(out, sources, computed_numbers(st.get("sid", "")))
        st["main"] = r["main"]   # for the claim-by-claim check
        lines = layout + [f"- number {u['number']} appears in no source: \"{u['context']}\"" for u in r["unsourced_numbers"]]
        lines += [f"- {b['cited']} does not exist in the sources: \"{b['context']}\"" for b in r["bad_citations"]]
        lines += [f"- this quote is not the words of {os.path.basename(r['main'])}"
                  + (f" (it is {q['from']}'s wording)" if q.get("from") else "")
                  + f"; quote the paper exactly, as pc__search_document shows it, or drop the quote marks and the attribution: \"{q['quote']}\""
                  for q in r["misquotes"]]
        lines += [f"- {w['number']} appears in the sources but never in {w['unit']}; check what {w['number']} measures with pc__search_document" for w in r["unit_swaps"]]
        lines += [f"- {e['number']} {e['unit']}: no source gives an energy figure of {e['number']} {e['unit']}. Use a figure a source "
                  "states in that unit (search for it with pc__search_document), or compute it in Python from such figures, or drop it"
                  for e in r["energy"]]
        lines += [f"- {', '.join(m['numbers_not_there'])} is not in {m['cited']} of {os.path.basename(r['main'])}: \"{m['context']}\"" for m in r["misplaced"]]
        lines += [f"- reuses the wording of {c['from']} (if that is the brief's own example or the abstract, replace it with "
                  f"a point of your own; don't just reword it): \"{c['context']}\"" for c in r["copied"]]
        return "\n".join(lines[:10])
    except Exception as e:
        sys.stderr.write(f"finish_check audit failed: {e!r}\n")
        return ""


def cove_flags(out, st):
    """Sentences a fresh-context model call finds the paper contradicts (cove.py), as lines for the model; '' if none.
    Runs after the auditor is clean, so mechanical errors are fixed first: once on the whole document (~4-5 min a
    critique), then once more on only the sentences the model rewrote. A 2026-11-24 run fixed a flagged reuse-type
    slip into another wrong reuse claim that nothing re-read."""
    if st.get("cove_runs", 0) >= 2 or not st.get("main"):
        return ""
    st["cove_runs"] = st.get("cove_runs", 0) + 1
    st["cove_done"] = st["cove_runs"] >= 2
    log = os.path.join(STATE_DIR, "cove.log")
    try:
        import cove
        with open(log, "a", encoding="utf-8") as f:
            f.write(f"{time.ctime()} start {out}\n")
        r = cove.check(out, st["main"], budget=COVE_BUDGET, skip=set(st.get("cove_seen", [])))
        st["cove_seen"] = st.get("cove_seen", []) + [x["claim"] for x in r["all"]]
        with open(log, "a", encoding="utf-8") as f:
            f.write(f"{time.ctime()} done {r['checked']}/{r['total']} in {r['seconds']} s, {len(r['wrong'])} wrong\n")
        return "\n".join(f"- \"{c['claim']}\"\n  the paper: \"{c['paper']}\"" for c in r["wrong"][:5])
    except Exception as e:
        sys.stderr.write(f"finish_check cove failed: {e!r}\n")
        return ""


def main():
    ev = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace") or "{}")
    sid = str(ev.get("session_id") or "none").replace(os.sep, "_")
    event = ev.get("event")
    if event == "UserPromptSubmit":
        save(sid, {"turn_start": time.time(), "dirs": load(sid)["dirs"], "blocks": 0, "last_block": 0})
        return
    if event == "PreToolUse":
        why = word_automation(ev)
        if why:
            sys.stdout.write(json.dumps({"decision": "block", "reason": why}))
        return
    st = load(sid)
    if event == "PostToolUse":
        d = ev.get("working_dir")
        if d and os.path.isdir(d) and d not in st["dirs"]:
            st["dirs"] = (st["dirs"] + [d])[-3:]
            save(sid, st)
        return
    if event != "Stop" or st["blocks"] >= MAX_BLOCKS:
        return
    docs = changed_docs(st)
    if not docs and st["blocks"] >= 1 and not st.get("cove_done") and os.path.isfile(st.get("target", "")):
        docs = [st["target"]]   # unchanged since the last block, but the claim-by-claim check hasn't run on it yet
    if not docs:
        return
    st["sid"] = sid
    target = max([d for d in docs if d.lower().endswith(".pdf")] or docs[-1:], key=os.path.getmtime)   # the hand-in
    st["target"] = target
    flags = audit_flags(target, st)
    if st["blocks"] >= 1 and not flags:   # the checklist goes out once; later blocks only for claims the checks still flag
        wrong = cove_flags(target, st)
        save(sid, st)
        if not wrong:
            return
        st["blocks"] += 1
        st["last_block"] = time.time()
        save(sid, st)
        sys.stdout.write(json.dumps({"decision": "block", "reason": (
            f"Before you finish: a separate check read each sentence of {os.path.basename(target)} against the matching passages "
            f"of {os.path.basename(st['main'])}, and these sentences say something the paper contradicts:\n{wrong}\n"
            "For each one, run pc__search_document on its key words and read the passage. If the paper says something "
            "different (a different kind, method or condition), rewrite the sentence to match the paper, or delete it. "
            "If the sentence is right and the check misread it, keep it. Then rebuild the file and give your final reply.")}))
        return
    st["blocks"] += 1
    st["last_block"] = time.time()
    save(sid, st)
    files = "; ".join(f"{os.path.basename(p)}: {describe(p)}" for p in docs)
    if flags:
        reason = (f"Before you finish: a script checked {os.path.basename(target)} (its page layout, and its claims against the "
                  f"source files) and found problems:\n{flags}\nFix any LAYOUT problem first. For each claim, run pc__search_document on the claim's words. If the source "
                  "has it under a different Section/Table/Figure, use that label. A flagged number is in no source and in no output of a Python "
                  "calculation you ran: compute it now with Python and use the printed result, or delete the claim. Never replace it "
                  f"with another guess. Then rebuild the file and give your final reply. Files changed this turn: {files}.")
        if st["blocks"] == 1:   # the first stop also gets the length / own-points checks below
            reason += (" Also check any length or page limit in the task against those counts, and that each point is your own, "
                       "not a restatement of an example or guiding question from the brief.")
        sys.stdout.write(json.dumps({"decision": "block", "reason": reason}))
        return
    reason = (f"Before you finish, check what you wrote. Files changed this turn: {files}. "
              "1) Every Section, Table or Figure number you cite: confirm it with pc__search_document in the source; fix any that are wrong. "
              "2) Every number you computed or estimated: recompute it with Python in the shell and use that result. "
              "3) Any length or page limit in the task: compare it with the counts above and cut if over. "
              "4) Make sure each point is your own, not a restatement of an example or guiding question from the brief. "
              "Fix what fails, rebuild the file if needed, then give your final reply saying what you checked.")
    sys.stdout.write(json.dumps({"decision": "block", "reason": reason}))


if __name__ == "__main__":
    try:
        main()
    except Exception as e:   # never wedge a session: no decision means Goose ends the turn normally
        sys.stderr.write(f"finish_check failed: {e!r}\n")
