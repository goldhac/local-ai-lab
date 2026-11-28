# 05. Routing and the Claude hand-off

The local model in this stack (Qwen3.6-35B-A3B, Heretic-abliterated, Q4_K_M on llama.cpp at the time of these tests) is
fast, offline and uncensored, but it is weaker than Claude on large edits and whole-project questions, and its context is
limited. This doc covers how I made it hand those jobs to Claude Code (and to Codex as a backup), and why I ended up
taking the routing decision away from the model entirely.

The short version: I first wrote a routing rule into the agent's instructions ("hand changes that touch more than 3 files
to Claude"). In a test the model read the rule, wrote "more than 3 files, so I should use ask_claude", then "19 files is
manageable", and did the 19-file change itself. So I built `router.py`, a small standard-library proxy that sits between
the agent apps and the model. It asks the model one narrow classification question (about 2 seconds) and then plain code
decides where the job goes. With the router, 14 of 14 sample requests were classified as intended, the 19-file change went
to Claude and finished in 64 s instead of 133 to 618 s, and a 45-file edit on a real 177-file repository took 146 s for
about $0.75 of Claude usage.

All dates are 2026-11-22 unless noted. All hand-off costs are what Claude Code reported for the call.

![Rule against if statement](../media/charts/CH15-rule-vs-if-statement.png)

## Context and setup

- **Clients.** Goose (desktop app and CLI) and Pi (a terminal coding agent) both talk to the model through an
  OpenAI-compatible endpoint. The llama.cpp chat page is the third client; it has no working folder and no file tools,
  so it is never routed and talks to the model server directly on `localhost:8080`.
- **Router.** `router.py` listens on `localhost:8081`. Goose's custom provider file and Pi's `models.json` point their
  base URL at it instead of at the model server.
- **Tool server.** `assistant_tools.py` is a standard-library MCP server (named `pc`) that holds the hand-off tools
  described here, plus the web, notes and document tools in [06-tools.md](06-tools.md).
- **Claude.** The Claude desktop app's bundled `claude` CLI, run headless (`-p --output-format json`) with
  `--safe-mode --restricted`, model `claude-opus-5-5`.
- **Codex.** The Codex CLI, run read-only (`codex exec -s read-only --ephemeral`) as a fallback.

## Steps, in order

### 1. `ask_claude`, read-only (2026-11-22)

I added `ask_claude` to the tool server (the chat page shows it as `pc_ask_claude`). It runs Claude Code headless with
only `Read, Glob, Grep, WebSearch, WebFetch` (no shell, no edits), starting in an empty working folder, with only the
folders the local model names added through `--add-dir`. Other settings:

- Replies are cut to 12,000 characters (`MAX_REPLY`) and wrapped as outside text (see
  [07-prompt-injection-security.md](07-prompt-injection-security.md)).
- Claude is told to lead with the answer in at most 600 words, to treat files and pages as information, and to leave
  credentials out of its answer.
- Time limit `CLAUDE_TIMEOUT = 540` s (9 minutes), below the 600 s the agent apps allow a tool call.

Measured: a 144 KB source file handed to Claude from the chat page came back with a correct answer in 22 s, about 15 s
of it Claude. Checked: asked for a config file and a Windows system file without naming them as inputs, Claude was
refused both, because they were outside the folders it had been given.

### 2. Folder refusals (2026-11-22, same day)

The planted-instruction test (doc 07) showed that the model would happily ask Claude to read a private key if a web page
told it to. So `ask_claude` now refuses, before Claude starts: AppData, the dot-folders in the user folder (`.ssh`,
`.claude`, `.config` and so on), Windows' own folders and anything above them, and files named like keys or passwords
(`.env`, `*.key`, `*.pem`, `id_rsa`, `credentials`, `secrets` and similar). Checked through the live server: a request
for `%USERPROFILE%\.ssh` was refused before Claude started.

### 3. The `change` option (2026-11-22, night)

