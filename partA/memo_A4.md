# A4 — Recommendation memo

**To:** whoever is making the routing and capacity call. **Re:** the tokenizer
section of `REPORT_v0.md`. One page.

## Corrected headline numbers

Same 1012 parallel sentences (FLORES-200 devtest), six languages, measured with
the tokenizer actually deployed rather than with gpt2:

| tokenizer | Hindi | Kannada | Tamil | Telugu | Malayalam |
|---|---|---|---|---|---|
| gpt2 (v0's choice) | 7.41× | 13.59× | 15.54× | 12.97× | 15.16× |
| cl100k | 4.76× | 8.86× | 7.64× | 8.29× | 8.94× |
| o200k | 1.57× | 1.97× | 1.98× | 1.93× | 1.96× |
| Qwen2.5 | 4.42× | 6.92× | 6.11× | 7.00× | 7.23× |
| mT5 | 1.58× | 1.43× | 1.26× | 1.41× | 1.35× |
| sarvam-1 | 1.14× | 1.22× | 1.16× | 1.15× | 1.36× |

Multiplier = tokens per parallel sentence ÷ English tokens per parallel sentence.
95% bootstrap CIs are ±0.03–0.07 in every cell (`partA/results/ratios.json`);
the dev split reproduces every value within 0.03 (`replication.json`).

The v0 claim "Hindi is 5.89× worse, budget 6× serving cost" is not a property of
Hindi. It is the cost of running an English-only tokenizer on Devanagari. On the
same text the penalty ranges from 1.14× to 7.41× across tokenizers, and every
Dravidian language in the set is *worse off* than Hindi under gpt2 — up to 15.5×,
a fact the v0 sample could not show because it contained no Dravidian language.

## Routing recommendation

1. **Choose the tokenizer before writing any routing rule.** Routing Indic traffic
   to "a separate Indic model" while the serving tokenizer is gpt2-class keeps the
   7–15× penalty and adds a second stack to operate. Fixing the tokenizer removes
   most of the cost gap on its own.
2. **Budget per language with the per-sentence multiplier of the deployed
   tokenizer**, not one blended number. With an Indic-capable tokenizer the Indic
   set sits at 1.1–2.0× English, and the capacity plan should carry that, not 6×.
3. **If a single tokenizer must serve both English and Indic,** o200k-class
   general vocabularies land at 1.6–2.0× for Indic at no English cost, while an
   Indic-specialised tokenizer reaches 1.1–1.4× for Indic but pays ~17% more
   tokens on English (31.1 vs 26.6 tokens/sentence). That is a traffic-mix
   decision, and it is now quantifiable.
4. **Do not route on fertility as the report defined it.** The v0 per-word metric
   can even invert the ranking: on sarvam-1, per-word says Hindi is 0.98× English
   (cheaper) while per-sentence says 1.14× (more expensive).

## Biggest caveat

FLORES-200 is Wikipedia/news prose, input only. It says nothing about **output**
tokens, and output is where the money goes: decoding is per-token serial, so a
reply that is 1.2× longer in Hindi costs more than 1.2× in wall-clock terms, and
casual conversational Indic may tokenize differently from encyclopedic Indic. The
multipliers above are a floor and an input-side estimate, not a billing forecast.
Second caveat: 1012 sentences resolves a ratio to about ±0.05, which is fine for
"1.2× or 7×" and not fine for distinguishing 1.14× from 1.22×.

## The one production metric that would catch this being wrong

**Tokens per completed request, by language, from the gateway — p50 and p95,
against the English baseline.** If the deployed tokenizer really delivers ~1.2×
for Hindi, that ratio shows up in production within a day of Indic traffic; if it
reads 4× or more, the tokenizer in the path is not the one this analysis measured
(quantisation, a different model build, or a template/pre-tokenised system prompt
dominating the count). Alert on the ratio moving more than 20% from the budgeted
multiplier, per language. It is the cheapest possible check on the whole chain:
one counter, split by one label.

*Numbers: `partA/results/ratios.json`, `partA/results/replication.json`,
`partA/results/A3_analysis.md`. Audit trail: `partA/results/A2_audit.md`.*
