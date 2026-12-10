# Defense prep

The brief says the 30-minute session is a gate: they will re-derive numbers,
modify code live, and ask counterfactuals. This file is the short list of what has
to be in your head, and what to say when you do not know.

## 1. Derivations you must be able to do on paper, cold

**KV cache per token (B1).**
`2 × layers × kv_heads × head_dim × bytes = 2 × 28 × 8 × 128 × 2 = 114,688 B`.
Say out loud *why* it is 8 and not 24: GQA shares one KV head across three query
heads, so K and V are stored 8 times per layer, not 24.

**Concurrency (B1).**
`24 × 0.92 = 22.08` engine budget; `− 8.4` weights (4.2B × 2 B); `− 1.6` overhead;
`= 12.08 GB`. Per sequence `4096 × 114,688 = 469.8 MB`. `12.08 / 0.4698 = 25.7`,
so 25 sequences. Then the check: `24 × 0.4698 / 12.08 = 0.933` against a logged
0.93 — that is the sentence that proves the model, not the number.

**Goodput of the batch-24 row (B3).**
`24 × 512 / 61.16 = 200.9` tok/s. Second route: `24 × 1000 / 96.07 = 249.8`. The
gap is prefill, which the ITL route excludes. Use 200.9 for capacity planning.

**The misread column.**
`reported_tok_s = num_requests × (prompt_len + gen_len) / wall_clock_s` — verify it
on the batch-1 row in ten seconds: `1 × (512+256) / 10.94 = 70.2`. That is the whole
of Part B's B3.

**The tokenizer number.**
Hindi on FLORES with gpt2: 198.1 tokens/sentence vs 26.7 English = 7.41×. With
sarvam-1: 35.5 vs 31.1 = 1.14×. Same sentences, same script, different tokenizer.

## 2. The counterfactuals they are most likely to ask

| question | the answer, and why |
|---|---|
| "What if you used q_heads instead of kv_heads?" | 344,064 B/token → 8 concurrent sequences. The log shows batch 16 running at util 0.62, which is impossible under that model, so the log itself refutes it. |
| "What if `max_model_len` were 8192?" | Capacity halves to 12 sequences at the same KV budget; the batch-24 row would then be over capacity and would preempt. |
| "What if `gpu_memory_utilization` were 0.85?" | Engine budget 20.4 GB, KV 10.4 GB → 22 sequences. Preemption would start one batch earlier. |
| "What if the tokenizer had a 200k Indic-covered vocab?" | That is o200k: Hindi 1.57×. The penalty collapses. That is the point of E8 — the script is constant, the tokenizer is the variable. |
| "What if your corpus were conversational, not Wikipedia?" | Unmeasured, and say so. Expect the ratios to *widen* for casual Indic (code-mixing, English loanwords in Latin script), but I did not measure it and would not claim a direction without doing so. |
| "Why per-sentence and not per-byte?" | Bytes are a script-encoding artifact: Devanagari is 3 UTF-8 bytes per code point, Latin 1. Per-byte would make English look cheap because of the encoding, not the content. Per-sentence holds content constant. |
| "Why not per grapheme?" | Closer, but orthographic density still varies (Devanagari clusters carry a vowel sign Kannada spells separately). Grapheme is the right second choice, not the first. |
| "Does your recommendation survive output tokens?" | Partly. FLORES is input-only; decoding is per-token serial, so if casual Indic replies run longer, the multiplier rises. The memo says this is the biggest caveat, and the production counter is how you check it. |
| "Is your CI honest?" | No, it is optimistic: it resamples sentences as if independent, but FLORES sentences cluster by document. Treat ±0.05 as a floor on the uncertainty, not a ceiling. |
| "What breaks your Part B story?" | If the preemption counter were zero at batch 32 with cache util below 0.9 and throughput still fell, the mechanism is not KV pressure. That is exactly what B4 names. |
| "Why is the report's throughput conclusion wrong in *direction*?" | On generation tokens only, batch 16 gives 294.5 tok/s at prompt 512 and 163.9 at prompt 3584. Longer prompts are worse per useful token, not better. |

## 3. Which number depends on which assumption

| number | depends on | how much it would move |
|---|---|---|
| 25 concurrent sequences | 24 GB read as decimal GB | GiB reading → 28 |
| 12.08 GB KV budget | 1.6 GB overhead from the spec | ±0.4 GB → ±1 sequence |
| 200.9 tok/s goodput | wall clock is honest | if wall clock excluded queueing, higher |
| 7.41× / 1.14× | tokenizer only | 1.14–15.5× across the set |
| every multiplier | per-sentence denominator | per-word gives 0.98–18.5×, and can invert |
| Part C arithmetic | 3 min/item review, 7–8B model | stated as assumptions A1–A5 in the memo |

## 4. Live-modification drills to practise once

Run these yourself before the call; they are the shape of "add this flag live".

```
python3 partA/corrected_analysis.py --langs eng,hin,kan,tam        # subset of languages
python3 partA/audit_experiments.py --flores-dir partA/corpus/data  # rerun the audit
```

- Add a tokenizer: put a repo id in `common.HF_SPECS` and rerun
  `corrected_analysis.py`. It will appear in every table.
- Change the denominator: `common.n_words_ws` → `common.n_words_naive` and rerun
  `audit_experiments.py`; the E1 row reproduces the v0 behaviour.
- Change a B constant: edit `SPEC` at the top of `partB/capacity.py`
  (`kv_heads`, `gpu_mem_util`, `max_model_len`) and rerun; the predicted-vs-logged
  table will show the model breaking.

## 5. Where to say "I don't know"

- Whether the multipliers hold on real chat traffic (unmeasured — the A4 monitor is
  how you would find out).
- Whether casual Indic outputs are longer than formal ones (unmeasured).
- Anything about the production tokenizer's actual configuration; the report gives
  no evidence of which tokenizer was deployed, and I flagged that rather than
  assuming gpt2 was in production.
- Part C's model-size and review-speed assumptions, which are labelled as
  assumptions and not measured.
