#!/usr/bin/env bash
# Convert WhatsApp voice notes (.opus/.ogg/.m4a) to 8 kHz mono 16-bit WAV, like a phone line.
# Usage: bash prep_audio.sh raw_notes/ clips/
# Name the raw files <speaker>_<line>.opus first, e.g. qasim_03.opus, s2_12.opus.
set -euo pipefail
src="${1:?raw folder}"; out="${2:?output folder}"
mkdir -p "$out"
for f in "$src"/*; do
  [ -f "$f" ] || continue
  name="$(basename "${f%.*}")"
  ffmpeg -nostdin -loglevel error -y -i "$f" -ac 1 -ar 8000 -sample_fmt s16 "$out/$name.wav"
  echo "$out/$name.wav"
done
