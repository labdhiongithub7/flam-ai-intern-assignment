# 00 — Requirements (transcribed from the brief)

Source: `AI_Intern_Assignment_2026.pdf`, "AI Team Intern Assignment — The Audit".
Everything below is what the grader scores. The rest of `specs/` turns these into
things I can check.

## Framing

- Timebox ~10 focused hours. "We grade thinking-per-hour, not volume."
- Format: take-home + a 30-minute live defense.
- AI tools are allowed and expected, but two rules make that work:
  1. **Evidence rule.** Every claim ("this line is a bug", "this metric is
     misleading") ships with a minimal experiment: the exact command, the
     before/after numbers, one sentence on why the delta proves the claim.
     A claimed flaw without measured evidence scores −5. Confident hallucination
     is punished harder than being wrong.
  2. **Defense.** Numbers get re-derived live, code gets modified live, and
     counterfactuals get asked. "If you can't defend it, don't submit it."
- `AI_USAGE.md` is required: an honest summary of where AI helped and where it
  misled. Fabricated evidence at any point (repo or defense) = automatic fail.

## Deliverables and tree

```
your-submission/
  NOTEBOOK.md      # chronological lab notebook: hypothesis -> experiment ->
                   # result -> revision, including dead ends
  AI_USAGE.md
  partA/           # code, corpus prep scripts, corrected analysis
  partB/           # calculations + written answers
  partC/memo.md
```

## Scoring

| component | pts |
|---|---|
| A1 corpus construction & caveats | 10 |
| A2 script/metric audit (evidence rule) | 20 |
| A3 corrected analysis & denominator reasoning | 12 |
| A4 recommendation memo | 8 |
| B1–B4 capacity reconciliation | 20 |
| C decision memo | 15 |
| Defense | 15 |
| **total** | **100** |

Unverified claimed flaws: −5 each (A2 floor 0). Fabricated evidence: fail.

## Part A requirements (50)

- **A1 (10).** Real multilingual eval set, ≥4 languages incl. English, Hindi and
  two Dravidian languages. Parallel corpora such as FLORES-200 are a fine
  starting point. Must state corpus size, domain, preprocessing, and one
  paragraph on what the corpus *cannot* tell you.
- **A2 (20).** Audit `fertility.py` and the metric. Contains: code bugs; at least
  one *conceptual* problem (the code computes exactly what it says, but that is
  the wrong thing to compute); and at least one thing that looks suspicious but
  is fine. Every flaw: isolate, measure the effect on the reported numbers, state
  direction and magnitude of the distortion.
- **A3 (12).** Recompute the cross-language comparison properly on the A1 corpus
  with ≥2 tokenizers (one multilingual/Indic-aware) and ≥2 denominators (per
  whitespace word, per grapheme cluster, per UTF-8 byte, per parallel sentence).
  Answer: which single number should drive a routing-and-cost decision, and why.
- **A4 (8).** ≤1 page: corrected headline numbers, routing recommendation, the
  biggest caveat, the one production metric that would catch this analysis being
  wrong.

## Part B requirements (20)

From `bench/model_spec.md` + `bench/bench_log.csv`:
- **B1 (7).** From the spec alone: (a) KV-cache bytes per token, exactly;
  (b) approximate max concurrent 4096-token sequences. Show the arithmetic, then
  check the prediction against the log.
- **B2 (6).** The prompt-3584 sweep has a throughput anomaly against naive
  "throughput scales with batch". Identify it, explain the mechanism with
  specific rows and columns, propose one config/deployment change with a
  predicted quantitative effect.
- **B3 (4).** REPORT_v0 §2 concludes longer prompts give better throughput and
  batch 48 gives ~3200 tok/s. Both come from one misread column. What is it, what
  is the honest goodput of the batch-24 long-prompt row (two independent
  derivations), what should the report have said?
- **B4 (3).** One paragraph: which single serving-stack counter confirms the B2
  mechanism, and what value it should show.

## Part C requirements (15)

Scenario: casual/conversational Hindi, Kannada, Tamil, Telugu, Bengali, Marathi
outputs; three paths (a) SFT on synthetic casualized pairs, (b) ≤1B inference-time
rewriter, (c) prompt engineering only. Constraints: one A100-80GB for 2 weeks, one
native reviewer (Hindi + Kannada) 10 h/week, launch review in 3 weeks, no external
API budget.

≤1 page containing, explicitly labelled: assumptions, back-of-envelope arithmetic
(data volume, training or serving cost, reviewer throughput), a success metric
with a numeric threshold, a kill criterion (and by when), and the day-1 experiment.

## Non-negotiable constraints I hold myself to

1. No number in any write-up that a script in this repo does not print.
2. No claim without the command that produced it.
3. Anything I cannot reproduce or explain does not go in.
4. Personal/process content (`AI_USAGE.md` first-person notes, time spent) is
   Labdhi's to write; the repo marks exactly where.
