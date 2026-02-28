# ghidra-ane — Production Roadmap (M1 → M5)

> **Status: every milestone past M1 is contingent on a
> validation oracle becoming available.** No public reference disassembler
> exists for any ANE generation; Apple publishes no ISA, no encoding manual,
> no compiler-IR specification. This document is therefore *plan-heavy and
> implementation-light* by design. The role of this repository is to keep
> the SLEIGH scaffold ahead of public reverse-engineering work so that the
> moment an oracle does land, the structural plumbing is already in place
> and only the bit positions need to be filled in.
>
> "Production target": as much speculative coverage as public RE permits,
> every entry tagged UNVALIDATED, with explicit notes on what each
> milestone unblocks if/when a real oracle becomes available.

## How to read this plan

Each milestone below carries five fields:

| Field         | Meaning |
|---------------|---------|
| **Family**    | Layer / primitive category covered                                  |
| **Count**     | New constructors added at this milestone (all UNVALIDATED)          |
| **Source**    | Public RE source the speculation derives from (Hollemans / tinygrad / Asahi / coremltools) |
| **Validates** | The specific external deliverable that would make this milestone real |
| **Unblocks**  | What downstream work becomes possible once this milestone is validated |

The bottom of this document lists the **validation oracle gap** — the
concrete artifacts we would need from Apple-internal references (the
`H11ANE.kext` binary, `AppleNeuralEngine.kext` ANEProgram type-info,
ANECompiler IR dumps) to elevate this project from "speculative scaffold"
to "production disassembler".

## Reference oracle (current state)

- Disassembler: **none publicly available**.
- Encoding source: piecewise inference from Hollemans + tinygrad + Asahi
  (see `docs/REFERENCES.md`).
- Test corpus: none — `tests/programs/` is reserved for the day an oracle
  emerges; tests today rely on synthetic byte streams.

## Milestone summary

| Milestone | Family                                | Count | Status        | Phase added |
|-----------|---------------------------------------|-------|---------------|-------------|
| M1        | Speculative bundle + descriptor scaffold | 10  | COMPLETE      | Phase 2     |
| M2        | Convolution descriptor expanded fields   | 8   | COMPLETE (UNVALIDATED) | Phase 3 |
| M3        | Matmul + activation/pool/elementwise expansion | 20 | COMPLETE (UNVALIDATED) | Phase 5 |
| M4        | DMA + cross-engine synchronization       | ~10 | PLANNED       | future      |
| M5        | Decompile-correct fused layer reconstruction | n/a | PLANNED   | future      |

Cumulative explicit-constructor count after Phase 3: **18 UNVALIDATED**.
After Phase 5 (M3) the count rises to **38 UNVALIDATED** explicit
constructors. The `unk_bundle` catch-all (0x10..0xFF for any opcode not
otherwise claimed) keeps full byte-stream coverage so every 32-bit word
in a command buffer still disassembles to *something*.

## M1 — Speculative bundle + descriptor framework  (COMPLETE — Phase 2)

- **Family:** bundle framing, descriptor reference, primary layer
  primitives (conv, dconv, matmul, relu, max-pool, DMA).
- **Count:** 10 explicit constructors in opcode space 0x00..0x0A
  (`nop`, `bundle_start`, `bundle_end`, `conv2d`, `dconv2d`, `matmul`,
  `relu`, `pool_max`, `dma_load`, `dma_store`).
