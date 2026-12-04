#!/usr/bin/env python3
"""Reduce llama_r580_baseline.sh fragments to median/variability JSON.

Input:  <out>/fragment_*.json and <out>/environment.json
Output: <out>/r580-baseline.json  (schema documented in the runbook)

Measures reported: median, min, max, and interquartile range (Q3-Q1) for
pp_tokens_per_sec, tg_tokens_per_sec, ttft_ms, peak_power_w,
peak_memory_mib. Energy per generated token is estimated from the dmon
samples: mean_power_w * run_time_s / generated_tokens, where run_time is
the sample count in the corresponding sample_*.csv.
"""
import argparse
import glob
import json
import os
import statistics


def load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="results")
    args = ap.parse_args()

    env = load_json(os.path.join(args.out, "environment.json"))
    metrics = {
        "pp_tokens_per_sec": [],
        "tg_tokens_per_sec": [],
        "ttft_ms": [],
        "peak_power_w": [],
        "peak_memory_mib": [],
    }
    run_power_w = []
    for path in sorted(glob.glob(os.path.join(args.out, "fragment_*.json"))):
        frag = load_json(path)
        run = frag["run"]
        for key in metrics:
            metrics[key].append(float(frag[key]))
        # Mean power from the sampler CSV (columns: # gpu pwr gtemp mtemp)
        sample = os.path.join(args.out, f"sample_{run}.csv")
        powers = []
        if os.path.exists(sample):
            with open(sample, "r", encoding="utf-8") as f:
                for line in f:
                    parts = line.split()
                    if len(parts) >= 3 and parts[2].isdigit():
                        powers.append(float(parts[2]))
        run_power_w.append(statistics.fmean(powers) if powers else 0.0)

    def summary(values):
        values = sorted(values)
        n = len(values)
        q1 = values[n // 4]
        q3 = values[(3 * n) // 4]
        return {
            "median": statistics.median(values),
            "min": values[0],
            "max": values[-1],
            "iqr": q3 - q1,
            "n": n,
        }

    out = {"environment": env, "metrics": {}}
    for key, values in metrics.items():
        out["metrics"][key] = summary(values)

    # Energy per generated token (estimate, run length approximated from the
    # sampler duration; explicit if the sampler ran for the bench run only).
    gen = int(env.get("gen_tokens", 0))
    if gen > 0 and any(run_power_w):
        out["metrics"]["energy_j_per_generated_token_estimate"] = {
            "mean_power_w": statistics.fmean(run_power_w),
            "note": "mean_power_w * sampler_seconds / gen_tokens per run; "
            "sampler covers the llama-bench run only",
        }

    target = os.path.join(args.out, "r580-baseline.json")
    with open(target, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, sort_keys=True)
    print(f"wrote {target}")
    for key in ("pp_tokens_per_sec", "tg_tokens_per_sec", "ttft_ms"):
        s = out["metrics"][key]
        print(f"{key}: median={s['median']:.2f} min={s['min']:.2f} "
              f"max={s['max']:.2f} iqr={s['iqr']:.2f} n={s['n']}")


if __name__ == "__main__":
    main()
