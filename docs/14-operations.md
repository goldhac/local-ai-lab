# 14. Operations: launchers, ports, Windows traps, clean-ups, git, the GPU lock and the health check

The stack is a set of long-running processes on one Windows 11 PC (RTX 5070 12 GB, i7-14700F, 32 GB DDR5): llama.cpp,
two PolyStrata model servers, a routing proxy, an image server, ComfyUI on demand, and Goose as the desktop app. Keeping
it running taught me a list of Windows-specific lessons (an app package that silently redirects AppData, LF line
endings that break `.cmd` files, terminal tabs that kill their child processes, a blocked script policy), one costly
lesson about freezing other jobs on the machine, and one rule that mattered more than any GPU flag: free RAM is the
real speed switch. I reclaimed disk in three deletion rounds (48.5 GB, 90 GiB and 64 GB). On 2026-11-28 I put the
project under git, gave every GPU job a shared lock file, and wrote `doctor.py`, a read-only health check. Its first
full run passed everything with one real warning: a Heretic job (doc [13](13-heretic-weight-editing.md)) was holding
8.6 GB of VRAM outside the lock.

## Why this mattered

- The stack is used through several clients (Goose, Pi, the llama.cpp chat page) and by several work sessions at
  once. Two jobs on a 12 GB card, a port taken by something else, or a server tied to a closed tab all break it, and
  usually without a clear error.
- I want to start it with one tap and trust it. A timed cold start and a health check turn "it worked last night"
  into something measured.
