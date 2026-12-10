# A — Corpus, audit and corrected analysis (spec)

Normative for `partA/`. Written before the code; `NOTEBOOK.md` records where
reality forced a change.

## A1 — Corpus

**Input.** `https://dl.fbaipublicfiles.com/nllb/flores200_dataset.tar.gz`
(FLORES-200, line-aligned across 200 languages).

**Build.** `partA/corpus/prepare_corpus.py`.

**Required properties**
- Languages: `eng`, `hin`, `kan`, `tam` minimum (brief: English, Hindi, two
  Dravidian). Also prepared and analysed: `tel`, `mal` — the remaining two major
  Dravidian languages, because "two" is the floor and the routing decision is
  about the Indic set, not two languages.
- Two splits: `devtest` (1012 sentences, headline) and `dev` (997 sentences,
  replication). Same pipeline, different data — the cheapest honest robustness
  check available.
- Line-aligned: every language file in a split has the same sentence count, and
  sentence *i* is the same content in every language. Asserted in code.
- Preprocessing: strip whitespace, drop empty lines. Nothing else. In particular
  no NFC and no lowercasing, so the audit can measure those choices instead of
  inheriting them.
- `manifest.json` records source URL, tarball sha256, per-language sentence /
  char / byte counts, and the preprocessing list.

**Acceptance checks**
- [x] all language files in a split have equal line counts (assert)
- [x] `manifest.json` exists and lists sha256 of the tarball
- [x] data committed to the repo so a reviewer can rerun without network
- [x] A1 write-up states size, domain, preprocessing, and the caveat paragraph

## A2 — Audit

**Unit of evidence.** One experiment per claim, each changing exactly one thing
from the v0 pipeline, reporting the *reported number* before and after.

**Metric definitions (fixed here, used by every experiment)**

| symbol | definition |
|---|---|
| `tokens(s)` | `len(encode(s))`, no special tokens |
| `words_naive(s)` | `len(s.split(" "))` — v0's denominator, empty strings counted |
| `words_ws(s)` | `len(s.split())` — whitespace words |
| `codepoints(s)` | `len(s)` |
| `graphemes(s)` | extended grapheme clusters, UAX #29 (`regex \X`) |
| `bytes(s)` | `len(s.encode("utf-8"))` |
| `fertility` | tokens / words |
| `tok_per_char` | tokens / codepoints (v0's column) |
| `mean_of_ratios` | unweighted mean over lines of per-line tokens/words |
| `ratio_of_sums` | Σtokens / Σwords over the corpus |

**Claim classes to test** (each must end with: measured delta, direction,
magnitude, verdict)
- C1 code: `line.split(" ")` counts empty strings as words.
- C2 statistics: `mean_of_ratios` instead of `ratio_of_sums`.
- C3 code: `line.lower()` before tokenizing.
- C4 units: `len(line)` is code points, reported as "characters"; and
  `tok/char > 1` is read as independent confirmation of `tok/word`.
- C5 data: the sample corpora are described as "parallel line-by-line".
- C6 conceptual: fertility per *word* is the wrong denominator for a cost
  decision — words do not hold content constant across languages.
- C7 conceptual: an English-only tokenizer (gpt2) is used to make a claim about
  what "any tokenizer" will do.
- C8 "looks suspicious, actually fine": candidates are NFC normalisation,
  `add_special_tokens=False`, `random.seed(1337)`. Each gets measured; the one
  with a measured null effect is reported as harmless, with the reason.

**Acceptance checks**
- [x] v0 numbers reproduced exactly before any claim is made (`X0`)
- [x] every claim carries: command, before, after, delta %, direction, verdict
- [x] no claim without a number (checked by reading `results/A2_audit.md`, which
      is generated from `results/audit_results.json`)
- [x] at least one "looks suspicious but fine" item with a measured null

## A3 — Corrected analysis

**Tokenizers** (≥2, ≥1 multilingual/Indic-aware):
`gpt2` (v0's), `cl100k_base`, `o200k_base`, `Qwen2.5-1.5B`, `mt5-small`,
`sarvam-1` (Indic-focused, 68k vocab).

**Denominators** (≥2): per whitespace word, per grapheme cluster, per UTF-8 byte,
per parallel sentence. All four reported; per-parallel-sentence is nominated as
the decision metric and must be *argued*, not asserted.

**Statistics**: ratio of sums; bootstrap 95% CI over sentences (2000 resamples)
for every multiplier vs English; replication on the `dev` split.

**Outputs**: `results/corrected_table.csv`, `results/ratios.json`,
`results/replication.json`, `figures/*.png`, `results/A3_analysis.md` (generated).

**Acceptance checks**
- [x] 6 tokenizers × 6 languages × 4 denominators
- [x] every multiplier carries a CI
- [x] dev-split replication reported next to the devtest number
- [x] the "which single number" answer names one metric and says what it holds
      constant and what it does not

## A4 — Memo

≤1 page. Must contain: corrected headline numbers, routing recommendation,
biggest caveat, the one production metric that would catch this being wrong.
Every number in it must appear in `results/ratios.json` or the replication file.
