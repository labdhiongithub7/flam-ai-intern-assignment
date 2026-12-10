# NOTEBOOK

Chronological. Hypothesis → experiment → result → what I changed. Dead ends are
kept in, including the ones that cost time. Times are IST, 10 Dec 2026; the work
below is one sitting, and where a step was redone the earlier attempt is still
visible.

---

## 22:54 — Start: read the brief, read the starter kit

Assignment PDF (10 pages) + `starter_kit.zip` (fertility.py, REPORT_v0.md, two
10-line corpora, bench/model_spec.md, bench/bench_log.csv).

What the brief actually grades: an *audit*, with an evidence rule (every claim
needs a measured before/after) and a live defense. It explicitly says a claimed
flaw without measured evidence scores **−5** each. So the plan is not "find bugs";
it is "find bugs, then price each one".

First decision, before touching code: **reproduce the reported numbers first.** If
I cannot reproduce 1.27 / 7.45 / 5.89, everything downstream is noise.

```
python fertility.py --corpus eng=corpus_sample/eng_sample.txt \
                    --corpus hin=corpus_sample/hin_sample.txt --tokenizer gpt2
→ eng 1.27 0.226 | hin 7.45 1.579 | hin is 5.89x the fertility of eng
```

Exact reproduction. Good — that becomes experiment `X0` and every later claim is
measured as a delta from it.

---

## 23:00 — A1: building a real corpus (first dead end)

Wanted FLORES-200. First two URLs guessed at from memory:

- `raw.githubusercontent.com/openlanguagedata/flores/main/flores200_dataset/devtest/eng_Latn.devtest` → **404**
- `raw.githubusercontent.com/facebookresearch/flores/main/...` → **404**

Lesson taken: don't reconstruct paths from memory. Found the actual distribution
Meta/NLLB publishes as a single tarball:
`https://dl.fbaipublicfiles.com/nllb/flores200_dataset.tar.gz` (25.6 MB, 200
languages, devtest 1012 + dev 997 sentences, line-aligned).

Built `partA/corpus/prepare_corpus.py`: six languages (eng, hin, kan, tam, tel,
mal), two splits, strip + drop-empty only, **no NFC and no lowercasing** — because
the v0 script does both and I want to measure those choices, not inherit them.
Assertion in code that every language file in a split has the same line count.

```
[devtest] 1012 sentences   eng 131,966 chars / 132,096 bytes
                           hin 131,058 / 337,073
                           kan 138,040 / 375,380
[dev]     997 sentences    (same shape)
```

Note already: Hindi has 2.6× the bytes of English for the same content. That number
is going to matter in A3, because it is why "per byte" is a bad denominator.

---

## 23:01 — First look at the sample corpora: they are not parallel

The brief says the intern describes the two sample files as "parallel
line-by-line". Checked line 1:

- eng: "Bengaluru International Airport handled record traffic in March."
- hin: "मुझे सुबह की चाय बहुत पसंद है।" = "I like morning tea very much."

Not a translation pair. Measured it instead of asserting it: Pearson correlation of
per-line word counts is **0.132** on the sample, **0.892** on FLORES eng/hin and
**0.870** on eng/kan. That is experiment E7, and it changes the shape of the whole
audit: on the intern's data there is no content held constant, so only a per-word
ratio is even computable — which is the wrong denominator (E9). This is the reason
A1 exists at all, and it is a stronger finding than any of the code nits.

---

## 23:02 — A2: enumerating candidate flaws, then measuring each

Candidates from reading `fertility.py` line by line: `split(" ")` (E1), mean of
per-line ratios (E2), `line.lower()` (E3), `len(line)` as "characters" (E4),
NFC (E5), `add_special_tokens=False` (E6), `random.seed(1337)`, plus two
conceptual claims from REPORT_v0 ("property of the script, not the tokenizer";
"6× serving cost") and the false parallelism claim (E7).

Wrote `audit_experiments.py` so each experiment changes exactly one thing and
prints before/after. Results, in the order they surprised me:

**E1** `split(" ")`: on the sample, fertility 1.265 → 1.283 (eng) and 7.448 →
7.598 (hin); ratio 5.888 → 5.922 (+0.58%). Small. Then FLORES showed the surprise:
Kannada has **208 lines with double spaces**, and the effect there is **+2.34%**.
So the bug is small in the intern's data and not small in a real corpus. I had
initially written the write-up as "+0.6% on the ratio, +0.01% on FLORES" — that
was true of the *ratio* and false of the *per-language* effect, and the renderer
now derives the sentence from the JSON instead of from my memory of the numbers.

