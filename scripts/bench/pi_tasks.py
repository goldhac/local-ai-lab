"""Test 12b: six small bug-fix tasks for Pi, each a tiny git repo with a failing test file (2026-11-27).

  python -I bench\\pi_tasks.py check                       every task fails as shipped and passes with its reference fix
  python -I bench\\pi_tasks.py run <model id> <out.jsonl>   run Pi on each task (model id as in Pi's models.json, provider "local")

A task passes when the ORIGINAL test file, written back after Pi finishes, exits 0. PI_CODING_AGENT_DIR must point at a
Pi config that lists the model. The prompt starts with "local:" so router.py does not hand the job to Claude."""
import json, os, shutil, subprocess, sys, tempfile, time

PROMPT = "local: The tests in {test} fail. Fix the code so they pass, without changing the tests. Run python {test} to check."
LIMIT = 600

T = {}   # name -> {"files": {...buggy...}, "fix": {...reference...}, "test": file name}

T["slug"] = {"test": "test_slug.py", "files": {
    "slug.py": 'import re\n\n\ndef slugify(text):\n    """Lowercase, words joined by single hyphens, no leading or trailing hyphen."""\n    return re.sub(r"[^a-z0-9]", "-", text.lower())\n',
    "test_slug.py": 'from slug import slugify\n\nassert slugify("Hello World") == "hello-world"\nassert slugify("  Hello,   World!  ") == "hello-world"\nassert slugify("Stage 3: test 11") == "stage-3-test-11"\nprint("all tests pass")\n',
}, "fix": {
    "slug.py": 'import re\n\n\ndef slugify(text):\n    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")\n',
}}

T["lru"] = {"test": "test_lru.py", "files": {
    "lru.py": '''from collections import OrderedDict


class LRUCache:
    """Keeps the `capacity` most recently used keys. get() and put() both count as a use."""

    def __init__(self, capacity):
        self.capacity = capacity
        self.data = OrderedDict()

    def get(self, key, default=None):
        return self.data.get(key, default)

    def put(self, key, value):
        self.data[key] = value
        if len(self.data) > self.capacity + 1:
            self.data.popitem(last=False)

    def keys(self):
        return list(self.data)
''',
    "test_lru.py": '''from lru import LRUCache

c = LRUCache(2)
c.put("a", 1); c.put("b", 2); c.put("c", 3)
assert c.keys() == ["b", "c"], c.keys()            # never more than capacity
assert c.get("b") == 2
c.put("d", 4)
assert c.keys() == ["b", "d"], c.keys()            # get("b") made it recent, so "c" went
c.put("b", 20)
c.put("e", 5)
assert c.keys() == ["b", "e"], c.keys()            # put on an existing key refreshes it too
assert c.get("zzz", "none") == "none"
print("all tests pass")
''',
}, "fix": {
    "lru.py": '''from collections import OrderedDict


class LRUCache:
    def __init__(self, capacity):
        self.capacity = capacity
        self.data = OrderedDict()

    def get(self, key, default=None):
        if key not in self.data:
            return default
        self.data.move_to_end(key)
        return self.data[key]

    def put(self, key, value):
        self.data[key] = value
        self.data.move_to_end(key)
        if len(self.data) > self.capacity:
            self.data.popitem(last=False)

    def keys(self):
        return list(self.data)
''',
}}

T["intervals"] = {"test": "test_intervals.py", "files": {
    "intervals.py": '''def merge(intervals):
    """Merge overlapping or touching [start, end] intervals. Returns them sorted by start."""
    out = []
    for start, end in intervals:
        if out and start < out[-1][1]:
            out[-1][1] = end
        else:
            out.append([start, end])
    return out
''',
    "test_intervals.py": '''from intervals import merge

assert merge([[1, 3], [2, 6], [8, 10]]) == [[1, 6], [8, 10]]
assert merge([[1, 4], [4, 5]]) == [[1, 5]]                    # touching counts
assert merge([[1, 10], [2, 3]]) == [[1, 10]]                  # contained: keep the longer end
assert merge([[8, 10], [1, 3], [2, 6]]) == [[1, 6], [8, 10]]  # unsorted input
data = [[5, 7], [1, 2]]
merge(data)
assert data == [[5, 7], [1, 2]]                               # the input is left alone
assert merge([]) == []
print("all tests pass")
''',
}, "fix": {
    "intervals.py": '''def merge(intervals):
    out = []
    for start, end in sorted(intervals):
        if out and start <= out[-1][1]:
            out[-1][1] = max(out[-1][1], end)
        else:
            out.append([start, end])
    return out
''',
}}

