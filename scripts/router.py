"""Router between the coding apps (Goose, Pi) and the local model: code, not the model, decides which jobs go to Claude.

  python router.py             -> listens on 127.0.0.1:8081 and forwards everything to llama.cpp on 8080 (start-llm.cmd runs this)
  python router.py --selftest  -> check the decision rules
Goose's provider points here (agent-apps\\goose\\config\\custom_providers\\llamacpp_local.json) and so does Pi's
(~/.pi/agent/models.json).

On each new message from the user, sent from inside a git project, it asks the model one narrow question (is this a
change or a question, and how many files) and applies the fixed limits below. Past them it answers Goose itself with an
ask_claude tool call, so the model cannot decide to do the job anyway. As a written rule the model ignored this 2 times
out of 2 ("19 files is manageable"). "local:" at the start of a message skips the router, "claude:" forces the hand-off.
It also cuts the list of skills Goose puts in every chat down to KEEP_SKILLS.
Any error in here falls back to plain forwarding. Standard library only."""
import http.client, json, os, re, sys, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)   # python -I leaves the script's folder out
from assistant_tools import git

UPSTREAM = ("127.0.0.1", int(os.environ.get("LAB_LLAMA_PORT", "8080")))
# The chat model runs on PolyStrata (8091) since 2026-11-26; it answers to both names. Take "qwen36-heretic" out to go back to llama.cpp.
OTHER = {"qwen36-heretic": 8091, "qwen3.6-35b-a3b-ud-q4_k_m": 8091,
         "qwen3.6-35b-a3b-uncensored-heretic-native-mtp-preserved-apex-i-compact": 8091,   # the model on 8091 since 2026-11-27
         "inkling-uncensored": 8093, "inkling-2-mini-uncensored-ad-iq4_xs": 8093}   # Goose's second model, started --lazy
# Two PolyStrata chat models, one graphics card: a request for one unloads the other first (make_room). The model name
# "active" means whichever was asked for last; the figure tool, the claim check and the picture tool use it.
STRATA_PORTS = tuple(int(p) for p in os.environ.get("LAB_STRATA_PORTS", "8091,8093").split(","))
ACTIVE = [None]   # the PolyStrata port used last; None until the first request after a start
PORT = int(os.environ.get("LAB_ROUTER_PORT", "8081"))
LOG = os.path.join(HERE, "router.log")
MAX_CHANGE = 3     # a change that touches more files than this goes to Claude
MIN_PROJECT = 10   # a whole-project question goes to Claude when the project has more tracked files than this
LISTED = 200       # file names shown to the model for the check
QUESTION = """[Router check. Do not act on my previous message yet and do not call tools.]
Project folder: {folder}
Its {count} tracked files:
{listing}

Classify my previous message. Reply with one line of JSON and nothing else:
{{"kind": "change" or "question" or "other", "files": number, "whole_project": true or false}}
- kind: "change" if it asks to create or modify files in this project. "question" if it asks about this project's code without changing it, which includes asking to explain, review or audit it. "other" for anything else (chat, a web lookup, a picture, a note, running one command).
- files: for a change, how many of the files listed above would be modified or created. A project-wide change reaches every file it applies to. 0 when it is not a change.
- whole_project: true only for a question that needs most of the project read to answer (how it works, how the parts fit together, a review, an audit)."""


def log(msg):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(f"{time.strftime('%m-%d %H:%M:%S')} {msg}\n")


def text_of(message):
    content = message.get("content") or ""
    if isinstance(content, list):
        content = "\n".join(p.get("text", "") for p in content if isinstance(p, dict) and p.get("type") == "text")
    return content.strip()


CONTEXT = re.compile(r"\s*<turn-context>.*?</turn-context>", re.S)   # Goose adds this to each user message: the time and its folder


# Goose lists every skill in ~/.claude/skills in each chat, with its skills switch on or off: 36 of them, about 6,000
# tokens of descriptions written for Claude. Only the ones named here stay; add a name to let a skill through.
KEEP_SKILLS = {"ponytail"}
SKILLS = re.compile(r"(?<=\n# Skills\n)(.*?)(?=\n# |\Z)", re.S)   # Goose's list, up to its next heading


def trim_skills(messages):
    """Cuts Goose's skills list down to KEEP_SKILLS. True when it changed the system message."""
    system = messages[0] if messages else {}
    if not isinstance(system.get("content"), str):
        return False

    def kept(block):
        out, keep = [], True   # the lines before the first "- name: " entry are the list's own heading text
        for line in block.group(1).split("\n"):
            entry = re.match(r"- ([\w.-]+): ", line)
            if entry:
                keep = entry.group(1) in KEEP_SKILLS
            if keep:
                out.append(line)
        return "\n".join(out).rstrip("\n") + "\n\n"

    trimmed = SKILLS.sub(kept, system["content"], count=1)
    changed = trimmed != system["content"]
    system["content"] = trimmed
    return changed