**E2** mean of ratios vs ratio of sums: FLORES ratio 6.104 → 6.330 (+3.7%). This is
the biggest purely statistical distortion in the script, and it is invisible in the
report because the sample lines are all similar length (the effect on the 10-line
sample is smaller than on 1012 real sentences).

**E3** `lower()`: changes token counts on 469 English FLORES lines and 14 Hindi
ones. English fertility +0.78%, Hindi +0.51%, so the ratio moves −0.3%. Direction
is against the report's own conclusion: lowercasing makes English *worse*
(`NASA` is one token, `nasa` is several), shrinking the gap it is trying to prove.

**E4** `len(line)`: Hindi sample has 290 code points but **188 grapheme clusters**
for the same text. So "characters per word" in the report is inflated by 54%. And
`tok/char = 1.579` is not independent evidence of anything: it is the same token
count over a different denominator. Its actual cause is byte fallback — measured
single-byte token share: gpt2 Hindi **48.3%**, gpt2 Kannada **98.0%**, cl100k Hindi
32.4%, o200k Hindi **5.8%**. Same script, 98% → 5.8% depending on the tokenizer.
That single table kills the report's causal claim before A3 even starts.

**E5** NFC: I expected to report this as a bug (Indic composition is scary). It is
not one. Zero lines change on the sample; on FLORES 102 of 4048 lines change and
the token delta is +0.017%. **Reclassified from "bug" to "looks suspicious, is
fine"** — and the write-up states the narrower claim (harmless for this
measurement on these corpora) rather than the general one.

**E6** `add_special_tokens=False`: also fine, and provably so — turning it on adds
exactly **1.0 token per line** on both HF tokenizers, a per-sequence constant that
does not belong in a per-word ratio.

**E7** the parallelism claim: correlation 0.132 vs 0.892 (above).

**E8/E9** the two conceptual flaws, quantified in A3 below.

---

## 23:03 — A3: corrected analysis, and two spec changes forced by the data

Spec said: report four denominators, nominate per-parallel-sentence as the decision
metric, and argue it. That held. Two things changed:

**Spec change 1 — tokenizer set.** My first pick for "multilingual/Indic-aware" was
mT5. Measured, mT5 gives Hindi **1.58×** English per sentence but is *worse than
o200k* (1.57×) on Hindi and much worse on Kannada (1.43× vs 1.97× — actually better
on Kannada, worse on Tamil). Point is: "multilingual" ≠ "Indic-aware", so I added
**sarvam-1** (68k vocab, Indic-focused). That is what makes the E8 comparison
honest: the best Indic tokenizer in the set vs the worst.

**Spec change 2 — the denominator claim got stronger than expected.** I expected
per-word to *understate* the penalty. It can **invert** it: sarvam-1 gives Hindi
**0.977×** English per word (Hindi looks cheaper) and **1.144×** per sentence (Hindi
costs more). Same corpus, same tokenizer, opposite decision. That turned E9 from
"the denominator matters" into "the denominator is the decision", and it is the
answer to A3's "which single number".

Numbers (FLORES devtest, 1012 sentences, ratio of sums, bootstrap CI 2000):

```
                Hindi            Kannada          Tamil
gpt2     7.41 [7.20,7.64]  13.59 [13.20,13.99]  15.54 [15.09,16.00]
cl100k   4.76 [4.62,4.90]   8.86 [8.60,9.13]    7.64 [7.42,7.87]
o200k    1.57 [1.53,1.62]   1.97 [1.91,2.03]    1.98 [1.92,2.04]
qwen2.5  4.42 [4.29,4.55]   6.92 [6.72,7.13]    6.11 [5.93,6.29]
mt5      1.58 [1.54,1.63]   1.43 [1.39,1.48]    1.26 [1.22,1.30]
sarvam1  1.14 [1.11,1.18]   1.22 [1.18,1.26]    1.16 [1.12,1.20]
```

Dev split (997 sentences) reproduces every cell within 0.03.

**Dead end inside this step:** the bootstrap was written in pure Python and the
first full run hit the 120 s timeout. Rewrote with numpy index sampling; 25 s for
6 tokenizers × 6 languages × 2 splits.

**Second bug, caught by an internal inconsistency:** the first table printed mT5
Hindi as **1.98×** while its own CI read **[1.54, 1.63]** — a point estimate outside
its own interval. Cause: the per-sentence multiplier divided by `rows[0]`, which is
gpt2's English row, not the current tokenizer's. Only gpt2 (the first tokenizer) was
right. Fixed to divide by each tokenizer's own English row; the numbers above are
post-fix. Worth keeping in the notebook because it is exactly the kind of error the
defense will look for, and because the CI caught it — that is the argument for
computing CIs at all.

