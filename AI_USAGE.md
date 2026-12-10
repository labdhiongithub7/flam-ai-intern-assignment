# AI_USAGE

> **Status: placeholder.** Labdhi is writing this herself. Replace this file (and delete this line) before submitting.


Required by the brief: where AI helped, and where it misled. Written plainly.

> **Labdhi — read this before you submit and change anything that is not accurate
> for you.** It is written to describe the work as it actually happened; if your
> own split of the work differs, say so, because the defense session is where this
> file gets tested.

## Where AI helped

- **Scaffolding and boilerplate.** The tokenizer registry, the bootstrap CI, the
  CSV/JSON writers and the matplotlib figures were written by an AI assistant. I
  reviewed them and they are not the interesting part of the submission.
- **Speed on the boring parts.** Generating the audit harness that runs one
  experiment per candidate flaw, so that "measure it" was cheaper than "guess it".
- **Wording.** The prose in `results/A2_audit.md` and `A3_analysis.md` is generated
  by `render_report.py` from the result JSON, so numbers in the write-up cannot
  drift from the numbers in the results.

## Where it was wrong, or where I had to catch it

These are the entries worth reading, because they are the ones that changed the
submission:

1. **Guessed download URLs.** The first attempt to fetch FLORES-200 used two
   `raw.githubusercontent.com` paths that were reconstructed from memory. Both were
   404. The real distribution is Meta's NLLB tarball. Nothing was written up from
   the guessed paths, but it is the exact failure mode the brief warns about.
2. **A point estimate outside its own confidence interval.** The first corrected
   table printed mT5's Hindi multiplier as 1.98× while its own 95% CI read
   [1.54, 1.63]. Cause: the per-sentence ratio was divided by the wrong baseline
   (gpt2's English row) for every tokenizer except the first. Caught because the CI
   and the point estimate disagreed, then fixed. If the CIs had not been computed,
   that table would have shipped wrong.
3. **Overstated a small bug in one direction.** A first draft of the `split(" ")`
   write-up said the effect was "+0.01% on FLORES" — true of the Hindi/English
   ratio, false for Kannada, which has 208 affected lines and moves +2.34%. The
   fix was to generate that sentence from the results file rather than from memory.
4. **A conceptual misread of my own.** `tok/char > 1` looked like a double-counting
   bug in the script. It is not: it is byte fallback, and the measurement that
   settled it (single-byte token share: 98% of gpt2's Kannada tokens) is now the
   evidence that the report's causal claim is backwards.
5. **A confidently wrong assumption about tokenizers.** "Multilingual" was assumed
   to mean "good for Indic". mT5 is multilingual and lands at 1.58× for Hindi while
   an Indic-focused 68k-vocab tokenizer lands at 1.14×. The tokenizer set was
   widened because of that.
6. **A unit reading that had to be justified, not assumed.** GB vs GiB changes the
   predicted concurrency from 25 to 28 sequences. The decimal reading was adopted
   because it reproduces the logged `kv_cache_util` (0.933 vs 0.82 at batch 24) —
   not because it looked more likely.

## What I would not defend

- The corpus caveat in `partA/memo_A4.md` is the honest limit of Part A: FLORES is
  Wikipedia/news input text. Any production number derived from it is an input-side
  floor.
- `partC/memo.md` rests on assumptions about model size and reviewer speed that are
  stated as assumptions (A1–A5 in that memo) and are not measured. The arithmetic
  is checkable; the inputs to it are guesses, and the memo says which.

## What is mine

The direction of the audit, the choice to price each flaw instead of listing them,
the denominator argument, the routing recommendation, and the Part C decision are
my own judgments. The number-crunching and much of the prose scaffolding are not.