def project_folder(messages):
    """The folder the app is working in, when it is inside a git project. Goose states it at the end of each user
    message, Pi in a <cwd> block in its system message."""
    found = (re.search(r"<working-directory>(.*?)</working-directory>", text_of(messages[-1]), re.S)
             or re.search(r"<cwd>(.*?)</cwd>", text_of(messages[0]), re.S))
    folder = os.path.normpath(found.group(1).strip()) if found else ""
    return folder if os.path.isdir(folder) and git(folder, "rev-parse", "--is-inside-work-tree") == "true" else None


def decide(text, verdict, tracked):
    """'change' (Claude edits), 'read' (Claude answers) or None (the local model keeps the job)."""
    forced = text.lower().startswith(("claude:", "codex:"))
    if verdict.get("kind") == "change" and (forced or int(verdict.get("files") or 0) > MAX_CHANGE):
        return "change"
    if forced or (verdict.get("kind") == "question" and verdict.get("whole_project") is True and tracked > MIN_PROJECT):
        return "read"   # the prefix is an explicit call: a PDF read classed "other" stayed local on 2026-11-23
    return None


INKLING_CAPS = {"thinking_budget_tokens": 4096, "max_tokens": 16384}


def cap_inkling(body, model):
    """Give an Inkling request the caps above unless it sets its own. True when the body changed."""
    if "inkling" not in str(model).lower():
        return False
    missing = {k: v for k, v in INKLING_CAPS.items() if k not in body}
    body.update(missing)
    return bool(missing)


def upstream(model=None):
    if model == "active":
        return ("127.0.0.1", ACTIVE[0] or STRATA_PORTS[0])
    return ("127.0.0.1", OTHER.get(model, UPSTREAM[1]))


def make_room(port):
    """Before a request goes to a PolyStrata model: when it is not the one used last, unload the other so only one is on
    the card. The model asked for loads by itself on the request (about 30 to 45 s)."""
    if port not in STRATA_PORTS or port == ACTIVE[0]:
        return
    try:   # the model asked for is not running: leave the other one on the card (the request itself then fails with 502)
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        c.request("GET", "/v1/status")
        c.getresponse().read()
        c.close()
    except OSError:
        return
    log(f"chat model on the card: port {ACTIVE[0]} -> {port}")
    ACTIVE[0] = port
    for other in STRATA_PORTS:
        if other != port:
            try:
                c = http.client.HTTPConnection("127.0.0.1", other, timeout=60)
                c.request("POST", "/v1/unload", body="{}", headers={"Content-Type": "application/json"})
                c.getresponse().read()
                c.close()
            except OSError:
                pass   # that server is not running: nothing to unload


def ask_model(body, folder, files):
    """The model's one-line verdict on the user's last message. The request keeps the chat's own start (tools, earlier
    messages) so llama.cpp reuses what it has already read, and the real request after it does too."""
    listing = "\n".join(files[:LISTED]) + (f"\n... and {len(files) - LISTED} more" if len(files) > LISTED else "")
    check = {**body, "stream": False, "max_tokens": 200, "temperature": 0, "tool_choice": "none",
             "chat_template_kwargs": {"enable_thinking": False},   # a count, not a problem to think through
             "messages": body["messages"] + [{"role": "user", "content": QUESTION.format(folder=folder, count=len(files), listing=listing)}]}
    for key in ("stream_options", "max_completion_tokens", "thinking_budget_tokens"):   # the app's own limits, not this check's
        check.pop(key, None)
    make_room(upstream(body.get("model"))[1])
    conn = http.client.HTTPConnection(*upstream(body.get("model")), timeout=120)
    try:
        conn.request("POST", "/v1/chat/completions", body=json.dumps(check).encode("utf-8"), headers={"Content-Type": "application/json"})
        answer = json.loads(conn.getresponse().read())["choices"][0]["message"].get("content") or ""
    finally:
        conn.close()
    return json.loads(re.search(r"\{.*\}", answer, re.S).group(0))


