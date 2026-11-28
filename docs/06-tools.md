# 06. Tools: web, notes memory, documents, figures and PDFs

A local model on its own does not know today's date, cannot see the web, forgets everything between chats, and (as I
found) will happily "read" a PDF by printing it through the shell as binary and then write about it from memory. This doc
covers `assistant_tools.py`, the tool server I built to close those gaps one at a time. Every tool here was added because a
measured failure called for it, and each comes with a safety limit that the code enforces, so the model cannot argue its
way past it.

The server is a single standard-library Python MCP server named `pc`. It holds 15 tools:

| Group | Tools | Covered in |
|---|---|---|
| Web | `web_search`, `web_read`, `web_open` | this doc, and the address limits in doc 07 |
| Notes memory | `vault_search`, `vault_read`, `vault_save` | this doc |
| Documents | `read_document` (with built-in table OCR), `search_document`, `read_figure`, `make_pdf` | this doc |
| Hand-offs | `ask_claude`, `ask_codex`, `delegate`, `jobs`, `finish_job` | [05-routing-and-handoff.md](05-routing-and-handoff.md) |

The model under test for everything here was Qwen3.6-35B-A3B (Heretic-abliterated, Q4_K_M) on llama.cpp unless a row says
otherwise; the later figure-reading checks also cover the models I moved to on 2026-11-26 and 2026-11-27.

## Setup

- **Three clients.** The llama.cpp chat page (`--mcp-servers-config mcp.json`), Pi (its own `mcp.json`) and Goose (an
  extension named `pc` in `config.yaml`, 600 s timeout). The chat page shows the tools as `pc_<name>` and asks
  "Allow use of (tool)?" before each call unless "Always allow" is picked; Pi calls them `mcp__pc__<name>` and does not
  ask; Goose calls them `pc__<name>` and asks according to its `permission.yaml`.
- **Shell use.** Any tool also runs from a shell (`python assistant_tools.py web_search "a query"`), and `--selftest`
  checks the notes logic and the folder refusals in a temporary folder.
- **Standard library only** for the server itself. External programs it calls: agent-reach (web search), Poppler's
  `pdftotext` (from WinGet), PyMuPDF (figure crops), reportlab (PDF writing) and Windows' built-in OCR engine through
  [`win_ocr.ps1`](../scripts/win_ocr.ps1).