---

## 23:03 — A4 memo

Wrote from `ratios.json` only. The load-bearing sentence: the penalty is a property
of the tokenizer (1.14× to 7.41× on identical text), so "budget 6× for Hindi" is a
budget for running an English tokenizer on Devanagari. Biggest caveat stated up
front: FLORES is input-only Wikipedia/news, so the multipliers are an input-side
floor, not a billing forecast — output tokens are where a chat product actually
pays.

---

## 23:03 — B: the arithmetic, and one unit decision that had to be justified

B1 by hand: `2 × 28 × 8 × 128 × 2 = 114,688 B` per token. The trap is using
`q_heads` (24) instead of `kv_heads` (8); that would give 344,064 B and 3× the
concurrency error.

Budget: `24 × 0.92 = 22.08`, `− 8.4` (weights) `− 1.6` (overhead) `= 12.08 GB`;
per sequence `4096 × 114,688 = 0.4698 GB`; `12.08 / 0.4698 = 25.72 → 25`.

**Surprise / spec change:** reading "24 GB" as GiB gives 28 sequences, and the log
rejects it — logged util at batch 24 is 0.93, and 24 × 0.4698 / 13.59 = 0.82. Under
decimal GB it is 0.933. So the spec's numbers are decimal, and the notebook records
that the unit reading was *chosen because it reproduces the log*, not assumed.

Then the check that made the whole part work: predicted util matches logged util to
±0.01 on all four rows that fit, and predicts **>1** exactly on the two rows with
preemptions (1.244 at batch 32 with 7 preempted, 1.867 at batch 48 with 23).

B3: `reported_tok_s = num_requests × (prompt_len + gen_len) / wall_clock_s` holds on
all 13 rows (max abs error 0.19). So the counter charges prompt tokens as
throughput. Batch-24 long-prompt goodput: **200.9 tok/s** by wall clock, **249.8**
by ITL (24 × 1000/96.07). The 24% gap is the prefill that the ITL route excludes —
which is the same distortion the report fell for.

**Small dead end:** `capacity.py` first crashed with `IndexError` when computing the
cap proposal, because the cap is 25 and the log has no batch-25 row. Fixed to use
the largest measured batch at or below the cap (24) and to say so in the output.

---

## 23:09 — C: the memo, and the constraint that decides it

First instinct was (a) SFT, because it is the "real" answer. The arithmetic kills
it for this launch: 30 reviewer-hours at 3 min/item = **600 judged items**, against
a minimum viable synthetic set of 12k–60k pairs for six languages. SFT would ship on
unvalidated data in four of six languages, because the reviewer speaks Hindi and
Kannada only. Same objection applies to a rewriter (b), plus it doubles Indic output
tokens and adds a forward pass on the same A100.

So the recommendation is (c) with a specific allocation of the 30 hours: build a
blind 300-item gold eval (Hindi + Kannada) and keep the four unreviewable languages
on the formal prompt behind a flag until someone can review them. Kill criterion is
dated day 10 so the fallback has 11 days.

---

## 23:10 — Where the work stands

Committed in phases: specs → partA code → partA results/memo → partB → partC.
Still to write: this notebook's tail (publishing), `AI_USAGE.md`, `README.md`,
`DEFENSE_PREP.md`, and the repo publication itself.

---

## 23:13 — Looked at the figures instead of trusting them

The second figure (multiplier vs English, by tokenizer and denominator) had twelve
series and a three-column legend inside the axes. Looking at the rendered PNG: the
legend sat on top of the tallest bar (gpt2 Malayalam, 22.2× per word), and the bar
was clipped by the y-limit. The numbers were right and the chart was unreadable —
the kind of thing that only shows up if you look.

Fixed: two panels sharing a y-axis (per sentence | per word), one legend outside
the axes, y-limit set to the data. Re-rendered and looked again.

## 23:14 — End-to-end reproducibility check

Ran `bash run_all.sh` from a clean tree: corpus build (cached tarball), audit,
corrected analysis, render, capacity. 33 s, exit 0, and `git status` clean
afterwards — every committed result file reproduces byte-identically from the
scripts. That is also the honest answer to the defense drill "run it again for
me": the pipeline is deterministic (fixed bootstrap seed, fixed corpus).

## 23:15 — Publishing

Repo created: `labdhiongithub7/flam-ai-intern-assignment` (public). Push is not
possible from this environment: GitHub requires sudo-mode identity confirmation to
add an SSH key or token, and the code goes to a college inbox that is not connected
here. The commits are staged locally and ready; the push is the only remaining step,
and it is recorded as such rather than described as done.