def route(body):
    """A hand-off to send back to Goose in place of the model's answer: (tool name, arguments, note), or None to forward."""
    messages = body.get("messages") or []
    names = [t.get("function", {}).get("name", "") for t in body.get("tools") or []]
    tool = next((n for n in names if n.endswith("ask_claude")), None)
    background = next((n for n in names if n.endswith("__delegate") or n == "pc_delegate"), None)
    if not tool or len(messages) < 2 or messages[-1].get("role") != "user":   # no Claude tool, or the model is mid-task
        return None
    text = CONTEXT.sub("", text_of(messages[-1])).strip()
    if not text or text.lower().startswith("local:"):
        return None
    folder = project_folder(messages)
    if not folder:
        return None
    files = (git(folder, "ls-files") or "").splitlines()
    start = time.time()
    verdict = ask_model(body, folder, files)
    where = decide(text, verdict, len(files))
    log(f"{where or 'local'} ({time.time() - start:.1f} s, {verdict}, {len(files)} files): {text[:80]!r}")
    if not where:
        return None
    earlier = [f"{m['role']}: {t[:500]}" for m in messages[1:-1] if m.get("role") in ("user", "assistant") and (t := CONTEXT.sub("", text_of(m)).strip())][-4:]
    task = (re.sub(r"^(claude|codex):\s*", "", text, flags=re.I) + f"\n\nProject folder: {folder}"
            + ("\n\nEarlier in the chat, for context only:\n" + "\n".join(earlier) if earlier else ""))
    if where == "change" and background:   # its own branch, in the background: Claude first, Codex as backup (decided 2026-11-23)
        engine = "codex" if text.lower().startswith("codex:") else "auto"
        return background, {"task": task, "project": folder, "engine": engine}, (
            f"Router: this change reaches about {verdict.get('files')} files, so it goes to "
            + ("Codex" if engine == "codex" else "Claude (Codex if Claude is out of usage)") + " as a background job.")
    arguments = {"task": task, "change": folder} if where == "change" else {"task": task, "files": [folder]}
    session = last_session(messages)
    if session:   # Claude already read this project earlier in the chat: carry on from there
        arguments["session"] = session
    if where == "change":
        return tool, arguments, f"Router: this change reaches about {verdict.get('files')} files, so it goes to Claude."
    return tool, arguments, ("Router: you asked for Claude, so it goes to Claude." if text.lower().startswith("claude:")
                             else "Router: this is a question about the whole project, so it goes to Claude.")


def last_session(messages):
    """The Claude session id in the newest ask_claude answer of this chat, if there is one."""
    for m in reversed(messages):
        found = m.get("role") == "tool" and re.search(r"\[Claude session ([\w-]+):", text_of(m))
        if found:
            return found.group(1)


class Router(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def forward(self, body=None, model=None):
        skip = ("host", "content-length", "connection", "transfer-encoding")
        make_room(upstream(model)[1])
        conn = http.client.HTTPConnection(*upstream(model), timeout=900)
        try:
            conn.request(self.command, self.path, body=body, headers={k: v for k, v in self.headers.items() if k.lower() not in skip})
            reply = conn.getresponse()
            self.send_response(reply.status)
            for k, v in reply.getheaders():
                if k.lower() not in skip:
                    self.send_header(k, v)
            self.end_headers()   # no length: the reply ends when this connection closes, which is how a stream is passed on
            while chunk := reply.read1(65536):
                self.wfile.write(chunk)
                self.wfile.flush()
        except ConnectionRefusedError:
            self.send_error(502, "the local model server is not running (PolyStrata on port 8091 for the chat model, llama.cpp on 8080 for the others)")
        except (BrokenPipeError, ConnectionError):
            pass   # Goose stopped listening; closing the connection below stops the model too
        finally:
            conn.close()

    def hand_off(self, body, tool, arguments, note):
        call = {"index": 0, "id": f"call_router_{int(time.time() * 1000)}", "type": "function",
                "function": {"name": tool, "arguments": json.dumps(arguments)}}
        base = {"id": f"chatcmpl-router-{int(time.time())}", "created": int(time.time()), "model": body.get("model")}
        usage = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
        if body.get("stream"):
            chunks = [{"delta": {"role": "assistant", "content": note}, "finish_reason": None},
                      {"delta": {"tool_calls": [call]}, "finish_reason": None}, {"delta": {}, "finish_reason": "tool_calls"}]
            out = "".join("data: " + json.dumps({**base, "object": "chat.completion.chunk", "choices": [{"index": 0, **c}]}) + "\n\n" for c in chunks)
            out += "data: " + json.dumps({**base, "object": "chat.completion.chunk", "choices": [], "usage": usage}) + "\n\ndata: [DONE]\n\n"
            kind = "text/event-stream"
        else:
            del call["index"]
            out = json.dumps({**base, "object": "chat.completion", "usage": usage, "choices": [
                {"index": 0, "finish_reason": "tool_calls", "message": {"role": "assistant", "content": note, "tool_calls": [call]}}]})
            kind = "application/json"
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.end_headers()
        self.wfile.write(out.encode("utf-8"))

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        model = None
        if self.path.endswith("/chat/completions"):
            try:
                parsed = json.loads(body)
                model = parsed.get("model")
                changed = trim_skills(parsed.get("messages") or [])
                # Inkling ran away 4 times in one Goose job on PolyStrata (28K to 117K tokens in a single reply, 2026-11-27);
                # PolyStrata sets no thinking cap of its own, so cap it here unless the app asked for something else.
                changed = cap_inkling(parsed, model) or changed
                if changed:
                    body = json.dumps(parsed, ensure_ascii=False).encode("utf-8")
                if os.environ.get("ROUTER_DUMP"):   # for looking at what Goose sends
                    with open(os.environ["ROUTER_DUMP"], "w", encoding="utf-8") as f:
                        json.dump(parsed, f, indent=1)
                answer = route(parsed)
                if answer:
                    return self.hand_off(parsed, *answer)
            except Exception as e:   # the router must never be the reason a chat fails
                log(f"router error, forwarded instead: {e!r}")
        self.forward(body, model)

    def do_GET(self):
        self.forward()


def selftest():
    change, question = {"kind": "change", "files": 19}, {"kind": "question", "files": 0, "whole_project": True}
    assert upstream() == upstream("qwen38-heretic") == UPSTREAM and upstream("qwen36-heretic")[1] == upstream("qwen3.6-35b-a3b-ud-q4_k_m")[1] == 8091
    assert upstream("inkling-uncensored")[1] == 8093 and upstream("active")[1] == (ACTIVE[0] or 8091)
    b = {"max_tokens": 5}
    assert cap_inkling(b, "inkling-2-mini-x") and b == {"max_tokens": 5, "thinking_budget_tokens": 4096}
    assert not cap_inkling(b, "inkling-2-mini-x") and not cap_inkling({}, "qwen36-heretic")
    assert decide("replace every print", change, 20) == "change"
    assert decide("fix the discount", {"kind": "change", "files": 2}, 20) is None
    assert decide("Claude: fix the discount", {"kind": "change", "files": 2}, 20) == "change"   # the word forces it
    assert decide("codex: fix the discount", {"kind": "change", "files": 2}, 20) == "change"
    assert decide("how does it fit together", question, 177) == "read"
    assert decide("how does it fit together", question, 6) is None                             # small enough to read itself
    assert decide("what does discount do", {"kind": "question", "whole_project": False}, 177) is None
    assert decide("claude: read the pdf in here", {"kind": "other"}, 1) == "read"              # the word forces it, whatever the kind
    assert decide("x", {"kind": "change", "files": None}, 20) is None and decide("x", {}, 20) is None
    assert text_of({"content": [{"type": "text", "text": " hi "}, {"type": "image_url"}]}) == "hi"
    chat = [{"role": "tool", "content": "x [Claude session aaa-1: pass it]"}, {"role": "user", "content": "[Claude session zzz: no]"},
            {"role": "tool", "content": [{"type": "text", "text": "y\n[Claude session bbb-2: pass it]"}]}, {"role": "tool", "content": "tests ok"}]
    assert last_session(chat) == "bbb-2" and last_session(chat[:2]) == "aaa-1" and last_session(chat[1:2]) is None   # newest, tool answers only
    said = {"content": f"fix it\n<turn-context>\n<working-directory>{HERE}\\no-such-folder</working-directory>\n</turn-context>"}
    assert CONTEXT.sub("", text_of(said)) == "fix it" and project_folder([{}, said]) is None   # a missing folder is not a project
    top = git(HERE, "rev-parse", "--show-toplevel")   # None while this folder is not a git project
    if top:   # Pi's form: forward slashes, in the system message
        assert project_folder([{"content": f"...\n<cwd>\n{top}\n</cwd>"}, {"content": "hi"}]) == os.path.normpath(top)
    prompt = {"content": "# Additional Instructions:\n\n# Skills\n\nYou have these skills:\n- pool: run many\nagents\n\n- ponytail: lazy dev\n- ponytail-audit: audit\n\n\n# Extensions\n\n- pool: not a skill"}
    assert trim_skills([prompt]) and not trim_skills([prompt]) and not trim_skills([{"content": "no list"}]) and not trim_skills([])
    assert prompt["content"] == "# Additional Instructions:\n\n# Skills\n\nYou have these skills:\n- ponytail: lazy dev\n\n\n# Extensions\n\n- pool: not a skill"
    print("selftest ok")


if __name__ == "__main__":
    if sys.argv[1:] == ["--selftest"]:
        selftest()
    else:
        ThreadingHTTPServer.allow_reuse_address = False   # on Windows the default lets a second copy share the port
        try:
            server = ThreadingHTTPServer(("127.0.0.1", PORT), Router)
        except OSError:   # the port is taken: a router is already running (start-llm.cmd and open-local-ai.cmd both start one)
            sys.exit(0)
        server.serve_forever()
