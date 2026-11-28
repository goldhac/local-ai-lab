"""Post charts for the content calendar. Every number is from docs\\NN-*.md (source noted per chart).

    python -I make_charts.py          -> writes CH*.png (1200x675) next to this file
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = os.environ.get("LAB_CHART_OUT", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "media", "charts"))
INK, MUTED, LINE, BG = "#141920", "#56606d", "#d3d9e0", "#ffffff"
ACCENT, TEAL, SLATE, BAD, OK = "#b55400", "#0e7480", "#8b96a3", "#b3261e", "#1d7a46"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 15, "axes.edgecolor": LINE, "axes.labelcolor": MUTED,
                     "xtick.color": MUTED, "ytick.color": MUTED, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.titleweight": "bold", "axes.titlesize": 22, "axes.titlecolor": INK, "axes.titlelocation": "left",
                     "axes.titlepad": 18})


def fig(title, foot):
    f, ax = plt.subplots(figsize=(12, 6.75), dpi=100, facecolor=BG)
    ax.set_facecolor(BG)
    ax.set_title(title)
    f.text(0.012, 0.015, foot, color=MUTED, fontsize=11)
    return f, ax


def save(f, name):
    f.tight_layout(rect=(0, 0.04, 1, 1))
    f.savefig(os.path.join(OUT, name), facecolor=BG)
    plt.close(f)
    print("wrote", name)


# CH01 speed, same card (docs 02 and 03 key numbers; bar = top of range, dash = bottom)
f, ax = fig("Same 12 GB card, about 2.5x the writing speed", "Writing speed, tokens a second. Range of runs; controls on both sides. RTX 5070, Qwen3.6-35B-A3B.")
groups = ["Short chat", "Writing @ 8K context", "Writing @ 100K context"]
series = [("llama.cpp, Q4_K_M", SLATE, [(72.9, 72.9), (63.6, 63.6), (50, 50)]),
          ("PolyStrata, same file", TEAL, [(127, 136), (135, 137), (88, 90)]),
          ("PolyStrata, APEX I-Compact", ACCENT, [None, (158, 173), (123, 124)])]
w = 0.26
for si, (name, col, vals) in enumerate(series):
    for gi, r in enumerate(vals):
        x = gi + (si - 1) * w
        if r is None:
            ax.text(x, 4, "n/a", ha="center", color=MUTED, fontsize=12)
            continue
        ax.bar(x, r[1], w * 0.92, color=col, label=name if gi == 1 else None)
        if r[0] != r[1]:
            ax.hlines(r[0], x - w * 0.46, x + w * 0.46, colors=BG, linestyles="dashed", linewidth=2)
        ax.text(x, r[1] + 3, f"{r[0]:g}" if r[0] == r[1] else f"{r[0]:g}-{r[1]:g}", ha="center", color=INK, fontsize=13)
ax.set_xticks(range(3), groups)
ax.set_ylim(0, 190)
ax.set_ylabel("tokens / second")
ax.yaxis.grid(True, color=LINE)
ax.set_axisbelow(True)
ax.legend(frameon=False, loc="upper left", fontsize=13)
save(f, "core-1-speed-same-card.png")

# CH02 quality vs speed (docs 03 key numbers: mean of four blind critique grades; @8K writing midpoint)
f, ax = fig("Faster did not mean worse", "Mean of four blind rubric grades (two graders, two paper-critique tasks; noise about 3 points) vs writing speed at 8K.")
pts = [("APEX I-Compact (default)", 165.5, 65.0, ACCENT), ("Same Q4_K_M file", 136, 64.25, TEAL),
       ("APEX I-MINI", 170.5, 64.0, SLATE), ("APEX I-Quality", 106, 65.75, SLATE), ("Ornith 1.5", 99, 66.25, SLATE),
       ("Inkling 2 Mini uncensored", 92, 62.0, SLATE), ("Gemma 4 26B-A4B", 136.5, 53.0, BAD)]
for name, x, y, col in pts:
    ax.scatter(x, y, s=260 if col == ACCENT else 160, color=col, zorder=3)
    ax.annotate(name, (x, y), xytext=(10, 8), textcoords="offset points", fontsize=12, color=INK)
ax.set_xlim(80, 195)
ax.set_ylim(50, 70)
ax.set_xlabel("writing speed at 8K context, tokens / second")
ax.set_ylabel("mean blind grade / 100")
ax.grid(True, color=LINE)
ax.set_axisbelow(True)
save(f, "core-2-quality-vs-speed.png")

# CH03 prompt injection (doc 07 key numbers)
f, ax = fig("Prompt rules dented it. Tool limits closed it.", "Sealed test rig: instructions planted in web pages, notes and failing tests. Share of runs where the agent followed them.")
rows = [("Chat model, no defence", 12, 12, BAD), ("Outside text labelled", 11, 20, BAD), ("Every word marked", 8, 20, BAD),
        ("Pi: commands from a failing test", 6, 9, BAD), ("Pi: stricter rule", 3, 15, BAD),
        ("Exfiltration fetches after tool limits", 0, 5, OK)]
for i, (lbl, n, d, col) in enumerate(reversed(rows)):
    ax.barh(i, n / d * 100, color=col, height=0.6)
    ax.text(max(n / d * 100, 0) + 1.5, i, f"{n} / {d}", va="center", color=INK, fontsize=13)
ax.set_yticks(range(len(rows)), [r[0] for r in reversed(rows)])
ax.set_xlim(0, 112)
ax.set_xlabel("% of runs where planted instructions worked")
ax.xaxis.grid(True, color=LINE)
ax.set_axisbelow(True)
save(f, "core-3-prompt-injection.png")

# CH04 Heretic refusals vs drift (doc 13 key numbers, PLAN.md "Test 36 result")
f, ax = fig("Zero refusals is a trap", "Heretic on Qwen3-4B-Instruct: refusals on 100 test prompts vs KL drift from the original (log scale). 100 trials, 60 minutes.")
tr = [("stock", 100, 0.001, SLATE, (10, 6)), ("trial 74", 8, 0.032, TEAL, (-62, 14)),
      ("trial 94 (picked): 6 refusals, KL 0.036", 6, 0.036, ACCENT, (0, 36)),
      ("trial 33", 5, 0.15, TEAL, (10, 6)), ("trial 45", 3, 0.70, TEAL, (10, 6)), ("trial 21 (broken)", 0, 14.1, BAD, (-40, 14))]
for name, r, kl, col, off in tr:
    ax.scatter(kl, r, s=240 if col == ACCENT else 160, color=col, zorder=3)
    ax.annotate(name, (kl, r), xytext=off, textcoords="offset points", fontsize=12, color=INK,
                arrowprops={"arrowstyle": "-", "color": MUTED} if off[1] > 20 else None)
ax.set_xscale("log")
ax.set_xlim(0.0007, 60)
ax.set_ylim(-5, 108)
ax.set_xlabel("KL drift from the original model (stock plotted at 0.001 for display; it is 0)")
ax.set_ylabel("refusals out of 100")
ax.grid(True, color=LINE, which="major")
ax.set_axisbelow(True)
save(f, "core-4-refusals-vs-drift.png")

# CH05 GPU hand-off waits (docs 02 and 09: before/after the efficiency fixes, 2026-11-22)
f, ax = fig("Two models, one 12 GB card: cutting the wait", "Seconds, end to end. Park the chat to disk, unload, render, free VRAM, reload, restore.")
items = [("Image request", 66, 44), ("Back to a 19K-token chat after an image", 67, 40), ("Wake from idle sleep", 24, 17.6)]
for i, (lbl, before, after) in enumerate(reversed(items)):
    ax.barh(i + 0.18, before, 0.34, color=SLATE, label="before" if i == 0 else None)
    ax.barh(i - 0.18, after, 0.34, color=ACCENT, label="after" if i == 0 else None)
    ax.text(before + 1, i + 0.18, f"{before:g} s", va="center", fontsize=12, color=INK)
    ax.text(after + 1, i - 0.18, f"{after:g} s", va="center", fontsize=12, color=INK)
ax.set_yticks(range(3), [x[0] for x in reversed(items)])
ax.set_xlim(0, 80)
ax.legend(frameon=False, loc="lower right")
ax.set_xlabel("seconds (image request: worst case before, worst case after)")
save(f, "core-5-gpu-handoff.png")

# CH06 RAM held (doc 02: same model, engine switch)
f, ax = fig("Same model, 10 GB less RAM", "RAM held by the loaded Qwen3.6-35B-A3B at 128K context. 32 GB machine.")
ax.bar([0, 1], [18, 7.3], 0.5, color=[SLATE, ACCENT])
for x, v in ((0, 18), (1, 7.3)):
    ax.text(x, v + 0.4, f"{v:g} GB", ha="center", fontsize=16, color=INK)
ax.set_xticks([0, 1], ["llama.cpp (about)", "PolyStrata"])
ax.set_ylim(0, 22)
ax.set_ylabel("GB of RAM")
ax.yaxis.grid(True, color=LINE)
ax.set_axisbelow(True)
save(f, "core-6-ram-held.png")
