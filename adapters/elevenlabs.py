"""ElevenLabs Scribe speech-to-text adapter for the Urdu phone-call benchmark.

Uses the batch endpoint (POST /v1/speech-to-text): the whole clip is uploaded
after it ends, so latency = upload + processing, measured from the moment the
request starts (end of audio) to the transcript arriving. This is not streamed
like adapters/soniox.py; keep that in mind when comparing latency.

Usage:
    export ELEVENLABS_API_KEY=...
    python -m adapters.elevenlabs clips/qasim_13.wav

Env (all optional except the key):
    ELEVENLABS_MODEL                 default scribe_v2
    ELEVENLABS_LANGUAGE              default "urd"; set to "" to let Scribe auto-detect
    ELEVENLABS_USD_PER_AUDIO_HOUR    default 0.22 (see note on USD_PER_AUDIO_HOUR)
"""
from __future__ import annotations

import json
import os
import sys
import time
import wave
from dataclasses import dataclass

import requests  # pip install requests

URL = "https://api.elevenlabs.io/v1/speech-to-text"
MODEL = os.environ.get("ELEVENLABS_MODEL", "scribe_v2")
LANGUAGE = os.environ.get("ELEVENLABS_LANGUAGE", "urd")
# NOT VERIFIED: sources disagreed on 12 Dec 2026 (elevenlabs.io/pricing/api snapshot
# said $0.20/h, third-party summaries from Oct-Nov 2026 said $0.22/h). Check the
# pricing page before publishing and set ELEVENLABS_USD_PER_AUDIO_HOUR.
USD_PER_AUDIO_HOUR = float(os.environ.get("ELEVENLABS_USD_PER_AUDIO_HOUR", "0.22"))
TIMEOUT_S = 120


@dataclass
class SttResult:
    text: str
    latency_s: float  # request start (= end of audio) -> transcript received
    audio_s: float
    provider: str = "elevenlabs"
    model: str = MODEL

    def cost_usd(self) -> float:
        return self.audio_s / 3600 * USD_PER_AUDIO_HOUR


def _audio_seconds(path: str) -> float:
    with wave.open(path, "rb") as w:
        return w.getnframes() / w.getframerate()


def transcribe(path: str) -> SttResult:
    key = os.environ.get("ELEVENLABS_API_KEY")
    if not key:
        raise SystemExit("Set ELEVENLABS_API_KEY first.")
    audio_s = _audio_seconds(path)
    with open(path, "rb") as f:
        data = f.read()

    form = {
        "model_id": MODEL,
        "tag_audio_events": "false",  # no "(laughter)" etc. in the transcript; it would count as errors
        "timestamps_granularity": "none",
        "diarize": "false",
    }
    if LANGUAGE:
        form["language_code"] = LANGUAGE

    start = time.perf_counter()
    resp = requests.post(
        URL,
        headers={"xi-api-key": key},
        data=form,
        files={"file": (os.path.basename(path), data, "audio/wav")},
        timeout=TIMEOUT_S,
    )
    done = time.perf_counter()
    if resp.status_code != 200:
        raise RuntimeError(f"ElevenLabs HTTP {resp.status_code}: {resp.text[:300]}")
    text = (resp.json().get("text") or "").strip()
    return SttResult(text=text, latency_s=round(done - start, 3), audio_s=round(audio_s, 2))


if __name__ == "__main__":
    for p in sys.argv[1:]:
        r = transcribe(p)
        print(json.dumps({"file": p, **r.__dict__, "cost_usd": round(r.cost_usd(), 6)}, ensure_ascii=False))
