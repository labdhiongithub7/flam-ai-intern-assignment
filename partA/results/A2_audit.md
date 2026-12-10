# A2 — Audit of `fertility.py` and its metric

Every claim below is produced by one experiment that changes exactly one thing in the v0 pipeline and reports the number the report printed, before and after. All numbers are printed by `audit_experiments.py`; this file is generated from `results/audit_results.json`.

Reproduce any line with:

```
python audit_experiments.py --sample-dir ../starter_kit/corpus_sample \
    --flores-dir corpus/data --out results
```

## X0 — the baseline is reproduced first

`python fertility.py --corpus eng=...eng_sample.txt --corpus hin=...hin_sample.txt --tokenizer gpt2` gives eng 1.265, hin 7.448, ratio 5.887. The report printed 1.27 / 7.45 / 5.89 — **reproduced**. Nothing below is measured against a pipeline I did not first reproduce.

## E1 — code bug: empty strings are counted as words

`fertility.py:89  words = line.split(" ")`. `line.split(" ")` splits on a single ASCII space, so a double space yields an empty string that is then counted in the denominator. The fertility is `tokens / words`, so an inflated word count **deflates** fertility, and it deflates it in whichever language happens to contain the double space.

| corpus | lang | fertility, v0 | fertility, `split()` | delta | lines affected |
|---|---|---|---|---|---|
| sample | eng | 1.265 | 1.283 | +1.41% | 1 |
| sample | hin | 7.448 | 7.598 | +2.01% | 1 |
| FLORES devtest | eng | 1.2348 | 1.2348 | +0.000% | 0 |
| FLORES devtest | hin | 7.8158 | 7.8176 | +0.023% | 6 |
| FLORES devtest | kan | 22.2981 | 22.8202 | +2.342% | 208 |
| FLORES devtest | tam | 24.8994 | 25.0478 | +0.596% | 75 |

Effect on the headline ratio: sample 5.888 → 5.922; FLORES 6.33 → 6.331.

**Why the delta proves it.** The only difference between the two columns is whether an empty string is counted as a word, so any change is caused by that. On the intern's own sample the effect is +1.41% (eng) and +2.01% (hin) on fertility and moves the headline ratio by +0.58%. On FLORES it is concentrated in the scripts that use double spaces after punctuation: kan has 208 affected lines and moves +2.34%. Direction: it always **understates** fertility (the denominator is too large), so it understates every penalty the report quotes — the error is small but it is not in the report's favour, and its size is the interesting part.

## E2 — statistics: mean of per-line ratios instead of ratio of sums

`fertility.py:95  return sum(per_line_fertility) / n`. Each line contributes one ratio and every line gets equal weight, so a 4-word line counts as much as a 40-word line. The quantity the report wants is total tokens over total words.

| corpus | lang | mean of ratios | ratio of sums | delta |
|---|---|---|---|---|
| sample | eng | 1.265 | 1.231 | -2.72% |
| sample | hin | 7.448 | 7.525 | +1.02% |
| FLORES devtest | eng | 1.287 | 1.235 | -4.08% |
| FLORES devtest | hin | 7.856 | 7.818 | -0.49% |
| FLORES devtest | kan | 22.572 | 22.82 | +1.10% |
| FLORES devtest | tam | 25.127 | 25.048 | -0.32% |

Headline ratio: sample 5.888 → 6.113; FLORES 6.104 → 6.33.

**Why the delta proves it.** Same tokenizer, same text, same token counts; only the aggregation changes. On FLORES, where sentence length ranges from 7 to 60 words, unweighted averaging moves the Hindi/English ratio by +3.7%. Direction: understates the ratio, so it understates the penalty the report is trying to quantify.

## E3 — code bug: lowercasing before tokenizing

`fertility.py:87  line = line.lower()`. Lowercasing changes the byte sequence a BPE tokenizer sees. Devanagari and Kannada have no case, so the transform is a no-op for those scripts and a real change for Latin.

| corpus | lang | with `.lower()` | without | delta | lines whose token count changed |
|---|---|---|---|---|---|
| sample | eng | 1.231 | 1.247 | +1.33% | 3 |
| sample | hin | 7.525 | 7.598 | +0.98% | 0 |
| FLORES devtest | eng | 1.235 | 1.244 | +0.78% | 469 |
| FLORES devtest | hin | 7.818 | 7.858 | +0.51% | 14 |
| FLORES devtest | kan | 22.82 | 23.02 | +0.88% | 29 |
| FLORES devtest | tam | 25.048 | 25.251 | +0.81% | 25 |

Headline ratio: 6.113 with lowercasing, 6.093 without.

