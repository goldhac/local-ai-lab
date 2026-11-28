"""Stage 1 speed tests: run setting variants of the chat model back to back on a private llama.cpp server.

  python -I stage1.py check                      start the server, list the variants, stop (loads no model)
  python -I stage1.py run <build> <variant>...   e.g. run old base kv16 base d1 base
  python -I stage1.py show
  python -I stage1.py ext <port> <model id> <label> [context]   measure a server that is already running

It never touches the live server (port 8080) or models.ini: it writes its own preset file and uses port 8090.
Every run appends one line to results.jsonl in this folder. Uses bench.py from the inference-optimisation skill.
"""
import ctypes
import json
import os
import statistics
import subprocess
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.environ.get("LAB_BENCH_LIB", HERE))   # folder holding bench.py (a small tok/s harness); see README
import bench  # noqa: E402

PORT = int(os.environ.get("LAB_STAGE1_PORT", "8090"))
URL = f"http://127.0.0.1:{PORT}"
MIN_FREE_RAM_GB = 13  # the model holds about 14 GB; started with less, Windows pages and speed drops 4x
LLAMA_DIR = os.environ.get("LAB_LLAMA_BUILDS", "llama.cpp")   # one sub-folder per llama.cpp build
MODELS = os.environ.get("LAB_MODELS_DIR", "models")
BUILDS = {
    "old": os.path.join(LLAMA_DIR, "b12627-cuda12.4"),
    "new": os.path.join(LLAMA_DIR, "b12755-cuda12.4"),
    "new13": os.path.join(LLAMA_DIR, "b12755-cuda13.5"),
}
M = os.path.join(MODELS, "qwen36-heretic", "") + r"Qwen3.6-35B-A3B-uncensored-heretic-Native-MTP-Preserved-"
BASE = {  # the live [qwen36-heretic] settings from models.ini, minus the slot-save path
    "model": M + "Q4_K_M.gguf", "mmproj": M + "mmproj-BF16.gguf", "load-on-startup": "false",
    "fit": "on", "fit-target": 1536, "ctx-size": 131072, "parallel": 1, "flash-attn": "on",
    "cache-type-k": "q8_0", "cache-type-v": "q8_0", "load-mode": "dio", "cache-ram": 2048,
    "spec-type": "draft-mtp", "spec-draft-n-max": 2, "reasoning-budget": 1024,
    "temp": 0.6, "top-p": 0.95, "top-k": 20,
}
VARIANTS = {  # None removes a setting
    "base": {},
    "kv16": {"cache-type-k": None, "cache-type-v": None},
    "d1": {"spec-draft-n-max": 1},
    "prob": {"spec-draft-sampling": "probabilistic"},
    "ub2048": {"ubatch-size": 2048},
    "best": {"ubatch-size": 2048, "cache-type-k": None, "cache-type-v": None},  # micro-batch 2048 + uncompressed KV
    "nodraft": {"spec-type": None, "spec-draft-n-max": None},
    "recipe": {"fit": "off", "gpu-layers": 999, "cpu-moe": "true", "moe-cache-mib": 4000, "load-mode": "mlock"},
    # same recipe plus the micro-batch win; dio because mlock could not lock the memory on this PC
    "recipeub": {"fit": "off", "gpu-layers": 999, "cpu-moe": "true", "moe-cache-mib": 4000, "ubatch-size": 2048},
    # a 2 GB cache would still fit the card when the desktop holds 3 GB of VRAM (Chrome open); 4 GB would not
    "recipe2k": {"fit": "off", "gpu-layers": 999, "cpu-moe": "true", "moe-cache-mib": 2000, "ubatch-size": 2048},
}
CTX_TESTS = {8: 12000, 32: 48000, 100: 152000}  # real context in K tokens -> size to ask bench.document for
# (bench.document overshoots on this tokenizer: the pilot run asked for 100000 and got 65,751 tokens)

