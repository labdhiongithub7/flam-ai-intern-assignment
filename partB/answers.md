# Part B — Capacity reconciliation

All numbers below are printed by `capacity.py` (`python capacity.py`), which writes
`results/capacity_results.json`. Inputs are `starter_kit/bench/model_spec.md` and
`starter_kit/bench/bench_log.csv`, unmodified.

## B1 — KV-cache bytes per token, and how many 4096-token sequences fit

**Per token, from the spec alone:**

```
kv_bytes_per_token = 2 (K and V) × layers × kv_heads × head_dim × bytes_per_elem
                   = 2 × 28 × 8 × 128 × 2 B
                   = 114,688 B = 112 KiB
```

The GQA factor is the trap: it is `kv_heads` (8), not `q_heads` (24). Using 24
would give 344,064 B and under-predict capacity by 3×.

**How many concurrent 4096-token sequences:**

```
engine_budget = 24 GB × 0.92                        = 22.08 GB
weights       = 4.2e9 params × 2 B (fp16)           =  8.40 GB
overhead      = spec's stated assumption            =  1.60 GB
kv_budget     = 22.08 − 8.40 − 1.60                 = 12.08 GB
per 4096-token seq = 4096 × 114,688 B               =  0.4698 GB
max_seqs      = floor(12.08 / 0.4698)               = 25.72 → 25 sequences
```

**Unit check, because this is where a prediction can silently go wrong.** Reading
"24 GB" as 24 × 2^30 bytes gives a 13.59 GB KV budget and 28 sequences. Reading it
as 24 × 10^9 bytes gives 25. The log decides: at batch 24 × 4096 tokens the logged
`kv_cache_util` is 0.93, and 24 × 0.4698 / 12.08 = 0.933 under the decimal reading,
versus 0.82 under the GiB reading. So the spec's numbers are decimal GB, and the
prediction is 25 sequences.

**Check against the log** — predicted util is
`num_requests × (prompt_len + gen_len) × 114,688 / kv_budget`:

| batch | prompt | predicted kv_util | logged kv_util | preempted_seqs |
|---|---|---|---|---|
| 4 | 3584 | 0.156 | 0.16 | 0 |
| 8 | 3584 | 0.311 | 0.31 | 0 |
| 16 | 3584 | 0.622 | 0.62 | 0 |
| 24 | 3584 | 0.933 | 0.93 | 0 |
| 32 | 3584 | 1.244 | 0.97 | 7 |
| 48 | 3584 | 1.867 | 0.97 | 23 |

Every row that fits matches to ±0.01, and the two rows that exceed the budget are
exactly the two rows with preemptions, with util pinned at 0.97. The arithmetic
from the spec predicts the log's behaviour, including where it breaks.

## B2 — the throughput anomaly in the long-context sweep

**The anomaly.** Reported throughput rises monotonically with batch until the
prompt-3584 sweep reaches batch 24 (1607.4 tok/s), then *falls* at batch 32
(1384.0) and again at batch 48 (1298.5) while the batch size keeps rising. The
short-prompt sweep never does this: it rises to 2267.3 at batch 64 with
`kv_cache_util` 0.47 and zero preemptions. So the break is not "throughput stops
scaling"; it is specific to the sweep that saturates KV memory.

**The mechanism, from the columns.** Batch 24 is the last row that fits
(`kv_cache_util` 0.93, predicted 0.933). At batch 32 the cache is over-subscribed
(predicted 1.24) and the scheduler must evict: `preempted_seqs` goes 0 → 7 → 23,
`kv_cache_util` pins at 0.97, and `wall_clock_s` goes 61.16 → 94.71 → 151.41.
Evicted sequences lose their KV blocks and are recomputed on re-admission, so the
same prefill work is paid more than once — at batch 48, 23 sequences × 3584 prompt
tokens = 82,432 extra prompt tokens to recompute, against 172,032 tokens of useful
prefill, i.e. ~48% extra prefill.

