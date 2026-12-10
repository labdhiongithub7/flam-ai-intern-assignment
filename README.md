# Flam — AI Intern take-home: audit of a tokenizer benchmark and a serving report

An audit of `REPORT_v0.md` and the code behind it, plus the corrected numbers and
the capacity reconciliation it should have been built on. The brief is in
`specs/00_requirements.md`; every number in the write-ups is printed by a script
in this repo.

## What is here

```
specs/            requirements + the specs each part was built against
NOTEBOOK.md       chronological log: hypothesis -> experiment -> result -> revision
AI_USAGE.md       where AI helped and where it was wrong
partA/            tokenizer audit (A1 corpus, A2 audit, A3 corrected analysis, A4 memo)
partB/            KV-cache arithmetic and bench-log reconciliation (B1-B4)
partC/memo.md     decision memo on casual Indic output
```

## Headline results

**The tokenizer claim in REPORT_v0 is a property of the tokenizer, not of Hindi.**
On 1012 parallel FLORES-200 sentences, tokens per parallel sentence against English:

| tokenizer | Hindi | Kannada | Tamil |
|---|---|---|---|
| gpt2 (v0's choice) | 7.41× | 13.59× | 15.54× |
| cl100k | 4.76× | 8.86× | 7.64× |
| o200k | 1.57× | 1.97× | 1.98× |
| sarvam-1 (Indic-focused) | 1.14× | 1.22× | 1.16× |

The v0 report's "5.89×, budget 6×" is the cost of running an English-only
tokenizer on Devanagari. The corrected recommendation is to choose the tokenizer
before writing routing rules, and to budget per language from the deployed
tokenizer's per-sentence multiplier.

**The serving report misreads one column.** `reported_tok_s` counts prompt tokens
as throughput (`num_requests × (prompt_len + gen_len) / wall_clock_s`, verified on
all 13 rows). The honest goodput of the batch-24 long-prompt row is **200.9 gen
tok/s** by wall clock (249.8 decode-only by ITL), not 1607; and batch 48 does not
deliver ~3200 tok/s, it delivers **162.3** because concurrency exceeds KV capacity.
KV arithmetic from the model spec alone predicts the capacity limit (25 concurrent
4096-token sequences) and reproduces the logged `kv_cache_util` to ±0.01.

## Reproduce

```
pip install -r requirements.txt
bash run_all.sh
```

`starter_kit/` is not included (it ships with the assignment); drop the four input
files in `starter_kit/` with the layout in `starter_kit/README.md` first. The
corpus downloads itself from Meta's FLORES-200 tarball and is also committed under
`partA/corpus/data/` so the analysis runs without network.

Individual parts:

```
python3 partA/corpus/prepare_corpus.py   # A1: build the corpus
python3 partA/audit_experiments.py       # A2: one experiment per claimed flaw
python3 partA/corrected_analysis.py      # A3: tokenizers x languages x denominators
python3 partA/render_report.py           # writes partA/results/A2_audit.md, A3_analysis.md
python3 partB/capacity.py                # B1-B3: arithmetic + log reconciliation
```

## What the numbers rest on

- Corpus: FLORES-200 devtest (1012 sentences) for headlines, dev (997) for
  replication, six languages, no normalisation. Input text only — the multipliers
  are an input-side floor, not a billing forecast (see the A4 caveat).
- Tokenizers: `gpt2`, `cl100k_base`, `o200k_base`, `Qwen/Qwen2.5-1.5B`,
  `google/mt5-small`, `sarvamai/sarvam-1`. Vocabularies from 50k to 250k.
- Statistics: ratio of sums, 95% bootstrap CI over sentences (2000 resamples).