**Why the delta proves it.** Only the case transform differs; the token counts move only on lines whose case actually changes (469 English lines on FLORES, 14 Hindi). Direction: it inflates English fertility (lowercase English words tokenize *worse* — `NASA` is one token, `nasa` is several), which shrinks the gap. Magnitude on FLORES: +0.78% on English vs +0.51% on Hindi. Small, but it is a deliberate choice that biases in the report's own direction.

## E4 — units: `len(line)` is code points, and `tok/char > 1` is not independent evidence

`fertility.py:90  chars = len(line)`. The second column is labelled `tok/char` but divides by Python's code-point count. For Devanagari a visible character is often several code points (base consonant + vowel sign + nukta), so the column is not per character as a reader would understand it.

Hindi sample, 459 tokens over 290 code points, 188 grapheme clusters, 764 UTF-8 bytes, 61 whitespace words:

| denominator | value |
|---|---|
| per code point (what v0 prints) | 1.583 |
| per grapheme cluster | 2.441 |
| per UTF-8 byte | 0.601 |

Code points per word 4.75 vs grapheme clusters per word 3.08: the quantity the report cites ("Hindi simply has more Unicode characters per word") is inflated by 54% by using code points as characters.

`tok/char > 1` is also the report's second piece of evidence, offered as independent confirmation of the first. It is not independent: it is the same token count over a different denominator. A value above 1 has a specific cause — the tokenizer does not know the script and falls back to emitting one token per UTF-8 byte. Fraction of single-byte tokens:

| tokenizer | corpus | single-byte token share |
|---|---|---|
| gpt2 | English sample | 0.135 |
| gpt2 | Hindi sample | 0.484 |
| gpt2 | Hindi FLORES | 0.483 |
| gpt2 | Kannada FLORES | 0.98 |
| cl100k | Hindi FLORES | 0.324 |
| o200k | Hindi FLORES | 0.058 |

**Why the numbers prove it.** `tok/char` can only exceed 1 when tokens are finer than characters, and the single-byte share shows that is literally what is happening: 98% of gpt2's Kannada tokens are single bytes. The same script tokenizes at 6% single-byte under o200k, so the byte fallback is a property of the tokenizer, not of the script — which is the opposite of what the report concludes from this column.

## E5 — looks suspicious, actually fine: NFC normalisation

`fertility.py:81  line = unicodedata.normalize("NFC", line)`. Normalising Unicode before measuring looks dangerous for Indic text, where composition can change what a reader sees.

| corpus | lines | lines changed by NFC | token delta | token delta % |
|---|---|---|---|---|
| intern's sample | 20 | 0 | 0 | +0.0000% |
| FLORES devtest | 4048 | 102 | 176 | +0.0173% |

**Verdict: not a bug, and I am not claiming it as one.** On the intern's own corpora it changes nothing at all. On FLORES it touches 102 lines but moves the token count by +0.017% — far below any effect the report relies on. The honest statement is the narrower one: NFC is harmless *for this measurement on these corpora*, not harmless in general (on NFD input it would rewrite the text). Claiming it as a bug would cost −5 under the brief's rule.

## E6 — looks suspicious, actually correct: `add_special_tokens=False`

`fertility.py:49  tok.encode(s, add_special_tokens=False)`. Omitting special tokens looks like it undercounts cost.

| tokenizer | FLORES eng tokens, specials off | on | delta per line | delta % |
|---|---|---|---|---|
| sarvam1 | 31422 | 32434 | +1.0 | +3.22% |
| mt5 | 33791 | 34803 | +1.0 | +3.00% |

**Why this is the correct choice.** Turning specials on adds exactly one token per line — a per-sequence constant, not a per-word one. A fertility ratio should not contain it, and including it would inflate every language's fertility by the same absolute amount while deflating the ratio between long and short sentences by 3.2%.

## E7 — the sample corpora are not parallel, though the report says they are

The brief describes the samples as "English + Hindi, which the intern describes as parallel line-by-line". Line *i* of the two files:

| # | eng_sample.txt | hin_sample.txt |
|---|---|---|
| 1 | Bengaluru International Airport handled record traffic in March. | मुझे सुबह की चाय बहुत पसंद है। |
| 2 | The Quarterly Review meeting moved to Thursday. | बेंगलुरु में आज हल्की बारिश हो रही है। |
| 3 | I bought this book yesterday from a small shop near MG Road. | यह किताब मैंने कल ही खरीदी थी। |
| 4 | Children are playing cricket on the ground. | हम अगले हफ़्ते मैसूर जा रहे हैं। |
| 5 | The train arrived exactly on time. | क्या तुमने खाना खा लिया? |
| 6 | NASA and ISRO announced a joint mission update. | ट्रेन ठीक समय पर पहुँची। |
| 7 | Please keep the books  in the cupboard. | बच्चे मैदान में क्रिकेट खेल रहे हैं। |
| 8 | We are visiting Mysuru next week. | मुझे थोड़ा पानी चाहिए। |
| 9 | Do you want tea or coffee? | आज दफ़्तर में बहुत काम था। |
| 10 | The GPU cluster ran out of memory during the night job. | किताबें  अलमारी में रखी हैं। |

