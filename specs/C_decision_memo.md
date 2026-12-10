# C — Decision memo (spec)

Normative for `partC/memo.md`. Hard limit: **one page** (~550 words).

## Question

Which of three paths makes the assistant's Hindi, Kannada, Tamil, Telugu, Bengali
and Marathi replies casual instead of textbook:
(a) SFT on synthetic casualized pairs,
(b) a ≤1B inference-time rewriter after the main model,
(c) prompt engineering only.

Constraints: one A100-80GB for 2 weeks; one native-speaker reviewer (Hindi +
Kannada) for 10 h/week; launch review in 3 weeks; no external API budget.

## Required sections, explicitly labelled

1. **Assumptions** — numbered, each with the number it drives. Anything I cannot
   source is flagged as an assumption, not stated as fact.
2. **Back-of-envelope arithmetic** — data volume (pairs needed, tokens, SFT
   compute on one A100), serving cost of a rewriter (added tokens × added
   latency per reply), reviewer throughput (10 h/week × 3 weeks against the
   review load implied by (1)). All arithmetic shown as a formula with numbers,
   not a conclusion.
3. **Recommendation** — one path, with the reason it wins on this constraint set.
4. **Success metric with a numeric threshold** — a metric a reviewer can apply,
   plus the threshold that counts as success by the launch review.
5. **Kill criterion** — the observation that abandons the path, and the date by
   which it would be observed. Must be an observation, not a feeling.
6. **Day-1 experiment** — the smallest thing that produces evidence for or
   against the path within days, on the actual constraints.

## Grading notes taken from the brief

- "There is no single right answer; there are many wrong ways to reason."
  So: label assumptions, show arithmetic, make the kill criterion falsifiable.
- The reviewer speaks Hindi and Kannada only — a plan that needs Bengali review
  is not a plan. This must be visible in the arithmetic.
- No external API budget rules out using a hosted model as the rewriter; an open
  ≤1B model on the same A100 competes with the main model for the GPU, which is a
  serving-arithmetic consequence worth stating.

## Acceptance checks

- [ ] ≤1 page
- [ ] every number traceable to an assumption or a stated formula
- [ ] kill criterion has a date and an observable
- [ ] reviewer-capacity arithmetic uses 10 h/week and only Hindi + Kannada