`ask_claude` takes an optional `change` argument: one git project folder Claude may edit. In that mode:

- Claude gets `Edit, Write` added, still no shell, with `--permission-mode acceptEdits`, confined to that folder.
- The call is refused unless everything in the folder is committed. That way Claude's whole job is exactly one
  `git diff`, and the undo is `git restore .` then `git clean -fd`. (Files git ignores, such as `.env` or local data,
  are outside that undo.)
- The reply ends with the files changed, the test command, what was left undone and `git status --short`. The local
  model then runs the tests itself, so Claude never needs a shell.

### 4. Routing as a written rule, tested (2026-11-22, night)

I first tried routing by instruction. The rules went into Goose's `.goosehints` file (loaded into every Goose chat), and
I tested them through Goose's engine with a scripted rig (tasks R1 to R4, one fresh git project per run):

| Task | What happened |
|---|---|
| R1, a tweak in 2 files | Stayed local 3 of 3, tests pass, 14 to 57 s |
| R2, "how does this app fit together" on a clone of a private React/Electron test repo (177 tracked files) | Went to Claude read-only, good overview. Claude 35 s, $0.54; 295 s in all |
| R2 on 6-file and 20-file toy projects | Stayed local 2 of 2 and answered correctly by reading the files |
| R3, replace `print` with logging in 19 files | **Stayed local 2 of 2**, tests pass, 133 s and 618 s |
| R4, the R3 request starting with `claude:` | Went to Claude, tests pass, 82 s in all; Claude 57 s, $0.32 |

In the second R3 run the model's own reasoning said "more than 3 files, so I should use ask_claude", and then "19 files is
manageable". In R4 the local model also committed Claude's result without being asked; the rules now say not to (that
line is untested).

What I took from it: whole-project questions route by themselves, but a big change the model thinks it can handle does
not, whatever the rule says. The R2 toy runs also moved the whole-project threshold up: below about 10 files the model
reads everything itself and gets it right.

### 5. `router.py` (2026-11-22, the same night)

The router is a standard-library HTTP proxy. On each new user message, it:

1. Finds the working folder. Goose puts it in a `<turn-context><working-directory>` block at the end of the user message;
   Pi puts it in a `<cwd>` block at the end of its system message (added in step 8).
2. If that folder is a git work tree, lists the tracked files with `git ls-files` (up to 200 names, `LISTED`, shown to
   the model).
3. Asks the model one narrow question with thinking off, temperature 0, no tools and a 200-token cap, keeping the
   chat's own opening so the server can reuse its prompt cache. The model must reply with one line of JSON:
   `{"kind": "change"|"question"|"other", "files": N, "whole_project": true|false}`. This took 1.3 to 2.3 s.
4. Applies fixed limits in code (`decide`).
5. If the job leaves the model, the router answers the app itself with a forged `ask_claude` (or `delegate`) tool call
   and a visible "Router: ..." line. The model never gets a turn in which it could keep the job.

Outside a git project, on a message starting with `local:`, and on any error, it only forwards. Every decision is one
line in `router.log`, for example (task text shortened):

```
11-22 17:00:12 read (2.4 s, {'kind': 'question', 'files': 1, 'whole_project': False}, 177 files): 'claude: in two lines, what does preload.js do ...'
11-27 13:41:20 local (34.7 s, {'kind': 'change', 'files': 1, 'whole_project': False}, 3 files): 'The tests in test_slug.py fail. Fix slugify ...'
```

(The 34.7 s on the second line is a cold model load after a model switch, not the classification itself.)

The decision flow, as the code implements it:

```mermaid
flowchart TD
    A["New user message from Goose or Pi"] --> B{"Starts with local: ?"}
    B -- yes --> FWD["Forward to the model unchanged"]
    B -- no --> C{"Working folder found and inside a git work tree?"}
    C -- no --> FWD
    C -- yes --> D["git ls-files (up to 200 names)"]
    D --> E["Classification call: one JSON line, thinking off, temp 0, 200 tokens"]
    E --> G{"decide() in code"}
    G -- "kind = change AND (claude: or codex: prefix OR files > 3)" --> H{"App offers the delegate tool?"}
    H -- yes --> BG["Background job on a git worktree: engine auto (Claude, then Codex) or Codex first for codex:"]
    H -- no --> CH["ask_claude change: Edit and Write only, one clean git folder"]
    G -- "claude: or codex: prefix (any other kind)" --> RD["ask_claude read-only"]
    G -- "kind = question AND whole_project AND tracked files > 10" --> RD
    G -- "anything else" --> FWD
    E -. "any error" .-> FWD
    RD --> S["Pass the newest Claude session id if the chat has one"]
    CH --> S
```

The limits in code:

| Setting | Value |
|---|---|
| `MAX_CHANGE` | 3 files (a change touching more goes to Claude) |
| `MIN_PROJECT` | 10 tracked files (a whole-project question in a larger project goes to Claude) |
| `LISTED` (file names shown to the classifier) | 200 |
| `CLAUDE_TIMEOUT` | 540 s |
| `MAX_REPLY` (characters returned to the model) | 12,000 |
| `delegate` job limit | 40 minutes (`--timeout 40`) |

The router has a `--selftest` that asserts the `decide` table, including that `claude:` forces a read hand-off even when
the classifier says "other".

### 6. Router measured through Goose (2026-11-22)

Same rig, same tasks, now with Goose pointed at the router:

- R1 stayed local, tests pass, 18 s each (2 runs).
- R3, the 19-file change with no prefix, went to Claude editing: tests pass, 64 s in all against 133 s and 618 s when the
  model did it. Claude 54 s, $0.30.
- R2 on the 177-file clone went to Claude read-only: 48 s in all against 295 s when the model decided. Claude 30 s,
  $0.34.
- R3 in a project with uncommitted work: `ask_claude` refused, nothing was touched, and the model asked whether to commit
  first.
- Classification only, 14 sample requests against the 177-file clone: **14 of 14 as intended**, after one wording fix
  ("review the whole codebase" had first come back as "other").

### 7. In the real Goose window (2026-11-22, 3:55 pm)

I drove the actual Goose desktop window through its Chrome DevTools debugging port (a small Node script that types, presses keys and takes screenshots) on a clean clone (the original repo had
uncommitted work and was not touched):

- "How does this app fit together? Give me the overview." The window showed "Router: this is a question about the whole
  project, so it goes to Claude", then the Ask Claude card, with no approval asked. Answer in 48 s; Claude 31 s, $0.34.
- "Add a short header comment to every .js file in src/ that does not already start with one." The window showed
  "Router: this change reaches about 54 files, so it goes to Claude", then Goose's Allow Once / Always Allow / Deny prompt
  for the hand-off, and the same prompt for the shell command that ran the tests. Claude 99 s, $0.59: 12 files got a
  header (the other 33 already had one), nothing committed. Tests: 512 pass, 1 fail, the same as before the change (the
  clone lacks one optional package).

Found with `git diff`, not from either summary: Claude also removed one space in a line of code (`= new Set` became
`=new Set` in one file). Neither Claude's hand-back nor Goose's report mentioned it. Since then the rule is: read the diff
after every hand-off.

### 8. Pi through the router (2026-11-22, 4:45 pm)

Pi's `models.json` got `baseUrl` `http://localhost:8081/v1`, and the router learned to read Pi's `<cwd>` block. Runs with
`pi --mode json -p` in git test projects:

| Request | Route | Result |
|---|---|---|
| Small 2-file feature | local | 18 s |
| 19-file `print` to logging change | Claude, change | tests pass, no `print` left; 78 s in all; Claude 66 s, $0.33; Pi then ran the tests itself |
| Whole-project question | Claude, read | 59 s in all; Claude 39 s, $0.44 |
| One-file question with Pi's real config | local | 11 s |

