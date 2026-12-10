#!/usr/bin/env python3
"""
audit_experiments.py -- Part A2. One isolated experiment per claimed flaw.

Every claim in the audit is produced by running a variant of the v0 pipeline
with exactly one thing changed, and reporting the reported-number before and
after. Nothing here is typed by hand: results/audit_results.json and
results/A2_audit.md are both written from the numbers computed below.

Run:
    python audit_experiments.py --sample-dir starter_kit/corpus_sample \
                               --flores-dir corpus/data --out results
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

REPORTED = {"eng_fertility": 1.27, "hin_fertility": 7.45, "ratio": 5.89}


# --------------------------------------------------------------------------
# v0 pipeline, reimplemented line for line (fertility.py:analyze)
# --------------------------------------------------------------------------
def v0_analyze(lines, encode):
    per_line_fertility, per_line_tpc = [], []
    for line in lines:
        line = line.lower()
        tokens = encode(line)
        words = line.split(" ")
        chars = len(line)
        per_line_fertility.append(len(tokens) / len(words))
        per_line_tpc.append(len(tokens) / chars)
    n = len(per_line_fertility)
    return sum(per_line_fertility) / n, sum(per_line_tpc) / n


def corr(a, b):
    ma, mb = statistics.mean(a), statistics.mean(b)
    num = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    den = (sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b)) ** 0.5
    return num / den


def main():
    ap = argparse.ArgumentParser()
    here = os.path.dirname(os.path.abspath(__file__))
    ap.add_argument("--sample-dir", default=os.path.join(here, "..", "starter_kit", "corpus_sample"))
    ap.add_argument("--flores-dir", default=os.path.join(here, "corpus", "data"))
    ap.add_argument("--out", default="results")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    sample_files = [os.path.join(args.sample_dir, f) for f in ("eng_sample.txt", "hin_sample.txt")]
    missing = [f for f in sample_files if not os.path.exists(f)]
    if missing:
        print("SKIPPED: the starter kit is not in this checkout (see starter_kit/README.md).")
        print("Missing:", ", ".join(missing))
        print("A1 and A3 do not need it; this audit does, because it measures the v0 script's")
        print("behaviour on the v0 corpora. Nothing was written.")
        return

    eng = common.read_lines(os.path.join(args.sample_dir, "eng_sample.txt"))
    hin = common.read_lines(os.path.join(args.sample_dir, "hin_sample.txt"))
    S = {"eng": eng, "hin": hin}
    F = {
        lang: common.read_lines(os.path.join(args.flores_dir, f"devtest.{lang}.txt"))
        for lang in ("eng", "hin", "kan", "tam")
    }
    gpt2 = common.load_encode("gpt2")

    R = {}

    # ---------------------------------------------------------------- X0
    eng_f, eng_c = v0_analyze(eng, gpt2)
    hin_f, hin_c = v0_analyze(hin, gpt2)
    R["X0_reproduce"] = {
        "title": "Reproduce the report's numbers with the shipped script",
        "command": "python fertility.py --corpus eng=...eng_sample.txt "
                   "--corpus hin=...hin_sample.txt --tokenizer gpt2",
        "measured": {"eng_fertility": round(eng_f, 3), "hin_fertility": round(hin_f, 3),
                     "ratio": round(hin_f / eng_f, 3),
                     "eng_tok_per_char": round(eng_c, 4), "hin_tok_per_char": round(hin_c, 4)},
        "reported": REPORTED,
        "verdict": "reproduced" if abs(eng_f - 1.27) < 0.005 and abs(hin_f - 7.45) < 0.005 else "MISMATCH",
    }

    # ---------------------------------------------------------------- E1
    # Bug: `words = line.split(" ")` splits on a single ASCII space, so a run of
    # two spaces yields an empty string that is counted as a word.
    def fert_with(lines, encode, words_fn, lower=True):
        vals = []
        for ln in lines:
            s = ln.lower() if lower else ln
            vals.append(len(encode(s)) / words_fn(s))
        return sum(vals) / len(vals)

    e1 = {
        "title": "E1: empty strings counted as words (line.split(\" \"))",
        "bug_line": "fertility.py:89  words = line.split(\" \")",
        "sample": {}, "flores": {},
    }
    for lang, lines in S.items():
        a = fert_with(lines, gpt2, common.n_words_naive)
        b = fert_with(lines, gpt2, common.n_words_ws)
        e1["sample"][lang] = {"fertility_v0": round(a, 3), "fertility_fixed": round(b, 3),
                              "delta_pct": round(100 * (b - a) / a, 2),
                              "extra_tokens_counted": sum(common.n_words_naive(l) - common.n_words_ws(l) for l in lines),
                              "lines_affected": sum(1 for l in lines if common.n_words_naive(l) != common.n_words_ws(l))}
    for lang, lines in F.items():
        a = common.ratio_of_sums(lines, gpt2, common.n_words_naive)
        b = common.ratio_of_sums(lines, gpt2, common.n_words_ws)
        e1["flores"][lang] = {"tok_per_word_v0": round(a, 4), "tok_per_word_fixed": round(b, 4),
                              "delta_pct": round(100 * (b - a) / a, 3),
                              "lines_affected": sum(1 for l in lines if common.n_words_naive(l) != common.n_words_ws(l))}
    e1["ratio_v0"] = round(e1["sample"]["hin"]["fertility_v0"] / e1["sample"]["eng"]["fertility_v0"], 3)
    e1["ratio_fixed"] = round(e1["sample"]["hin"]["fertility_fixed"] / e1["sample"]["eng"]["fertility_fixed"], 3)
    e1["flores_ratio_v0"] = round(e1["flores"]["hin"]["tok_per_word_v0"] / e1["flores"]["eng"]["tok_per_word_v0"], 3)
    e1["flores_ratio_fixed"] = round(e1["flores"]["hin"]["tok_per_word_fixed"] / e1["flores"]["eng"]["tok_per_word_fixed"], 3)
    R["E1_empty_word_tokens"] = e1

    # ---------------------------------------------------------------- E2
    # Statistical flaw: averaging per-line ratios gives every line the same
    # weight regardless of length, and ratio-of-means is not mean-of-ratios.
    e2 = {"title": "E2: mean of per-line ratios instead of ratio of sums",
          "bug_line": "fertility.py:95  return sum(per_line_fertility) / n",
          "sample": {}, "flores": {}}
    for lang, lines in S.items():
        a = common.mean_of_ratios(lines, gpt2)
        b = common.ratio_of_sums(lines, gpt2)
        e2["sample"][lang] = {"mean_of_ratios": round(a, 3), "ratio_of_sums": round(b, 3),
                              "delta_pct": round(100 * (b - a) / a, 2)}
    for lang, lines in F.items():
        a = common.mean_of_ratios(lines, gpt2)
        b = common.ratio_of_sums(lines, gpt2)
        e2["flores"][lang] = {"mean_of_ratios": round(a, 3), "ratio_of_sums": round(b, 3),
                              "delta_pct": round(100 * (b - a) / a, 2),
                              "shortest_line_words": min(common.n_words_ws(l) for l in lines),
                              "longest_line_words": max(common.n_words_ws(l) for l in lines)}
    e2["sample_ratio_v0"] = round(e2["sample"]["hin"]["mean_of_ratios"] / e2["sample"]["eng"]["mean_of_ratios"], 3)
    e2["sample_ratio_fixed"] = round(e2["sample"]["hin"]["ratio_of_sums"] / e2["sample"]["eng"]["ratio_of_sums"], 3)
    e2["flores_ratio_v0"] = round(e2["flores"]["hin"]["mean_of_ratios"] / e2["flores"]["eng"]["mean_of_ratios"], 3)
    e2["flores_ratio_fixed"] = round(e2["flores"]["hin"]["ratio_of_sums"] / e2["flores"]["eng"]["ratio_of_sums"], 3)
    R["E2_mean_of_ratios"] = e2

    # ---------------------------------------------------------------- E3
    # line.lower() before tokenizing changes token counts, and does so
    # unevenly across scripts (Devanagari/Kannada have no case).
    e3 = {"title": "E3: line.lower() before tokenizing", "bug_line": "fertility.py:87  line = line.lower()",
          "sample": {}, "flores": {}}
    for lang, lines in S.items():
        a = common.ratio_of_sums(lines, gpt2)
        b = fert_with(lines, gpt2, common.n_words_ws, lower=False)
        e3["sample"][lang] = {"with_lower": round(a, 3), "without_lower": round(b, 3),
                              "delta_pct": round(100 * (b - a) / a, 2),
                              "lines_changed": sum(1 for l in lines if len(gpt2(l.lower())) != len(gpt2(l)))}
    for lang, lines in F.items():
        a = common.ratio_of_sums(lines, gpt2)
        b = fert_with(lines, gpt2, common.n_words_ws, lower=False)
        e3["flores"][lang] = {"with_lower": round(a, 3), "without_lower": round(b, 3),
                              "delta_pct": round(100 * (b - a) / a, 2),
                              "lines_changed": sum(1 for l in lines if len(gpt2(l.lower())) != len(gpt2(l)))}
    e3["sample_ratio_with_lower"] = round(e3["sample"]["hin"]["with_lower"] / e3["sample"]["eng"]["with_lower"], 3)
    e3["sample_ratio_without_lower"] = round(e3["sample"]["hin"]["without_lower"] / e3["sample"]["eng"]["without_lower"], 3)
    R["E3_lowercase"] = e3

    # ---------------------------------------------------------------- E4
    # len(line) is a code-point count. v0 calls it "characters" and the report
    # reasons from it ("Hindi has more Unicode characters per word").
    e4 = {"title": "E4: len(line) is code points, not characters, and tok/char>1 is the byte-fallback signature",
          "bug_line": "fertility.py:90  chars = len(line)"}
    hin_ = S["hin"]
    toks = sum(len(gpt2(l.lower())) for l in hin_)
    e4["sample_hin"] = {
        "tokens": toks,
        "codepoints": sum(common.n_codepoints(l) for l in hin_),
        "graphemes": sum(common.graphemes(l) for l in hin_),
        "utf8_bytes": sum(common.n_bytes(l) for l in hin_),
        "words_ws": sum(common.n_words_ws(l) for l in hin_),
    }
    e4["sample_hin"]["tok_per_codepoint"] = round(toks / e4["sample_hin"]["codepoints"], 3)
    e4["sample_hin"]["tok_per_grapheme"] = round(toks / e4["sample_hin"]["graphemes"], 3)
    e4["sample_hin"]["tok_per_byte"] = round(toks / e4["sample_hin"]["utf8_bytes"], 3)
    e4["sample_hin"]["codepoints_per_word"] = round(e4["sample_hin"]["codepoints"] / e4["sample_hin"]["words_ws"], 2)
    e4["sample_hin"]["graphemes_per_word"] = round(e4["sample_hin"]["graphemes"] / e4["sample_hin"]["words_ws"], 2)
    e4["byte_fallback"] = {
        "gpt2_sample_hin": round(common.byte_fallback_fraction(hin_, "gpt2"), 3),
        "gpt2_sample_eng": round(common.byte_fallback_fraction(eng, "gpt2"), 3),
        "gpt2_flores_hin": round(common.byte_fallback_fraction(F["hin"], "gpt2"), 3),
        "gpt2_flores_kan": round(common.byte_fallback_fraction(F["kan"], "gpt2"), 3),
        "cl100k_flores_hin": round(common.byte_fallback_fraction(F["hin"], "cl100k"), 3),
        "o200k_flores_hin": round(common.byte_fallback_fraction(F["hin"], "o200k"), 3),
    }
    R["E4_codepoints"] = e4

    # ---------------------------------------------------------------- E5
    # Candidate "looks suspicious but is fine": unicodedata.normalize("NFC").
    e5 = {"title": "E5: NFC normalisation -- looks like it could corrupt Indic text",
          "bug_line": "fertility.py:81  line = unicodedata.normalize(\"NFC\", line)",
          "sample": {}, "flores": {}}
    for name, corpus in (("sample", S), ("flores", F)):
        changed_lines = 0
        tok_delta = 0
        for lines in corpus.values():
            for l in lines:
                n = unicodedata.normalize("NFC", l)
                if n != l:
                    changed_lines += 1
                    tok_delta += len(gpt2(n)) - len(gpt2(l))
        total = sum(len(v) for v in corpus.values())
        e5[name] = {"lines": total, "lines_changed": changed_lines,
                    "token_delta": tok_delta,
                    "token_delta_pct": round(100 * tok_delta / sum(len(gpt2(l)) for v in corpus.values() for l in v), 4)}
    R["E5_nfc"] = e5

    # ---------------------------------------------------------------- E6
    # Candidate "looks suspicious but is fine": add_special_tokens=False.
    e6 = {"title": "E6: add_special_tokens=False -- looks like it undercounts cost",
          "bug_line": "fertility.py:49  tok.encode(s, add_special_tokens=False)"}
    from transformers import AutoTokenizer
    for name, repo in (("sarvam1", common.HF_SPECS["sarvam1"]), ("mt5", common.HF_SPECS["mt5"])):
        tok = AutoTokenizer.from_pretrained(repo)
        lines = F["eng"]
        off = sum(len(tok.encode(l, add_special_tokens=False)) for l in lines)
        on = sum(len(tok.encode(l, add_special_tokens=True)) for l in lines)
        e6[name] = {"flores_eng_tokens_off": off, "flores_eng_tokens_on": on,
                    "delta_per_line": (on - off) / len(lines),
                    "delta_pct": round(100 * (on - off) / off, 3)}
    R["E6_special_tokens"] = e6

    # ---------------------------------------------------------------- E7
    # Data flaw: the brief and the report both call the sample corpora
    # "parallel line-by-line". They are not.
    e7 = {"title": "E7: the sample corpora are not parallel", "pairs": []}
    for i, (a, b) in enumerate(zip(eng, hin)):
        e7["pairs"].append({"line": i + 1, "eng": a, "hin": b})
    e7["corr_wordcount_sample"] = round(corr([common.n_words_ws(l) for l in eng],
                                             [common.n_words_ws(l) for l in hin]), 3)
    e7["corr_wordcount_flores_eng_hin"] = round(corr([common.n_words_ws(l) for l in F["eng"]],
                                                     [common.n_words_ws(l) for l in F["hin"]]), 3)
    e7["corr_wordcount_flores_eng_kan"] = round(corr([common.n_words_ws(l) for l in F["eng"]],
                                                     [common.n_words_ws(l) for l in F["kan"]]), 3)
    R["E7_not_parallel"] = e7

    # ---------------------------------------------------------------- E8/E9
    # Conceptual flaws, quantified: the tokenizer choice drives the headline
    # number, and the denominator can flip the routing decision.
    e8 = {"title": "E8: 'any tokenizer will struggle' -- same script, six tokenizers",
          "flores_hin_per_sentence": {}, "flores_kan_per_sentence": {},
          "ratio_hin_over_eng_per_sentence": {}, "ratio_hin_over_eng_per_word": {}}
    for tn in common.all_tokenizers():
        enc = common.load_encode(tn)
        hin_ps = sum(len(enc(l)) for l in F["hin"]) / len(F["hin"])
        kan_ps = sum(len(enc(l)) for l in F["kan"]) / len(F["kan"])
        eng_ps = sum(len(enc(l)) for l in F["eng"]) / len(F["eng"])
        e8["flores_hin_per_sentence"][tn] = round(hin_ps, 2)
        e8["flores_kan_per_sentence"][tn] = round(kan_ps, 2)
        e8["ratio_hin_over_eng_per_sentence"][tn] = round(hin_ps / eng_ps, 3)
        e8["ratio_hin_over_eng_per_word"][tn] = round(common.ratio_of_sums(F["hin"], enc) /
                                                      common.ratio_of_sums(F["eng"], enc), 3)
    R["E8_tokenizer_dependence"] = e8

    e9 = {"title": "E9: the denominator decides the routing answer",
          "note": "Hindi vs English on FLORES devtest, per-word vs per-parallel-sentence"}
    for tn in ("gpt2", "cl100k", "o200k", "sarvam1"):
        enc = common.load_encode(tn)
        per_word = common.ratio_of_sums(F["hin"], enc) / common.ratio_of_sums(F["eng"], enc)
        per_sent = (sum(len(enc(l)) for l in F["hin"]) / len(F["hin"])) / \
                   (sum(len(enc(l)) for l in F["eng"]) / len(F["eng"]))
        e9[tn] = {"per_word": round(per_word, 3), "per_sentence": round(per_sent, 3),
                  "decision_flips": (per_word < 1) != (per_sent < 1)}
    R["E9_denominator"] = e9

    with open(os.path.join(args.out, "audit_results.json"), "w", encoding="utf-8") as f:
        json.dump(R, f, indent=2, ensure_ascii=False)

    # compact console summary
    print(json.dumps({k: R[k] for k in ("X0_reproduce",)}, indent=2))
    print("\nE1 sample:", json.dumps(e1["sample"]), "\nE1 ratios:", e1["ratio_v0"], "->", e1["ratio_fixed"],
          "| flores", e1["flores_ratio_v0"], "->", e1["flores_ratio_fixed"])
    print("E2 sample ratio:", e2["sample_ratio_v0"], "->", e2["sample_ratio_fixed"],
          "| flores", e2["flores_ratio_v0"], "->", e2["flores_ratio_fixed"])
    print("E3:", json.dumps(e3["sample"]), e3["sample_ratio_with_lower"], "->", e3["sample_ratio_without_lower"])
    print("E3 flores:", json.dumps(e3["flores"]))
    print("E4:", json.dumps(e4["sample_hin"]), json.dumps(e4["byte_fallback"]))
    print("E5:", json.dumps(e5))
    print("E6:", json.dumps(e6))
    print("E7 corr:", e7["corr_wordcount_sample"], e7["corr_wordcount_flores_eng_hin"])
    print("E8 per-sentence ratio:", json.dumps(e8["ratio_hin_over_eng_per_sentence"]))
    print("E8 per-word ratio:", json.dumps(e8["ratio_hin_over_eng_per_word"]))
    print("E9:", json.dumps({k: v for k, v in e9.items() if k != "title" and k != "note"}))


if __name__ == "__main__":
    main()