The tell that this is queueing, not slow decode: `itl_ms_p50` stays at ~100 ms at
batches 32 and 48, essentially the same as batch 24's 96.07 ms. If 48 sequences
really decoded concurrently at 100 ms/token, that row would deliver ~480 tok/s of
generation; it delivers 162.3 (`goodput_wc`). The time is going into preemption and
recompute, not into decoding, which is why per-token latency looks healthy while
`e2e_ms_p95` explodes from 69.2 s to 105.4 s and `ttft_ms_p50` from 500 ms to
955 ms.

**Proposed change, with predicted effect.** Cap concurrency at the B1 capacity
(`max_num_seqs = 25`, or equivalently `max_num_seqs = 24` to match a measured
batch). A batch-48 workload then runs as `ceil(48 / 24) = 2` waves of the batch-24
row: predicted wall clock 2 × 61.16 = 122.3 s instead of 151.4 s. Goodput rises
from 162.3 to 200.9 gen tok/s (+23.8%), and `e2e_ms_p95` returns to roughly the
batch-24 figure instead of 105 s. Assumption stated: waves are independent and
there is no warm-up effect — if the second wave benefits from a warm cache the gain
is larger, not smaller.

## B3 — the misread column

**The identity.** `reported_tok_s == num_requests × (prompt_len + gen_len) /
wall_clock_s` holds on all 13 rows with a maximum absolute error of 0.19
(`results/capacity_results.json` → `B3_reported_tok_s_identity`). The harness
counts **prompt tokens as throughput**.

That single fact produces both of the report's conclusions:

- "Longer prompts give better throughput": the long-prompt row counts 3584
  prompt tokens per request as if they were generated. Prompt tokens are prefill —
  processed in parallel across the sequence — so adding them inflates the counter
  without adding decode work. On generation tokens only, batch 16 gives 294.5
  tok/s at prompt 512 and 163.9 tok/s at prompt 3584: **longer prompts are worse
  per unit of useful work**, the opposite of the report's conclusion.
- "Batch 48 gives ~3200 tok/s": that is a linear extrapolation of an inflated
  counter, past the point where the log shows throughput *falling*.

**Honest goodput of the batch-24 long-prompt row, two ways:**

1. From wall clock: `num_requests × gen_len / wall_clock_s` = 24 × 512 / 61.16 =
   **200.9 gen tok/s**. This includes prefill and queueing, so it is the number a
   capacity plan should use.
2. From inter-token latency: `num_requests × (1000 / itl_ms_p50)` = 24 × (1000 /
   96.07) = **249.8 gen tok/s**. This is decode-only and excludes prefill, so it is
   an upper bound on steady-state decode.

The two agree to within 24%, and the gap is exactly the prefill time that method 2
omits — which is the same reason the reported counter overstates: it charges
prefill as if it were free output.

**What the report should have said.** "At prompt 3584 the deployment delivers about
200 generated tok/s at batch 24, which is its capacity limit; beyond 24 concurrent
sequences KV memory is oversubscribed and throughput *falls* (162 tok/s at batch
48). The goodput-optimal operating point is at the capacity boundary, not at the
largest batch. Prompt length does not improve throughput; it reduces it per
generated token."

The error is not a rounding issue: 3200 vs 162 is a factor of ~20 on the metric that
matters, and the direction of the prompt-length conclusion is inverted.

## B4 — the one counter that confirms the B2 mechanism

**`vllm:num_preemptions_total` (its per-second rate), read next to
`vllm:gpu_cache_usage_perc`.** Expected: at batch ≥ 32 the preemption rate is
non-zero and scales with over-subscription — roughly 7/32 ≈ 0.22 preemptions per
request at batch 32 and 23/48 ≈ 0.48 at batch 48, so ~0.5 preemptions per request at
the highest batch — while `gpu_cache_usage_perc` sits pinned at ~0.97 and stops
rising. If instead the cache util stays below ~0.9 with no preemptions and
throughput still falls, the mechanism is not KV pressure (it would be, e.g.,
scheduler or memory-bandwidth contention) and the B2 explanation is wrong. That is
the value that discriminates between the explanation and its alternatives: a
preemption rate that rises exactly where the anomaly starts, with cache utilisation
already saturated.