- Before 2026-11-28 my only undo was hand-made `backups\` folders, and one clean-up script overwrote its own backup.

## The memory budget behind every decision

Everything on this machine competes for two pools: 12 GB of VRAM and 32 GB of system RAM.

![Where the 12 GB goes: the desktop takes 1.5 to 3 GB, leaving roughly 9 to 10.5 GB for models](../media/charts/CH35-where-12gb-goes.png)

The i7-14700F has no integrated graphics, so the Windows desktop draws on the same card: 1.5 to 3 GB of VRAM depending
on what is open (3.0 GB with Chrome open, 2.4 GB with it closed, board test 2). That leaves roughly 9 to 10.5 GB for
models, which is why only one large model (or one ComfyUI job) can be on the card at a time.

The 35B mixture-of-experts chat model does not fit in that, so most of its experts live in system RAM. That makes free
RAM the deciding factor for chat speed:

![Free RAM decided my chat speed: 13 to 18 tok/s with 7.5 GB free, 80 to 88 tok/s on a quiet PC](../media/charts/CH02-free-ram-chat-speed.png)

| Condition (llama.cpp, same model file, 2026-11-22) | Writing speed |
|---|---|
| Started with 7.5 GB of RAM free, background jobs running | 13 to 18 tok/s |
| Started with 13 GB of RAM free | 51 to 59 tok/s |
| Background jobs paused | 67 tok/s |
| Final launcher settings, PC quiet | 80 to 88 tok/s |
| Same settings, background jobs and the emulator back on | 62 to 68 tok/s |

Switching engines cut the RAM bill itself. On the same model file at 128K context, llama.cpp held about 18 GB of RAM
and PolyStrata held 7.3 GB (board test 11, 2026-11-26; details in doc [02](02-inference-speed.md)):

![Same model, 10 GB less RAM: llama.cpp about 18 GB, PolyStrata 7.3 GB](../media/charts/core-6-ram-held.png)

Even after that, free RAM still moved the numbers. On 2026-11-27 the PolyStrata APEX I-MINI build wrote at 136 and 140
tok/s in a short chat with Chrome, Edge and another desktop app open and downloads running, and at 179 and 162 tok/s with
those apps closed and 20 GB of RAM free (two runs each, board test 14):

![Same file, three apps closed: 136 and 140 tok/s against 179 and 162](../media/charts/CH03-three-apps-closed.png)

Rule that came out of this: before any speed reading, check free RAM and the model server's log for a line saying
the experts do not fit in free RAM, and close the browsers first. The benchmark harness
([`stage1.py`](../scripts/bench/stage1.py)) has a free-RAM guard (from 2026-11-26) that refuses a run below 13 GB
free; it skips that check when more than 6,000 MiB of VRAM is already in use, that is, when a model is already loaded.

## Steps, in order

### 1. 2026-11-22: launchers

`start-llm.cmd` starts the whole stack in order:

1. writes the chat page's system instructions into its UI config;
2. starts the image server on `localhost:<image-port>`;
3. starts `router.py` on `localhost:<router-port>` ([router.py](../scripts/router.py), doc [05](05-routing-and-handoff.md));
4. starts PolyStrata's default model on `localhost:<default-model-port>`, unless that port already answers;
5. starts the uncensored Inkling on `localhost:<second-model-port>` with `--lazy` (it waits unloaded until asked),
   unless that port already answers;
6. starts llama.cpp b12755 in router mode on `localhost:<llama-port>` with `--models-max 1 --sleep-idle-seconds 900`.

It also sets `CUDA_CACHE_MAXSIZE` to 4 GB. The default 1 GB CUDA kernel cache was 1,001 of 1,024 MB full; when the RTX
50 kernels get pushed out of it, the next start is 25 to 67 s slower (a figure from a llama.cpp issue, doc
[16](16-sources.md)). Stop: Ctrl+C, then Y.

A desktop shortcut runs `open-local-ai.cmd`: if the llama.cpp port does not answer, it starts `start-llm.cmd` in its
own window and waits up to 2 minutes; if the router port does not answer, it starts the router minimised; then it opens
Goose. A rule written into the file: never edit a `.cmd` while it is running (cmd.exe reads batch files as it goes).
The PolyStrata and Inkling lines were added on 2026-11-26 and 2026-11-27.

### 2. 2026-11-22: background jobs stopped, and the freeze lesson

This PC normally runs other long-lived work: several network-bound Node.js pipelines, a browser automation profile,
and an Android emulator with a Python automation. On 2026-11-22 they used about 6 CPU cores and lowered local LLM
speed by roughly 20 percent.

- For the first speed test I suspended those process trees (NtSuspendProcess, not kill) for about 19 minutes. After
  resuming, all four runs of one batch job were gone and two other pipelines sat at zero CPU. I could not tell
  finished from died.
- Later that day I stopped them properly. Killing the Node processes was not enough: a bash supervisor script that had
  been running for three days relaunched one of them within seconds. Stopping the supervisor first is what kept them
  down. I saved their command lines to a text file so they could be restarted exactly.
- **Lesson:** network-bound jobs do not survive a long freeze. Before a benchmark, check what else is running, then
  stop it cleanly or wait. Keep any freeze to a couple of minutes. My standing rule since 2026-11-27 is narrower:
  close Chrome, Edge and other heavy desktop apps when a test needs the memory, and leave background jobs alone.

### 3. 2026-11-22: Windows traps

- **AppData redirect (MSIX).** The desktop app I run my coding tools from is an MSIX package. Writes from shells it
  spawns into a *new* folder under `%APPDATA%` are diverted to
  `%LOCALAPPDATA%\Packages\<app>\LocalCache\Roaming`, invisible to Explorer and to any normal terminal. I hit it with
  Goose's config folder. A Python tool installed that way then failed with "uv trampoline failed to canonicalize
  script path"; [`assistant_tools.py`](../scripts/assistant_tools.py) runs it from its real path instead. Fix: create
  app config folders from a normal terminal and copy configs with `robocopy`. Later installs (the Kokoro speech model,
  2026-11-28) went into their own folder outside AppData entirely.
- **Execution policy.** This PC's PowerShell blocks `.ps1` scripts. Use native commands (robocopy) where possible; a
  CLI that ships as `pi.ps1` plus `pi.cmd` must be called as `pi.cmd`. [`scan_text.py`](../scripts/scan_text.py) calls
  [`win_ocr.ps1`](../scripts/win_ocr.ps1) with `-ExecutionPolicy Bypass` for that one call only.
- **Terminal tabs kill their processes.** Anything started from an embedded terminal tab is killed when the tab
  closes; closing one took the model server down on 2026-11-22. Start the stack with
  `explorer.exe "<project>\start-llm.cmd"` so Explorer owns it. A tab that ran `start-llm.cmd` cannot be reused after
  Ctrl+C because the image server stays attached to it.
- **Router restarts.** The router keeps the MCP tool process alive, so changes to
  [`image_tool.py`](../scripts/image_tool.py) need a server restart. To restart the router without tying it to a tab:
  `Invoke-CimMethod Win32_Process Create` with `cmd.exe /c start "Local AI router" /min python -I router.py`.
- **Child processes and stdin.** A child process must not inherit the MCP server's stdin (`stdin=DEVNULL`), or it can
  read the protocol stream.
- **Heredocs halve backslashes.** A bash heredoc run from that same app halved the backslashes in a Python file once
  and broke `router.py`. Python source with `\n` escapes is now written with a file editor, never through a heredoc.

### 4. 2026-11-22 (evening): startup clean-up, code out of cloud sync

I turned off startup apps the way Task Manager does it (a pair of `.cmd` scripts, one to switch off, one to undo):
Steam, Epic, Discord, Spotify, both Teams, WhatsApp, Loom, NVIDIA Broadcast, Office Hub, a coding app, Microsoft Lists,
and the Edge and Chrome launchers. Cloud sync clients, the VPN, Windows Security and my own scheduled tasks stayed.
Code projects moved from a cloud-synced folder to a local `dev` folder, each checked file for file before the synced
copy was deleted (it stays in the cloud's recently deleted for 30 days).

### 5. 2026-11-26: CRLF and the port clash

- **LF line endings kill `goto`.** A setup script died on its first two runs ("cannot find the batch label", window
  closing in a blink). It had been written with LF line endings, and cmd.exe then fails `goto <label>`. Rule: convert
  every `.cmd` that has a label to CRLF, and dry-run a copy with the action lines swapped for `echo` first.
- **Router port taken.** The router's port was held by a VS Code web server (`code-tunnel.exe serve-web`) started by
  another tool session, so `router.py` exited and Goose and Pi got HTTP 404 and 405 errors. I stopped it; tool calls
  then passed 3 of 3. Rule: never start anything else on the llama.cpp, router or image-server ports, and check
  `netstat` for the router port before blaming the model.
- **Benchmark noise.** Single runs misled me twice (run-to-run noise 5 to 10 percent, more with the emulator running),
  so every change is measured between control runs (doc [02](02-inference-speed.md)).

### 6. 2026-11-26 and 2026-11-27: setup scripts I dry-run, then run by hand

PolyStrata's own installer (`START-HERE.bat --setup ...`) downloads, configures and starts a model server. I never let
anything run it unattended. Each setup or start is a `.cmd` in the project root that I dry-run first (against a fake
PolyStrata folder with stand-in programs, or a copy with the action lines replaced by `echo`), then start by hand.
Model downloads are fetched and SHA-256 checked first by a separate script, and the setup scripts wait for its
`.verified` marker files before doing anything.

| Script | Written | What it does |
|---|---|---|
| `polystrata-pictures.cmd` | 2026-11-26 | Restore point, then re-runs setup with picture input on (a 0.9 GB vision projector) and restarts the default model |
| `polystrata-pictures-norestore.cmd` | 2026-11-26 | Same without the restore point (which needs a click at the PC); the one that ran, after the LF failures |
| `polystrata-inkling.cmd` | 2026-11-26 | Board test 12: stock Inkling 2 Mini (about 18.7 GB download) on a second port, Qwen unloaded first |
| `polystrata-inkling-uncensored.cmd` | 2026-11-27 | Board test 13: waits for the file's `.verified` marker and for the test port to be free, then sets up the uncensored Inkling |
| `polystrata-apex-ornith.cmd` | 2026-11-27 | Board tests 33 and 32: waits for two markers, runs setup twice with `--no-start`, then starts both models `--lazy` |
| `polystrata-inkling-standby.cmd` | 2026-11-27 | Starts the uncensored Inkling unloaded when the stack is already up |
| `polystrata-three-models.cmd` | 2026-11-27 | Board tests 14 and 30: three markers, setup three times, then three models `--lazy` on three ports |

Two switch scripts written on 2026-11-27 were deleted an hour later, replaced by the model choice inside Goose. Most of
these scripts did their one job and now point at ports or models that are gone; I keep them as the record, not as
launchers.

### 7. 2026-11-27: swapping models on one card

Only one large model fits on the card at a time, so every switch is an unload plus a load. Measured end to end (one
run each, doc [04](04-agent-apps.md)):

![Swapping models on one card: 35 to 37 s for a model switch, 87 s for the picture tool's unload and reload](../media/charts/CH33-swapping-models.png)

| Swap | Seconds |
|---|---|
| Goose CLI with `--model inkling-uncensored` (first answer, swap included) | 37 |
| Swap back to the default model | 35 |
| Goose window, first question after a menu switch | 37 |
| Picture tool: unload Inkling, make a picture, reload Inkling | 87 |

### 8. 2026-11-27, 1:20 pm: clean-up 1 (48.5 GB)

Deleted for good: stock Inkling, Ornith 1.5 and Gemma 4 12B, the losers of board tests 12, 32 and 21. Their servers
were stopped first, their settings and start scripts removed, and their logs kept. The download script and the router
had their entries removed or commented out so nothing re-downloads them. The deletion script used explicit paths only.
The uncensored Inkling (16.4 GB) was **not** deleted in this round: the decision to delete came together with a
question about whether it was really no better, so I held it, and later kept it as a switchable second model.

### 9. 2026-11-27, 6:21 pm: clean-up 2 (90 GiB)

246 GB free before, 336 GB after: APEX I-MINI, APEX I-Quality, Gemma 4 26B, Cydonia 24B, Gemma 4 31B, the Krea 2
nvfp4 file, and their PolyStrata packs. Configs, logs and run files were moved to a logs folder, not deleted.

### 10. 2026-11-27, 9:22 pm: test files kept in the project

The test session's temp folder (115 MB) moved into `bench\kept-2026-11-27\` with a README, the output of 99
background jobs, and all 40 blind grader reports in one file (they had existed only in a session transcript, and a
small script pulled them out). [`run_full.sh`](../scripts/bench/run_full.sh) now reads its kit from there. Every test
file now lives in the project (doc [15](15-lessons-learned.md), lesson 25).

### 11. 2026-11-27, 9:23 to 9:48 pm: cold start check

I stopped everything first: Goose, llama-server, the router, the image servers, both PolyStrata servers and five old
launcher windows, 15 processes in all. All six service ports were free and VRAM was at 0.6 GB. A timing script was
started before I tapped `start-llm.cmd`, so the times include the wait for my tap.

![From cold start to ready: router ready in 1 s, all services up at 65 to 66 s, default model loaded at 73 s](../media/charts/CH34-cold-start-to-ready.png)

| Milestone | Seconds after the script started |
|---|---|
| Inkling server, llama.cpp, image server, router all answering | 65 to 66 |
| Default model loaded | 73 |
| Inkling | waits unloaded, as intended |
| Router answering "ready" after it starts | 1 |
| `doctor.py --quick` afterwards | about 15 |

**The start script works from cold.** In the Goose window afterwards I checked a video (133 s), a picture (78 s), an
edit (73 s), the switch to Inkling (37 s including the swap; it answered 17 x 23 = 391) and back, and the Save button
after a fix (doc [09](09-images.md)). Goose closed by itself once about a minute after its first start, with no crash
entry in the event log; started again, it stayed up for the whole test. That one is not explained.

### 12. 2026-11-28, 12:08 to 12:15 am: clean-up 3 (64 GB)

262 GB free before, 325 GB after: stock Qwen3.6 (22.7 GB), the Qwen3.8 27B and its vision file (11.5 GB), and the full
MiniMax H3 transformer (34 GB). Their sections were removed from the model presets and Goose's model list. Kept on
purpose: the Q4_K_M fallback and a hard link to the same file under a second name, which costs no extra space.

**My mistake:** I ran the clean-up script a second time, and it overwrote its own backups of the two preset files with
the already cleaned versions. I rebuilt one backup from the file as it was read before the change; the other is lost.
The removed sections all pointed at files deleted the same night, so nothing usable was lost, but it ended the
backup-folder habit.

| Date | Action | Size |
|---|---|---|
| 2026-11-27 1:20 pm | Clean-up 1 (stock Inkling, Ornith, Gemma 12B) | 48.5 GB |
| 2026-11-27 6:21 pm | Clean-up 2 (round-2 losers, Krea nvfp4) | 90 GiB (246 to 336 GB free) |
| 2026-11-27 9:53 pm | MiniMax H3 downloads queued | 76.1 GB (332 GB free before) |
| 2026-11-28 12:15 am | Clean-up 3 (stock Qwen, 27B, full H3) | 64 GB (262 to 325 GB free) |
| 2026-11-28 1:30 am | Heretic base model and exports | 30 GB |
| 2026-11-28 | Models folder total afterwards | 75 GB |

### 13. 2026-11-28, 12:40 am: git

The project folder became a git repo: code, configs, docs and small text results. `.gitignore` leaves out logs and
caches, the UI config that is rebuilt on every start, 1.2 GB of test clones from the security tests, the old
`backups\` folders, media and big binaries (png, jpg, mp4, mp3, wav, safetensors, gguf and so on), and `gpu.lock`.
`core.autocrlf false` is set locally so git never rewrites `.cmd` line endings (step 5). New rule: commit before and
after a change instead of making backup folders.

### 14. 2026-11-28, 12:43 am: the shared GPU lock

Two incidents on 2026-11-27 made this necessary. A self-test rendered a real 3-minute clip and took the chat model off
the card. Then one tool shut down ComfyUI when its job finished and killed a video render that was
using the same ComfyUI (doc [10](10-video.md)). The first fix that night was `comfy_busy()`, a check before shutdown.
The lasting fix is a lock that every GPU job takes. It is about 300 lines added across
[`image_tool.py`](../scripts/image_tool.py) and [`doctor.py`](../scripts/doctor.py).

```mermaid
flowchart TD
    A[GPU job wants the card] --> B{create gpu.lock with O_CREAT and O_EXCL}
    B -- created --> C[write pid, owner, since] --> D[run the job] --> E[delete gpu.lock]
    B -- exists --> F{holder pid alive? OpenProcess}
    F -- yes --> G[fail: the graphics card is in use by owner]
    F -- no --> H[take over the stale lock] --> C
