# Urdu phone-call speech-to-text benchmark (v1)

**Headline finding:** _(one sentence, filled after the run)_

![results](results/results.png)

## Why this exists

Word error rate treats every word the same. On a Pakistani cash-on-delivery call, a few words decide what a voice agent does next: نہیں, a day, an amount, a house number, a size. A transcript can score a low WER and still turn "not tomorrow" into "tomorrow". This benchmark scores those words directly.

## Results

Sorted by critical words hit, not by WER, because that is what changes an agent's action.

| Provider and model | WER raw (%) | WER normalised (%) | Critical words hit | Negations hit | Median latency (s) | Cost (PKR per min) | Worst miss (reference vs transcript) |
|---|---|---|---|---|---|---|---|
| | | | | | | | |

## What's inside

- `data/references.csv`: 15 cash-on-delivery lines with the critical words marked (40 per speaker, 7 of them negations). Accepted spellings are listed, including English for code-switched words (کنفرم / confirm) and digits for numbers (بیالیس / 42).
- `clips/`: each line read by N speakers, recorded as WhatsApp voice notes and converted to 8 kHz mono to match a phone line.
- `urdu_text.py`: Urdu normalisation (letter variants, diacritics, Urdu digits, punctuation) and scoring.
- `adapters/`: one file per provider.

## Run it

```
pip install -r requirements.txt
bash prep_audio.sh raw_notes/ clips/          # WhatsApp notes -> 8 kHz mono WAV
python run.py --provider soniox --out results/soniox.jsonl
python score.py results/*.jsonl --pkr-per-usd <rate>
```

## Add a provider

Add `adapters/<name>.py` with one function, `transcribe(path)`, that returns the text, the latency in seconds (end of audio to final transcript) and the audio length, plus `cost_usd()`. `adapters/soniox.py` is a complete example.

## Limits

- N speakers only
- Read speech, not live calls
- WhatsApp's codec, not a real phone line
- Latency measured from one location in Pakistan

## Consent and licence

Every speaker gave a written OK to publish their voice (see CONSENT.md). Provider output is kept to the score table and a few quoted misses, because some providers' terms (Soniox) bar building datasets from their transcripts. Code: MIT. Audio and reference text: CC BY 4.0.
