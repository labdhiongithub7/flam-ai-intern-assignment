# Casual conversational Indic: which path, and how we would know

What this memo does and does not do: it picks a path for this launch and says how we would know if it is working. It does not claim the path is proven. The numbers below are assumptions stated in advance, so they can be argued with rather than discovered later.

Assumptions, numbered, with the decision each drives:

1. The main model is 7-8B dense on one A100-80GB, so LoRA SFT fits and full fine-tuning does not. Drives: option (a) can only be LoRA.
2. "Casual" means a native speaker's texting register: contractions, code-mixed English where normal, shorter clauses, no textbook honorific stacking. Drives: what the reviewer scores.
3. The reviewer takes about 3 minutes per item. Drives: 30 reviewer-hours is roughly 600 judgments. If it is 6 minutes, it is 300, and the plan below does not fit.
4. There is no external API budget, so synthetic data comes from the model itself and any automatic judge is the same model. Drives: nothing from (a) can be trusted without human review.
5. Indic tokens cost 1.1 to 2.0x English with an Indic-capable tokenizer. Drives: a second generation pass multiplies a cost that is already worse than English.

Arithmetic, from those assumptions:

- Reviewer capacity: 10h a week for 3 weeks is 30 hours, about 600 judged items, and only for Hindi and Kannada.
- SFT data: style transfer needs roughly 2k to 10k pairs per language, so six languages is 12k to 60k. 600 judgments covers 1 to 5 percent of even the smallest viable set, which means (a) would ship on unvalidated synthetic data in four of six languages.
- Rewriter: regenerating every reply is about 2x output tokens plus a forward pass on the same GPU, landing near 3x English effective cost.
- Calendar: two weeks of GPU inside a three-week launch review means training must be frozen by day 10.

Recommendation: option (c), prompt engineering, for this launch. A style guide plus three few-shot examples per language behind a per-language flag. Hindi and Kannada on at launch. Tamil, Telugu, Bengali and Marathi stay on the formal prompt until someone can review them. The reviewer's 30 hours go into a blind gold eval rather than into spot-checking synthetic pairs.

Why this one: it is reversible, it is reviewable within the time we have, and it produces the measurement that any later fine-tune would need anyway. It is not chosen because I believe it will hit a target. It is chosen because it fails cheaply and visibly.

Success metric, provisional: blind A/B against current output, 150 items per language. Target at least 80% rated 4-5 on naturalness and at least 95% meaning-preserved, with no more than 10% regression on formal-use cases like support, billing and safety. The 80% is a placeholder until the day-1 baseline exists; the baseline sets it, not this memo.

Kill criterion: by day 10, if naturalness is below 60% after two prompt iterations, or meaning-preserved below 90%, drop (c) and train the 1B rewriter on the pairs already judged. Day 10 leaves 11 days to train and review before the launch review.

Day-1 experiment: 60 real production prompts, 40 general and 20 formal-use, across 6 languages and 3 prompt variants, with 40 Hindi and 40 Kannada replies judged blind and in random order. Output is a 3x2 table of naturalness and meaning-preserved rates, plus the reviewer's list of what "casual" is still missing. That table becomes the baseline.

What would change my mind: if the model has no casual Tamil or Telugu register to draw on, prompt engineering cannot create one, and with no reviewer for those languages our own eval would not catch it. Keeping four languages formal at launch is a product decision in technical clothing and should be owned explicitly by someone, not hidden in this memo.