- **Source:** Hollemans "Apple Neural Engine: A Look Inside" (post #1 layer
  inventory, post #2 bundle/descriptor observation); tinygrad
  `extra/accel/ane/lib.py` H11ANEInterface submission notes.
- **Validates if:** a tinygrad-style round-trip harness ever publishes
  byte-exact mappings between Core ML graph nodes and the resulting ANE
  bundle bytes.
- **Unblocks:** ability to even *call out* unknown vs known opcode bytes
  via `scripts/decode_coverage.py`; ground for analyst tooling.
- **Topic .sinc files:** `ane_base`, `ane_descriptor`, `ane_conv`,
  `ane_matmul`, `ane_pool`, `ane_activation`, `ane_elementwise`, `ane_dma`,
  `ane_flow`, `ane_misc`.
- **Per-version slaspecs:** `ane_v1`..`ane_v4` reuse the same topic set.
- **Exit criteria (met):** all four per-generation slaspecs compile
  cleanly; 33 tests pass; every opcode row in `docs/opcodes.csv` carries
  `source="UNVALIDATED-<key>"`.

## M2 — Convolution descriptor expanded fields  (COMPLETE — Phase 3)

- **Family:** convolution descriptor expansion. Carries named field views
  for kernel size, stride, padding mode, dilation, fused activation,
  quantization mode, DMA pre/post hooks, and grouped-conv multiplier.
- **Count:** 8 new UNVALIDATED constructors:
  - `conv2d.relu` (opcode=0x03, op_flags=0x10) — fused conv + ReLU
  - `conv2d.gelu` (opcode=0x03, op_flags=0x20) — fused conv + GELU
  - `conv1d` (opcode=0x08)
  - `conv3d` (opcode=0x0B)
  - `conv_depthwise_expanded` (opcode=0x0C)
  - `conv_transposed` (opcode=0x0D)
  - `conv_grouped` (opcode=0x0E)
  - `conv2d_dilated` (opcode=0x0F)
- **Length:** each M2 conv constructor is 8 bytes (32-bit bundle header +
  32-bit `desc_word`). The M1 single-word conv forms remain valid.
- **Source:**
  - Kernel/stride/padding/dilation observation: UNVALIDATED-hollance
    ("Apple Neural Engine: A Look Inside" post on convolution layout).
  - Fused activation observation: UNVALIDATED-hollance (MAC unit fuses
    activation after accumulate).
  - Grouped-conv field: UNVALIDATED-tinygrad (tinygrad commit history
    around `extra/accel/ane` references group counts in descriptors).
  - Quantization mode enumeration: UNVALIDATED-coreml (modes cribbed from
    coremltools' `QuantizationMode` enum order; ANE mapping is opaque).
- **Validates if:** the `H11ANE.kext` binary is RE'd to byte-exact
  descriptor layout, OR tinygrad's harness captures and publishes the
  exact bytes emitted by Core ML for a known conv layer set.
- **Unblocks:** real per-field SLEIGH operations
  (`kern_h` -> kernel-height register), real disassembly output that
  reads `conv2d_dilated [3], k3x3, s2x2, same, d2x2, act:relu, q:int8_pc`
  with correct values rather than placeholder positions. Also unblocks
  M5's fused-layer reconstruction pass which depends on the per-field
  semantics being real.
- **What is shipped:**
  - New `desc_word(32)` token in `ane_base.sinc` with 8 named fields and
    display attaches for `pad_mode` / `act_sel` / `qmode`.
  - 6 subtables (`KernHW`, `StrideHW`, `DilHW`, `PadMode`, `ActSel`,
    `QMode`, `GroupLg2`) that surface field values in disassembly.
  - 8 new constructors in `ane_conv.sinc`, each calling
    `AneDescriptorLoad()` as a TODO-marked placeholder pcodeop.
  - Every M2 row in `docs/opcodes.csv` tagged
    `source="UNVALIDATED-hollance"` or `source="UNVALIDATED-tinygrad"`.
  - `docs/ENCODING.md` documents the `desc_word` bit layout with each
    field marked TODO.
- **Exit criteria (met):** all four per-generation slaspecs compile
  cleanly; 33 tests pass; every opcode row in `docs/opcodes.csv` carries
  `source="UNVALIDATED-<key>"`.

## M3 — Matmul + activation/pool/elementwise expansion  (COMPLETE — Phase 5)

- **Family:** matrix multiply descriptor expansion plus the broader
  activation, pool, and elementwise primitive families.
- **Count:** 20 new UNVALIDATED constructors:
  - Matmul (6): `matmul.relu` (0x05/op_flags=0x10), `matmul.gelu`
    (0x05/op_flags=0x20), `matmul_transposed` (0x05/op_flags=0x40),
    `matmul_quantized` (0x11), `matmul_depthwise` (0x12),
    `matmul_batched` (0x13).
  - Activation (6): `gelu` (0x20), `sigmoid` (0x21), `tanh` (0x22),
    `leaky_relu` (0x23), `softmax` (0x24), `silu` (0x25).
  - Pool (3): `pool_avg` (0x26), `pool_global` (0x27), `pool_l2` (0x28).
  - Elementwise (8): `elw_add` (0x30), `elw_mul` (0x31), `elw_sub` (0x32),
    `elw_div` (0x33), `elw_min` (0x34), `elw_max` (0x35),
    `elw_quantize` (0x36), `elw_dequantize` (0x37).
- **Length:**
  - 4-byte header-only forms for all activation / pool / elementwise.
  - 8-byte forms for all matmul variants (32-bit bundle header +
    32-bit `matmul_desc_word`).
- **Source:**
  - Matmul descriptor fields: UNVALIDATED-tinygrad.
  - Fused-activation matmul: UNVALIDATED-hollance.
  - Activation enumeration: UNVALIDATED-coreml + UNVALIDATED-hollance.
  - Pool family: UNVALIDATED-hollance + UNVALIDATED-coreml.
  - Elementwise family: UNVALIDATED-hollance + UNVALIDATED-coreml.
- **Validates if:** same as M2 — `H11ANE.kext` byte-exact RE, OR a
  tinygrad round-trip oracle that emits a known matmul layer and lets us
  compare bytes.
- **Unblocks:** transformer-model decompilation flow. M-series transformer
  workloads (M3+ "Apple Intelligence" foundation models) are dominated by
  matmul + softmax + gelu — without M3 validated, decompiling a real
  Core ML transformer is impossible.
- **What is shipped:**
  - New `matmul_desc_word(32)` token in `ane_base.sinc` with 10 named
    fields (M/N/K dims, transpose-A/B, accumulator mode, qmode, fused
    activation selector, batch hint, descriptor extension).
  - 8 matmul subtables (`MmShape`, `MmTransA`, `MmTransB`, `MmAcc`,
    `MmQMode`, `MmActSel`, `MmBatch`).
  - 6 new matmul constructors in `ane_matmul.sinc`.
  - 6 new activation constructors in `ane_activation.sinc`.
  - 3 new pool constructors in `ane_pool.sinc`.
  - 8 new elementwise constructors in `ane_elementwise.sinc`.
  - Every M3 row in `docs/opcodes.csv` tagged
    `source="UNVALIDATED-<key>"`.
  - `test_decode_coverage.py` extended with an M3 set test and an
    "every row must be UNVALIDATED" guard.
- **Exit criteria (met):** all four per-generation slaspecs compile
  cleanly; 32 tests pass; every opcode row in `docs/opcodes.csv` carries
  `source="UNVALIDATED-<key>"` (enforced by test).

## M4 — DMA + cross-engine synchronization  (PLANNED)

- **Family:** real DMA descriptor decode and ANE↔CPU / ANE↔AGX
  synchronization primitives.
- **Count target:** ~10 UNVALIDATED constructors, split:
  - Real `dma_load` / `dma_store` with source/dest/stride/tile fields (2)
  - `dma_load_strided`, `dma_store_strided` — stride-aware variants (2)
  - `dma_load_tiled`, `dma_store_tiled` — double-buffered tile staging (2)
  - `sync_signal`, `sync_wait` — sync flag set / wait primitives (2)
  - `barrier_global`, `barrier_local` — bundle-level barriers (2)
- **Source:**
  - DMA descriptor field set: UNVALIDATED-tinygrad (tinygrad mentions DMA
    descriptors but no byte-exact decode).
  - Sync primitives: UNVALIDATED-asahi (Asahi peripheral reversing shows
    interrupt and doorbell registers consistent with sync-flag semantics).
  - Barrier scoping: speculative (Hollemans does not discuss; tinygrad
    barely mentions).
- **Validates if:** the Asahi project reverses the ANE doorbell/interrupt
  surface end-to-end, OR `H11ANE.kext` symbol-mining reveals sync-flag
  message selectors. This milestone is the most likely to get partial
  validation from Asahi independent of Apple internal RE.
- **Unblocks:** annotated cross-engine flow in `AneAnalyzer.java` — the
  ability to say "this bundle synchronizes with AGX before consuming its
  output texture" rather than treating the ANE program as a closed system.
- **Topic files affected:** `ane_dma.sinc` (grows from 2 to ~6
  constructors); a new `ane_sync.sinc` topic file added. `ane.pspec`
  gains real descriptor-pointer registers per generation if ANEv4 widens
  the descriptor pointer file.

## M5 — Decompile-correct fused layer reconstruction  (PLANNED)

- **Family:** higher-level decompile flow rather than new opcodes.
- **Count target:** 0 new opcodes — this milestone is about teaching the
  decompiler to *collapse* sequences like
  `bundle_start ... conv2d_dilated ... relu ... bundle_end` into a single
  high-level "fused conv block" node that resembles a Core ML graph.
- **Source:** depends on M1+M2+M3+M4 having all transitioned from
  UNVALIDATED to VALIDATED. The decompiler can only produce meaningful
  pseudo-C if the underlying SLEIGH semantics are real.
- **Validates if:** the decompile output for a known Core ML model can be
  diff'd against the model's mlmodel-graph dump and the diff is empty
  (allowing for cosmetic re-ordering of independent layers).
- **Unblocks:** the project's headline analyst-facing goal: paste a
  `.mlmodelc` package payload into Ghidra and read back the model graph.
- **Components shipped at M5:**
  - Real `.cspec` ABI for ANE submission (Core ML / Espresso lowering).
  - `AneAnalyzer.java` grows into a layer-reconstruction analyzer pass.
  - DMA descriptor decode into typed memory references.
  - Decompile-to-file output that resembles a Core ML graph rather than a
    bundle dump.

## Cross-cutting work (not milestone-gated)

These can progress independently of the validation-oracle blocker:

- **Loader:** Investigate `.mlmodelc` package internals and identify the
  blob layout that holds the ANE payload. Even without ISA knowledge a
  proper loader can extract payloads and present them in Ghidra. A
  Phase-4 candidate task.
- **Scripts:** Continue porting analysis scripts from the intelgpu sister
  project as new analysis dimensions become relevant.
- **Test harness:** Expand `tests/programs/` if/when public sample ANE
  programs become available.
- **Documentation:** Keep `docs/REFERENCES.md` current as new community RE
  work appears.

## Validation oracle gap

This is the headline risk: without a validation oracle we cannot tell
whether any opcode value, bit position, or field width in this module is
correct. The following specific deliverables — none of which are within
this project's power to produce — would transform the project from
speculative to real.

### Tier 1 — would validate everything

1. **`H11ANE.kext` (or `AppleNeuralEngine.kext`) ANEProgram type-info
   dump.** A symbol-mined or class-dump'd view of the
   `Espresso::ANEProgram` C++ type, including its descriptor structures
   and their field layouts. This single artifact would let us replace
   every `desc_word` TODO with real bit positions in one pass.
2. **`ANECompiler.framework` IR enum.** The Espresso compiler's
   internal enum for "primitive type" — i.e. the canonical answer to
   "what is opcode 0x03?". Hollemans has reported seeing the symbol
   strings but not published the enum values.

### Tier 2 — would validate per-family

3. **A tinygrad round-trip oracle.** A working
   "compile Core ML model → submit to ANE → observe ANE output → compare
   to CPU reference" loop, captured with bundle-byte logging. tinygrad's
   `extra/accel/ane` has the scaffolding but no published byte-exact
   model corpus. A single annotated 10-conv MobileNet would validate
   most of M2.
4. **A public ANE bundle corpus.** Even one production model's bundle
   bytes, annotated with the Core ML graph it was compiled from, lets
   us validate per-opcode and per-field by inspection. None has been
   published to date.

### Tier 3 — would validate per-opcode

5. **Asahi peripheral RE of the ANE block.** Asahi has reversed the AGX
   GPU; the ANE has had less attention. Doorbell, interrupt-status, and
   command-buffer pointer registers would validate the sync primitives
   in M4 even without Apple cooperation.
6. **A Core ML compiler "verbose-IR" dump.** `coremlcompiler` has a
   verbose mode that, if it surfaced post-Espresso IR, would let us
   work backward from layer-graph → command-buffer.

Until at least one Tier 1 or two Tier 2 items materialize, every
milestone past M1 stays UNVALIDATED. This is a deliberate design
position: ship the SLEIGH scaffold ahead of the RE work so the moment an
oracle appears, the structural plumbing is already in place and only the
bit positions need to be filled in.

## Risk: speculative output mistaken for ground truth

The biggest project risk is an analyst publishing ANE analysis derived
from this module without flagging the speculative status. Mitigations
shipped through Phase 3:

- README leads with a bold UNVALIDATED warning.
- `docs/ENCODING.md` opens with a callout box; the M2 `desc_word` table
  carries TODO markers on every field.
- Every opcode row in `docs/opcodes.csv` carries an `UNVALIDATED-<key>`
  source tag (enforced by `tests/test_sleigh_compile.py`).
- `RISK_ASSESSMENT.md` flags the medium information-disclosure risk.
- Analysis scripts print "(SPECULATIVE)" banners.
- M2 constructors use a `AneDescriptorLoad()` placeholder pcodeop
  rather than fake per-field loads, so a downstream pcode consumer sees
  an opaque op (and a TODO comment) rather than wrong semantics.

These cannot prevent misuse but make it hard for a downstream consumer to
miss the status.