```

- **`gpu.lock`** in the project folder holds `{pid, owner, since}`. `gpu_lock()` creates it with an exclusive create
  (`os.O_CREAT | os.O_EXCL`), so two processes cannot both win.
- **A live holder** makes the caller fail with "the graphics card is in use by ...".
- **A dead holder's lock is taken over.** Liveness is checked through the Windows kernel (`OpenProcess` with
  `PROCESS_QUERY_LIMITED_INFORMATION`), because on Windows `os.kill(pid, 0)` does not test the process: it terminates
  it.
- **Who takes it:** `ensure_comfy()` takes it, so the picture, edit, video, music and cut-out tools and every bench
  script share it; `release_comfy()` and `render()` free it.
- **Outside jobs** (Heretic, a training run, anything else on the card) run inside the lock with
  `python -I image_tool.py --gpu-lock "<what it is>" -- <command...>`.
- **Busy-card check in `render()`:** it refuses to start when more than 4,000 MiB of VRAM is in use with the chat
  models off. The desktop alone uses 1.5 to 3 GB, so 4,000 MiB means something else is on the card.
- **Known shortcut, written in the code:** a stale lock whose pid Windows has reused for a new process looks held.
  If that happens, delete `gpu.lock` by hand. The running MCP image server only picks up the lock code after a
  restart.

### 15. 2026-11-28: `doctor.py`, the health check

[`doctor.py`](../scripts/doctor.py) is read-only (about 190 lines). `--quick` skips the model call and takes about 15 s; a
full run takes about 30 to 60 s. Exit code 0 means everything passed.

| Check | PASS / WARN / FAIL rule |
|---|---|
| Ports: llama.cpp, router, default model, second model, image server, ComfyUI | Required ports must answer; reports which process holds each port |
| Models on the card | Lists what each PolyStrata server has loaded |
| Default model | FAIL unless the default server reports the APEX I-Compact model |
| RAM | WARN under 8 GB free ("close Chrome/Edge before heavy work") |
| VRAM and the GPU lock | WARN if more than 4,000 MiB is in use with no lock holder and no chat model loaded; WARN on a stale lock from a dead pid |
| Finish-check plugin | The installed copy matches the project copy ([finish-check](../scripts/finish-check/)) |
| Goose config (optional, when `LAB_GOOSE_CONFIG_SRC` points at your project copy) | The live config points at the project's instruction file, and every project permission entry is still in the live list |
| Goose model provider files (same option) | Byte-identical to the project copy |
| Five self-tests | router, assistant_tools, image_tool, the claim auditor, the claim-by-claim checker |
| One real tool call through the router | Skipped while the card is busy, so the check never fights a running job |

**First results.**

- Early runs had one FAIL: "Goose config differs from the project copy". Goose rewrites its own `config.yaml` and
  `permission.yaml` (it drops comments and adds approvals), so comparing bytes was meaningless. The check now confirms
  the two things that matter: the instruction-file path points at the project file, and every permission I set is
  still present.
- Final run: **all pass, 1 warning**: "GPU lock: free, but 8601 MiB of VRAM is in use with no chat model loaded: a job
  outside the lock is on the card". The job was the Heretic comparison (doc [13](13-heretic-weight-editing.md)). I let
  it finish; the router tool-call check skipped itself because the card was busy. The same job made `render()` refuse
  six GPU steps of another test batch at 8,811 to 9,557 MiB (doc [12](12-audio-and-new-abilities.md)).
- These first-run results come from my session notes; `doctor.py` prints to the console and I did not save that
  output to a file, so they cannot be re-checked from disk. Saving its output is on the open list.

## Ports

All services listen on `localhost` only. In my setup each role has a fixed port, set at the top of `start-llm.cmd`
and in the scripts; the rule is that nothing else may use them.

| Role | Address | Notes |
|---|---|---|
| llama.cpp chat page and OpenAI-compatible API | `localhost:<llama-port>` | Q4_K_M fallback, router mode, one model at a time |
| Router (Goose and Pi talk to this) | `localhost:<router-port>` | [router.py](../scripts/router.py) |
| PolyStrata, default model | `localhost:<default-model-port>` | APEX I-Compact build of the heretic Qwen3.6 35B-A3B |
| PolyStrata, second model | `localhost:<second-model-port>` | Uncensored Inkling, `--lazy` |
| Image server | `localhost:<image-port>` | Picture, edit, video, music, speech and cut-out tools |
| ComfyUI | `localhost:<comfy-port>` | Only while a job runs |

## What was rejected, and why

| Rejected | Why |
|---|---|
| Suspending background jobs for a benchmark | Network-bound jobs died during a 19-minute freeze |
| Writing configs into AppData from the MSIX app's shells | Silently redirected; use a normal terminal and robocopy |
| Byte-comparing Goose's live config with the project copy | Goose rewrites its own files |
| Starting the stack from an embedded terminal tab | The tab owns the processes; use Explorer |
| More `backups\` folders | Replaced by git commits from 2026-11-28 |
| Deleting the uncensored Inkling with the others | The instruction was ambiguous, so I waited for a clear answer |
| `os.kill(pid, 0)` as a liveness test | On Windows it terminates the process |

## Problems hit and how I fixed them

| Date | Problem | Fix |
|---|---|---|
| 2026-11-22 | Background jobs lost runs after a 19-minute suspend | Stop cleanly or wait; short freezes only |
| 2026-11-22 | A supervisor relaunched killed jobs in seconds | Stop the supervisor first |
| 2026-11-22 | AppData writes diverted into the app package's private folder | Normal terminal plus robocopy; run tools from real paths |
| 2026-11-22 | Closing a terminal tab killed the model server | Start via `explorer.exe` |
| 2026-11-26 | `.cmd` with LF endings died at `goto` | CRLF plus a dry run of a copy |
| 2026-11-26 | A VS Code web server held the router port | Stopped it; ports reserved; `netstat` first |
| 2026-11-27 | A self-test rendered a real 3-minute clip | Self-tests call validators that cannot render |
| 2026-11-27 | One tool's ComfyUI shutdown killed a parallel render | `comfy_busy()`, then `gpu.lock` |
| 2026-11-27 | Goose closed by itself once after start | Not explained; stayed up after a restart |
| 2026-11-28 | Re-running a clean-up script overwrote its backups | One backup rebuilt, one lost; git from then on |
| 2026-11-28 | `doctor.py` FAIL on Goose config | Check the entries that matter, not bytes |
| 2026-11-28 | Heretic job held 8.6 to 9.6 GB outside the lock | doctor WARN and `render()` refusal; `--gpu-lock` wrapper for outside jobs |

## Limits and what is still open

- **Stale lock after pid reuse** looks held until someone deletes `gpu.lock`.
- **The MCP image server** only uses the lock after a restart; a long-running old copy would not.
- **`doctor.py` output is not saved.** Writing each run to a dated file would make its results checkable later.
- **Goose's one unexplained exit** after its first start on 2026-11-27.
- **A stray 35-byte file** in the project root, created when a shell quoting slip turned the end of a comment into a
  file name. It is ignored by git and nothing reads it; safe to delete by hand.
- **The free-RAM effect is measured, not modelled.** I know the speeds at a few free-RAM levels, not the curve.

## Key numbers

| Measure | Value | Source |
|---|---|---|
| Cold start to all services up | 65 to 66 s (includes the wait for my tap) | cold start check, 2026-11-27 |
| Cold start to default model loaded | 73 s | cold start check, 2026-11-27 |
| Router "ready" after start | 1 s | cold start check, 2026-11-27 |
| `doctor.py --quick` | about 15 s | 2026-11-28 |
| doctor first full result | all pass, 1 WARN (8,601 MiB outside the lock) | session notes, 2026-11-28 |
| Model swap on the card | 35 to 37 s; 87 s for the picture tool's unload and reload | doc 04 |
| RAM held, same model at 128K | about 18 GB (llama.cpp) against 7.3 GB (PolyStrata) | board test 11 |
| PolyStrata writing, short chat, apps open vs closed | 136 and 140 vs 179 and 162 tok/s | board test 14, two runs each |
| llama.cpp writing, 7.5 GB vs 13 GB free at start | 13 to 18 vs 51 to 59 tok/s | 2026-11-22 |
| Background jobs' cost (2026-11-22) | about 6 cores, about 20 percent slower LLM | 2026-11-22 |
| Freeze that lost runs | about 19 minutes | 2026-11-22 |
| Benchmark run-to-run noise | 5 to 10 percent | doc 02 |
| Disk reclaimed in three clean-ups | 48.5 GB, 90 GiB, 64 GB | steps 8, 9, 12 |
| Busy-card threshold | 4,000 MiB with no chat model loaded | image_tool.py, doctor.py |
| CUDA kernel cache | raised from 1 GB (1,001 of 1,024 MB full) to 4 GB | start-llm.cmd |

## Reproduce it

- **Health check:** `python -I scripts/doctor.py --quick` (about 15 s) or without `--quick` for the full run with one
  real tool call. Edit the `PORTS` table at the top to match your own ports. See
  [doctor.py](../scripts/doctor.py).
- **GPU lock:** wrap any GPU job: `python -I scripts/image_tool.py --gpu-lock "<what it is>" -- <command...>`. The lock
  functions (`gpu_lock()`, `gpu_unlock()`, `lock_holder()`, `_alive()`, `ensure_comfy()`, `release_comfy()`,
  `comfy_busy()`) are in [image_tool.py](../scripts/image_tool.py).
- **Free RAM before a speed test:** [stage1.py](../scripts/bench/stage1.py) refuses runs below 13 GB free when no model
  is loaded; run the same test with browsers open and closed to see the effect on your own machine.
- **Windows checklist:** CRLF in every `.cmd` with a label; start long-running servers through `explorer.exe`; never
  write configs into AppData from a packaged app's shell; reserve your ports and check them with `netstat`.
- **Charts:** [make_charts.py](../scripts/charts/make_charts.py) and
  [make_post_charts.py](../scripts/charts/make_post_charts.py).