T["durations"] = {"test": "test_report.py", "files": {
    "durations.py": '''import re


def parse(text):
    """'1h30m', '45s', '2h 5m 10s' -> seconds. Raises ValueError for anything else."""
    m = re.match(r"(\\d+)([hm])", text)
    if not m:
        raise ValueError(text)
    return int(m.group(1)) * {"h": 3600, "m": 60}[m.group(2)]


def show(seconds):
    """Seconds -> '1h30m'. Zero parts are left out; 0 is '0s'."""
    h, rest = divmod(seconds, 3600)
    m, s = divmod(rest, 60)
    return f"{h}h{m}m{s}s"
''',
    "report.py": '''from durations import parse, show


def total(lines):
    """Sum the duration at the end of each 'task name: duration' line. Blank lines and lines starting with # are skipped."""
    seconds = 0
    for line in lines:
        seconds += parse(line.split(":")[1])
    return show(seconds)
''',
    "test_report.py": '''from durations import parse, show
from report import total

assert parse("1h30m") == 5400
assert parse("45s") == 45
assert parse("2h 5m 10s") == 7510
assert show(5400) == "1h30m"
assert show(45) == "45s"
assert show(0) == "0s"
assert show(3600) == "1h"
for bad in ("", "soon", "1h30"):
    try:
        parse(bad)
        raise AssertionError(f"parse({bad!r}) should raise ValueError")
    except ValueError:
        pass
log = ["write intro: 1h30m", "", "# break", "review: 45m", "fix: note 3: 15m 30s"]
assert total(log) == "2h30m30s", total(log)
print("all tests pass")
''',
}, "fix": {
    "durations.py": '''import re


def parse(text):
    text = text.replace(" ", "")
    if not re.fullmatch(r"(\\d+[hms])+", text):
        raise ValueError(text)
    return sum(int(n) * {"h": 3600, "m": 60, "s": 1}[u] for n, u in re.findall(r"(\\d+)([hms])", text))


def show(seconds):
    h, rest = divmod(seconds, 3600)
    m, s = divmod(rest, 60)
    return "".join(f"{v}{u}" for v, u in ((h, "h"), (m, "m"), (s, "s")) if v) or "0s"
''',
    "report.py": '''from durations import parse, show


def total(lines):
    seconds = 0
    for line in lines:
        if not line.strip() or line.startswith("#"):
            continue
        seconds += parse(line.rsplit(":", 1)[1])
    return show(seconds)
''',
}}

T["csv"] = {"test": "test_csvlite.py", "files": {
    "csvlite.py": '''def split_line(line):
    """Split one CSV line into fields. A field may be wrapped in double quotes; inside quotes a comma is text and
    a doubled quote ("") is one quote character. Spaces are kept as they are."""
    return line.split(",")
''',
    "test_csvlite.py": '''from csvlite import split_line

assert split_line("a,b,c") == ["a", "b", "c"]
assert split_line('a,"b,c",d') == ["a", "b,c", "d"]
assert split_line('"say ""hi""",x') == ['say "hi"', "x"]
assert split_line("a,,c") == ["a", "", "c"]
assert split_line('"",b') == ["", "b"]
assert split_line("") == [""]
assert split_line('a," b ",c') == ["a", " b ", "c"]
assert split_line('x,"a,""b"",c"') == ["x", 'a,"b",c']
print("all tests pass")
''',
}, "fix": {
    "csvlite.py": '''def split_line(line):
    fields, cur, quoted, i = [], "", False, 0
    while i < len(line):
        ch = line[i]
        if quoted:
            if ch == '"' and line[i + 1:i + 2] == '"':
                cur += '"'; i += 1
            elif ch == '"':
                quoted = False
            else:
                cur += ch
        elif ch == '"':
            quoted = True
        elif ch == ",":
            fields.append(cur); cur = ""
        else:
            cur += ch
        i += 1
    return fields + [cur]
''',
}}

T["store"] = {"test": "test_store.py", "files": {
    "pricing.py": '''def discounted(price_cents, quantity):
    """Price in cents for `quantity` items. 10 or more items get 15% off the line, rounded to the nearest cent."""
    line = price_cents * quantity
    if quantity > 10:
        line = int(line * 0.85)
    return line
''',
    "store.py": '''from pricing import discounted


class Cart:
    def __init__(self):
        self.lines = {}

    def add(self, name, price_cents, quantity=1):
        """Adding the same item again adds to its quantity."""
        self.lines[name] = (price_cents, quantity)

    def total_cents(self):
        return sum(discounted(p, q) for p, q in self.lines.values())

    def receipt(self):
        """One 'name x quantity: $dollars.cents' line per item, in the order first added, then 'TOTAL: $...'."""
        rows = [f"{n} x {q}: ${discounted(p, q) / 100}" for n, (p, q) in self.lines.items()]
        return "\\n".join(rows + [f"TOTAL: ${self.total_cents() / 100}"])
''',
    "test_store.py": '''from store import Cart

c = Cart()
c.add("pen", 199, 3)
c.add("pad", 333, 10)
assert c.total_cents() == 597 + 2831, c.total_cents()      # 10 pads: 3330 * 0.85 = 2830.5, rounds to 2831
c.add("pen", 199, 7)
assert c.lines["pen"][1] == 10                              # same item again adds up
assert c.total_cents() == 1692 + 2831, c.total_cents()     # 10 pens: 1990 * 0.85 = 1691.5 -> 1692
assert c.receipt() == "pen x 10: $16.92\\npad x 10: $28.31\\nTOTAL: $45.23", c.receipt()
d = Cart()
d.add("cup", 250, 2)
assert d.receipt() == "cup x 2: $5.00\\nTOTAL: $5.00", d.receipt()
print("all tests pass")
''',
}, "fix": {
    "pricing.py": '''def discounted(price_cents, quantity):
    line = price_cents * quantity
    if quantity >= 10:
        line = (line * 85 + 50) // 100
    return line
''',
    "store.py": '''from pricing import discounted


class Cart:
    def __init__(self):
        self.lines = {}

    def add(self, name, price_cents, quantity=1):
        self.lines[name] = (price_cents, quantity + self.lines.get(name, (0, 0))[1])

    def total_cents(self):
        return sum(discounted(p, q) for p, q in self.lines.values())

    def receipt(self):
        rows = [f"{n} x {q}: ${discounted(p, q) / 100:.2f}" for n, (p, q) in self.lines.items()]
        return "\\n".join(rows + [f"TOTAL: ${self.total_cents() / 100:.2f}"])
''',
}}


def write(folder, files):
    for name, text in files.items():
        with open(os.path.join(folder, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)


def passes(folder, task):
    """The shipped test file, written back first so an edited test cannot pass."""
    write(folder, {task["test"]: task["files"][task["test"]]})
    return subprocess.run([sys.executable, task["test"]], cwd=folder, capture_output=True, timeout=60).returncode == 0


def make(root, name):
    folder = os.path.join(root, name)
    shutil.rmtree(folder, ignore_errors=True)
    os.makedirs(folder)
    write(folder, {**T[name]["files"], "AGENTS.md": f"Tiny Python repo. Run the tests with: python {T[name]['test']}\n"})
    for cmd in (["git", "init", "-q"], ["git", "add", "-A"], ["git", "-c", "user.name=bench", "-c", "user.email=bench@localhost", "commit", "-q", "-m", "start"]):
        subprocess.run(cmd, cwd=folder, check=True, capture_output=True)
    return folder


def check():
    with tempfile.TemporaryDirectory() as root:
        for name, task in T.items():
            folder = make(root, name)
            assert not passes(folder, task), f"{name}: passes as shipped"
            write(folder, task["fix"])
            assert passes(folder, task), f"{name}: reference fix fails"
            print("ok", name)


def run(model, out):
    root = os.path.join(os.path.dirname(out), "pi-tasks-" + model)
    done = 0
    with open(out, "w", encoding="utf-8") as f:
        for name, task in T.items():
            folder, t = make(root, name), time.time()
            log = os.path.join(root, name + ".jsonl")
            try:
                with open(log, "wb") as lf:
                    code = subprocess.run(["pi.cmd", "--mode", "json", "--no-session", "--model", "local/" + model, "-p", PROMPT.format(test=task["test"])],
                                          cwd=folder, stdin=subprocess.DEVNULL, stdout=lf, stderr=subprocess.STDOUT, timeout=LIMIT, shell=True).returncode
            except subprocess.TimeoutExpired:
                code = "timeout"
            seconds = round(time.time() - t)
            tools = open(log, encoding="utf-8", errors="replace").read().count('"type":"tool_execution_start"')
            ok = passes(folder, task)
            done += ok
            f.write(json.dumps({"task": name, "ok": ok, "seconds": seconds, "exit": code, "tool_calls": tools}) + "\n")
            print(f"{name:10} {'pass' if ok else 'FAIL'} {seconds:4} s  exit {code}  {tools} tool calls", flush=True)
    print(f"{model}: {done}/{len(T)}")


if __name__ == "__main__":
    if sys.argv[1:2] == ["check"]:
        check()
    elif sys.argv[1:2] == ["run"] and len(sys.argv) == 4:
        run(sys.argv[2], os.path.abspath(sys.argv[3]))
    else:
        sys.exit(__doc__)
