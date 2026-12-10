# C — Casual conversational Indic: which path, and how we would know

> **Status: placeholder.** Labdhi is writing this herself. Replace this file (and delete this line) before submitting.


## Assumptions

1. The main model is 7–8B dense, served on the one A100-80GB we are given; a LoRA
   SFT of it fits that card, full fine-tuning does not.
2. "Casual" means a native speaker's texting register: contractions, code-mixed
   English loanwords where they are normal, shorter clauses, no textbook
   honorific stacking — not slang that will age in three months.
3. The reviewer's 10 h/week is the only human judgment available, and they speak
   **Hindi and Kannada only**. Tamil, Telugu, Bengali and Marathi have no reviewer
   in this cycle.
4. No external API budget means synthetic data comes from the model itself, and
   any judge is the same model.
5. Indic tokens cost 1.1–2.0× English with an Indic-capable tokenizer
   (`partA/results/ratios.json`), so anything that adds a generation pass to Indic
   traffic multiplies an already-worse number.

## Back-of-envelope arithmetic

- **Reviewer throughput.** 10 h/week × 3 weeks = 30 h. At 3 min per item (read the
  reply, score naturalness, score meaning-preservation, write one note) that is
  **600 judged items total**, for two languages.
- **SFT data volume.** Style transfer needs roughly 2k–10k pairs per language; for
  six languages that is 12k–60k pairs. Generating them is cheap (≈18M output tokens,
  a few GPU-hours). *Validating* them is not: 30 reviewer-hours buys 600 judgments,
  i.e. 1–5% of the smallest viable set. SFT would ship on unvalidated synthetic
  data in four of six languages.
- **Rewriter serving cost.** A ≤1B rewriter regenerates every reply: ~2× output
  tokens for Indic traffic, on the same A100, in the same KV budget. With Indic
  already at ~1.5× English per token, effective Indic cost becomes ~3× English, plus
  a second forward pass of latency on every reply.
- **Calendar.** 2 weeks of GPU inside a 3-week launch review means training must be
  finished and frozen by day 10 for anything to be reviewed before day 21.

## Recommendation

**Path (c), prompt engineering, for this launch — with the reviewer's hours spent
building the measurement, not tuning prose.**

The constraint set, not taste, decides it. Paths (a) and (b) both require
per-language quality judgment that only exists for two of the six languages, and
both spend the GPU window on a pipeline whose output nobody can check in the other
four. Path (c) is reversible per language in a config push, needs no GPU, and its
failure mode — style drift or meaning drift — is visible in a day of blind review.
The 30 reviewer-hours are worth more as a gold eval that all three paths will need
anyway than as a spot-check on synthetic pairs.

Concretely: a per-language style guide plus 3 few-shot examples per language,
shipped behind a per-language flag. Hindi and Kannada on by default at launch.
Tamil, Telugu, Bengali and Marathi **stay on the formal prompt** until a reviewer
exists for them — shipping unvalidated casual register to users who cannot be
sampled is the one outcome worse than sounding formal.

## Success metric and threshold

Blind, randomized A/B against the current output, judged by the reviewer on two
axes (5-point naturalness; meaning preserved yes/no):

- **≥80% of sampled Hindi and Kannada replies rated 4–5 on naturalness**, and
- **≥95% meaning-preserved** (≤5% of items judged as changed meaning), and
- **≤10% regression on the formal-use cases** (support, billing, safety) where
  casual register is wrong.

Gate: 150 items per language (100 general + 50 formal-use), 300 total ≈ 15
reviewer-hours, leaving 15 h for one revision round.

## Kill criterion

**By day 10**, if blind naturalness on Hindi and Kannada is below **60%** after two
prompt iterations, or meaning-preserved is below **90%**, abandon prompt-only and
switch to path (b) with a ≤1B rewriter, trained on the pairs the reviewer has
already judged. Day 10 leaves 11 days to train and review a rewriter before the
launch review; a decision later than that is a decision to launch untested.

Second, harder kill: if by day 10 the model cannot produce casual Hindi *and*
Kannada from the same prompt without code-mixing artifacts the reviewer flags as
wrong-register, the six-language scope is the problem, not the path — cut to the
two reviewable languages and say so.

## Day-1 experiment

One afternoon, no GPU: take 60 real production prompts (40 general, 20 formal-use),
generate each in all six languages under three prompt variants (current; style guide
+ 3 examples; style guide + examples + explicit "no honorific stacking" rule), and
put 40 Hindi and 40 Kannada pairs in front of the reviewer blind, in random order.
Output: a 3×2 table of naturalness and meaning-preserved rates, plus the reviewer's
own list of what "casual" is failing to capture. That table is the baseline every
later number in this memo is measured against, and it is the first thing the
launch review should ask for.
