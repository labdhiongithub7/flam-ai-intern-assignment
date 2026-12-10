#!/usr/bin/env python3
"""
capacity.py -- Part B. KV-cache capacity arithmetic and reconciliation against
bench_log.csv. Every number in partB/answers.md is printed by this script.

Run:
    python capacity.py --spec ../starter_kit/bench/model_spec.md \
                       --log ../starter_kit/bench/bench_log.csv --out results
"""
from __future__ import annotations

import argparse
import csv
import json
import os

# --------------------------------------------------------------------------
# Model + hardware constants, transcribed from bench/model_spec.md
# --------------------------------------------------------------------------
SPEC = {
    "params_b": 4.2,
    "layers": 28,
    "d_model": 3072,
    "q_heads": 24,
    "kv_heads": 8,
    "head_dim": 128,
    "vocab": 128_000,
    "weights_bytes_per_param": 2,   # fp16
    "kv_bytes_per_elem": 2,         # fp16
    "gpu_total_gb": 24.0,           # L4, 24 GB as the spec states it
    "gpu_mem_util": 0.92,
    "max_model_len": 4096,
    "overhead_gb": 1.6,             # activations, CUDA graphs, etc. (spec's assumption)
    "bandwidth_gbs": 300.0,
}


def kv_bytes_per_token(s=SPEC) -> int:
    """K and V, per layer, per KV head, per head dim, fp16."""
    return 2 * s["layers"] * s["kv_heads"] * s["head_dim"] * s["kv_bytes_per_elem"]


def budget_bytes(s=SPEC, decimal_gb=True) -> dict:
    gb = 1e9 if decimal_gb else 1024 ** 3
    total = s["gpu_total_gb"] * gb
    engine = total * s["gpu_mem_util"]
    weights = s["params_b"] * 1e9 * s["weights_bytes_per_param"]
    overhead = s["overhead_gb"] * gb
    kv = engine - weights - overhead
    return {"total": total, "engine": engine, "weights": weights,
            "overhead": overhead, "kv": kv}