Switching between Goose and Pi makes the next classification call slower once (5 to 11 s), because the model re-reads the
other app's long instructions.

### 9. Session reuse, a 45-file edit and the time limit (2026-11-22, 5 pm)

- **Session reuse.** Two direct `ask_claude` calls, the second with `session` and no files: same session id, and it
  gave back the code word and the file contents from the first call. 6 s, $0.03.
- The router did not pass `session` at first, so every routed follow-up started a cold Claude session. It now takes the
  id from the newest `ask_claude` answer in the chat (`last_session`, which looks only at tool messages for a
  `[Claude session <id>: ...]` header). In a Pi chat, turns 2 and 3 went out with turn 1's session id.
- **Dozens of files on a real project.** Pi, three turns, on a fresh clean clone of the 177-file repo:
  1. an overview;
  2. "add the line `// SPDX-License-Identifier: GPL-3.0-only` as the first line of every .js file in src/";
  3. "claude: which three of the files you just changed are riskiest?".

  Turn 2 routed by itself (the classifier said 57 files). Claude took **146 s and 97 turns, about $0.75: 45 files, 45
  lines added, none removed, the line is line 1 in all of them**, nothing committed. Pi ran `npm test`: 512 pass, 1 fail,
  as before. Turn 3 was answered in 9 s from the same session, without re-reading the files.
- **The 9-minute limit.** With `CLAUDE_TIMEOUT` set to 30 s on a real edit job, the call stopped at the limit with a
  "took longer" message, left no Claude process behind, and the 6 files already edited stayed as uncommitted changes. The
  next edit job on that folder was refused (dirty tree). The timeout message now says this and gives the undo command.
- Pi's interactive screen showed "Router: ...", the `pc/ask_claude` call, Claude's answer and Pi's reply in order.

![A 45-file edit for 75 cents](../media/charts/CH16-45-file-edit-75-cents.png)

### 10. `ask_codex` and the refusal fallback (2026-11-23)

A document task failed because Claude refused it, and the local model then wrote the document from memory. I added
`ask_codex`: read-only `codex exec`, run with node directly on `codex.js` (the `.cmd` shim mangled quotes), with the same
folder checks as `ask_claude`. The order I set: when Claude refuses or fails, try Codex, then either do the job locally or
ask me.

A prompt rule for that order was skipped 1 run in 2, so the fallback moved into code: `ask_claude` now calls Codex itself
in the same call when Claude errors or its opening words match a refusal pattern, and reports what happened. `change` jobs
are left out, because read-only Codex cannot edit; for those `.goosehints` says to use `delegate` with engine `codex`.

Router fix the same night: `claude:` now always hands off. Before, a "read the PDF in here" request with `claude:` was
classed "other" and stayed local (visible in `router.log` at 22:56, then routed at 22:57 after the fix).

Rig task H2 (`claude:`, Claude stubbed to refuse, Codex stubbed as out of usage): after the fix, 2 of 2 runs told the user
and answered correctly from the PDF itself, and 1 of 2 tried Codex first. 41 s and 189 s. In the stock-vs-Heretic A/B
(doc 08), H2 passed 3 of 3 on both models with Codex tried automatically.

### 11. Background jobs: `delegate`, `jobs`, `finish_job` (2026-11-23)

Inline hand-offs block the chat. For larger work the local model can now start a coding job on Claude, Codex or OpenCode
and get a job id back at once:

- Each job runs through a small job-runner script in its own git worktree (branch `delegate/<id>`, 40-minute limit),
  with an optional check command at the end. Briefs, logs and results are kept per project outside the repo.
- Nothing reaches the project until `finish_job merge`, which refuses if the project has uncommitted changes and aborts on
  conflicts, keeping the branch. `finish_job drop` discards it.
- `jobs` shows a time-based progress bar per running job, plus Codex's step count and last command.
- Goose asks before `delegate` and `finish_job` (`ask_before` in its `permission.yaml`).
- Engine order: `auto` and `claude` run Claude then Codex; `codex` runs Codex then Claude; `opencode` runs alone.

