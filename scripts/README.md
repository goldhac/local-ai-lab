# Scripts

The code I run on the PC, cleaned for publishing: every machine path and port now comes from an environment variable
(see [`config.example.env`](config.example.env)), and anything that pointed at private files takes a file argument instead.
Everything was written for **Windows 11** with an NVIDIA card; most of it is Python standard library only.

| Folder / file | What it is | Doc |
|---|---|---|
| [`router.py`](router.py) | OpenAI-compatible proxy between the agent apps and the local model; code decides which jobs go to Claude | [05](../docs/05-routing-and-handoff.md) |
| [`assistant_tools.py`](assistant_tools.py) | MCP server: web search/read/open, notes search/read/save, ask_claude / ask_codex, document reading, read_figure, make_pdf, background hand-offs | [06](../docs/06-tools.md) |
| [`image_tool.py`](image_tool.py) | MCP server: pictures, edits, replace_text, video, music, speech, cut-outs; owns the GPU lock and the GPU hand-off | [09](../docs/09-images.md), [10](../docs/10-video.md), [12](../docs/12-audio-and-new-abilities.md) |
| [`scan_text.py`](scan_text.py) + [`win_ocr.ps1`](win_ocr.ps1) | Change text in a scan with OCR, font matching and redraw; no AI drawing, no GPU | [11](../docs/11-scan-text.md) |
| [`speak.py`](speak.py) | Kokoro-82M text to speech on the CPU, with word timings | [12](../docs/12-audio-and-new-abilities.md) |
| [`doctor.py`](doctor.py) | Health check of the whole stack | [14](../docs/14-operations.md) |
| [`bench/`](bench/) | The test kits behind the numbers | [02](../docs/02-inference-speed.md), [03](../docs/03-model-evaluation.md) |
| [`charts/`](charts/) | Rebuild every chart in `media/charts` from the numbers in the docs | |
| [`finish-check/`](finish-check/) | Goose plugin: makes the model check a document it wrote before it ends the turn | [08](../docs/08-writing-verification.md) |

## Requirements

- Windows 10/11, Python 3.12 or 3.13 on PATH, an NVIDIA GPU with `nvidia-smi` (12 GB is what I used).
- A chat server that speaks the OpenAI API: [llama.cpp](https://github.com/ggml-org/llama.cpp) `llama-server`, and optionally PolyStrata.
- Per script, extra pieces (all optional unless you use that feature):
  - `image_tool.py`: [ComfyUI portable](https://github.com/comfyanonymous/ComfyUI) with the model files the workflows name (Krea 2 Turbo, Qwen-Image, LTX-2.5, ACE-Step 1.5, BiRefNet); see [THIRD-PARTY.md](../THIRD-PARTY.md) for licences.
  - `speak.py`: a separate Python 3.12 venv with `kokoro`, `soundfile`, `numpy` and CPU PyTorch.
  - `scan_text.py`: `Pillow` and `numpy`.
  - `assistant_tools.py`: `pymupdf`, `pypdf`, `reportlab` for documents and PDFs; poppler's `pdftotext` on PATH; the agent-reach CLI for web search; Claude Code (`claude`) for `ask_claude`; Codex for `ask_codex`.
  - `charts/`: `matplotlib`.
- Nothing here installs anything. If a piece is missing, the tool that needs it fails with a message saying what to set.

## Setup

```powershell
Copy-Item scripts\config.example.env scripts\config.env   # then edit the folders you use
python -I scripts\router.py --selftest
python -I scripts\assistant_tools.py --selftest
python -I scripts\image_tool.py --selftest
python -I scripts\finish-check\scripts\audit.py --selftest
python -I scripts\finish-check\scripts\cove.py --selftest
```

Each self-test runs offline against temporary folders and prints `selftest ok`.

## How to run

```powershell
python -I scripts\router.py                 # router on LAB_ROUTER_PORT, forwards to llama.cpp / PolyStrata
python -I scripts\assistant_tools.py        # MCP server on stdio: register it in your agent app or llama-server's mcp.json
python -I scripts\image_tool.py             # MCP server on stdio
python -I scripts\image_tool.py "a red bicycle against a white brick wall"   # one picture from the shell
python -I scripts\scan_text.py page.png "12 March 2025" "4 June 2026" out.png
python -I scripts\doctor.py --quick         # health check without a model call
```

## What each script touches

| Script | Reads | Writes | Deletes | Network / processes |
|---|---|---|---|---|
| `router.py` | requests from the apps | `router.log` next to it | nothing | listens on 127.0.0.1 only; forwards to the local model ports; may ask PolyStrata to unload one model before loading another |
| `assistant_tools.py` | web pages you or the model found, the notes folder, files you pass | `assistant_tools.log`; notes only under `LAB_NOTES_DIR\_memory`; PDFs you ask for | nothing | web search and reads through agent-reach; **`web_read` only opens links it has already seen in results, `web_open` asks first**, and an address holding 16+ letters of a private note or Claude answer is refused; `ask_claude` runs Claude Code read-only with no shell; `ask_claude`/`delegate` refuse AppData, `.ssh`, dot-folders and system folders; a `change` job needs a clean git folder so it is one `git diff` to undo |
| `image_tool.py` | prompts, input pictures | outputs in ComfyUI's `output` folder; `image_tool.log`; `gpu.lock` | its own `gpu.lock`, and ComfyUI's process (stopped after each job to give back VRAM and RAM) | calls the local chat server to unload/reload the model; starts ComfyUI on 127.0.0.1; serves finished files on `LAB_IMAGES_PORT` (127.0.0.1 only) |
| `scan_text.py` | the page image, Windows fonts | the output image | nothing | runs `win_ocr.ps1` (Windows' built-in OCR, offline) |
| `speak.py` | text on stdin | one WAV | nothing | none once Kokoro's files are on disk (first run downloads them from Hugging Face) |
| `doctor.py` | ports, VRAM, RAM, file copies | nothing | nothing | one chat request through the router unless `--quick` |

The GPU lock: every GPU job (pictures, video, music, a Heretic run) takes `gpu.lock` first, so two jobs never fight over
12 GB. To run any other GPU job under the same lock:

```powershell
python -I scripts\image_tool.py --gpu-lock "my job" -- python my_gpu_job.py
```

## What changed from my private copies

- Paths and ports moved to environment variables; the defaults are the ports I used.
- The bench kits take their prompts and questions from files. The original question sets were about third-party papers
  and my private notes, so they are not published; small examples are in `bench/examples/`.
- The full-run script no longer runs the figure-reading and paper-critique steps (their inputs are third-party papers).
- A few comments and self-test fixtures were reworded so they do not name the papers I tested on; the logic is the same.
- The scan-text test page's fixture names (a username, two cities) changed, so pixel widths on those swaps differ slightly from my runs.
