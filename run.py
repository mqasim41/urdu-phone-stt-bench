"""Transcribe every clip with one provider and save the results.

    python run.py --provider soniox --clips clips/ --out results/soniox.jsonl

Clips are named <speaker>_<line id>.wav, e.g. qasim_13.wav (see prep_audio.sh).
"""
from __future__ import annotations

import argparse
import importlib
import json
import pathlib


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--provider", required=True, help="module name in adapters/, e.g. soniox")
    ap.add_argument("--clips", default="clips")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    adapter = importlib.import_module(f"adapters.{args.provider}")
    out = pathlib.Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    if out.exists():  # resume: skip clips already transcribed
        done = {json.loads(l)["clip"] for l in out.read_text(encoding="utf-8").splitlines() if l.strip()}

    with out.open("a", encoding="utf-8") as f:
        for wav in sorted(pathlib.Path(args.clips).glob("*.wav")):
            if wav.name in done:
                continue
            speaker, line_id = wav.stem.rsplit("_", 1)
            try:
                r = adapter.transcribe(str(wav))
                row = {"clip": wav.name, "speaker": speaker, "line_id": line_id,
                       "provider": r.provider, "model": r.model, "text": r.text,
                       "latency_s": r.latency_s, "audio_s": r.audio_s, "cost_usd": r.cost_usd()}
            except Exception as e:  # keep going; the error is recorded
                row = {"clip": wav.name, "speaker": speaker, "line_id": line_id,
                       "provider": args.provider, "error": str(e)}
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            f.flush()
            print(row.get("text") or row.get("error"), "<-", wav.name)


if __name__ == "__main__":
    main()
