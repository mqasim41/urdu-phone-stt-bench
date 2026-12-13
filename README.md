# Urdu phone-call speech-to-text benchmark (v1)

**Headline finding:** On 15 cash-on-delivery lines over a phone-quality line, Soniox caught 39 of 40 critical words with a 0.48 s median latency, while ElevenLabs and Gemini heard the Urdu well but often wrote it in Hindi or Roman script, so a voice agent matching Urdu words would miss most of their negations.

## Why this exists

Word error rate treats every word the same. On a Pakistani cash-on-delivery call, a few words decide what a voice agent does next: نہیں, a day, an amount, a house number, a size. A transcript can score a low WER and still turn "not tomorrow" into "tomorrow". This benchmark scores those words directly.

## Results

Sorted by critical words hit, not by WER, because that is what changes an agent's action.

Run on 13 Dec 2026: 15 lines, 1 speaker, 49.5 s of audio, 0 failed requests.

| Provider and model | WER raw (%) | WER normalised (%) | Critical words hit | Negations hit | Median latency (s) | Cost (PKR per min) | Worst miss (reference vs transcript) |
|---|---|---|---|---|---|---|---|
| Soniox stt-rt-v6 | 9.2 | 9.2 | 39 of 40 | 7 of 7 | 0.48 | 0.55 | جی گیارہ ٹو (G-11/2) vs جی 112 |
| OpenAI gpt-4o-transcribe | 6.3 | 6.3 | 38 of 40 | 7 of 7 | 0.87 | 2.12 | 42 vs فورٹی ٹو (heard right, written as English words in Urdu letters) |
| ElevenLabs scribe_v2 | 47.9 | 47.9 | 27 of 40 | 2 of 7 | 1.15 | 0.92 | بدھ کو نہیں vs دکانیں (the negation is lost) |
| Gemini gemini-3.5-flash-lite | 73.9 | 73.9 | 25 of 40 | 2 of 7 | 1.38 | 0.42 | کل نہیں، پرسوں vs kal nahi parso (Roman Urdu) |

- Cost uses list prices from the providers' pricing pages (Soniox real-time $0.12 per audio hour, 12 Dec 2026; the rest read 13 Dec 2026: ElevenLabs Scribe v2 $0.20 per audio hour; OpenAI gpt-4o-transcribe $6 per 1M audio tokens in, $2.50 text in, $10 out; Gemini 3.5 Flash-Lite $0.30 per 1M tokens in, $2.50 out) and 276.65 PKR per USD (interbank, 13 Dec 2026). OpenAI and Gemini bill by token, so their cost is computed from the token counts each request reported.
- Latency is from the end of the audio to the final transcript. Soniox streams the audio while it plays; the other three receive the whole clip after it ends, so their figure includes the upload.
- ElevenLabs (with the language set to Urdu) wrote 5 of 15 lines partly or wholly in Devanagari. Gemini (prompted for Urdu script) wrote 10 of 15 in Roman Urdu or Devanagari. Those words count as misses: an agent matching Urdu-script words would not see them.

### What they heard, script aside

To separate hearing from script, the ElevenLabs and Gemini transcripts were rewritten by hand in Urdu script, word for word: Devanagari and Roman-Urdu words were converted, English words and place names were left as they were, and mishearings were kept. Where a Roman spelling was ambiguous, the standard spelling of the word as written was used.

| Provider and model | Critical words hit | Negations hit |
|---|---|---|
| Gemini gemini-3.5-flash-lite | 40 of 40 (39 if "parso" is read strictly as پرسو) | 7 of 7 |
| Soniox stt-rt-v6 | 39 of 40 | 7 of 7 |
| OpenAI gpt-4o-transcribe | 38 of 40 | 7 of 7 |
| ElevenLabs scribe_v2 | 36 of 40 | 6 of 7 |

WER is not compared here: English words left in Latin letters count as errors against the Urdu-script reference. Gemini also paraphrases (بھیجنا for بھیجیں) and once added a word that was not said, which the critical-word score does not catch.

## What's inside

- `data/references.csv`: 15 cash-on-delivery lines with the critical words marked (40 per speaker, 7 of them negations). Accepted spellings are listed, including English for code-switched words (کنفرم / confirm) and digits for numbers (بیالیس / 42).
- `clips/`: each line read by one speaker so far, recorded as WhatsApp voice notes and converted to 8 kHz mono to match a phone line.
- `urdu_text.py`: Urdu normalisation (letter variants, diacritics, Urdu digits, punctuation) and scoring.
- `adapters/`: one file per provider.

## Run it

```
pip install -r requirements.txt
bash prep_audio.sh raw_notes/ clips/          # WhatsApp notes -> 8 kHz mono WAV
python run.py --provider soniox --out results/soniox.jsonl   # also: elevenlabs, openai, gemini
python score.py results/*.jsonl --pkr-per-usd <rate>
```

## Add a provider

Add `adapters/<name>.py` with one function, `transcribe(path)`, that returns the text, the latency in seconds (end of audio to final transcript) and the audio length, plus `cost_usd()`. `adapters/soniox.py` is a complete example.

## Limits

- One speaker only
- Read speech, not live calls
- WhatsApp's codec, not a real phone line
- Latency measured from one location in Pakistan

## Consent and licence

Every speaker gave a written OK to publish their voice (see CONSENT.md). Provider output is kept to the score table and a few quoted misses, because some providers' terms (Soniox) bar building datasets from their transcripts. Code: MIT. Audio and reference text: CC BY 4.0.
