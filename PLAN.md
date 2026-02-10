# ghidra-ane — Roadmap (M1 → M5)

> **Every milestone past M1 is contingent on a validation oracle becoming
> available** (Apple internal references, a tinygrad-style round-trip RE
> harness, or a community-published byte-exact ANE corpus). The milestones
> below describe the *shape* of the work; the *schedule* is gated on
> external events outside this project's control.

## M1 — Speculative bundle + descriptor framework  (CURRENT)

- 32-bit bundle header token (`opcode` | `op_flags` | `reserved` | `desc_idx`).
- 10 explicit speculative constructors in opcode space 0x00..0x0A:
  `nop`, `bundle_start`, `bundle_end`, `conv2d`, `dconv2d`, `matmul`,
  `relu`, `pool_max`, `dma_load`, `dma_store`.
- `unk_bundle` catch-all for opcode_hi != 0 so unrecognized bytes still
  disassemble.
- Topic .sinc files: `ane_base`, `ane_descriptor`, `ane_conv`,
  `ane_matmul`, `ane_pool`, `ane_activation`, `ane_elementwise`, `ane_dma`,
  `ane_flow`, `ane_misc`.
- Per-version slaspecs (`ane_v1`..`ane_v4`) reuse the same topic set.
- Tests verify spec presence, UNVALIDATED labelling, SLEIGH compile, and
  decode-coverage plumbing on synthetic raw streams.

**Exit criteria (met):** all four per-generation slaspecs compile cleanly;
all 33 tests pass; every opcode row in `docs/opcodes.csv` carries
`source="UNVALIDATED-<key>"`.

## M2 — Expanded convolution descriptor fields

**Blocker:** no public reference disassembler. Requires either:
- Hollemans teardown writeups landing a byte-exact descriptor layout, OR
- tinygrad capturing and publishing real Core ML → ANE conv bundles with
  human-annotated decodes.

**Scope when unblocked:**

- Replace `desc_idx` placeholder with a richer descriptor token (input
  shape, weight pointer, output stride, padding mode, fused activation).
- Add fused-activation variants (`conv2d.relu`, `conv2d.gelu`).
- Add `conv1d` and `conv3d` if those route to ANE separately from `conv2d`
  in the descriptor IR.
- Add dilation / stride / group-count fields if the descriptor exposes
  them inline.
- Topic file: `ane_conv.sinc` grows; `ane_descriptor.sinc` gains real
  load/store helpers.
- Update `docs/ENCODING.md` with the recovered descriptor format and
  retire the `UNVALIDATED-` prefix on rows that have round-trip evidence.

## M3 — Matmul + activation expansion

**Blocker:** same as M2 — needs validation oracle.

**Scope when unblocked:**

- Real matmul descriptor (transpose flags, accumulator type, bias pointer,
  fused activation).
- Activation primitives beyond ReLU: `relu6`, `prelu`, `gelu`, `silu`,
  `sigmoid`, `tanh`, `softmax`. Opcode space is unknown — likely 0x20..0x2F
  range based on Hollemans's hint that activations cluster.
- Elementwise primitives in `ane_elementwise.sinc`: add, mul, sub, div,
  max, min.
- Reshape / transpose / permute in `ane_misc.sinc`.

## M4 — DMA + cross-engine synchronization

**Blocker:** ANE's DMA descriptor is mentioned in tinygrad but not
documented byte-exact. Cross-engine sync between the ANE and CPU/AGX is
even less documented.

**Scope when unblocked:**

- Real DMA descriptors (source address, destination address, stride,
  tile size, double-buffering hints).
- Sync flag pcodeops bound to real bit patterns.
- Wait/signal primitives for ANE↔CPU and ANE↔ANE-core handoffs.
- Update `ane.pspec` with real descriptor pointer registers per
  generation if ANEv4 widens the descriptor pointer file.

## M5 — Decompile flow (contingent on validation oracle)

**Blocker:** all earlier milestones must be UNVALIDATED → VALIDATED. The
decompiler can only produce meaningful pseudo-C if the underlying SLEIGH
matches reality.

**Scope when unblocked:**

- Real `.cspec` ABI for ANE submission (Core ML / Espresso lowering).
- `AneAnalyzer.java` grows into a layer-reconstruction pass: collapse
  `bundle_start ... conv2d ... relu ... bundle_end` into a single
  high-level "fused conv" node visible in the decompiler.
- DMA descriptor decode into typed memory references.
- Decompile-to-file output that resembles a Core ML graph rather than a
  bundle dump.

## Cross-cutting work (not milestone-gated)

These can progress independently of the validation-oracle blocker:

- **Loader:** Investigate `.mlmodelc` package internals and identify the
  blob layout that holds the ANE payload. Even without ISA knowledge a
  proper loader can extract payloads and present them in Ghidra.
- **Scripts:** Continue porting analysis scripts from the intelgpu sister
  project as new analysis dimensions become relevant.
- **Test harness:** Expand `tests/programs/` if/when public sample ANE
  programs become available.
- **Documentation:** Keep `docs/REFERENCES.md` current as new community RE
  work appears.

## Risk: speculative output mistaken for ground truth

The biggest project risk is an analyst publishing ANE analysis derived
from this module without flagging the speculative status. Mitigations
shipped in M1:

- README leads with a bold UNVALIDATED warning.
- `docs/ENCODING.md` opens with a callout box.
- Every opcode row in `docs/opcodes.csv` carries an `UNVALIDATED-<key>`
  source tag (enforced by a test).
- `RISK_ASSESSMENT.md` flags the medium information-disclosure risk.
- Analysis scripts print "(SPECULATIVE)" banners.

These cannot prevent misuse but make it hard for a downstream consumer to
miss the status.