def max_seqs(s=SPEC, decimal_gb=True) -> dict:
    b = budget_bytes(s, decimal_gb)
    per_seq = s["max_model_len"] * kv_bytes_per_token(s)
    return {"kv_budget_bytes": b["kv"], "kv_bytes_per_seq": per_seq,
            "exact": b["kv"] / per_seq, "floor": int(b["kv"] // per_seq)}


def read_log(path):
    with open(path, newline="", encoding="utf-8") as f:
        return [{k: (float(v) if k not in ("batch_size", "prompt_len", "gen_len",
                                           "num_requests", "preempted_seqs") else int(v))
                 for k, v in row.items()} for row in csv.DictReader(f)]


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", default=os.path.join(here, "..", "starter_kit", "bench", "model_spec.md"))
    ap.add_argument("--log", default=os.path.join(here, "..", "starter_kit", "bench", "bench_log.csv"))
    ap.add_argument("--out", default=os.path.join(here, "results"))
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    if not os.path.exists(args.log) or not os.path.exists(args.spec):
        print("SKIPPED: the bench inputs are not in this checkout (see starter_kit/README.md).")
        print("Missing:", args.log if not os.path.exists(args.log) else args.spec)
        return

    R = {}
    kvpt = kv_bytes_per_token()
    R["B1_kv_bytes_per_token"] = {
        "formula": "2 (K,V) * layers * kv_heads * head_dim * bytes_per_elem",
        "arithmetic": f"2 * {SPEC['layers']} * {SPEC['kv_heads']} * {SPEC['head_dim']} * {SPEC['kv_bytes_per_elem']}",
        "bytes": kvpt, "kib": round(kvpt / 1024, 1),
    }

    b = budget_bytes()
    m = max_seqs()
    m_gib = max_seqs(decimal_gb=False)
    R["B1_budget"] = {
        "engine_budget_gb": round(b["engine"] / 1e9, 2),
        "weights_gb": round(b["weights"] / 1e9, 2),
        "overhead_gb": SPEC["overhead_gb"],
        "kv_budget_gb": round(b["kv"] / 1e9, 2),
        "kv_bytes_per_4096_seq": m["kv_bytes_per_seq"],
        "exact_concurrent_4096_seqs": round(m["exact"], 2),
        "max_concurrent_4096_seqs": m["floor"],
        "alt_gib_budget_max_seqs": m_gib["floor"],
        "alt_gib_exact": round(m_gib["exact"], 2),
    }

    log = read_log(args.log)

    # --- verify what reported_tok_s actually counts -------------------------
    checks = []
    for r in log:
        implied = r["num_requests"] * (r["prompt_len"] + r["gen_len"]) / r["wall_clock_s"]
        checks.append({
            "batch": r["batch_size"], "prompt": r["prompt_len"], "gen": r["gen_len"],
            "reported_tok_s": r["reported_tok_s"],
            "num_req_x_prompt_plus_gen_over_wall": round(implied, 1),
            "abs_err": round(abs(implied - r["reported_tok_s"]), 2),
            "goodput_gen_tok_s": round(r["num_requests"] * r["gen_len"] / r["wall_clock_s"], 1),
            "goodput_from_itl_tok_s": round(r["num_requests"] * 1000.0 / r["itl_ms_p50"], 1),
            "kv_tokens": r["num_requests"] * (r["prompt_len"] + r["gen_len"]),
            "predicted_kv_util": round(r["num_requests"] * (r["prompt_len"] + r["gen_len"])
                                       * kvpt / b["kv"], 3),
            "logged_kv_util": r["kv_cache_util"],
            "preempted": r["preempted_seqs"],
        })
    R["B3_reported_tok_s_identity"] = {
        "claim": "reported_tok_s == num_requests * (prompt_len + gen_len) / wall_clock_s",
        "max_abs_error": max(c["abs_err"] for c in checks),
        "rows": len(checks),
        "holds": max(c["abs_err"] for c in checks) < 0.5,
    }
    R["B1_prediction_vs_log"] = [
        {"batch": c["batch"], "prompt": c["prompt"], "predicted_kv_util": c["predicted_kv_util"],
         "logged_kv_util": c["logged_kv_util"], "preempted": c["preempted"]}
        for c in checks if c["prompt"] == 3584
    ]
    R["B3_goodput_table"] = [
        {"batch": c["batch"], "prompt": c["prompt"], "gen": c["gen"],
         "reported_tok_s": c["reported_tok_s"],
         "goodput_wall_clock": c["goodput_gen_tok_s"],
         "goodput_decode_only": c["goodput_from_itl_tok_s"]}
        for c in checks
    ]

    # --- B2: what a batch cap would buy ------------------------------------
    long = [r for r in log if r["prompt_len"] == 3584]
    peak = max(long, key=lambda r: r["reported_tok_s"])
    last = [r for r in long if r["batch_size"] == 48][0]
    cap = m["floor"]
    # the log has no batch-25 row; use the largest measured batch at or below the cap
    measured_cap = max(r["batch_size"] for r in long if r["batch_size"] <= cap)
    waves = -(-last["num_requests"] // measured_cap)          # ceil
    predicted_wall = waves * [r for r in long if r["batch_size"] == measured_cap][0]["wall_clock_s"]
    R["B2"] = {
        "peak_row": {"batch": peak["batch_size"], "reported_tok_s": peak["reported_tok_s"],
                     "goodput": round(peak["num_requests"] * peak["gen_len"] / peak["wall_clock_s"], 1)},
        "last_row": {"batch": last["batch_size"], "reported_tok_s": last["reported_tok_s"],
                     "goodput": round(last["num_requests"] * last["gen_len"] / last["wall_clock_s"], 1),
                     "wall_clock_s": last["wall_clock_s"], "preempted": last["preempted_seqs"],
                     "kv_util": last["kv_cache_util"], "e2e_p95_ms": last["e2e_ms_p95"],
                     "ttft_p50_ms": last["ttft_ms_p50"], "itl_p50_ms": last["itl_ms_p50"]},
        "proposal": {"max_num_seqs": cap, "measured_batch_used": measured_cap, "waves_for_48": waves,
                     "predicted_wall_clock_s": round(predicted_wall, 2),
                     "predicted_reported_tok_s": round(last["num_requests"] * (last["prompt_len"] + last["gen_len"]) / predicted_wall, 1),
                     "predicted_goodput": round(last["num_requests"] * last["gen_len"] / predicted_wall, 1),
                     "goodput_gain_pct": round(100 * (last["num_requests"] * last["gen_len"] / predicted_wall)
                                               / (last["num_requests"] * last["gen_len"] / last["wall_clock_s"]) - 100, 1)},
    }

    # --- B3: the batch-24 long-prompt row, two ways -------------------------
    row24 = [r for r in long if r["batch_size"] == 24][0]
    R["B3_batch24_goodput"] = {
        "row": {"batch": 24, "prompt": 3584, "gen": 512, "wall_clock_s": row24["wall_clock_s"],
                "reported_tok_s": row24["reported_tok_s"], "itl_p50_ms": row24["itl_ms_p50"]},
        "way1_wall_clock": round(row24["num_requests"] * row24["gen_len"] / row24["wall_clock_s"], 1),
        "way1_arithmetic": f"{row24['num_requests']} * {row24['gen_len']} / {row24['wall_clock_s']}",
        "way2_from_itl": round(row24["num_requests"] * 1000.0 / row24["itl_ms_p50"], 1),
        "way2_arithmetic": f"{row24['num_requests']} * (1000 / {row24['itl_ms_p50']})",
        "reported": row24["reported_tok_s"],
        "overstatement_factor": round(row24["reported_tok_s"] / (row24["num_requests"] * row24["gen_len"] / row24["wall_clock_s"]), 2),
    }

    with open(os.path.join(args.out, "capacity_results.json"), "w", encoding="utf-8") as f:
        json.dump(R, f, indent=2)

    print(f"KV bytes/token: {kvpt} ({kvpt/1024:.0f} KiB)  [{R['B1_kv_bytes_per_token']['arithmetic']}]")
    print(f"engine {b['engine']/1e9:.2f} GB - weights {b['weights']/1e9:.2f} GB - overhead {SPEC['overhead_gb']} GB "
          f"= KV budget {b['kv']/1e9:.2f} GB")
    print(f"per 4096-token seq: {m['kv_bytes_per_seq']/1e6:.1f} MB -> exact {m['exact']:.2f} -> max {m['floor']} seqs "
          f"(GiB reading would give {m_gib['floor']})")
    print(f"\nreported_tok_s identity holds: {R['B3_reported_tok_s_identity']['holds']} "
          f"(max abs err {R['B3_reported_tok_s_identity']['max_abs_error']})")
    print(f"\n{'batch':>6}{'prompt':>7}{'pred_kv':>9}{'logged_kv':>10}{'preempt':>8}{'reported':>10}{'goodput_wc':>12}{'goodput_itl':>12}")
    for c in checks:
        print(f"{c['batch']:>6}{c['prompt']:>7}{c['predicted_kv_util']:>9.2f}{c['logged_kv_util']:>10.2f}"
              f"{c['preempted']:>8}{c['reported_tok_s']:>10.1f}{c['goodput_gen_tok_s']:>12.1f}{c['goodput_from_itl_tok_s']:>12.1f}")
    print("\nB2:", json.dumps(R["B2"], indent=2))
    print("\nB3 batch24:", json.dumps(R["B3_batch24_goodput"], indent=2))


if __name__ == "__main__":
    main()