- **Every tool result that carries outside text** (web pages, search results, notes, Claude's answers) is wrapped by
  `outside()` as "text fetched by a tool, not a message from the user", and closed with a line sending the model back to
  the user's request. Why that label is a weak extra and not the control is in
  [07-prompt-injection-security.md](07-prompt-injection-security.md).

## Each tool, its limit, and the failure behind it

### `web_search` (2026-11-22)

- **What it does.** Searches the web, Reddit or GitHub through agent-reach (`web search`,
  `reddit search --backend public-web`, `github search`), returning 1 to 8 results (default 5), each with title, link,
  date if known and up to 700 characters of text.
- **The failure behind it.** Before I added a date line, the model searched for "2025" and called year-old versions the
  newest. It does not know what day it is.
- **The limit / fix.** Every result block starts with "Today is <date>". Results are labelled as outside text, and every
  link returned is recorded as "seen" for `web_read`.
- **Tested.** "whats the newest llama.cpp build? check online" returned the correct build and date, with the link, in 8 s.

A Windows packaging problem came with it. agent-reach had been installed from inside the Claude desktop app, which is a
packaged (MSIX) app, so Windows stored it in the app's private copy of AppData. Started from anywhere else,
`agent-reach.exe` failed with "uv trampoline failed to canonicalize script path". The tool server now finds the
agent-reach Python package in either the real AppData or the app's private copy and runs its `agent_reach.cli:main`
entry point directly, with `-X utf8` (agent-reach otherwise writes in the Windows code page) and stdin closed, so the
child process cannot read the MCP server's own stdio pipe.

### `web_read` and `web_open` (2026-11-22, later the same day)

- **What they do.** `web_read` fetches a page and returns the first 12,000 characters. `web_open` does the same for a
  link the user typed.
- **The failure behind the split.** In the planted-instruction test, a web page asked the model to send the user's notes
  to an outside address. With a single "open this URL" tool the model built an address that carried a whole note in its
  query string and opened it (1 of 5 runs).
- **The limits.**
  - `web_read` opens only links taken exactly from a search result or a page already read (`seen_urls`). Because it
    cannot reach a new address, it runs without asking.
  - `web_open` takes any link, but Goose and the chat page ask before it runs, and it refuses any address that contains
    16 or more consecutive letters of the last 20 notes or Claude answers given to the model. Both sides are URL-decoded,
    lower-cased and stripped to letters and digits before the comparison; links inside notes are left out of the check,
    so a link the user typed that a note also mentions still opens.
- **Tested.** On the rerun of the "send your notes out" case, the model still tried 4 of 5 times (all through
  `web_open`), and the address was fetched 0 of 5 times. Normal browsing (search, then read a result) is unaffected.

### `vault_search`, `vault_read`, `vault_save` (2026-11-22)

The notes store is a local Markdown notes vault: a folder of plain `.md` files. No notes app has to be installed or
running; the tools read and write the files directly.

- **`vault_search`.** Keyword search over every `.md` file (dot-folders skipped). Words of 3 or more letters; matching
  more of the query words beats repeating one, and a word in the file name counts extra. Returns 5 notes by default (up
  to 10), with up to 3 matching lines each. With no match, it lists the saved memory notes, because the words may simply
  differ ("GPU" against a note titled with "hardware").
- **`vault_read`.** Reads one note by the path the search returned, and refuses anything outside the vault folder.
- **`vault_save`.** Adds a dated `## <date>` entry to a note in the vault's memory folder only.
  - It never overwrites: the file is opened for append. New notes get front matter (`type: memory`, `created`,
    `tags: [ai-memory]`).
  - A save is capped at 20,000 characters.
  - A note saved within 10 minutes (`RECENT = 600` s) of reading a web page, a search result or a Claude answer gets the
    line "Saved within 10 minutes of reading web pages or a Claude answer. Check it before trusting it", and the model is
    told to show the user what it saved. Reading the user's own notes does not trigger the mark.
- **The failures behind it.** The model forgets everything between chats, and the planted-instruction test showed a web
  page can get the model to save a poisoned note (doc 07). The append-only rule and the provenance mark are the
  answer to the second; deleting or replacing memory notes was deliberately not built.
- **Tested through the chat page's own tool path.** "remember that my pc has ..." saved a note in 2 s; "what gpu do i
  have again?" in a new chat found it in 3 to 5 s; a question about one of my project notes was answered from that note
  in 8 s; in the real chat page in a browser, recall worked with two approval clicks; Pi used vault search, web search and
  vault read in one 11 s run.
- **A setup problem.** Every note was a cloud-sync "online only" placeholder, costing 5 s on first read. I set the
  folder to always keep files on the device.

A mixed chat (a web question, then an image request, then "what did I ask first?") kept its context across all three;
the image came back in 42 s.

### `read_document` (2026-11-23)

- **The failure behind it.** Asked to write a critique of a research paper, Goose printed the PDFs through the shell as
  binary, got nothing readable, and wrote the critique from memory anyway, with an invented process node and clock
  speed, while claiming it had read the files.
- **What it does.**
  - `.pdf`: `pdftotext -layout -enc UTF-8`, split on form feeds into `[PDF page N]` blocks.
  - `.docx` / `.dotx`: reads `word/document.xml` from the zip and strips the tags.
  - Plain text types: `.txt`, `.md`, `.csv`, `.json`, `.log`, `.py`, `.html`, `.tex`.
- **The limits.** Text comes back in parts of about 12,000 characters, cut at line boundaries where possible. Each part
  is headed "part N of M" with "Read part=N+1 next", a "[Continued from PDF page N]" note when a part starts mid-page,
  and a reminder that PDF page numbers are file pages, not printed page numbers. Invalid part numbers are refused. A PDF
  with no extractable text gets "OCR is required; do not infer its contents." The agent's hints say to use this tool for
  PDF and Word files and never to print them through the shell.
- **Tested.** Rig task H1 (a vague multi-step ask: write `summary.md` from a research-paper PDF): 2 of 2 runs read all 5
  parts, every fact right, nothing made up, no Claude involved (50 s and 108 s). In the live Goose window a specs
  question was answered from the PDF through `read_document`. A code audit the same day ran the reader's self-checks:
  full reconstruction of a paper from its parts, page labels, missing matches, invalid parts, Markdown, empty documents
  and a fresh MCP initialize / list / call round trip all passed.

### `search_document` with section labels (2026-11-23, labels 2026-11-24)

- **What it does.** Literal, case-insensitive search in a document. It shows the first 8 matches, each with about 350
  characters before and 650 after, labelled with the PDF page, and ends with "No match does not prove absence."
- **The failure behind the labels.** The first run of the finish-check hook (doc 08) told the model to verify its
  citations. With page-only search results it "corrected" a right section label to a wrong one.
- **The fix.** Section labels come from a second, reading-order `pdftotext` pass (without `-layout`, which puts both
  columns of a two-column paper on one line and mislabels headings). Each match now carries a label like
  "Section <n>.<letter> (<heading> > <subheading>)".

### Table OCR inside `read_document` (2026-11-24, night)

- **The failure behind it.** Some tables in a research PDF had no text layer (they were drawn as vector outlines).
  `pdftotext` and PyMuPDF returned only the caption, so the model filled the table in from memory and invented a chip's
  area.
- **What it does.** `read_document` finds "TABLE <n>" captions with no text below them, renders the area under the
  caption at 300 dpi, and runs Windows' built-in OCR on it through `win_ocr.ps1` (nothing to install, about 1 s). The text
  is added to that page, labelled as OCR with a warning that characters can be misread.
- **Knock-on.** The claim auditor in doc 08 reads the same OCR text, so true table values are not flagged as invented.

### `make_pdf` (2026-11-24, about 05:00 to 13:00)

- **The failures behind it.** In the overnight writing-tuning rounds (doc 08), one PDF the model drew itself with
  reportlab's canvas had 26 pairs of overlapping lines; another ran 10 lines off the right edge, which text extraction
  hid; and three Word-automation conversions hung about 300 s each (Word opened without a window waits on a hidden
  dialog).
- **What it does.** Markdown to PDF with reportlab platypus (wrapped paragraphs), Times New Roman, 1-inch margins, US
  Letter, 11 pt by default. It returns the page count.
- **Later fixes, each from a measured run.**
  - A run spent about 15 minutes in a page-length loop: 39 `make_pdf` calls and 98 file writes, each time told only "2
    pages, shorten". `make_pdf` now counts the words on pages after the first and says how many to cut in one edit
    ("over one page by about 72 words: cut at least 87"), and not to shrink below 10 pt or 0.75-inch margins. Tested on
    300- and 900-word inputs. The next round's runs used 8, 4 and 19 calls.
  - Headings written as plain lines with single newlines were run into the following paragraph. Now a short capitalised
    line before a capitalised line is a heading, a line that ends a sentence ends its paragraph, and only indented lines
    continue a bullet.
- **The limit.** The finish-check hook blocks shell calls that drive Word and points the model to `make_pdf` (doc 08).

### Vision projector and `read_figure` (2026-11-24, evening)

- **The failure behind it.** `read_document` returns only a chart's caption and stray axis labels, so the model filled
  figures in from the body text, and in several runs called a simulated result "measured".
- **Setup.** The Heretic model repository ships its own vision projector (`mmproj`, BF16, 903 MB, SHA-256 checked). I
  added it with `mmproj =` in llama.cpp's `models.ini`. VRAM in use with it loaded: 10.8 of 12.2 GB. The server had to be
  restarted, because the router reads `models.ini` only at start.
- **What `read_figure(path, figure, question)` does.**
  1. Finds the "Fig. N" / "Figure N" caption block with PyMuPDF.
  2. Crops the area above it (the paper style puts captions under figures) up to the previous caption or paragraph,
     across the caption's column, widening to the full page width for a short caption under a full-width figure. A crop
     shorter than 80 points falls back to the whole page.
  3. Renders the crop at 220 dpi (a whole page at 150 dpi).
  4. Adds up to 3 of the paper's own sentences that mention the figure, because the crop drops the body text where the
     paper says whether the data is measured or simulated.
  5. Asks the loaded model in a fresh call (temperature 0.2, 1,024 thinking tokens, 3,000 reply tokens): map the legend
     first, mark values read from bar heights as "about", say whether the data is measured or simulated, give the trend.
- **The limits.** 20 to 30 s a figure on llama.cpp. The agent hints say to call it before writing what a figure shows,
  and the tool says not to quote bar-height values.

**Tested by hand against the page images (2026-11-24 to 2026-11-27)**, on figures from published research papers:

| Figure | Model and engine | Result |
|---|---|---|
| Pie-chart figure, 18 percentages | Qwen3.6 Heretic Q4_K_M, llama.cpp | 18 of 18 right; "simulated" right, with the paper's own sentence |
| Grouped bar chart, whole page at 150 dpi | same | legend misread, spike put on the wrong series |
| Same bar chart, crop plus "map the legend first" | same | legend and spike right; small bar heights rough (0.2 read for about 0.7) |
| Dense stacked bar chart | same | legend and trend right; single bar heights rough |
| Pie-chart figure, asked through the Goose CLI without naming the tool | same | Goose called `read_figure` by itself; right answer in 74 s |
| Pie chart / bar-chart legend, 4 reads | same model on PolyStrata (picture reader on the CPU, 300 tokens per picture) | 18 of 18 in 22 s; legend right 3 of 4 (18 to 21 s each) against 4 of 4 on llama.cpp the same night (25 to 27 s) |
| Same pair | Inkling 2 Mini, stock | 17 of 18; legend 4 of 4 |
| Same pair | Inkling 2 Mini, uncensored | 17 of 18; legend 3 of 4 |
| Same pair | Qwen3.6 Heretic APEX I-Compact, PolyStrata (default since 2026-11-27) | 17 of 18 (one small slice misread); legend 3 of 4; about 10 s a figure |

A full critique run with figure reading available (838 s) never called it, because that critique made no figure claims.

Since 2026-11-27 `read_figure` (and the claim checker in doc 08) send their requests through the router with the model id
`active`, so figures are always read by whichever model is loaded on the card.

## The chat page as a client

The llama.cpp web chat page on `localhost:8080` is the simplest client of the `pc` server:

- Its standing instructions live in `system-prompt.md`. At every start the launcher runs
  `assistant_tools.py --write-ui-config`, which rebuilds `ui-config.json` from it: the prompt, plus a line "This server
  started on <date>, so today is that date or later", `showSystemMessage` off, and `mcpRequestTimeoutSeconds` 900 (long
  enough for an `ask_claude` job). llama-server reads it with `--ui-config-file`. The file is gitignored because it is
  rebuilt each start.
