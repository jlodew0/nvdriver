# DCR000 collaboration package — GP100 (P100) R580 baseline and reliability inventory

Prepared 2026-12-04. **Status: complete; publication pending final
approval by the board operator** (approval record at the end).

This package is based directly on the official upstream nvdriver master
(`dcr000/nvdriver`, 5879d3b33b13) and contains only the shareable
documentation, benchmark tooling and measured results listed under
"File layout", in the dedicated top-level directory
`collab/dcr000-r580-baseline-20261204/`. No internal branch history,
credentials, proprietary firmware, or authentication-related
implementation details are included.

## Scope and exclusions

Included:

1. R580 benchmark tooling and measured results (section 2).
2. Board part number, PCI IDs and VBIOS version (section 1).
3. Inventory of reliability fixes (section 3).
4. Regression test methodology and results (section 4).
5. Independent hardware qualification evidence, public-safe summary
   (section 5).
6. Which general reliability fixes are absent from dcr000's branches
   (section 6).

Excluded, deliberately:

- **Unique hardware identifiers**: board serial numbers and GPU UUIDs
  are removed from every file in this package.
- **Private infrastructure references and local paths**: host and guest
  names, internal IP addresses, hypervisor layout, and local filesystem
  paths are removed or generalized; the out-of-band thermal failsafe is
  described behaviorally only.
- **Credentials**: no SSH keys, tokens, passwords, or account details.
- **Proprietary firmware**: no PROM captures, VBIOS images, bootloader
  images, or NVIDIA shared libraries. The isolated 580.178.04 NVML
  library used for telemetry is described in method only.
- **Authentication-related experimental implementation details**:
  internal bring-up state, register-level trace data, and firmware
  security internals are summarized at the level shown in section 5 and
  nothing deeper.
- **Deferred research**: allocator stability work that has not yet been
  rebased onto an integration branch is not part of this package.

## 1. Board identification

Two provenance classes are distinguished: **visual** (read from the
operator's archived board photographs during the earlier disassembly;
originals and SHA-256 preservation copies retained by the operator,
observations pinned to EXIF-oriented pixel crops — no re-disassembly was
performed for this package) and **software** (live NVML readout under
the stock 580.178.04 kernel driver).

| Field | Value | Provenance |
| --- | --- | --- |
| Product | Tesla P100-PCIE-16GB | software (NVML) |
| PCI device / subsystem | 10de:15f8 / 10de:118f | software (NVML) |
| Board model designation | PH400 (bare-PCB silkscreen, repeated on the assembled regulatory label); cooler sticker adds SKU 201 | visual |
| **PCB (board artwork) part number** | **180-1H400-DAAB-C02** | visual |
| **Assembly part number** | **699-2H400-0201-500** (label suffix `D`) | visual (assembly label, independently agreed by a second label on the cooler) |
| GPU die/package marking | GP100-892-A1 | visual |
| **VBIOS version** | **86.00.3A.00.03** | visual (factory BIOS label) **and** software (live NVML readback) |
| Cooler stamp / backplate marking | 097-0097-200 / 367-0385-200 (backplate also carries T01 C01 M03 and 03-24-2017) | visual |
| Memory | 16 GiB HBM2 | software (NVML) + product class |
| Bus | PCIe, one x16 slot | visual + software |
| Board serial / GPU UUID | withheld by the board operator | — |

No separate "REV x.x" silkscreen reading is recorded in the operator's
archive; the assembly-label suffix `D` is the recorded revision letter
on the label. No firmware access was performed. The VBIOS revision
differs from the two revisions dcr000 has referenced for P100 boards
(86.00.41.00.06 and 86.00.4d.00.01); this board is a third distinct
revision, which may be relevant to the VBIOS survey.

**Photographic evidence**: `hardware/GALLERY.md` in this package holds
a captioned gallery derived from the operator's archived disassembly
photographs (board overviews plus identification close-ups cropped from
the recorded marking regions). GPS and all EXIF metadata were stripped;
label/sticker views that show serials or barcodes are withheld, with
their identified contents preserved as text. The gallery is subject to
the operator's approval gates before publication.

## 2. R580 benchmark: method

- Stock upstream llama.cpp at `8642541b255bfb5dc39cd351a178be09013a55d6`,
  built locally from source for CUDA compute capability sm60 (ggml CUDA
  backend, `-ngl 99`, ctx 4096) with gcc-14 and CUDA 12.9.1; no vendor
  binaries.
