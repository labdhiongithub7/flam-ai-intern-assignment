# AI_USAGE

I used an AI assistant for most of the code in this repo, and for a lot of the first-draft prose. Here is how I worked, and where it was wrong.

How I worked: spec first, code second. Before any code existed I wrote the spec for each part - what had to be measured, which tokenizers were in scope, which denominator holds content constant, what each table had to contain, and what the memo had to decide. The assistant wrote code against that spec. When its output contradicted the spec, or contradicted its own numbers, I rejected it and sent it back. Work went in phases, so each stage was reviewable on its own rather than one dump at the end.

That is also why the flaws below were catchable: almost every one showed up as a number disagreeing with another number, not as code I could not read.

Where it helped: the tokenizer registry, the bootstrap, the plotting, the CSV and JSON plumbing. None of that is the interesting part of the submission.

Where it was wrong, and what caught it:

1. It guessed two download URLs for FLORES from memory. Both 404'd. The real distribution is Meta's NLLB tarball. Nothing was written from the guessed paths, but that is exactly the failure mode the brief punishes.

2. The first corrected table printed mT5's Hindi multiplier as 1.98x while its own 95% CI said [1.54, 1.63], a point estimate outside its own interval. The cause was dividing by the wrong baseline for every tokenizer except the first. I only caught it because the CI and the point estimate disagreed, which is the argument for computing CIs at all.

3. It wrote the split(" ") bug up as +0.01% on FLORES. That was true of the Hindi/English ratio and false for Kannada, where 208 lines are affected and the effect is +2.34%. Every number in the write-ups is now generated from the results file rather than from a summary of it.

4. It read tok/char above 1 as a double-counting bug. It is not, it is byte fallback, and the measurement that settled it (98% of gpt2's Kannada tokens are single bytes, against 5.8% under o200k) became the evidence that REPORT_v0's causal claim is backwards.

5. It assumed "multilingual" meant "good for Indic". mT5 is multilingual and sits at 1.58x for Hindi, an Indic-focused tokenizer sits at 1.14x. That assumption is why the tokenizer set is six and not three.

6. It assumed "24 GB" in the model spec. Reading it as GiB predicts 28 concurrent sequences, the log only fits the decimal reading (0.933 against 0.82 at batch 24). I took decimal because the log says so, not because it looked more likely.

7. Its first figure had a legend sitting on top of the tallest bar. The numbers were right and the chart was unreadable.

What I decided: to price every flaw instead of listing them, that per-parallel-sentence is the only denominator that holds content constant, that the tokenizer has to be chosen before any routing rule is written, and the Part C recommendation. The code is mostly the assistant's. Those calls, and the spec it was built against, are mine.