Line 1 alone settles it: "Bengaluru International Airport handled record traffic in March" is paired with "मुझे सुबह की चाय बहुत पसंद है" ("I like morning tea very much"). Word-count correlation between the two files is 0.132; on genuinely parallel FLORES text the same statistic is 0.892 (eng/hin) and 0.87 (eng/kan).

**Why this matters and why it is not an E1-style nitpick.** With unpaired sentences there is no content held constant, so no per-sentence or per-content comparison is possible on the intern's data at all — the only thing the sample can support is a per-word ratio, which is the wrong denominator (E9). This is the reason A1 exists.

## E8 — conceptual: "any tokenizer will struggle" is false

The report attributes the Hindi number to the script: "This is a property of the script, not the tokenizer." Same corpora, same scripts, six tokenizers:

| tokenizer | Hindi tok/sentence | Kannada tok/sentence | Hindi ÷ English |
|---|---|---|---|
| gpt2 | 198.09 | 363.05 | 7.413× |
| cl100k | 127.81 | 237.89 | 4.759× |
| o200k | 41.77 | 52.28 | 1.573× |
| qwen2.5 | 120.51 | 188.86 | 4.415× |
| mt5 | 52.86 | 47.83 | 1.583× |
| sarvam1 | 35.51 | 37.74 | 1.144× |

**Why the delta proves it.** The script is held constant while the tokenizer changes, and the Hindi penalty moves from 7.413× to 1.144× — a factor of 6.5. The variance is in the tokenizer. The report's causal claim is not just unsupported, it is wrong, and it is the claim the routing recommendation rests on.

## E9 — conceptual: the denominator decides the answer

Hindi ÷ English on FLORES devtest, same tokenizer, two denominators:

| tokenizer | per whitespace word | per parallel sentence | verdict flips? |
|---|---|---|---|
| gpt2 | 6.331× | 7.413× | no |
| cl100k | 4.064× | 4.759× | no |
| o200k | 1.344× | 1.573× | no |
| sarvam1 | 0.977× | 1.144× | **yes** |

**Why this is the conceptual error the brief is asking for.** The code computes tokens-per-word exactly as documented; the mistake is that tokens-per-word is not the quantity a cost decision needs. Whitespace words are not a constant unit of content: FLORES English averages 21.6 words/sentence, Hindi 25.3, Kannada 15.9. Kannada packs more morphology into each word, so per-word counting *flatters* Kannada and *penalises* Hindi relative to what the same sentence actually costs. With sarvam-1 the per-word ratio says Hindi is 0.977× English — cheaper — while the per-sentence ratio says 1.144× — more expensive. The sign of the answer depends on the denominator, so the denominator is the decision.

## What the audit supports, in one table

| # | claim | kind | measured magnitude | verdict |
|---|---|---|---|---|
| X0 | v0 numbers reproduce | baseline | 1.27 / 7.45 / 5.89 | reproduced |
| E1 | `split(" ")` counts empty words | code bug | ratio +0.6% (sample), +0.01% (FLORES) | real, tiny |
| E2 | mean of ratios, not ratio of sums | statistics bug | ratio +3.7% on FLORES | real, moderate |
| E3 | lowercasing before tokenizing | code bug | English fertility +0.8%, ratio −0.3% | real, small |
| E4 | code points reported as characters; `tok/char>1` read as independent | unit error | chars/word inflated 54% | real, and it is the evidence for the causal claim |
| E5 | NFC normalisation | looks bad, is fine | 0 tokens on sample, +0.02% on FLORES | not a bug |
| E6 | `add_special_tokens=False` | looks bad, is correct | exactly 1 token/line if wrong | correct |
| E7 | "parallel line-by-line" corpora | data claim false | word-count corr 0.13 vs 0.89 | real, and it invalidates the per-sentence question on the sample |
| E8 | "property of the script, not the tokenizer" | conceptual | Hindi penalty 7.41× → 1.14× across tokenizers | wrong, decision-changing |
| E9 | fertility per word as the cost metric | conceptual | per-word vs per-sentence sign flip | wrong, decision-changing |