- 5 runs per model: llama-bench pp512/tg128 plus 5 llama-cli
  verification runs; nvidia-smi dmon power/temperature sampling at 1 s
  and a 1 s VRAM poll during each run; TTFT derived from the pp
  measurement (512 / pp × 1000 ms).
- Telemetry via the isolated official 580.178.04 NVML library (extracted
  with `--extract-only`, LD_PRELOAD only — nothing installed; the guest's
  system NVML is a different build, which is why the isolation exists).
- Safety: the board's out-of-band failsafe cooling controller was
  verified live and armed before the runs (FAILSAFE → AUTOMATIC with a
  valid temperature feed); max observed temperature **58 °C** (limit
  75 °C); max power sample 182 W (250 W envelope); strictly read-only
  with respect to the GPU (no clocks, voltage, power limit, fan, or
  driver change).

### Results (median of 5 runs)

| Model | Quant | Prompt t/s | Gen t/s | TTFT 512 tok | Peak VRAM |
| --- | --- | --- | --- | --- | --- |
| Qwen3-4B | Q4_K_M | 1049.07 | 64.42 | 488.05 ms | per-run json |
| Qwen3-8B | Q4_K_M | 688.82 | 41.24 | 743.30 ms | 5267 MiB |
| Qwen3-14B | Q4_K_M | 278.98 | 24.36 | 1835.26 ms | per-run json |
| Qwen3-30B-A3B | Q3_K_M (MoE, 3.1B active) | 485.37 | 69.67 | 1054.87 ms | per-run json |

Raw artifacts per model under `results/` in the package directory:
`r580-baseline.json` (summary incl. energy-per-token estimate),
`environment.json` (driver, CUDA, clocks, model SHA-256, llama.cpp SHA),
`fragment_1..5.json`, `bench_1..5.txt`, `cli_1..5.txt`, `sample_*.csv`
(power/temp series), `mem_*.csv`. Tooling: `tools/` in the package
directory.

## 3. Reliability fix inventory

Maintained on the package operator's internal integration branch. Each
fix is listed with its files and regression evidence; internal commit
identifiers are withheld from this public package and available on
request.

| Fix | Files | Evidence |
| --- | --- | --- |
| Legacy MMIO poll timeout + BAR0 bus loss reported as ExecError instead of silent success | `src/nvidia/src/gpu/legacy_hal.rs`, `src/nvidia/kernel/adapter_start.rs` | Rust harness + hardware bring-up levels; submitted upstream as PR #481 https://github.com/nvdriver/nvdriver/pull/481 (OPEN, MERGEABLE) |
| PCI configuration bus-loss detection (read_pci_checked) | `src/nvidia/kernel/rmapi_engine.rs` | regression harnesses; level runs |
| GP100 physical VRAM capacity validated separately from configured limits (16 GiB cards no longer misconfigured as 4 GiB legacy window) | `src/nvidia/kernel/rmapi_node.rs`, `src/nvidia/src/mmu/vram.rs` | harnesses + both POST indications sampled on hardware |
| Exclusive GP100 flush DMA owner through prepare/rollback/retry/remove | `src/nvidia/kernel/adapter_start.rs`, `src/nvidia/kernel/lib.rs` | real DMA adapter fixture tests |
| Hardware runlist status polling before runlist buffer writes | `src/nvidia/kernel/rmapi_engine.rs` | harnesses + level runs |

Formatting and Clippy cleanliness are enforced on the integration
branch; full details of the harness counts and fixtures are recorded in
the internal fork.

## 4. Regression test methodology

Every reliability change is paired with the project's emulator-vs-binary
test rig, which replays each routine against the recorded instruction
trace of the closed NVIDIA 580 driver and requires byte-identical
register effects. Additional layers:

- **Emulation oracles** — per-routine validated instruction cases, e.g.
  Base PreInit 2,032 cases; Base Load 7,450; OBJMC bodies 3,066;
  KernelMc 256; Intr 1,613; interrupt/ACR levels 742 tests 30/30;
  lsfm-mask 4,517; ZBC 235 rows; graphics init/load/unload suites.
- **Rust harnesses** — module-level regression tests covering every fix
  listed in section 3, including real DMA adapter fixtures.
- **Physical bring-up levels** — a gated ladder (levels 1–7) executed on
  the physical P100 under the operator's safety protocol, including the
  reversible WPR selector readout and read-only PROM acquisitions;
  levels beyond 7 remain gated and are not claimed here.
- **Toolchain hygiene** — `cargo fmt` and `clippy` enforced.