# Stage 2, test 9: the dense Qwen3.8-27B. Variants start with "q38"; results go to results-q38.jsonl.
M27 = os.path.join(MODELS, "qwen38-heretic", "")
BASE27 = {  # the live [qwen38-heretic] settings from models.ini, minus the slot-save path
    "model": M27 + "RVN-Qwen3.8-27B-Heretic-GSQ-RCO-IQ3_XXS-mtp.gguf", "mmproj": M27 + "mmproj-Qwen3.8-27B-BF16.gguf",
    "no-mmproj-offload": "true", "load-on-startup": "false", "fit": "on", "fit-target": 1024, "ctx-size": 98304,
    "parallel": 1, "flash-attn": "on", "cache-type-k": "q8_0", "cache-type-v": "q8_0", "load-mode": "dio",
    "cache-ram": 2048, "spec-type": "draft-mtp", "spec-draft-n-max": 2, "reasoning-budget": 1024,
    "temp": 0.6, "top-p": 0.95, "top-k": 20,
}
VARIANTS.update({
    "q38": {},
    "q38kv16": {"cache-type-k": None, "cache-type-v": None},
    "q38ub": {"ubatch-size": 2048},
    "q38nodraft": {"spec-type": None, "spec-draft-n-max": None},
    "q38c32": {"ctx-size": 32768},
    "q38c32kv16": {"ctx-size": 32768, "cache-type-k": None, "cache-type-v": None},
    "q38c32nodraft": {"ctx-size": 32768, "spec-type": None, "spec-draft-n-max": None},
})
CTX_TESTS27 = {8: 12000, 24: 36000, 80: 121000}  # 80K is where the critique runs peak; skipped at 32K context


def is27(variant):
    return variant.startswith("q38")


def results_path(variant):
    return os.path.join(HERE, "results-q38.jsonl" if is27(variant) else "results.jsonl")


def free_ram_gb():
    class MS(ctypes.Structure):
        _fields_ = [("len", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in
                    ("total", "avail", "tpage", "apage", "tvirt", "avirt", "aext")]
    m = MS(); m.len = ctypes.sizeof(MS)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return m.avail / 2**30


def vram_used_mib():
    out = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                         capture_output=True, text=True).stdout.strip()
    return int(out or 0)


def write_preset():
    path = os.path.join(HERE, "models-bench.ini")
    lines = ["version = 1", ""]
    for name, over in VARIANTS.items():
        lines.append(f"[{name}]")
        lines += [f"{k} = {v}" for k, v in {**(BASE27 if is27(name) else BASE), **over}.items() if v is not None]
        lines.append("")
    with open(path, "w") as f:
        f.write("\n".join(lines))
    return path


def get(path):
    with urllib.request.urlopen(URL + path, timeout=5) as r:
        return json.loads(r.read() or b"{}")


def start(build):
    log = open(os.path.join(HERE, f"server-{build}.log"), "a")
    p = subprocess.Popen([os.path.join(BUILDS[build], "llama-server.exe"), "--models-preset", write_preset(),
                          "--models-max", "1", "--host", "127.0.0.1", "--port", str(PORT)],
                         stdin=subprocess.DEVNULL, stdout=log, stderr=log)
    for _ in range(60):
        try:
            if get("/v1/models").get("data"):
                return p
        except Exception:
            time.sleep(1)
    stop(p)
    sys.exit(f"server from build {build} did not come up; see server-{build}.log")


def stop(p):
    # idle here, so a tree kill is safe; the router runs each model in a child process
    subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True)


