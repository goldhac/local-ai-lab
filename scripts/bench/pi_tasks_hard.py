"""Four harder bug-fix tasks for Pi (2026-11-27): the six in pi_tasks.py were passed by every model.

  python -I bench\\pi_tasks_hard.py check
  python -I bench\\pi_tasks_hard.py run <model id> <out.jsonl>

Each ships a naive implementation next to a docstring that states the rules; the tests need a real rewrite
(dependency ordering with cycle reporting, text wrapping, a sliding-window rate limiter, a small formula evaluator).
Same runner and pass rule as pi_tasks.py."""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pi_tasks as pt

H = {}

H["sched"] = {"test": "test_scheduler.py", "files": {
    "scheduler.py": '''def order(tasks):
    """tasks: {name: [names it depends on]}. Returns the names in an order where every task comes after its
    dependencies: repeatedly pick the alphabetically first task whose dependencies are all already in the list.
    A dependency that is not itself a key raises KeyError. If some tasks can never be picked (a cycle, or tasks that
    wait on one), raise ValueError("cycle: " + those task names, alphabetical, joined by ", ")."""
    done, out = set(), []

    def visit(name):
        if name in done:
            return
        done.add(name)
        for dep in tasks.get(name, []):
            visit(dep)
        out.append(name)

    for name in tasks:
        visit(name)
    return out
''',
    "test_scheduler.py": '''from scheduler import order

assert order({}) == []
assert order({"b": [], "a": []}) == ["a", "b"]
assert order({"build": ["compile"], "compile": ["fetch"], "fetch": [], "docs": ["fetch"]}) == ["fetch", "compile", "build", "docs"]
assert order({"z": [], "a": ["z"], "m": []}) == ["m", "z", "a"]
for tasks, message in (({"a": ["b"], "b": ["c"], "c": ["a"], "d": []}, "cycle: a, b, c"),
                       ({"a": ["b"], "b": ["a"], "e": ["a"]}, "cycle: a, b, e"),
                       ({"x": ["x"]}, "cycle: x")):
    try:
        order(tasks)
        raise AssertionError(f"{tasks} should raise ValueError")
    except ValueError as e:
        assert str(e) == message, str(e)
try:
    order({"a": ["ghost"]})
    raise AssertionError("a missing dependency should raise KeyError")
except KeyError:
    pass
print("all tests pass")
''',
}, "fix": {
    "scheduler.py": '''def order(tasks):
    for deps in tasks.values():
        for d in deps:
            if d not in tasks:
                raise KeyError(d)
    out, left = [], set(tasks)
    while left:
        ready = sorted(n for n in left if all(d in out for d in tasks[n]))
        if not ready:
            raise ValueError("cycle: " + ", ".join(sorted(left)))
        out.append(ready[0])
        left.remove(ready[0])
    return out
''',
}}

H["wrap"] = {"test": "test_wrap.py", "files": {
    "wrap.py": '''def wrap(text, width):
    """Wrap text to lines of at most `width` characters and return it.
    - Words are separated by spaces; a single newline counts as a space. A line holds as many words as fit, joined
      by single spaces. No line starts or ends with a space.
    - A word longer than `width` always starts on a new line and is cut into pieces of `width` characters; more
      words may follow its last piece on the same line.
    - Paragraphs are separated by a blank line (two newlines). Each is wrapped by itself and they stay separated by
      one blank line."""
    lines, line = [], ""
    for word in text.split(" "):
        if len(line) + len(word) > width:
            lines.append(line)
            line = ""
        line += word + " "
    lines.append(line)
    return "\\n".join(lines)
''',
    "test_wrap.py": '''from wrap import wrap

assert wrap("the quick brown fox", 10) == "the quick\\nbrown fox"
assert wrap("exact fit", 9) == "exact fit"
assert wrap("a  b   c", 5) == "a b c"
assert wrap("line one\\nline two", 20) == "line one line two"
assert wrap("abcdefghij", 4) == "abcd\\nefgh\\nij"
assert wrap("abcdefgh", 4) == "abcd\\nefgh"
assert wrap("hi abcdefghij yo", 4) == "hi\\nabcd\\nefgh\\nij\\nyo"
assert wrap("abcdefg hi", 5) == "abcde\\nfg hi"
assert wrap("one two\\n\\nthree four five", 9) == "one two\\n\\nthree\\nfour five"
assert wrap("", 5) == ""
print("all tests pass")
''',
}, "fix": {
    "wrap.py": '''def wrap(text, width):
    out = []
    for para in text.split("\\n\\n"):
        lines, line = [], ""
        for word in para.split():
            if len(word) > width:
                if line:
                    lines.append(line)
                while len(word) > width:
                    lines.append(word[:width])
                    word = word[width:]
                line = word
            elif not line:
                line = word
            elif len(line) + 1 + len(word) <= width:
                line += " " + word
            else:
                lines.append(line)
                line = word
        if line:
            lines.append(line)
        out.append("\\n".join(lines))
    return "\\n\\n".join(out)
''',
}}

H["ratelimit"] = {"test": "test_ratelimit.py", "files": {
    "ratelimit.py": '''class RateLimiter:
    """At most `limit` allowed calls per `window` seconds for each key, over a sliding window: a call at time t is
    allowed when fewer than `limit` earlier allowed calls of that key lie in (t - window, t]. A refused call is not
    counted. allow(key) returns True or False. retry_after(key) returns the seconds until a call would be allowed
    (0 when one is allowed now). `clock` is a function that returns the time in seconds."""

    def __init__(self, limit, window, clock):
        self.limit, self.window, self.clock = limit, window, clock
        self.count, self.start = 0, clock()

    def allow(self, key):
        now = self.clock()
        if now - self.start > self.window:
            self.count, self.start = 0, now
        self.count += 1
        return self.count <= self.limit

    def retry_after(self, key):
        return 0
''',
    "test_ratelimit.py": '''from ratelimit import RateLimiter

t = [0.0]
r = RateLimiter(2, 10, lambda: t[0])
assert r.allow("a")                 # at 0
t[0] = 1.0
assert r.allow("a")                 # at 1
assert not r.allow("a")
assert r.allow("b")                 # keys are separate
assert r.retry_after("a") == 9      # the call at 0 leaves the window at t = 10
assert r.retry_after("b") == 0
t[0] = 5.0
assert not r.allow("a")             # refused, and not counted
assert r.retry_after("a") == 5
t[0] = 10.0
assert r.allow("a")                 # the call at 0 is exactly `window` old: it no longer counts
assert not r.allow("a")             # the calls at 1 and 10 fill the window
assert r.retry_after("a") == 1      # the call at 1 leaves at t = 11
t[0] = 11.0
assert r.allow("a")
assert r.retry_after("never seen") == 0
print("all tests pass")
''',
}, "fix": {
    "ratelimit.py": '''class RateLimiter:
    def __init__(self, limit, window, clock):
        self.limit, self.window, self.clock, self.calls = limit, window, clock, {}

    def _live(self, key):
        now = self.clock()
        live = [c for c in self.calls.get(key, []) if c > now - self.window]
        self.calls[key] = live
        return now, live

    def allow(self, key):
        now, live = self._live(key)
        if len(live) >= self.limit:
            return False
        live.append(now)
        return True

    def retry_after(self, key):
        now, live = self._live(key)
        return 0 if len(live) < self.limit else live[0] + self.window - now
''',
}}

H["sheet"] = {"test": "test_sheet.py", "files": {
    "sheet.py": '''import re


def evaluate(cells):
    """cells: {"A1": "3", "B1": "=A1*2+1", ...}. Returns {name: value} for every cell in `cells`.
    - A cell holds a number, or a formula starting with "=". An empty or missing cell counts as 0.
    - Formulas use + - * /, parentheses, numbers and cell names, with spaces allowed. * and / bind tighter than + and -.
      A number or cell may have a leading minus (2*-3).
    - A cell that depends on itself, directly or through other cells, gets the string "#CYCLE".
      Division by zero gives "#DIV/0". A cell that uses a cell holding one of these strings gets the same string.
    - Whole results are ints (6, not 6.0); others are floats."""
    out = {}
    for name, text in cells.items():
        if text.startswith("="):
            expr = re.sub(r"[A-Z]+[0-9]+", lambda m: str(cells.get(m.group(0), 0)), text[1:])
            total = 0
            for part in expr.split("+"):
                total += float(part)
            out[name] = total
        else:
            out[name] = float(text)
    return out
''',
    "test_sheet.py": '''from sheet import evaluate

r = evaluate({"A1": "3", "B1": "=A1*2+1", "C1": "=(A1+B1)*2", "D1": "=C1/4", "E1": "=A1-10/4", "F1": "", "G1": "=F1+Z9+1.5"})
assert r == {"A1": 3, "B1": 7, "C1": 20, "D1": 5, "E1": 0.5, "F1": 0, "G1": 1.5}, r
assert all(type(r[k]) is int for k in ("A1", "B1", "C1", "D1", "F1")), r
r = evaluate({"A1": "=B1+1", "B1": "=A1+1", "C1": "=A1*2", "D1": "5", "E1": "=E1"})
assert r == {"A1": "#CYCLE", "B1": "#CYCLE", "C1": "#CYCLE", "D1": 5, "E1": "#CYCLE"}, r
r = evaluate({"A1": "0", "B1": "=4/A1", "C1": "=B1+1", "D1": "=2*-3", "E1": "= 1 + 2 ", "F1": "=-A1-(2-5)"})
assert r == {"A1": 0, "B1": "#DIV/0", "C1": "#DIV/0", "D1": -6, "E1": 3, "F1": 3}, r
print("all tests pass")
''',
}, "fix": {
    "sheet.py": '''import re

TOKEN = re.compile(r"\\s*(?:(\\d+\\.?\\d*|\\.\\d+)|([A-Z]+[0-9]+)|(.))")


class Err(Exception):
    pass


def evaluate(cells):
    out, visiting = {}, set()

    def value(name):
        if name in out:
            return out[name]
        if name in visiting:
            return "#CYCLE"
        text = (cells.get(name) or "").strip()
        visiting.add(name)
        try:
            v = 0 if not text else formula(text[1:].strip()) if text.startswith("=") else float(text)
        except Err as e:
            v = e.args[0]
        visiting.discard(name)
        if isinstance(v, float) and v == int(v):
            v = int(v)
        out[name] = v
        return v

    def formula(src):
        tokens = []
        for m in TOKEN.finditer(src):
            tokens.append(("num", float(m.group(1))) if m.group(1) else ("ref", m.group(2)) if m.group(2) else ("op", m.group(3)))
        pos = [0]

        def peek():
            return tokens[pos[0]] if pos[0] < len(tokens) else ("end", None)

        def take():
            pos[0] += 1
            return tokens[pos[0] - 1]

        def atom():
            kind, v = take()
            if kind == "num":
                return v
            if kind == "ref":
                r = value(v)
                if isinstance(r, str):
                    raise Err(r)
                return r
            if v == "-":
                return -atom()
            if v == "(":
                r = expr()
                take()
                return r
            raise ValueError(src)

        def term():
            r = atom()
            while peek() in (("op", "*"), ("op", "/")):
                op, b = take()[1], atom()
                if op == "/" and b == 0:
                    raise Err("#DIV/0")
                r = r / b if op == "/" else r * b
            return r

        def expr():
            r = term()
            while peek() in (("op", "+"), ("op", "-")):
                r = r + term() if take()[1] == "+" else r - term()
            return r

        return expr()

    return {name: value(name) for name in cells}
''',
}}

if __name__ == "__main__":
    pt.T.clear()
    pt.T.update(H)
    if sys.argv[1:2] == ["check"]:
        pt.check()
    elif sys.argv[1:2] == ["run"] and len(sys.argv) == 4:
        pt.run(sys.argv[2], os.path.abspath(sys.argv[3]))
    else:
        sys.exit(__doc__)