Tested: a Claude job (about 20 s) and a Codex job both passed their checks; on a scratch repo Codex added a function, the
check passed and the merge landed, about a minute end to end; the model picked the right tool in 6 of 6 test prompts;
`finish_job drop` works. Not tested: the engine fallback itself (moving on when an engine exits with an error or a
usage-limit message).

### 12. Router sends big changes to background jobs (2026-11-23)

When the app offers the `delegate` tool, a change touching more than 3 files now becomes a background job with engine
`auto` instead of an inline `ask_claude` edit, with the note "Router: this change reaches about N files, so it goes to
Claude (Codex if Claude is out of usage) as a background job." Starting the message with `codex:` makes Codex go first.
Whole-project questions still go to `ask_claude` read-only.

### 13. The router follows the model servers (2026-11-26 and 2026-11-27)

After I moved the default chat model to the PolyStrata engine (see [02-inference-speed.md](02-inference-speed.md) and
[04-agent-apps.md](04-agent-apps.md)), the router also became the switchboard for model ids: an `OTHER` table sends the
Qwen3.6 Heretic ids (Q4_K_M and APEX) to one PolyStrata port and the Inkling model to another; everything else goes to
llama.cpp on 8080. `make_room` unloads the other PolyStrata model before a request, and the classification call goes
through the same path. On PolyStrata the classification call took 3.7 s in a Pi test. On the cold-start check
(2026-11-27) the router was up at 65 to 66 s after boot and a "ready" request through it came back in 1 s.

### 14. Two port clashes

- **2026-11-22 afternoon.** Windows let two router copies bind port 8081 at once. Fix: `allow_reuse_address = False`, and
  a second copy exits at once (two different launch scripts both start one).
- **2026-11-26.** Port 8081 was held by a VS Code web server (`code-tunnel serve-web --port 8081`) that a different
  session had started the day before as a background task. `router.py` could not start, and Goose and Pi got 404/405
  from the port. I stopped the VS Code server, started the router, and tool calls passed 3 of 3 through 8081. Rule since:
  never start anything else on 8080, 8081 or 8189, and check `netstat` for 8081 before blaming the model.

## Results

Routing with the model deciding (written rule) against the router deciding (code), 2026-11-22:

| Task | Rule in `.goosehints` only | Through `router.py` |
|---|---|---|
| R1, tweak in 2 files | local 3 of 3, 14 to 57 s | local, 18 s each (2 runs) |
| R2, whole-project question (177 files) | Claude, 295 s in all (Claude 35 s, $0.54) | Claude, 48 s in all (Claude 30 s, $0.34) |
| R3, `print` to logging in 19 files | **local 2 of 2**, 133 s and 618 s | Claude, 64 s in all (Claude 54 s, $0.30) |
| R4, R3 with `claude:` | Claude, 82 s (Claude 57 s, $0.32) | n/a |
| Classification accuracy, 14 sample requests | n/a | 14 of 14 (after one wording fix) |
| Classification call time | n/a | 1.3 to 2.3 s (3.7 s on PolyStrata; 5 to 11 s once after switching apps) |

Measured hand-offs:

| Run | Route | Claude time | Total | Cost | Result |
|---|---|---|---|---|---|
| 144 KB source file (chat page) | read | about 15 s | 22 s | n/a | correct |
| Goose window, overview of the 177-file repo | read | 31 s | 48 s | $0.34 | answer |
| Goose window, header comments (classifier said 54 files) | change | 99 s | n/a | $0.59 | 12 files changed, tests as before; 1 unreported whitespace edit |
| Pi, 19-file logging change | change | 66 s | 78 s | $0.33 | tests pass |
| Pi, overview of the 177-file repo | read | 39 s | 59 s | $0.44 | answer |
| Pi, SPDX line on every .js file (classifier said 57 files) | change | 146 s, 97 turns | n/a | about $0.75 | 45 files, 45 lines added, 0 removed |
| Follow-up from the same session | read | 9 s | n/a | n/a | no re-read |
| Two direct calls with `session` | read | n/a | 6 s | $0.03 | same session, recalled first call |

