"""Gemini speech-to-text adapter for the Urdu phone-call benchmark.

Gemini has no dedicated STT endpoint: we send the WAV inline to generate_content
with a "transcribe verbatim" instruction. The whole clip is sent after it ends,
so latency = upload + generation, measured from the moment the request starts
(end of audio) to the response. Not streamed like adapters/soniox.py.

Cost is computed from the token counts Gemini returns (audio + prompt in,
transcript + any thinking tokens out), not from audio length.

Usage:
    export GEMINI_API_KEY=...
    python -m adapters.gemini clips/qasim_13.wav

Env (all optional except the key):
    GEMINI_STT_MODEL           default gemini-3.5-flash-lite (same as domesticworks)
    GEMINI_USD_PER_M_INPUT     default 0.30 (see note below)
    GEMINI_USD_PER_M_OUTPUT    default 0.30 (see note below)
"""
from __future__ import annotations

import json
import os
import sys
import time
import wave
from dataclasses import dataclass

from google import genai  # pip install google-genai
from google.genai import types

MODEL = os.environ.get("GEMINI_STT_MODEL", "gemini-3.5-flash-lite")
# NOT VERIFIED: on 12 Dec 2026 OpenRouter/Vercel listed $0.30 per 1M input tokens
# (audio included) for 3.5 Flash-Lite; Google's own page couldn't be read cleanly,
# and no reliable OUTPUT price was found. Check ai.google.dev/gemini-api/docs/pricing
# and set both env vars before publishing the cost column.
USD_PER_M_INPUT = float(os.environ.get("GEMINI_USD_PER_M_INPUT", "0.30"))
USD_PER_M_OUTPUT = float(os.environ.get("GEMINI_USD_PER_M_OUTPUT", "0.30"))

PROMPT = (
    "Transcribe this phone-call audio exactly as spoken. The speaker talks Urdu, "
    "sometimes mixing in English words. Write Urdu words in Urdu script (not Roman Urdu). "
    "Write English words in English letters, as spoken. Do not translate, correct, "
    "summarise or add anything. Output only the transcript, with no quotes, labels or notes. "
    "If nothing is said, output nothing."
)


@dataclass
class SttResult:
    text: str
    latency_s: float  # request start (= end of audio) -> response received
    audio_s: float
    provider: str = "gemini"
    model: str = MODEL
    in_tokens: int = 0
    out_tokens: int = 0  # transcript + thinking tokens (both billed as output)

    def cost_usd(self) -> float:
        return (self.in_tokens * USD_PER_M_INPUT + self.out_tokens * USD_PER_M_OUTPUT) / 1_000_000


def _audio_seconds(path: str) -> float:
    with wave.open(path, "rb") as w:
        return w.getnframes() / w.getframerate()


_client: genai.Client | None = None


def transcribe(path: str) -> SttResult:
    global _client
    key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not key:
        raise SystemExit("Set GEMINI_API_KEY first.")
    if _client is None:
        _client = genai.Client(api_key=key)
    audio_s = _audio_seconds(path)
    with open(path, "rb") as f:
        data = f.read()

    start = time.perf_counter()
    resp = _client.models.generate_content(
        model=MODEL,
        contents=[types.Part.from_bytes(data=data, mime_type="audio/wav"), PROMPT],
        config=types.GenerateContentConfig(temperature=0),
    )
    done = time.perf_counter()

    u = resp.usage_metadata
    in_tok = (getattr(u, "prompt_token_count", 0) or 0) if u else 0
    out_tok = 0
    if u:
        out_tok = (getattr(u, "candidates_token_count", 0) or 0) + (getattr(u, "thoughts_token_count", 0) or 0)

    text = (resp.text or "").strip().strip('"').strip()
    return SttResult(
        text=text,
        latency_s=round(done - start, 3),
        audio_s=round(audio_s, 2),
        in_tokens=in_tok,
        out_tokens=out_tok,
    )


if __name__ == "__main__":
    for p in sys.argv[1:]:
        r = transcribe(p)
        print(json.dumps({"file": p, **r.__dict__, "cost_usd": round(r.cost_usd(), 6)}, ensure_ascii=False))
