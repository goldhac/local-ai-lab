# Third-party software and models

**No model weights, binaries or third-party code are included in this repository.** The scripts call these tools and
models when you install them yourself. Each has its own licence; read it before you use it, and check it again, since
several model licences have changed after release. Licence names below are from each project's repository or model card
as of 2026-11-28. This is a list, not legal advice.

## Engines and apps

| Project | Used for | Licence |
|---|---|---|
| [llama.cpp](https://github.com/ggml-org/llama.cpp) (`llama-server`, builds b12627 and b12755) | Chat model server, chat page | MIT |
| [PolyStrata](https://github.com/simplexai-labs/PolyStrata) (v0.2.20-poly.5) | Faster MoE chat server (about 2x on my card) | MIT |
| [ComfyUI](https://github.com/Comfy-Org/ComfyUI) (portable build) | Runs the picture, video, music and cut-out workflows | GPL-3.0 (my scripts only talk to it over its local HTTP API) |
| [Goose](https://github.com/aaif-goose/goose) | Desktop agent app | Apache-2.0 |
| [Pi coding agent](https://github.com/earendil-works/pi) (v1.6.0) | Terminal coding agent | MIT |
| [Heretic](https://github.com/p-e-w/heretic) (2.1.0) | Weight editing (abliteration) experiment | AGPL-3.0 (run as a separate tool; no Heretic code is in this repo) |
| [Kokoro](https://github.com/hexgrad/kokoro) | Text to speech library | Apache-2.0 |
| [PyMuPDF](https://github.com/pymupdf/PyMuPDF) | PDF reading in `assistant_tools.py` | AGPL-3.0 (imported if you install it; fine for own use, check it for anything you distribute) |
| pypdf, reportlab, Pillow, numpy, matplotlib | Documents, images, charts | BSD / permissive (see each project) |
| Windows OCR (`Windows.Media.Ocr`) | Text boxes for `scan_text.py` | Part of Windows |
| Claude Code (Anthropic) | Where the router hands big jobs (`ask_claude`), on my own plan | Anthropic's terms |
| Codex CLI (OpenAI) | Fallback for hand-offs | OpenAI's terms |

## Models

| Model | Used for | Licence | Notes |
|---|---|---|---|
| [Qwen3.6-35B-A3B uncensored heretic](https://huggingface.co/llmfan46/Qwen3.6-35B-A3B-uncensored-heretic) and the APEX I-Compact GGUF build of it | Main chat model | Apache-2.0 (model card) | Community abliterated builds of Qwen3.6 |
| Qwen3.8-27B heretic (IQ3_XXS) | Tested, then deleted | Apache-2.0 base ([Qwen/Qwen3.8-27B](https://huggingface.co/Qwen/Qwen3.8-27B)) | |
| Inkling 2 Mini uncensored, Ornith 1.5 and the other chat models in [docs/03](docs/03-model-evaluation.md) | Compared | See each model card | Ornith 1.5 lists MIT |
| [Qwen3-4B-Instruct-2507](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507) | Heretic test model | Apache-2.0 | |
| [Krea 2 Turbo](https://huggingface.co/krea/Krea-2-Turbo) | Pictures | Krea 2 Community License | Free for personal use and small businesses per a community summary I did not verify against the full text. The model card makes content filtering a condition for open-weights deployers; read it before you deploy anything built on it |
| [Qwen-Image 2.1](https://huggingface.co/Qwen/Qwen-Image-2.1) | Picture edits | `qwen-research` | Research licence, not Apache-2.0 |
| [LTX-2.5](https://huggingface.co/Lightricks/LTX-2.5) | Video with sound | LTX-2.x Community License Agreement | Free under US$10M yearly revenue per the sources I read; one clause bars disabling the model's safety features |
| [MiniMax H3 / H3-Tiny](https://huggingface.co/MiniMaxAI/MiniMax-H3) | "High quality" video mode | MiniMax H3 Community License Agreement | The grant excludes the EU, the UK, South Korea and the United States by default. I applied on MiniMax's licence page and received written authorisation before downloading. Do not download it without checking your own eligibility |
| [ACE-Step 1.5](https://github.com/ace-step/ACE-Step-1.5) | Music | MIT | |
| [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) | Speech | Apache-2.0 | Runs on the CPU |
| [BiRefNet](https://github.com/ZhengPeng7/BiRefNet) | Background removal | MIT | Built into ComfyUI |

## Data and prompt sets

- The refusal and Heretic tests used Heretic's default prompt sets (public, linked from the Heretic repository) and my own
  set of thirty mild everyday prompts. Neither is reproduced here; the docs give counts and method only.
- The document-reading and paper-critique tests used published research papers. The papers, the questions about them and
  the outputs are not included.

## Media in this repo

Every image and clip in `media/` was made on my PC with the models above (or is a chart I drew). People shown are
generated, not real. Clips were re-encoded smaller for the repo.
