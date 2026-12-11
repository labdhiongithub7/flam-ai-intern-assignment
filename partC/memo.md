# Casual conversational Indic: which path, and how we would know

What this memo does: picks a path for this launch and says how we would know if it works. It does not claim the path is proven - the numbers below are assumptions stated in advance, so they can be argued with.

Assumptions, numbered, with the decision each drives:

1. The main model is 7-8B dense on one A100-80GB, so LoRA SFT fits and full fine-tuning does not. Drives: (a) can only be LoRA.
2. "Casual" means a native speaker's texting register: contractions, code-mixed English where normal, shorter clauses, no textbook honorific stacking. Drives: what the reviewer scores.
3. The reviewer takes about 3 minutes per item. Drives: 30 reviewer-hours is roughly 600 judgments; at 6 minutes it is 300 and the plan does not fit.
4. No external API budget: synthetic data comes from the model itself and any judge is the same model. Drives: nothing from (a) can be trusted without review.
5. Indic tokens cost 1.1 to 2.0x English with an Indic-capable tokenizer. Drives: a second generation pass multiplies a cost already worse than English.

Arithmetic, from those assumptions:

- Reviewer capacity: 10h a week for 3 weeks is 30 hours, about 600 judged items, for Hindi and Kannada only.
- SFT data: 2k to 10k pairs per language, so six languages is 12k to 60k. 600 judgments covers 1 to 5 percent of even the smallest viable set, so (a) would ship on unvalidated synthetic data in four of six languages.
- Rewriter: regenerating every reply is about 2x output tokens plus a forward pass on the same GPU, near 3x English effective cost.
- Calendar: two weeks of GPU inside a three-week launch review means training must be frozen by day 10.

Recommendation: option (c), prompt engineering. A style guide plus three few-shot examples per language behind a per-language flag. Hindi and Kannada on at launch; Tamil, Telugu, Bengali and Marathi stay formal until someone can review them. The reviewer's 30 hours go into a blind gold eval, not into spot-checking synthetic pairs.

Why this one: it is reversible, reviewable in the time we have, and produces the measurement any later fine-tune would need - it fails cheaply rather than expensively.

Success metric, provisional: blind A/B against current output, 150 items per language - at least 80% rated 4-5 on naturalness, at least 95% meaning-preserved, no more than 10% regression on formal-use cases such as support and billing. The 80% is a placeholder: the day-1 baseline sets it.

Kill criterion: by day 10, if naturalness is below 60% after two prompt iterations, or meaning-preserved below 90%, drop (c) and train the 1B rewriter on the pairs already judged. Day 10 leaves 11 days to train and review before launch.

Day-1 experiment: 60 real production prompts, 40 general and 20 formal-use, across 6 languages and 3 prompt variants; 40 Hindi and 40 Kannada replies judged blind in random order. Output: a 3x2 table of naturalness and meaning-preserved rates plus the reviewer's list of what casual is still missing. That table becomes the baseline.

One caveat to own: if the model has no casual Tamil or Telugu register to draw on, prompt engineering cannot create one and our own eval would not catch it; keeping four languages formal at launch is a product decision that should be owned explicitly.
