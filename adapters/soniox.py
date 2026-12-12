"""Soniox real-time speech-to-text adapter for the Urdu phone-call benchmark.

Auth: the API key goes on the WebSocket handshake as `Authorization: Bearer <key>`,
NOT as `api_key` in the first (config) message. Soniox stops accepting the
first-message key on 15 Jan 2027 (their mail of 10 Dec 2026).

Usage:
    export SONIOX_API_KEY=...
    python -m adapters.soniox clips/qasim_13.wav

Every adapter in this folder exposes the same function:
    transcribe(path) -> SttResult(text, latency_s, audio_s, provider, model), with .cost_usd()
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
import time
import wave
from dataclasses import dataclass

import websockets  # pip install websockets>=13 (uses additional_headers)

SONIOX_URL = "wss://stt-rt.soniox.com/transcribe-websocket"
MODEL = os.environ.get("SONIOX_MODEL", "stt-rt-v6")
# Real-time list price on soniox.com/pricing, 12 Dec 2026: $0.12 per hour of audio.
USD_PER_AUDIO_HOUR = 0.12
CHUNK_MS = 100  # size of each audio frame we send


@dataclass
class SttResult:
    text: str
    latency_s: float  # end of audio sent -> final transcript received
    audio_s: float
    provider: str = "soniox"
    model: str = MODEL

    def cost_usd(self) -> float:
        return self.audio_s / 3600 * USD_PER_AUDIO_HOUR


def _wav_info(path: str) -> tuple[int, int, int, float]:
    with wave.open(path, "rb") as w:
        rate, ch, width = w.getframerate(), w.getnchannels(), w.getsampwidth()
        return rate, ch, width, w.getnframes() / rate


async def _transcribe(path: str, api_key: str, realtime_pacing: bool = True) -> SttResult:
    rate, ch, width, audio_s = _wav_info(path)
    bytes_per_chunk = int(rate * ch * width * CHUNK_MS / 1000)
    with open(path, "rb") as f:
        data = f.read()

    config = {
        "model": MODEL,
        "audio_format": "auto",  # we send the WAV file as-is; Soniox reads the header
        "language_hints": ["ur", "en"],  # Urdish: Urdu with English words mixed in
        # No "api_key" here on purpose: the key is on the handshake below.
    }

    final_tokens: list[str] = []
    async with websockets.connect(
        SONIOX_URL,
        additional_headers={"Authorization": f"Bearer {api_key}"},
        max_size=None,
    ) as ws:
        await ws.send(json.dumps(config))

        async def sender() -> float:
            for i in range(0, len(data), bytes_per_chunk):
                await ws.send(data[i : i + bytes_per_chunk])
                if realtime_pacing:
                    await asyncio.sleep(CHUNK_MS / 1000)  # stream like a live call
            await ws.send("")  # empty TEXT frame = end of audio
            return time.perf_counter()

        send_task = asyncio.create_task(sender())
        async for raw in ws:
            msg = json.loads(raw)
            if msg.get("error_code"):
                send_task.cancel()
                raise RuntimeError(f"Soniox {msg['error_code']}: {msg.get('error_message')}")
            for tok in msg.get("tokens", []):
                if tok.get("is_final"):
                    final_tokens.append(tok["text"])
            if msg.get("finished"):
                break
        done_at = time.perf_counter()
        end_of_audio = await send_task

    text = "".join(final_tokens).strip()
    return SttResult(text=text, latency_s=round(done_at - end_of_audio, 3), audio_s=round(audio_s, 2))


def transcribe(path: str, realtime_pacing: bool = True) -> SttResult:
    key = os.environ.get("SONIOX_API_KEY")
    if not key:
        raise SystemExit("Set SONIOX_API_KEY first.")
    return asyncio.run(_transcribe(path, key, realtime_pacing))


if __name__ == "__main__":
    for p in sys.argv[1:]:
        r = transcribe(p)
        print(json.dumps({"file": p, **r.__dict__, "cost_usd": round(r.cost_usd(), 6)}, ensure_ascii=False))
