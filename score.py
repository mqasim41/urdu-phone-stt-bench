"""Score result files against the reference text and print the results table.

    python score.py results/*.jsonl --pkr-per-usd <today's rate>

Sorted by critical words hit, not WER: those are the words that change what an agent does.
"""
from __future__ import annotations

import argparse
import csv
import json
import statistics
from collections import defaultdict

from urdu_text import critical_hits, normalise, raw_words, wer


def load_refs(path: str) -> dict[str, dict]:
    with open(path, encoding="utf-8") as f:
        return {r["id"]: r for r in csv.DictReader(f)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("results", nargs="+")
    ap.add_argument("--refs", default="data/references.csv")
    ap.add_argument("--pkr-per-usd", type=float, help="exchange rate for the cost column")
    ap.add_argument("--misses", action="store_true", help="also list every missed critical word")
    args = ap.parse_args()
    refs = load_refs(args.refs)

    agg = defaultdict(lambda: {"e_raw": 0, "n_raw": 0, "e_norm": 0, "n_norm": 0, "crit": 0, "crit_n": 0,
                               "neg": 0, "neg_n": 0, "lat": [], "cost": 0.0, "audio": 0.0,
                               "misses": [], "errors": 0})
    for path in args.results:
        for line in open(path, encoding="utf-8"):
            if not line.strip():
                continue
            row = json.loads(line)
            key = f"{row['provider']} {row.get('model', '')}".strip()
            a = agg[key]
            if "error" in row or row["line_id"] not in refs:
                a["errors"] += 1
                continue
            ref = refs[row["line_id"]]
            e, n = wer(raw_words(ref["text"]), raw_words(row["text"]))
            a["e_raw"] += e; a["n_raw"] += n
            e, n = wer(normalise(ref["text"]).split(), normalise(row["text"]).split())
            a["e_norm"] += e; a["n_norm"] += n
            hits = critical_hits(ref["critical_words"], row["text"])
            a["crit"] += sum(h["hit"] for h in hits); a["crit_n"] += len(hits)
            negs = [h for h in hits if h["negation"]]
            a["neg"] += sum(h["hit"] for h in negs); a["neg_n"] += len(negs)
            a["lat"].append(row["latency_s"]); a["cost"] += row["cost_usd"]; a["audio"] += row["audio_s"]
            for h in hits:
                if not h["hit"]:
                    a["misses"].append((len(negs) and h["negation"], row["clip"], h["word"], ref["text"], row["text"]))

    cost_head = "Cost (PKR per min)" if args.pkr_per_usd else "Cost (USD per min)"
    print(f"| Provider and model | WER raw (%) | WER normalised (%) | Critical words hit | Negations hit "
          f"| Median latency (s) | {cost_head} | Worst miss (reference vs transcript) |")
    print("|---|---|---|---|---|---|---|---|")
    order = sorted(agg.items(), key=lambda kv: -(kv[1]["crit"] / kv[1]["crit_n"] if kv[1]["crit_n"] else 0))
    for key, a in order:
        if not a["n_raw"]:
            print(f"| {key} | no scored clips ({a['errors']} errors) | | | | | | |")
            continue
        per_min = a["cost"] / (a["audio"] / 60) if a["audio"] else 0
        if args.pkr_per_usd:
            per_min *= args.pkr_per_usd
        worst = ""
        if a["misses"]:
            m = sorted(a["misses"], key=lambda x: not x[0])[0]  # a missed negation first
            worst = f"{m[2]} missed: \"{m[3]}\" vs \"{m[4]}\" ({m[1]})"
        print(f"| {key} | {100*a['e_raw']/a['n_raw']:.1f} | {100*a['e_norm']/a['n_norm']:.1f} "
              f"| {a['crit']} of {a['crit_n']} | {a['neg']} of {a['neg_n']} "
              f"| {statistics.median(a['lat']):.2f} | {per_min:.3f} | {worst} |")
        if a["errors"]:
            print(f"<!-- {key}: {a['errors']} clips failed or had no reference -->")
    if args.misses:
        for key, a in order:
            print(f"\n{key}")
            for _, clip, word, ref, hyp in a["misses"]:
                print(f"- {clip}: {word} | ref: {ref} | hyp: {hyp}")


if __name__ == "__main__":
    main()
