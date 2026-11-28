r"""Text to speech with Kokoro-82M (hexgrad, Apache-2.0) on the CPU. Board test 40.

Runs in Kokoro's own Python (%LAB_KOKORO_DIR%\.venv, Python 3.12 with CPU-only PyTorch), so the graphics card stays
free for pictures and video. image_tool.py's speak() calls it:
  <kokoro python> -I speak.py <out.wav> <voice> <speed>      (text on stdin)
Prints one JSON line: {"seconds": <audio length>, "words": [{"word", "start", "end"}, ...]} (times in seconds).
"""
import json, sys
import numpy as np
import soundfile as sf
import torch
from kokoro import KPipeline

torch.set_num_threads(4)   # leave most cores to the chat model, which also runs partly on the CPU (research, test 40)
RATE = 24000               # Kokoro's sample rate

out, voice, speed = sys.argv[1], sys.argv[2], float(sys.argv[3])
text = sys.stdin.read().strip()
pipe = KPipeline(lang_code=voice[0], repo_id="hexgrad/Kokoro-82M")   # a = American English, b = British English
chunks, words, offset = [], [], 0.0
for r in pipe(text, voice=voice, speed=speed):   # one result per sentence-sized chunk
    audio = r.audio.numpy() if hasattr(r.audio, "numpy") else np.asarray(r.audio)
    for t in r.tokens or []:   # per-word timing inside the chunk; None for some punctuation
        if t.start_ts is not None and t.end_ts is not None and t.text.strip():
            words.append({"word": t.text, "start": round(offset + t.start_ts, 3), "end": round(offset + t.end_ts, 3)})
    chunks.append(audio)
    offset += len(audio) / RATE
if not chunks:
    sys.exit("no audio came out (empty text?)")
sf.write(out, np.concatenate(chunks), RATE)
print(json.dumps({"seconds": round(offset, 2), "words": words}))
