# finish-check (Goose plugin)

Before the local model ends a turn in which it wrote a document, the plugin blocks the stop once and hands the model a
list of problems to fix. Checks that run in code beat rules in the prompt: the model could not argue its way past them.
Details and the measured rounds: [08-writing-verification.md](../../docs/08-writing-verification.md).

| File | Role |
|---|---|
| [`hooks/hooks.json`](hooks/hooks.json) | Wires `finish_check.py` to Goose's `UserPromptSubmit`, `PostToolUse` and `Stop` events |
| [`scripts/finish_check.py`](scripts/finish_check.py) | Tracks the turn; on `Stop`, finds the document written this turn and runs the checks; blocks at most `MAX_BLOCKS` times |
| [`scripts/audit.py`](scripts/audit.py) | Claim auditor: numbers in no source, citations to sections/tables/figures that do not exist, numbers cited to the wrong section, swapped units, misquotes, copied wording, page layout faults |
| [`scripts/cove.py`](scripts/cove.py) | Claim-by-claim check in the style of factored Chain-of-Verification ([arXiv:2309.11495](https://arxiv.org/abs/2309.11495)): each sentence goes to a fresh model call with only its neighbours and the best-matching source passages |

## Install

1. Copy this folder to your Goose plugins folder (I used `%USERPROFILE%\.agents\plugins\finish-check`).
2. `hooks.json` runs `python`; if your Python is not on PATH, put its full path there.
3. `cove.py` and `read_figure` call the chat model at `COVE_URL` (default: the router at `LAB_ROUTER_URL`).
4. `audit.py` imports `assistant_tools.py` for PDF tables; it looks two folders up, or set `LAB_SCRIPTS_DIR`.

## Self-tests

```powershell
python -I scripts\audit.py --selftest
python -I scripts\cove.py --selftest
```

## What it touches

- Reads the document the model wrote and the sources in the same folder.
- Writes a small state file per session under `%TEMP%\goose-finish-check\`. Logs go to stderr only (stdout is Goose's decision channel).
- Deletes nothing. Network: only the local chat model, for `cove.py`.
- The CoVe prompt's wording was lightly edited for this public copy (one word changed); the logic is the same as in my runs.
