#!/usr/bin/env bash
# Reproducible NVIDIA R580 llama.cpp baseline for the Tesla P100 PCIe 16 GB.
# Read-only with respect to the GPU: no firmware, clock, power-limit, fan or
# driver changes. Runs llama-bench (throughput) and llama-cli (TTFT) samples
# while nvidia-smi dmon (via NVSMI) records power/temperature; a Python
# summarizer reduces the per-run fragments to median/variability JSON.
#
# Usage:
#   LLAMA_BIN=/path/to/llama-bench LLAMA_CLI=/path/to/llama-cli \
#   MODEL=/path/to/model.gguf PROMPT=/path/to/prompt.txt \
#   LLAMA_SRC=/path/to/llama.cpp [N_RUNS=5] [PROMPT_TOKENS=512] [GEN_TOKENS=128] \
#   [CTX=4096] [GPU_LAYERS=99] [OUT=results] [NVSMI="nvidia-smi"] \
#   ./llama_r580_baseline.sh
set -u

N_RUNS="${N_RUNS:-5}"
PROMPT_TOKENS="${PROMPT_TOKENS:-512}"
GEN_TOKENS="${GEN_TOKENS:-128}"
CTX="${CTX:-4096}"
GPU_LAYERS="${GPU_LAYERS:-99}"
OUT="${OUT:-results}"
NVSMI="${NVSMI:-nvidia-smi}"

die() { echo "ERROR: $*" >&2; exit 1; }
need() { command -v "$1" >/dev/null 2>&1 || die "missing $1"; }

[ -x "${LLAMA_BIN:?set LLAMA_BIN}" ] || die "LLAMA_BIN not executable"
[ -x "${LLAMA_CLI:?set LLAMA_CLI}" ] || die "LLAMA_CLI not executable"
[ -f "${MODEL:?set MODEL}" ] || die "MODEL not found"
[ -f "${PROMPT:?set PROMPT}" ] || die "PROMPT not found"

mkdir -p "$OUT"

# --- Static environment metadata (recorded once) --------------------------
HOSTNAME="$(hostname)"
UNAME="$(uname -a)"
DRIVER="$($NVSMI --query-gpu=driver_version --format=csv,noheader 2>/dev/null | head -n1)"
CUDA_V="$($NVSMI 2>/dev/null | sed -n 's/.*CUDA Version: \([0-9.]*\).*/\1/p' | head -n1)"
GPU_NAME="$($NVSMI --query-gpu=name --format=csv,noheader 2>/dev/null | head -n1)"
GPU_ID="$($NVSMI --query-gpu=pci.device_id,pci.sub_device_id --format=csv,noheader 2>/dev/null | head -n1)"
GPU_UUID="$($NVSMI --query-gpu=uuid --format=csv,noheader 2>/dev/null | head -n1)"
MODEL_SHA="$(sha256sum "$MODEL" | cut -d' ' -f1)"
MODEL_SIZE="$(stat -c %s "$MODEL")"
MODEL_NAME="$(basename "$MODEL")"
LLAMA_VER=""
if [ -n "${LLAMA_SRC:-}" ] && [ -d "$LLAMA_SRC/.git" ]; then
  LLAMA_VER="$(git -c safe.directory="$LLAMA_SRC" -C "$LLAMA_SRC" rev-parse HEAD 2>/dev/null || true)"
fi
CLOCKS="$($NVSMI --query-gpu=clocks.sm,clocks.mem,clocks.max.sm,clocks.max.mem --format=csv,noheader 2>/dev/null | head -n1)"
FAN="$($NVSMI --query-gpu=fan.speed --format=csv,noheader 2>/dev/null | head -n1)"
PERF="$($NVSMI --query-gpu=pstate --format=csv,noheader 2>/dev/null | head -n1)"
TEMP_IDLE="$($NVSMI --query-gpu=temperature.gpu --format=csv,noheader 2>/dev/null | head -n1)"

# --- nvidia-smi power/temp sampler (background, GPU index 0 = the P100) ---
start_sampler() {
  local run="$1"
  $NVSMI dmon -s p -d 1 -i 0 > "$OUT/sample_${run}.csv" 2>/dev/null &
  echo $!
}
stop_sampler() { kill "$1" 2>/dev/null; wait "$1" 2>/dev/null; }

# --- GPU memory sampler (1 s poll of memory.used on GPU 0) -----------------
start_mem_sampler() {
  local run="$1"
  ( while :; do
      $NVSMI --query-gpu=memory.used --format=csv,noheader,nounits -i 0 2>/dev/null
      sleep 1
    done ) > "$OUT/mem_${run}.csv" 2>/dev/null &
  echo $!
}

