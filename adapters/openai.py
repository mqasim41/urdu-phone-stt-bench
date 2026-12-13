"""OpenAI speech-to-text adapter (gpt-4o-transcribe) for the Urdu phone-call benchmark.

Uses the batch transcription endpoint: the whole clip is uploaded after it ends,
so latency = upload + processing, measured from the moment the request starts
(end of audio) to the transcript arriving. This is not streamed like
adapters/soniox.py; keep that in mind when comparing latency.

Note: run it as `python -m adapters.openai` or through run.py, never as
`python adapters/openai.py`. Run directly, this file would shadow the openai SDK it imports.

Usage:
    export OPENAI_API_KEY=...
    python -m adapters.openai clips/qasim_13.wav

Env (all optional except the key):
    OPENAI_STT_MODEL     default gpt-4o-transcribe (gpt-4o-mini-transcribe also works)
    OPENAI_STT_LANGUAGE  default "ur"; set to "" to auto-detect
"""
from __future__ import annotations

import json
import os
import sys
import time
import wave
from dataclasses import dataclass

from openai import OpenAI  # pip install openai>=1.70

MODEL = os.environ.get("OPENAI_STT_MODEL", "gpt-4o-transcribe")
LANGUAGE = os.environ.get("OPENAI_STT_LANGUAGE", "ur")
# Token prices from OpenAI's gpt-4o-transcribe model page (checked 12 Dec 2026), USD per 1M tokens.
USD_PER_M_AUDIO_IN = 6.00
USD_PER_M_TEXT_IN = 2.50
USD_PER_M_TEXT_OUT = 10.00
# Fallback only if the response carries no token usage: ~$0.006/min, a third-party
# estimate (not an official OpenAI figure).
USD_PER_AUDIO_MIN_FALLBACK = 0.006
# Nudges spelling toward what the references accept. Kept short and neutral so it
# doesn't put words in the model's mouth.
PROMPT = "اردو فون کال۔ انگریزی الفاظ جیسے confirm، order، delivery بھی بولے جاتے ہیں۔"


@dataclass
class SttResult:
    text: str
    latency_s: float  # request start (= end of audio) -> transcript received
    audio_s: float
    provider: str = "openai"
    model: str = MODEL
    audio_tokens: int | None = None
    text_in_tokens: int | None = None
    out_tokens: int | None = None

    def cost_usd(self) -> float:
        if self.audio_tokens is None or self.out_tokens is None:
            return self.audio_s / 60 * USD_PER_AUDIO_MIN_FALLBACK
        return (
            self.audio_tokens * USD_PER_M_AUDIO_IN
            + (self.text_in_tokens or 0) * USD_PER_M_TEXT_IN
            + self.out_tokens * USD_PER_M_TEXT_OUT
        ) / 1_000_000


def _audio_seconds(path: str) -> float:
    with wave.open(path, "rb") as w:
        return w.getnframes() / w.getframerate()


_client: OpenAI | None = None


def transcribe(path: str) -> SttResult:
    global _client
    if not os.environ.get("OPENAI_API_KEY"):
        raise SystemExit("Set OPENAI_API_KEY first.")
    if _client is None:
        _client = OpenAI()
    audio_s = _audio_seconds(path)
    with open(path, "rb") as f:
        data = f.read()

    kwargs = {
        "model": MODEL,
        "file": (os.path.basename(path), data, "audio/wav"),
        "response_format": "json",
        "temperature": 0,
        "prompt": PROMPT,
    }
    if LANGUAGE:
        kwargs["language"] = LANGUAGE

    start = time.perf_counter()
    resp = _client.audio.transcriptions.create(**kwargs)
    done = time.perf_counter()

    audio_tok = text_tok = out_tok = None
    usage = getattr(resp, "usage", None)
    if usage is not None and getattr(usage, "type", None) == "tokens":
        details = getattr(usage, "input_token_details", None)
        audio_tok = getattr(details, "audio_tokens", None)
        text_tok = getattr(details, "text_tokens", None)
        out_tok = getattr(usage, "output_tokens", None)
        if audio_tok is None:  # no breakdown: count all input as audio (the dearer rate)
            audio_tok = getattr(usage, "input_tokens", None)

    return SttResult(
        text=(resp.text or "").strip(),
        latency_s=round(done - start, 3),
        audio_s=round(audio_s, 2),
        audio_tokens=audio_tok,
        text_in_tokens=text_tok,
        out_tokens=out_tok,
    )


if __name__ == "__main__":
    for p in sys.argv[1:]:
        r = transcribe(p)
        print(json.dumps({"file": p, **r.__dict__, "cost_usd": round(r.cost_usd(), 6)}, ensure_ascii=False))
