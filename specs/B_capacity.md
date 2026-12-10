# B — Capacity reconciliation (spec)

Normative for `partB/`. Inputs: `starter_kit/bench/model_spec.md`,
`starter_kit/bench/bench_log.csv`. Implementation: `partB/capacity.py`.

## Constants (from the spec, not assumed)

| name | value | source |
|---|---|---|
| layers | 28 | model table |
| kv heads (GQA) | 8 | model table |
| head dim | 128 | model table |
| kv element size | 2 B (fp16) | model table |
| params | 4.2 B | model table |
| weight element size | 2 B (fp16) | model table |
| GPU memory | 24 GB | hardware table |
| gpu_memory_utilization | 0.92 | hardware table |
| max_model_len | 4096 | hardware table |
| non-KV overhead | 1.6 GB | hardware table (an assumption the spec states) |

## B1 — arithmetic

```
kv_bytes_per_token = 2 (K and V) × layers × kv_heads × head_dim × 2 B
                   = 2 × 28 × 8 × 128 × 2 = 114,688 B = 112 KiB
engine_budget      = 24 GB × 0.92
kv_budget          = engine_budget − weights − overhead
weights            = 4.2e9 × 2 B
per_4096_seq       = 4096 × kv_bytes_per_token
max_seqs           = floor(kv_budget / per_4096_seq)
```

**Unit choice must be stated and justified.** GB is read as 10^9 B (not 2^30):
that reading is the one that reproduces the logged `kv_cache_util` (see below).
Both readings are computed; the GiB reading is reported as an alternative with
the batch it would predict, so the choice is auditable rather than hidden.

**Prediction check.** For every log row compute
`predicted_kv_util = num_requests × (prompt_len + gen_len) × kv_bytes_per_token / kv_budget`
and compare to the logged `kv_cache_util`.

Acceptance: predicted util matches logged util to ±0.01 on every row that does
not preempt; predicted util > 1 exactly on the rows that do preempt.

## B2 — anomaly and mechanism

- Identify the anomaly from the data: reported throughput peaks at the row where
  `kv_cache_util` first approaches 1, then falls while batch keeps rising, and
  `preempted_seqs` becomes non-zero.
- Mechanism must be argued from named rows and columns, including at least:
  wall clock growth, `preempted_seqs`, `kv_cache_util`, `ttft_ms_p50`,
  `e2e_ms_p95`, `itl_ms_p50`.
- One proposed change, with a predicted quantitative effect computed from the
  log (not asserted): cap concurrency at the B1 capacity and predict wall clock
  for the batch-48 workload as `ceil(48 / cap) × wall_clock(cap row)`.

Acceptance: the predicted effect is arithmetic on logged numbers and the
assumption behind it is stated (waves are independent; no warm-up effects).

## B3 — the misread column

- Establish the identity empirically:
  `reported_tok_s == num_requests × (prompt_len + gen_len) / wall_clock_s` on all
  rows, with max absolute error reported.
- Goodput of the batch-24 long-prompt row, two independent derivations:
  1. `num_requests × gen_len / wall_clock_s`
  2. `num_requests × (1000 / itl_ms_p50)`
- Explain why they differ (1 includes prefill and queueing; 2 is decode-only) and
  say which one belongs in a capacity plan.
- State what the report should have said, including the sign of the error.

## B4 — confirming counter

One counter, the value expected, and why that value confirms the mechanism.

## Honesty requirements

- No number typed into `answers.md` that `capacity.py` does not print.
- Where the log is internally inconsistent with a model (e.g. `itl_p50` staying
  flat above capacity), say so instead of smoothing it over.
