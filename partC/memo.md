# Casual conversational Indic: which path, and how we would know

What this memo does: picks a path for this launch and says how we would know if it works. It does not claim the path is proven; the numbers below are assumptions, stated so they can be argued with.

Assumptions (numbered, with the decision each drives):

1. The main model is 7-8B dense on one A100-80GB, so LoRA SFT fits and full fine-tuning does not. Drives: (a) can only be LoRA.
2. "Casual" means a native speaker's texting register: contractions, code-mixed English where normal, shorter clauses, no honorific stacking. Drives: what the reviewer scores.
3. The reviewer takes about 3 minutes per item. Drives: 30 reviewer-hours is roughly 600 judgments; at 6 minutes it is 300 and the plan does not fit.
4. No external API budget, so synthetic data comes from the model itself and any judge is the same model. Drives: nothing from (a) can be trusted without review.
5. Indic tokens cost 1.1 to 2.0x English with an Indic-capable tokenizer. Drives: a second generation pass multiplies a cost already worse than English.

Arithmetic:

- Reviewer: 10h a week for 3 weeks is 30 hours, about 600 judged items, Hindi and Kannada only.
- SFT data: 2k to 10k pairs per language, 12k to 60k across six. 600 judgments covers 1 to 5 percent of even the smallest set, so (a) ships unvalidated in four languages.
- Rewriter: about 2x output tokens plus a forward pass on the same GPU, near 3x English effective cost.
- Calendar: two weeks of GPU inside a three-week launch review means training must be frozen by day 10.

Recommendation: option (c), prompt engineering. Style guide plus three few-shot examples per language behind a per-language flag. Hindi and Kannada on at launch; Tamil, Telugu, Bengali and Marathi stay formal until reviewed. The reviewer's 30 hours go into a blind gold eval.

Why this one: reversible, reviewable in the time we have, and it produces the measurement any later fine-tune would need - it fails cheaply.

Success metric, provisional: blind A/B against current output, 150 items per language - 80% or more rated 4-5 on naturalness, 95% or more meaning-preserved, no more than 10% regression on formal-use cases. The 80% is a placeholder: the day-1 baseline sets it.

Kill criterion: by day 10, if naturalness is below 60% after two prompt iterations, or meaning-preserved below 90%, drop (c) and train the 1B rewriter on the pairs already judged. That leaves 11 days to train and review.

Day-1 experiment: 60 real production prompts, 40 general and 20 formal-use, across 6 languages and 3 prompt variants; 40 Hindi and 40 Kannada replies judged blind in random order. Output: a 3x2 table of naturalness and meaning-preserved rates, plus what casual is still missing.

One caveat to own: if the model has no casual Tamil or Telugu register, prompt engineering cannot create one and our eval would not catch it; keeping four languages formal at launch is a product decision to own.