def one_run(build, variant, tag, url=URL, model=None, ctx=None):
    if free_ram_gb() < MIN_FREE_RAM_GB and vram_used_mib() < 6000:  # second clause: a model is already loaded
        sys.exit(f"only {free_ram_gb():.1f} GB of RAM free; need {MIN_FREE_RAM_GB}. Close apps and rerun.")
    name = f"{tag}-{build}-{variant}"
    cfg = {"name": name, "base_url": url, "model": model or variant, "concurrency": 1, "prefill_lengths": [], "temperature": 0.6}
    cfg_path = os.path.join(HERE, "config.json")
    json.dump(cfg, open(cfg_path, "w"))
    t0 = time.monotonic()
    # warm-up loads the model, then short-chat decode samples (3 for the 27B: it writes about 8x slower)
    res = bench.run(cfg_path, skip_cn=True, reps=3 if is27(variant) else 6)
    res.update(build=build, variant=variant, total_s=None, ram_free_gb=round(free_ram_gb(), 1), vram_mib=vram_used_mib())
    srv = bench.Server({**cfg, "extra_body": {"chat_template_kwargs": {"enable_thinking": False}}})
    ctx_size = ctx or ({**BASE27, **VARIANTS[variant]}["ctx-size"] if is27(variant) else BASE["ctx-size"])
    tests = {L: s for L, s in (CTX_TESTS27 if is27(variant) else CTX_TESTS).items() if L * 1000 + 2000 < ctx_size}
    for L, size in tests.items() if res.get("ok") else ():
        doc, codes = bench.document(size, seed=L)
        try:
            r = srv.chat(doc + " Then write about 300 words on how lighthouses work.", 400)
            res[f"ctx{L}"] = {"tokens": r["prompt_tokens"], "read": round(r["prompt_tokens"] / r["ttft"], 1),
                              "write": r["decode"] and round(r["decode"], 2),
                              "codes": f"{sum(c in r['text'] for c in codes)}/{len(codes)}",
                              "loop": bench.looping(r["text"])}
        except Exception as e:
            res[f"ctx{L}"] = {"error": repr(e)}
        bench.log(f"ctx {L}", res[f"ctx{L}"])
    res["total_s"] = round(time.monotonic() - t0)
    with open(results_path(variant), "a") as f:
        f.write(json.dumps(res) + "\n")
    return res


def show(variant="base"):
    CTX_TESTS = CTX_TESTS27 if is27(variant) else globals()["CTX_TESTS"]
    rows = [json.loads(l) for l in open(results_path(variant)) if l.strip()]
    print(f"{'run':26}{'chat':>7}{'spread':>12}" + "".join(f"{'w@' + str(L) + 'k':>8}{'r@' + str(L) + 'k':>8}" for L in CTX_TESTS) + "  vram  codes")
    for d in rows:
        c = d.get("c1_all") or [0]
        ctx = [d.get(f"ctx{L}", {}) for L in CTX_TESTS]
        print(f"{d['name'][:26]:26}{d.get('c1_decode') or 0:>7}{f'{min(c):.0f}-{max(c):.0f}':>12}"
              + "".join(f"{x.get('write') or 0:>8}{x.get('read') or 0:>8}" for x in ctx)
              + f"  {d.get('vram_mib')}  " + ",".join(x.get("codes", "-") for x in ctx) + ("  " + ",".join(d.get("flags", []))))


if __name__ == "__main__":
    os.chdir(HERE)  # bench.py writes ledger.jsonl to the current folder
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "check":
        p = start("old")
        try:
            ids = sorted(m["id"] for m in get("/v1/models")["data"])
            assert ids == sorted(VARIANTS), ids
            print("ok:", ids, f"| RAM free {free_ram_gb():.1f} GB | VRAM used {vram_used_mib()} MiB")
        finally:
            stop(p)
    elif cmd == "run":
        build, variants = sys.argv[2], sys.argv[3:]
        assert build in BUILDS and all(v in VARIANTS for v in variants), "unknown build or variant"
        p = start(build)
        try:
            for i, v in enumerate(variants):
                one_run(build, v, f"{time.strftime('%H%M')}-{i:02d}")
        finally:
            stop(p)
        show(variants[0])
    elif cmd == "ext":  # a server someone else started (PolyStrata): ext <port> <model id> <label> [context]
        port, model, label = sys.argv[2:5]
        one_run("ext", label, time.strftime("%H%M"), f"http://127.0.0.1:{port}", model, int(sys.argv[5]) if len(sys.argv) > 5 else None)
        show()
    elif cmd == "show":
        show(sys.argv[2] if len(sys.argv) > 2 else "base")  # "show q38" prints the 27B runs
    else:
        sys.exit(__doc__)