Results summary (not re-derived here): all oracles byte-identical, all
harnesses green at the cited revisions, physical levels 1–7 completed
with the documented end states; no firmware state or clock/voltage
change was performed at any point.

## 5. Independent hardware qualification evidence

The physical card was qualified independently of the NVIDIA driver
stack where possible, with the out-of-band thermal failsafe as a
precondition:

- **Thermal and electrical safety envelope**: failsafe controller live
  and armed; max temperature across all R580 benchmark runs 58 °C;
  max power sample 182 W; board idle at 30–31 °C / ~34 W. All
  temperatures read through the isolated official NVML library (the
  controller's own feed is out-of-band and independent of the guest).
- **Cold-start device initialization**: the DEVINIT sequencer was
  validated on the physical card (POST indication 0 → 2, MB0 0x100,
  CSTATUS 0 → 0x209 on the cold board).
- **Reversible, read-only qualification on the physical card**:
  cold bind, WPR selector readout, two read-only PROM acquisitions
  (SHA-256 recorded), hwmon, unload — 18 fixture tests passed.
- **What is NOT claimed**: firmware execution and CUDA workloads under
  nvdriver remain unqualified; no VBIOS modification or firmware
  flashing was attempted.

## 6. Absence analysis: dcr000's branches vs. our reliability fixes

Verification method: raw-file identifier checks against the pinned SHAs
below (fetch of the named files at those SHAs, string match on the fix
identifiers). This is an *absence* check, not a semantic diff: where an
identifier exists in dcr000's tree, behavioral equivalence was **not**
established.

Branches checked: `master` @ 5879d3b33b13, `gp100-next` @ 3ee518b6f98a.

| Fix (ours) | Identifier | master | gp100-next |
| --- | --- | --- | --- |
| Legacy MMIO poll timeout (PR #481) | `ExecError` in `src/nvidia/src/gpu/legacy_hal.rs`, `adapter_start.rs` | **absent** | **absent** |
| 16 GiB physical capacity vs. legacy window | `legacy_runtime_capacity` in `rmapi_node.rs`, `vram.rs` | **absent** | **absent** |
| PCI bus-loss check | `read_pci_checked` in `rmapi_engine.rs` | present | present |
| Flush DMA owner | `pascal_flush` in `adapter_start.rs` | absent | present |
| VRAM window base support | `vram_window` in `vram.rs` | present | present |

Conclusions offered to dcr000:

1. **PR #481 is still absent from both of dcr000's branches** — it is
   open and mergeable upstream; the package invites review there.
2. **The 16 GiB legacy-capacity fix is absent from both branches** and
   is the most impactful gap for P100 users: without it, a 16 GiB card
   is sized against the 4 GiB legacy window. This is the best candidate
   for a second upstream PR (authorship attribution preserved; see
   section 7).
3. `pascal_flush` exists on `gp100-next` but not `master`; the two
   implementations have not been diffed against each other.

## 7. Licensing and contributor attribution

- **License**: GPL-2.0, per the upstream nvdriver project. The upstream
  LICENSE file on the base branch applies to this package; the benchmark
  tooling and documentation herein are offered under the same license.
- **Upstream project**: the nvdriver project and its contributors
  (base driver tree, dcr000's branches, and the community reports
  cited in the readiness assessments).
- **Upstream PR #481**: submitted by the package operator's team;
  authorship is preserved in the PR record on GitHub.
- **Benchmark execution, results and package assembly**: the physical
  card's operator with Codex-assisted tooling; the original commit
  authorship is preserved in the private fork and is available to dcr000
  on request.
- All measurements in this package were produced on the operator's
  physical Tesla P100 PCIe 16 GB board; nothing is third-party or
  estimated beyond what each artifact states.

## File layout of the package

The package lives entirely in the dedicated top-level directory
`collab/dcr000-r580-baseline-20261204/`:

- `README.md` — this manifest.
- `tools/llama_r580_baseline.sh`, `tools/summarize_r580_baseline.py` —
  self-contained benchmark tooling (GPU-0 sampler pinning,
  isolated-NVML override, memory sampler, TTFT derivation).
- `results/` — sanitized results copy (README + per-model raw
  artifacts).
- `hardware/GALLERY.md` + `hardware/img/` — the photographic evidence
  gallery described in section 1 (EXIF-stripped derivatives;
  serial/barcode-bearing views withheld).

The public branch consists of the official upstream master base plus
exactly this directory. Nothing else is carried over from the internal
fork.

## Approval record

- [ ] Approved for publication by the board operator.

Date / notes:
