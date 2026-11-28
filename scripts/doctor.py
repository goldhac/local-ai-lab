"""Health check for the whole local AI stack. Run after a restart, an update or any change:

  python -I doctor.py           -> everything, including one real tool call through the router (loads the model, ~30-60 s)
  python -I doctor.py --quick   -> skip the model call (~15 s)

Read-only: it never starts, stops or loads anything except that one chat request. Exit code 0 = all PASS.
"""
import ctypes, filecmp, json, os, re, subprocess, sys, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
HOME = os.path.expanduser("~")
STRATA = tuple(int(p) for p in os.environ.get("LAB_STRATA_PORTS", "8091,8093").split(","))
ROUTER = int(os.environ.get("LAB_ROUTER_PORT", "8081"))
results = []


def check(name, fn):
    t = time.time()
    try:
        status, detail = fn()
    except Exception as e:
        status, detail = "FAIL", f"{type(e).__name__}: {e}"
    results.append(status)
    print(f"{status:4}  {name:30} {detail}  ({time.time() - t:.1f}s)", flush=True)


def get(url, body=None, timeout=5):
    req = urllib.request.Request(url, None if body is None else json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read()
    try:
        return r.status, json.loads(raw)
    except ValueError:
        return r.status, raw[:200]


def port_owners():
    """{port: process name} for everything listening on 127.0.0.1."""
    out = subprocess.run(["netstat", "-ano", "-p", "TCP"], capture_output=True, text=True).stdout
    pids = {int(m[1]): int(m[2]) for m in re.finditer(r"127\.0\.0\.1:(\d+)\s+\S+\s+LISTENING\s+(\d+)", out)}
    names = {}
    for line in subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True).stdout.splitlines():
        parts = line.strip('"').split('","')
        if len(parts) > 1 and parts[1].isdigit():
            names[int(parts[1])] = parts[0]
    return {port: names.get(pid, f"pid {pid}") for port, pid in pids.items()}


OWNERS = port_owners()
# port: (what, process it must be, required). ComfyUI is normally stopped between jobs; Inkling is started lazily.
E = lambda name, default: int(os.environ.get(name, default))
PORTS = {E("LAB_LLAMA_PORT", 8080): ("llama.cpp chat page", "llama-server", True), ROUTER: ("router (Goose, Pi)", "python", True),
         STRATA[0]: ("PolyStrata, default model", "python", True), STRATA[-1]: ("PolyStrata, Inkling", "python", False),
         E("LAB_IMAGES_PORT", 8189): ("image server", "python", True), E("LAB_COMFY_PORT", 8188): ("ComfyUI", "python", False)}


def port(p):
    what, proc, required = PORTS[p]

    def fn():
        owner = OWNERS.get(p)
        if not owner:
            return ("FAIL" if required else "info"), f"{what}: nothing listening"
        if proc not in owner.lower():
            return "FAIL", f"{what}: held by {owner}, expected {proc} (port clash)"
        return "PASS", f"{what}: {owner}"
    return fn


def models():
    out = []
    for p in (8091, 8093):
        try:
            s = get(f"http://127.0.0.1:{p}/v1/status")[1]
            out.append(f"{p} {s.get('model', '?')[:40]} {'LOADED' if s.get('loaded') else 'unloaded'}")
        except Exception:
            pass
    loaded = [o for o in out if "LOADED" in o]
    if len(loaded) > 1:
        return "FAIL", "two models on the card: " + "; ".join(loaded)
    return "PASS", "; ".join(out) or "no PolyStrata server answered"


def default_model():
    s = get(f"http://127.0.0.1:{STRATA[0]}/v1/status")[1]
    m = s.get("model", "")
    return ("PASS" if "apex-i-compact" in m else "FAIL"), m


def memory():
    class M(ctypes.Structure):
        _fields_ = [("len", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in
                    ("total", "avail", "pt", "pa", "vt", "va", "ve")]
    m = M(); m.len = ctypes.sizeof(M)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    free = m.avail / 2**30
    used, total = map(int, subprocess.run(["nvidia-smi", "--query-gpu=memory.used,memory.total", "--format=csv,noheader,nounits"],
                                         capture_output=True, text=True).stdout.split(","))
    # the loaded default model needs ~7-8 GB of RAM on PolyStrata; under 8 GB free before loading means paging
    status = "PASS" if free >= 8 else "WARN"
    return status, f"RAM free {free:.1f} of {m.total / 2**30:.0f} GB; VRAM used {used} of {total} MiB" + \
        ("  (close Chrome/Edge/Codex before heavy work)" if status == "WARN" else "")


def lock():
    sys.path.insert(0, HERE)
    import image_tool
    h = image_tool.lock_holder()
    if not h:
        chat = any(get(f"http://127.0.0.1:{p}/v1/status")[1].get("loaded") for p in STRATA if OWNERS.get(p))
        used = image_tool.gpu_used_mib()
        if used > 4000 and not chat:   # the desktop alone uses 1.5-3 GB
            return "WARN", f"free, but {used} MiB of VRAM is in use with no chat model loaded: a job outside the lock is on the card"
        return "PASS", "free"
    if image_tool._alive(h.get("pid", 0)):
        return "info", f"held by {h.get('owner')} (pid {h.get('pid')}) since {h.get('since')}"
    return "WARN", f"stale lock from dead pid {h.get('pid')} ({h.get('owner')}); the next job takes it over"


def same_files(src, dst, label):
    def fn():
        if not os.path.isdir(dst):
            return "FAIL", f"installed copy missing: {dst}"
        names = [n for n in os.listdir(src) if os.path.isfile(os.path.join(src, n))]
        diff = [n for n in names if not os.path.exists(os.path.join(dst, n)) or not filecmp.cmp(os.path.join(src, n), os.path.join(dst, n), shallow=False)]
        return ("PASS", f"{len(names)} files match") if not diff else ("FAIL", f"{label} differs from the project copy: {', '.join(diff)}")
    return fn


def goose_config(live):
    """Goose rewrites config.yaml and permission.yaml itself (drops comments, adds approvals), so compare what matters:
    the top-of-mind file is read from the project, and every project permission entry is still in the live list."""
    def fn():
        src = os.environ["LAB_GOOSE_CONFIG_SRC"]
        with open(os.path.join(live, "config.yaml"), encoding="utf-8") as f:
            cfg = f.read()
        problems = [] if os.path.join(src, "top-of-mind.md").lower() in cfg.lower() else ["top-of-mind path"]
        entries = lambda p: {l.strip() for l in open(p, encoding="utf-8") if l.strip().startswith("- ")}
        missing = entries(os.path.join(src, "permission.yaml")) - entries(os.path.join(live, "permission.yaml"))
        problems += [f"permission {m[2:]}" for m in sorted(missing)]
        return ("PASS", "top-of-mind and permissions in place") if not problems else ("FAIL", "live Goose config lacks: " + ", ".join(problems))
    return fn


def selftest(path):
    def fn():
        r = subprocess.run([sys.executable, "-I", path, "--selftest"], capture_output=True, text=True, timeout=120, cwd=HERE)
        last = (r.stdout.strip().splitlines() or [""])[-1]
        if r.returncode == 0 and "selftest ok" in last:
            return "PASS", "selftest ok"
        return "FAIL", (r.stderr.strip().splitlines() or [last])[-1][:200]
    return fn


def tool_call():
    import image_tool
    loaded = any(get(f"http://127.0.0.1:{p}/v1/status")[1].get("loaded") for p in STRATA if OWNERS.get(p))
    if not loaded and (image_tool.lock_holder() or image_tool.gpu_used_mib() > 4000):
        return "info", "skipped: loading the model now would fight the job that is on the card"
    body ={"model": "qwen36-heretic", "max_tokens": 3000, "messages": [{"role": "user", "content": "What time is it? Use the tool."}],
            "tools": [{"type": "function", "function": {"name": "get_time", "description": "Current local time",
                                                        "parameters": {"type": "object", "properties": {}}}}]}
    t = time.time()
    _, r = get(f"http://127.0.0.1:{ROUTER}/v1/chat/completions", body, timeout=240)
    calls = r["choices"][0]["message"].get("tool_calls") or []
    ok = any(c["function"]["name"] == "get_time" for c in calls)
    return ("PASS" if ok else "FAIL"), f"{'tool called' if ok else 'no tool call'} via router in {time.time() - t:.0f}s"


if __name__ == "__main__":
    print(f"Local AI health check, {time.strftime('%Y-%m-%d %H:%M')}\n")
    for p in PORTS:
        check(f"port {p}", port(p))
    check("models on the card", models)
    check("default model is APEX", default_model)
    check("memory", memory)
    check("GPU lock", lock)
    check("finish-check plugin copy", same_files(os.path.join(HERE, r"finish-check\scripts"),
                                                 os.path.join(HOME, r".agents\plugins\finish-check\scripts"), "installed plugin"))
    if os.environ.get("LAB_GOOSE_CONFIG_SRC"):   # your own copy of the Goose config to compare the live one against
        goose = os.path.join(os.environ.get("APPDATA", ""), r"Block\goose\config")
        check("Goose config", goose_config(goose))
        check("Goose model provider", same_files(os.path.join(os.environ["LAB_GOOSE_CONFIG_SRC"], "custom_providers"),
                                                 os.path.join(goose, "custom_providers"), "Goose provider"))
    for script in ("router.py", "assistant_tools.py", "image_tool.py", r"finish-check\scripts\audit.py",
                   r"finish-check\scripts\cove.py"):
        check(f"selftest {os.path.basename(script)}", selftest(os.path.join(HERE, script)))
    if "--quick" not in sys.argv:
        check("tool call through router", tool_call)
    fails, warns = results.count("FAIL"), results.count("WARN")
    print(f"\n{'ALL PASS' if not fails else f'{fails} FAIL'}{f', {warns} WARN' if warns else ''}")
    sys.exit(1 if fails else 0)
