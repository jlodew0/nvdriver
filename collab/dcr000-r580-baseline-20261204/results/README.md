# R580 llama.cpp baseline — Tesla P100 PCIe 16 GB · 4 December 2026

Permanent R580 reference for future nvdriver comparisons. Executed on a
physical P100 in a VFIO PCIe-passthrough guest under the stock NVIDIA
580.178.04 kernel driver.
Strictly read-only: no firmware, clock, voltage, power-limit, fan or
driver-installation change. The P100 was explicitly selected
(`CUDA_VISIBLE_DEVICES=0`); the RTX A400 was excluded.

This copy is sanitized for external sharing (host and guest names,
local paths, and unique hardware identifiers removed); see the
collaboration manifest `../README.md` at the package root.

## Safety and thermal conditions during the run

- External cooling controller (LGT8F328P): verified operational before the
  runs; exited FAILSAFE into AUTOMATIC with valid live P100 temperature
  (controller status `OK AUTOMATIC req=35 applied=35` at idle, temp 31 C).
  Its independent out-of-band failsafe watchdog remained armed.
- Maximum GPU temperature observed across all runs: **58 C** (limit 75 C).
- Maximum instantaneous power sample: 182 W (board envelope 250 W).
- The isolated official 580.178.04 `libnvidia-ml.so` (extracted from
  `NVIDIA-Linux-x86_64-580.178.04.run` with `--extract-only`, not
  installed) was preloaded for nvidia-smi telemetry only; the system NVML
  library was not modified.

## Environment

- GPU: Tesla P100-PCIE-16GB, 10de:15f8 / 10de:118f, VBIOS 86.00.3A.00.03
  (board serial and GPU UUID withheld from this public copy). Board
  designation PH400 SKU 201; PCB artwork 180-1H400-DAAB-C02, assembly
  label 699-2H400-0201-500 (suffix D) — visual identification from the
  operator's archived board photographs.
- Driver: 580.178.04 (kernel RM), userspace NVML 580.196.07 on the guest
  (the mismatch is why the isolated 580.178.04 NVML library is used; the
  library itself is NVIDIA-proprietary and is not included in this
  package).
- Host: KVM/QEMU VFIO passthrough, guest Linux 7.0.0-44-generic, 4 vCPU,
  30 GiB RAM. Clocks: SM idle 405 MHz / max 1328 MHz, mem 715 MHz, P0.
- llama.cpp: stock upstream vendor tree at
  `8642541b255bfb5dc39cd351a178be09013a55d6`, built locally from source
  for CUDA sm60 (ggml CUDA backend, -ngl 99).
- CUDA toolkit: 12.9.1, nvcc 12.9.86, gcc-14 host compiler; runtime
  libraries from the same toolkit. Models: local GGUF files, SHA-256
  recorded per run.

## Protocol

Per model: 5 runs of llama-bench (pp512/tg128, ctx derived by llama-bench,
-ngl 99, 1 repetition each) plus 5 llama-cli verification runs (-n 1,
ctx 4096). nvidia-smi dmon samples power/temp at 1 s; a 1 s memory poll
captures peak VRAM. TTFT = prompt-eval time for 512 tokens, derived from
the llama-bench pp measurement (512 / pp * 1000).

## Results (median over 5 runs; min-max-IQR in the machine-readable files)

| Model | Quant | pp t/s | tg t/s | TTFT ms (512 tok) | Peak VRAM MiB | Peak power W |
| --- | --- | --- | --- | --- | --- | --- |
| Qwen3-4B | Q4_K_M | 1049.07 | 64.42 | 488.05 | (see json) | (see json) |
| Qwen3-8B | Q4_K_M | 688.82 | 41.24 | 743.30 | 5267 | 49 |
| Qwen3-14B | Q4_K_M | 278.98 | 24.36 | 1835.26 | (see json) | (see json) |
| Qwen3-30B-A3B | Q3_K_M | 485.37 | 69.67 | 1054.87 | (see json) | (see json) |

Raw artifacts per model: `results-<name>/` with `r580-baseline.json`
(summary), `environment.json`, `fragment_1..5.json`, `bench_1..5.txt`,
`cli_1..5.txt`, `sample_*.csv` (power/temp), `mem_*.csv` (memory).

Limitations: power integration covers the llama-bench window only
(energy-per-token is an estimate); fan speed reports N/A (blower PWM is
the external controller, tach via the out-of-band controller); SM clock
was sampled at idle 405 MHz — during the runs it is at the P0 maximum
(1328 MHz per the clock maximum reading); the 30B-A3B is a MoE model
(3.1B active), which explains its generation speed relative to the 14B
dense model.
