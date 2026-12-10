#!/usr/bin/env python3
"""
corrected_analysis.py -- Part A3. Cross-language tokenizer comparison done properly.

Design decisions, and why:

* Denominator. The question a routing/cost decision asks is "how many tokens do I
  pay to deliver the same content in language L". So the denominator has to hold
  content constant. On a parallel corpus, one sentence is the same content in
  every language, so tokens-per-parallel-sentence is the content-controlled
  metric. Whitespace words do not hold content constant (Kannada packs more
  morphology per word, so it has fewer words per sentence than English), and
  UTF-8 bytes do not either (Devanagari is 3 bytes per code point, Latin is 1),
  so both move with the script rather than with the content.

* Tokenizers. One English-only tokenizer (gpt2, what v0 used), two general
  production tokenizers (cl100k, o200k), and three multilingual ones including
  an Indic-focused one (sarvam-1). The point is that the answer is a property of
  the deployed tokenizer, not of the language.

* Aggregation. Ratio of sums over the whole corpus, with a bootstrap CI over
  sentences so the reader can see how much of a difference the 1012-sentence
  sample can actually resolve.

Outputs (all numbers in results/A3_analysis.md come from these files):
    results/corrected_table.csv     per tokenizer x language x denominator
    results/ratios.json             multipliers vs English + bootstrap CIs
    results/replication.json        dev split, same pipeline
    figures/*.png
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

LANGS = ["eng", "hin", "kan", "tam", "tel", "mal"]
LANG_NAMES = {"eng": "English", "hin": "Hindi", "kan": "Kannada",
              "tam": "Tamil", "tel": "Telugu", "mal": "Malayalam"}
BOOT = 2000


def per_sentence_counts(lines, encode):
    return [len(encode(ln)) for ln in lines]


def bootstrap_ratio_ci(base_counts, other_counts, n=BOOT, seed=0):
    """95% percentile CI for mean(other)/mean(base), resampling sentences."""
    import numpy as np

    rng = np.random.default_rng(seed)
    b = np.asarray(base_counts, dtype=np.float64)
    o = np.asarray(other_counts, dtype=np.float64)
    idx_b = rng.integers(0, b.size, size=(n, b.size))
    idx_o = rng.integers(0, o.size, size=(n, o.size))
    vals = np.sort(o[idx_o].mean(axis=1) / b[idx_b].mean(axis=1))
    return float(vals[int(0.025 * n)]), float(vals[int(0.975 * n)])


def analyse(split_dir, split, tokenizers, langs):
    data = {l: common.read_lines(os.path.join(split_dir, f"{split}.{l}.txt")) for l in langs}
    n_sent = {l: len(v) for l, v in data.items()}
    assert len(set(n_sent.values())) == 1, f"{split} not line-aligned: {n_sent}"

    rows = []
    ratios = {"split": split, "sentences": n_sent["eng"], "by_tokenizer": {}}

    for tn in tokenizers:
        enc = common.load_encode(tn)
        counts = {l: per_sentence_counts(data[l], enc) for l in langs}
        base = counts["eng"]
        entry = {"vocab": common.vocab_size(tn), "languages": {}, "multiplier_vs_eng": {}}
        for l in langs:
            c = counts[l]
            t = common.totals(data[l], enc)
            row = {
                "tokenizer": tn, "split": split, "lang": l,
                "tokens_per_sentence": round(sum(c) / len(c), 2),
                "tokens_per_word": round(t["tokens"] / t["words_ws"], 3),
                "tokens_per_grapheme": round(t["tokens"] / t["graphemes"], 3),
                "tokens_per_byte": round(t["tokens"] / t["bytes"], 3),
                "words_per_sentence": round(t["words_ws"] / t["lines"], 2),
                "graphemes_per_sentence": round(t["graphemes"] / t["lines"], 1),
                "bytes_per_sentence": round(t["bytes"] / t["lines"], 1),
                "tokens_total": t["tokens"],
            }
            rows.append(row)
            lo, hi = bootstrap_ratio_ci(base, c)
            entry["languages"][l] = row
            entry["multiplier_vs_eng"][l] = {
                "per_sentence": None, "per_sentence_ci95": [round(lo, 3), round(hi, 3)],
                "per_word": None,
            }
        # multipliers are always relative to this tokenizer's own English row
        eng_row = entry["languages"]["eng"]
        for l in langs:
            entry["multiplier_vs_eng"][l]["per_sentence"] = round(
                entry["languages"][l]["tokens_per_sentence"] / eng_row["tokens_per_sentence"], 3)
            entry["multiplier_vs_eng"][l]["per_word"] = round(
                entry["languages"][l]["tokens_per_word"] / eng_row["tokens_per_word"], 3)
        entry["multiplier_vs_eng"][langs[0]] = {"per_sentence": 1.0, "per_sentence_ci95": [1.0, 1.0],
                                               "per_word": 1.0}
        ratios["by_tokenizer"][tn] = entry

    return rows, ratios


def make_figures(rows, ratios, outdir):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    os.makedirs(outdir, exist_ok=True)
    tokenizers = list(ratios["by_tokenizer"])
    langs = LANGS

    # fig 1: tokens per parallel sentence, one group per tokenizer
    fig, ax = plt.subplots(figsize=(9, 4.6))
    width = 0.8 / len(langs)
    xs = range(len(tokenizers))
    for i, l in enumerate(langs):
        vals = [ratios["by_tokenizer"][t]["languages"][l]["tokens_per_sentence"] for t in tokenizers]
        ax.bar([x + i * width for x in xs], vals, width=width, label=LANG_NAMES[l])
    ax.set_xticks([x + 0.4 - width / 2 for x in xs])
    ax.set_xticklabels(tokenizers)
    ax.set_ylabel("tokens per sentence (FLORES-200 devtest)")
    ax.set_title("Same 1012 parallel sentences: tokens per sentence by tokenizer")
    ax.legend(ncol=6, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.12))
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(os.path.join(outdir, "tokens_per_sentence.png"), dpi=160)
    plt.close(fig)

    # fig 2: the multiplier vs English depends on both tokenizer and denominator.
    # Two panels sharing a y-axis; one legend per panel, outside the axes, so no
    # bar is ever hidden behind it.
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.8), sharey=True)
    panels = [("per_sentence", "tokens / parallel sentence"),
              ("per_word", "tokens / whitespace word")]
    for ax, (dname, dlabel) in zip(axes, panels):
        w = 0.8 / len(tokenizers)
        for i, t in enumerate(tokenizers):
            vals = [ratios["by_tokenizer"][t]["multiplier_vs_eng"][l][dname] for l in langs[1:]]
            ax.bar([x + i * w for x in range(len(langs) - 1)], vals, width=w, label=t)
        ax.set_xticks([x + 0.4 - w / 2 for x in range(len(langs) - 1)])
        ax.set_xticklabels([LANG_NAMES[l] for l in langs[1:]])
        ax.set_title(dlabel, fontsize=10)
        ax.axhline(1.0, color="black", linewidth=0.8)
        ax.spines[["top", "right"]].set_visible(False)
        ax.set_ylim(0, 24)
    axes[0].set_ylabel("cost multiplier vs English")
    axes[0].legend(fontsize=7.5, title="tokenizer", title_fontsize=7.5)
    fig.suptitle("Multiplier vs English: the denominator changes the answer", fontsize=11)
    fig.tight_layout()
    fig.savefig(os.path.join(outdir, "multiplier_by_tokenizer_and_denominator.png"), dpi=160)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    here = os.path.dirname(os.path.abspath(__file__))
    ap.add_argument("--corpus-dir", default=os.path.join(here, "corpus", "data"))
    ap.add_argument("--out", default=os.path.join(here, "results"))
    ap.add_argument("--figures", default=os.path.join(here, "figures"))
    ap.add_argument("--langs", default=",".join(LANGS))
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    langs = args.langs.split(",")
    tokenizers = common.all_tokenizers()

    rows, ratios = analyse(args.corpus_dir, "devtest", tokenizers, langs)
    _, repl = analyse(args.corpus_dir, "dev", tokenizers, langs)

    with open(os.path.join(args.out, "corrected_table.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    with open(os.path.join(args.out, "ratios.json"), "w", encoding="utf-8") as f:
        json.dump(ratios, f, indent=2, ensure_ascii=False)
    with open(os.path.join(args.out, "replication.json"), "w", encoding="utf-8") as f:
        json.dump(repl, f, indent=2, ensure_ascii=False)

    make_figures(rows, ratios, args.figures)

    print(f"{'tokenizer':10}{'vocab':>8}" + "".join(f"{LANG_NAMES[l][:5]:>12}" for l in langs))
    for t in tokenizers:
        e = ratios["by_tokenizer"][t]
        print(f"{t:10}{e['vocab']:>8}" + "".join(
            f"{e['languages'][l]['tokens_per_sentence']:>12.1f}" for l in langs))
    print("\nmultiplier vs English (per parallel sentence) [95% CI]:")
    for t in tokenizers:
        e = ratios["by_tokenizer"][t]
        print(f"{t:10}" + "  ".join(
            f"{LANG_NAMES[l][:5]} {e['multiplier_vs_eng'][l]['per_sentence']:.2f}"
            f"[{e['multiplier_vs_eng'][l]['per_sentence_ci95'][0]:.2f},{e['multiplier_vs_eng'][l]['per_sentence_ci95'][1]:.2f}]"
            for l in langs[1:]))
    print("\nmultiplier vs English (per whitespace word):")
    for t in tokenizers:
        e = ratios["by_tokenizer"][t]
        print(f"{t:10}" + "  ".join(
            f"{LANG_NAMES[l][:5]} {e['multiplier_vs_eng'][l]['per_word']:.2f}" for l in langs[1:]))
    print("\nreplication (dev split, 997 sentences) per-sentence multipliers:")
    for t in tokenizers:
        e = repl["by_tokenizer"][t]
        print(f"{t:10}" + "  ".join(
            f"{LANG_NAMES[l][:5]} {e['multiplier_vs_eng'][l]['per_sentence']:.2f}" for l in langs[1:]))


if __name__ == "__main__":
    main()