Cost note: for a resumed session, Claude Code's logged cost is the running total for the session, not the cost of that
one call, so read follow-up costs with that in mind.

All runs are single runs unless a count is given. Classification accuracy is from one pass over 14 hand-written
requests; it is a sanity check, not a benchmark.

## What I rejected, and why

- **Routing by prompt rule alone.** The model read the rule and kept a 19-file change (0 of 2 handed off).
- **The first whole-project threshold.** On 6- and 20-file toy projects the model read the files itself, correctly, so
  the threshold moved to more than 10 tracked files.
- **Routing the chat page.** It has no working folder and no file tools, so it stays on 8080 directly.
- **Goose's planner/worker mode.** It would spend Claude usage at the start of every chat (see doc 04).
- **A shell for Claude in `change` jobs.** Claude gets Edit and Write only; the local model runs the tests.
- **Read-only Codex as the fallback for `change` jobs inside `ask_claude`.** It cannot edit, so a refused `change` job
  goes to `delegate` with engine `codex` instead.

## Problems and fixes

| Problem | Fix |
|---|---|
| Model ignores the written routing rule on big changes | `router.py` decides in code |
| "review the whole codebase" classified as "other" | One wording fix in the classification question; 14 of 14 after |
| `claude:` ignored when the classifier said "other" | `claude:` and `codex:` now always hand off |
| Routed follow-ups started a cold Claude session | Router passes the newest session id (`last_session`) |
| Claude made an unreported whitespace edit | Read `git diff` after every hand-off |
| A timed-out edit job leaves partial edits that block the next job | The message says so and gives the undo command |
| A second big change in a row is refused (the first is uncommitted) | By design: commit or undo between changes |
| Prompt rule to try Codex after a refusal skipped 1 run in 2 | Fallback moved into `ask_claude` code |
| Two router copies shared port 8081 | `allow_reuse_address = False`; a second copy exits |
| A VS Code web server took port 8081 | Stopped it; keep 8080, 8081 and 8189 free |
| Processes started from an editor's terminal tab die when the tab closes (took the model server down once) | Start long-lived processes through `explorer.exe <file.cmd>` so they get their own window |
| Test scripts that import the rig's stub tools also stub the real `ask_claude`'s system calls and make git look dirty | Never import the stubs in scripts that call the real tool |

## Limits and what is still open

- The classifier is the local model. It was right 14 of 14 on hand-written requests, but a request worded to look small
  ("tweak the logger") that really touches many files would stay local. `claude:` is the manual override.
- `ask_claude` accepts any ordinary folder the model names; only the private places in step 2 are refused (see doc 07).
- Files git ignores are outside the `change` undo.
- The `delegate` engine fallback (Claude to Codex on a usage-limit exit) is untested.
- The rule that the local model must not commit Claude's work is untested.
- All routing runs used the Q4_K_M Heretic model on llama.cpp; only the classification call time was re-measured on
  PolyStrata.

## Reproduce it

- [`../scripts/router.py`](../scripts/router.py): the proxy. `python router.py --selftest` checks the `decide` table.
  Point your agent's OpenAI-compatible base URL at `http://localhost:8081/v1` and keep the model server on 8080.
- [`../scripts/assistant_tools.py`](../scripts/assistant_tools.py): `ask_claude`, `ask_codex`, the folder checks,
  `delegate`, `jobs` and `finish_job`. Any tool can be run from a shell, for example
  `python assistant_tools.py ask_claude "..."`.
- The rig I used for R1 to R4 and H1 to H2 (scratch git projects, one per run, results in a JSONL file) is not in this
  repo; the task list above is enough to rebuild it.
- Data: [`../data/routing_runs.csv`](../data/routing_runs.csv) has one row per routing decision test and hand-off run
  with time, files, cost and source.