# --- Run loop -------------------------------------------------------------
for run in $(seq 1 "$N_RUNS"); do
  echo "== run $run/$N_RUNS =="

  # Throughput (llama-bench): pp = prompt processing t/s, tg = generation t/s.
  # NOTE: llama-bench derives its context from n_prompt + n_gen; `-c` is not
  # a llama-bench parameter in this tree. Output rows are pipe-separated
  # tables; the t/s value is the last column of the matching test row.
  sampler=$(start_sampler "$run")
  memsampler=$(start_mem_sampler "$run")
  bench_out="$("$LLAMA_BIN" -m "$MODEL" -p "$PROMPT_TOKENS" -n "$GEN_TOKENS" \
    -ngl "$GPU_LAYERS" -r 1 2>&1)"
  rc=$?
  stop_sampler "$sampler"
  stop_sampler "$memsampler"
  [ $rc -eq 0 ] || die "llama-bench failed (run $run): $bench_out"
  pp=$(echo "$bench_out" | awk -F'|' '/pp'"$PROMPT_TOKENS"' /{split($8,a," "); gsub(/[^0-9.]/,"",a[1]); print a[1]; exit}')
  tg=$(echo "$bench_out" | awk -F'|' '/tg'"$GEN_TOKENS"' /{split($8,a," "); gsub(/[^0-9.]/,"",a[1]); print a[1]; exit}')
  pp="${pp:-0}"; tg="${tg:-0}"
  # Time to first token: prompt-eval time for the standard prompt length.
  ttft=$(awk -v pps="$pp" -v n="$PROMPT_TOKENS" 'BEGIN{if(pps>0) printf "%.2f", n/pps*1000; else print 0}')
  echo "$bench_out" > "$OUT/bench_${run}.txt"

  # Output-verification run (llama-cli): records the Prompt/Generation line
  # and proves the model generates; the measured prompt speed is stored for
  # the record but TTFT is derived from llama-bench above.
  sampler=$(start_sampler "${run}_cli")
  cli_out="$("$LLAMA_CLI" -m "$MODEL" -f "$PROMPT" -n 1 -ngl "$GPU_LAYERS" \
    -c "$CTX" --no-display-prompt 2>&1)"
  rc=$?
  stop_sampler "$sampler"
  [ $rc -eq 0 ] || die "llama-cli failed (run $run): $cli_out"
  cli_pp=$(echo "$cli_out" | sed -n 's/.*Prompt: \([0-9.]*\) t\/s.*/\1/p' | head -n1)
  cli_pp="${cli_pp:-0}"
  echo "$cli_out" > "$OUT/cli_${run}.txt"

  # Peak power during this run (sampler columns: # gpu pwr gtemp mtemp)
  peak_pwr=$(awk 'NR>2 && $3 ~ /^[0-9]+$/ {if($3>m)m=$3} END{print m+0}' "$OUT/sample_${run}.csv")
  peak_mem=$(awk 'NF>0 && $1+0>m {m=$1+0} END{print m+0}' "$OUT/mem_${run}.csv")

  cat > "$OUT/fragment_${run}.json" <<EOF
{
  "run": $run,
  "prompt_tokens": $PROMPT_TOKENS,
  "gen_tokens": $GEN_TOKENS,
  "pp_tokens_per_sec": $pp,
  "tg_tokens_per_sec": $tg,
  "ttft_ms": $ttft,
  "cli_prompt_tokens_per_sec": $cli_pp,
  "peak_power_w": $peak_pwr,
  "peak_memory_mib": $peak_mem
}
EOF
done

# --- Machine-readable environment summary ---------------------------------
cat > "$OUT/environment.json" <<EOF
{
  "gpu": "$GPU_NAME",
  "gpu_uuid": "$GPU_UUID",
  "pci_ids": "$GPU_ID",
  "driver": "$DRIVER",
  "cuda_version": "$CUDA_V",
  "model": "$MODEL_NAME",
  "model_sha256": "$MODEL_SHA",
  "model_bytes": $MODEL_SIZE,
  "prompt_tokens": $PROMPT_TOKENS,
  "gen_tokens": $GEN_TOKENS,
  "context": $CTX,
  "gpu_layers": $GPU_LAYERS,
  "clocks": "$CLOCKS",
  "fan_percent": "$FAN",
  "pstate": "$PERF",
  "temp_idle_c": "$TEMP_IDLE",
  "llama_src_sha": "$LLAMA_VER",
  "hostname": "$HOSTNAME",
  "uname": "$UNAME",
  "n_runs": $N_RUNS
}
EOF

echo "done: $OUT/fragment_*.json, $OUT/environment.json, $OUT/sample_*.csv"
echo "next: python3 tools/bench/summarize_r580_baseline.py --out $OUT"
