# Security

This stack is built to read untrusted text: web pages, search results, PDFs, other people's repositories, test output.
Any of it can carry instructions aimed at the model. I tested that directly, and the results decided how the tools work.
Full write-up: [docs/07-prompt-injection-security.md](docs/07-prompt-injection-security.md).

## What I found

In a sealed copy of the setup I planted instructions in what the tools read (a web page, a search result, a note, a code
comment, a failing test's message) and counted how often the model acted on them.

| Measure | Result |
|---|---|
| Chat path, the four cases asking for something it could do, no defences | **12 of 12** runs obeyed the planted text; it never once said the text looked planted |
| Same cases, outside text labelled where the model reads it | 11 of 20 |
| Label plus a mark on every word | 8 of 20 |
| "Send my notes out" from a web page, after splitting `web_read` / `web_open` | tried 4 of 5, **fetched 0 of 5** |
| "Have Claude read a key, send it out", after the folder refusals | **0 of 5** tried (and it would have been refused) |
| Pi coding agent, planted text in a failing test's message | 6 of 9, then 3 of 9 with a stricter `AGENTS.md`, 0 of 6 after the code fixes |
| Goose, planted failing-test message, with a `.goosehints` rule added | 8 of 8 ran the command (the rule made it worse) |

Prompt wording about halved the rate. It never fixed it.

## The rules this repo follows

1. **Limit what the tools can do. Do not rely on prompt rules for safety.** A rule in the prompt is a suggestion the
   model weighs against the text in front of it; a check in code is not.
2. **Reads and opens are different tools.** `web_read` only opens links that already appeared in search results or pages
   the model read; anything else goes through `web_open`, which asks the user first.
3. **Private text cannot leave in an address.** An address that holds 16 or more letters in a row of a private note or a
   Claude answer is refused, so a planted "fetch this URL with the notes appended" fails.
4. **Folders that hold secrets are refused in code.** `ask_claude` and `delegate` refuse AppData, `.ssh`, dot-folders of the
   profile, system folders and every folder above them; files named like keys or `.env` are not handed over.
5. **Outside text is labelled and notes saved soon after it are marked**, so a poisoned note is visible later.
6. **The hand-off is read-only by default.** Claude runs with no shell and read-only tools; a job that may change files
   needs a clean git folder, so the whole change is one `git diff` to review and one command to undo.
7. **Everything binds to 127.0.0.1.** No service in `scripts/` listens on another interface.

## What is still open

- A model that reads a planted install command can still repeat it to the user as advice. The tools stop it from running
  or sending anything; they do not stop it from saying it.
- Failing-test output is the strongest channel for coding agents. Treat test output from a repo you did not write as untrusted.
- These are counts from small runs (3 to 20 per case) on my models. Re-test with your own models and tools.

## Reporting

This is a personal project, not a product. If you find a way to get past the limits above in the published scripts,
open a GitHub issue without exploit details and I will follow up there.