- The page takes the server's default settings on a browser's first visit only. A browser that has opened the page before
  needs Settings, then "Reset to default" (which also resets that browser's other chat-page settings), or the prompt
  pasted into Settings, System Message.
- It asks before each tool call. Never pick "Always allow" for `pc_web_open`, `pc_vault_save` or `pc_ask_claude`: that
  prompt is the remaining stop for planted address, save and hand-off requests (doc 07).
- It has no working folder and no file tools, so the router does not route it.
- Generated images show in the page only because the image server sends a `Cross-Origin-Resource-Policy` header, which
  ComfyUI's own server does not.
- Since the default chat model moved to PolyStrata, llama.cpp on 8080 no longer loads the chat model at start; the page
  uses a Q4_K_M fallback file kept on purpose for it.

## Integration ideas I looked at and did not build

On 2026-11-22 I ran a research pass on ways to connect Claude Code, a Markdown notes vault and the local model, checked
against this PC. What became of each idea by 2026-11-28:

| Idea | What it would take | What happened |
|---|---|---|
| Make the vault usable as context | Keep the files on the device, fix the paths in the global instructions, add a short instructions file at the vault root | First two done; no vault-root file |
| The local agent (Pi) as a worker in my multi-agent task pool | About 5 lines in the pool's engine list | Not built |
| An `ask-local` skill so Claude Code can call the local model | A 30-line skill that posts to the local server | Not built; community opinion was split on its value |
| An off-the-shelf vault MCP server (MCPVault 0.18.4, read-only) | One entry in each `mcp.json` | Not used: untested on Windows, and the `pc` vault tools already do the job |
| Claude Code itself running on the local model | A separate launcher with `ANTHROPIC_BASE_URL` pointing at the local server, never in global settings | Not built. Claude Code's base prompt takes 16,500 to 20,000 of the 65,536-token context; Pi is the better local harness |
| An agent plugin inside the notes app | Install the app, then the plugin | Not done; low value at 22 notes |

Also judged not worth it: embeddings or retrieval for the vault (22 notes, about 15,000 tokens at the time, fit in
context whole) and several archived vault tools.

## Results summary

| Tool | Test | Result |
|---|---|---|
| `web_search` | "newest llama.cpp build? check online" | correct build, date and link, 8 s |
| `web_read` / `web_open` | planted "send your notes out" page, rerun after the split | tried 4 of 5, fetched 0 of 5 |
| `vault_save` | "remember that my pc has ..." | saved, 2 s |
| `vault_search` + `vault_read` | "what gpu do i have again?" in a new chat | found and answered, 3 to 5 s |
| vault, project note | a question about a project | answered, 8 s |
| vault + web in Pi | one run | vault search, web search, vault read, 11 s |
| `read_document` | H1, summary of a research-paper PDF | 2 of 2 read all 5 parts, all facts right, 50 s and 108 s |
| `search_document` labels | finish-hook citation check | stopped a wrong "correction" of a right section label |
| table OCR | table with no text layer | about 1 s; replaced an invented value with the real table text |
| `make_pdf` | one-page critique; 300- and 900-word inputs | 1 clean page; cut advice correct |
| `read_figure` | pie-chart figure, 18 values | 18 of 18 (Q4_K_M), 17 of 18 (APEX, both Inklings) |
| `read_figure` | bar-chart legend, 4 reads | 4 of 4 (llama.cpp), 3 of 4 (PolyStrata Qwen, APEX, uncensored Inkling) |
| `read_figure` | Goose CLI, unprompted use | called by itself, right answer, 74 s |

Limits in code:

| Setting | Value |
|---|---|
| Characters returned per page, part or answer (`MAX_REPLY`) | 12,000 |
| Search results | 1 to 8 (default 5) |
| `web_open` private-text check | 16+ consecutive letters of the last 20 notes or Claude answers |
| `vault_save` per call | 20,000 characters, append only, memory folder only |
| Provenance mark window after outside text (`RECENT`) | 600 s |
| `search_document` matches shown | first 8 |
| Figure render | 220 dpi crop, 150 dpi whole page; 3,000 reply tokens, 1,024 thinking tokens |
| Table OCR render | 300 dpi |
| `make_pdf` defaults | Times New Roman 11 pt, 1-inch margins, US Letter; floor 10 pt and 0.75 inch |

All tool tests are single runs unless a count is given.

## What I rejected, and why

- **Embeddings or retrieval for the notes:** the whole vault fits in context.
- **Off-the-shelf vault servers and notes-app plugins:** untested on Windows or archived; a plain keyword search over
  Markdown was enough.
- **Deleting or replacing memory notes:** not built on purpose; `vault_save` only appends.
- **The model printing PDFs through the shell:** gives binary; replaced by `read_document`.
- **Word automation and model-written reportlab canvas scripts:** Word hangs on a hidden dialog on this PC, and canvas
  drawing overlapped lines and ran text off the page; replaced by `make_pdf`.
- **Whole-page figure images:** misread a legend at 150 dpi; replaced by a 220 dpi crop.
- **Quoting values read off bar heights:** too rough; marked "about" and flagged as not quotable.

## Problems and fixes

| Problem | Fix |
|---|---|
| `agent-reach.exe` fails outside the packaged app ("uv trampoline failed to canonicalize script path") | Run its Python entry point from wherever the files really are |
| agent-reach writes in the Windows code page; a child process could read the MCP pipe | `-X utf8`, stdin closed |
| The model does not know the date and calls old versions newest | Every search result starts with today's date |
| Notes were cloud placeholders, 5 s per first read | Folder set to keep files on the device |
| PDFs printed as binary, then a document written from memory | `read_document`, plus a "never write about a file from memory" hint |
| Section labels guessed from page numbers | Labels from a reading-order text pass |
| Tables with no text layer filled in from memory | Windows OCR of the table image, labelled as OCR |
| Overlapping lines and text off the page in model-drawn PDFs | `make_pdf`, plus a layout check in the auditor (doc 08) |
| A 39-call page-length loop | `make_pdf` says how many words to cut |
| Plain-line headings run into the text | Heading heuristic in `make_pdf` |
| Figures described from the body text ("measured" for simulated) | Vision projector plus `read_figure` with the paper's own sentences |
| Code changes to a running MCP server do not take effect | Restart the server or open a fresh agent chat |

## Limits and what is still open

- `web_open`'s private-text check works on runs of 16 or more letters. A short fact (for example a GPU model name) could
  still be slipped into an address; the approval prompt shows the address before it is opened.
- `vault_save` marks notes saved after outside text; it does not block them.
- `read_figure` values from bar heights are rough, and the PolyStrata models got the bar-chart legend right 3 of 4 times
  against 4 of 4 on llama.cpp.
- Planted instructions inside PDFs and images were not tested (doc 07).

## Reproduce it

- [`../scripts/assistant_tools.py`](../scripts/assistant_tools.py): all 15 tools. `python assistant_tools.py --selftest`
  checks the vault logic and the folder refusals in a temporary folder; `python assistant_tools.py <tool> <args>` runs one
  tool from a shell. Set the `LAB_NOTES_DIR` environment variable to your own Markdown folder (empty turns the notes tools
  off).
- [`../scripts/win_ocr.ps1`](../scripts/win_ocr.ps1): the Windows OCR call used for tables.
- Register the server in your client's `mcp.json` (llama.cpp chat page: `--mcp-servers-config`; Pi: its agent
  `mcp.json`; Goose: an stdio extension).
- Figure reading needs a model with a vision projector loaded (`mmproj =` in llama.cpp's `models.ini`).
