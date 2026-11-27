<!-- Copyright 2026 Christopher Wright; SPDX-License-Identifier: AGPL-3.0-or-later -->
# ghidra-ane

A Ghidra processor module for disassembling **Apple Neural Engine (ANE)**
accelerator binaries (ANEv1 through ANEv4).

> **STATUS: SPECULATIVE M1–M3 SCAFFOLD — EVERY OPCODE IS UNVALIDATED.**
> Apple publishes no ANE ISA. No public reference disassembler exists.
> The SLEIGH constructors in this repo are working hypotheses derived
> from community reverse-engineering writeups (chiefly Hollemans's
> `neural-engine` and tinygrad's `extra/accel/ane`). Validation is
> **blocked** until an Apple-internal reference or a tinygrad-style
> round-trip RE oracle becomes available. See
> [`docs/ENCODING.md`](docs/ENCODING.md) and
> [`docs/REFERENCES.md`](docs/REFERENCES.md) for the full caveats.

## Not the GPU

The Apple Neural Engine is a *dedicated matrix / convolution accelerator
block* on Apple Silicon SoCs — a separate hardware unit from the AGX GPU.
If you are looking for the **AGX GPU** target, see the sister repo
[ghidra-applegpu](https://github.com/xpu-forge/ghidra-applegpu). This
repo (`ghidra-ane`) targets the **Neural Engine only**.

The ANE was first introduced on A11 Bionic in 2017 and is present on
every shipping A- and M-series chip since. It is driven by Apple's
**Core ML / Espresso** framework, which lowers neural network graphs into
an opaque IR and submits command buffers through the `AppleNeuralEngine`
and `ANEServices` kernel extensions on macOS / iOS.

| Generation | SoCs                          | Variant ID         | Status            |
|------------|-------------------------------|--------------------|-------------------|
| ANEv1      | A11 / A12 / A13               | `ANE:LE:64:v1`     | M1–M3 (UNVALIDATED) |
| ANEv2      | A14, M1                       | `ANE:LE:64:v2`     | M1–M3 (UNVALIDATED) |
| ANEv3      | A15 / A16, M2                 | `ANE:LE:64:v3`     | M1–M3 (UNVALIDATED) |
| ANEv4      | A17 / A18, M3 / M4 (16+ core) | `ANE:LE:64:v4`     | M1–M3 (UNVALIDATED) |

The "generation" labels above are an informal grouping commonly used by
RE researchers; Apple itself does not publish a public revision number
for the ANE.

## What's here (M1–M3)

```
ghidra-ane/
├── data/languages/             # SLEIGH module (speculative)
│   ├── ane.ldefs               # variant registry
│   ├── ane.pspec               # processor spec
│   ├── ane.cspec               # compiler spec (placeholder ABI)
│   ├── ane_base.sinc           # registers, tokens, pcodeops
│   ├── ane_descriptor.sinc     # descriptor scaffolding
│   ├── ane_conv.sinc           # conv2d, dconv2d and the M2 conv forms
│   ├── ane_matmul.sinc         # matmul and the M3 matmul forms
│   ├── ane_pool.sinc           # pool_max, pool_avg, pool_global, pool_l2
│   ├── ane_activation.sinc     # relu, gelu, sigmoid, tanh, …
│   ├── ane_elementwise.sinc   # elw_* (M3)
│   ├── ane_dma.sinc           # dma_load, dma_store
│   ├── ane_flow.sinc          # nop, bundle_start, bundle_end
│   ├── ane_misc.sinc          # unk_bundle catch-all
│   ├── ane_v1.slaspec          # per-gen entry points (all UNVALIDATED)
│   ├── ane_v2.slaspec
│   ├── ane_v3.slaspec
│   └── ane_v4.slaspec
├── src/main/java/ane/
│   └── AneAnalyzer.java       # post-disassembly analyzer (skeleton)
├── scripts/                    # Ghidra Java scripts + Python tools
│   ├── DumpUnknown.java
│   ├── AnalyzeAne.java
│   ├── DecompToFile.java
│   ├── PrintDisassembly.java
│   ├── DecompileTest.java
│   ├── DisassembleAll.java
│   ├── DisassembleEntry.java
│   ├── decode_coverage.py
│   ├── opcode_frequency.py
│   ├── validate_sleigh.sh
│   ├── ci_test.sh
│   ├── ane_compile_oracle.py   # level-1 Espresso layer catalog (macOS only)
│   └── generate_sbom.py
├── docs/
│   ├── ANE_OPS_FROM_FRAMEWORK.md  # op names from ANECompiler.framework
│   ├── ANE_THREE_LEVEL_CATALOG.md # Espresso / ANECompiler / bytecode levels
│   ├── ENCODING.md             # speculative encoding (UNVALIDATED)
│   ├── opcodes.csv             # every row source="UNVALIDATED-..."
│   ├── REFERENCES.md           # citation graph
│   ├── RISK_ASSESSMENT.md
│   ├── STIG_CHECKLIST.md
│   └── SUPPLY_CHAIN.md
├── tests/
│   ├── conftest.py             # synthetic raw-bundle fixtures
│   ├── test_sleigh_compile.py  # spec presence + sleigh -a check
│   ├── test_decode_coverage.py # plumbing tests for decode_coverage.py
│   ├── test_espresso_layer_catalog.py # checks the Espresso layer snapshot
│   └── corpus/espresso_layers.json    # level-1 layer catalog snapshot
├── PLAN.md                     # M1→M5 plan with blocker notes
├── PROVENANCE.md               # validation status
└── build.gradle, ghidra.gradle, settings.gradle, extension.properties
```

## M1 + M2 speculative opcode set

The table below lists the M1 and M2 rows (opcodes `0x00..0x0F`). M3 adds
20 more in `0x11..0x37` (matmul variants, activations, pools and
elementwise ops); `docs/opcodes.csv` has all 36 rows. Opcodes not listed
there fall through to
the `unk_bundle` catch-all (which still produces disassembly output rather
than `UNKNOWN`). Every row of `docs/opcodes.csv` carries
`source="UNVALIDATED-<citation_key>"`. M2 forms are 8 bytes (32-bit bundle
header + 32-bit `desc_word` exposing named field views for kernel size,
stride, padding mode, dilation, fused activation, quantization mode).

| Hex  | Mnemonic                    | Len | Pcodeop                       | Phase |
|------|-----------------------------|-----|-------------------------------|-------|
| 0x00 | `nop`                       | 4B  | `AneNop`                      | M1    |
| 0x01 | `bundle_start`              | 4B  | `AneBundleStart`              | M1    |
| 0x02 | `bundle_end`                | 4B  | `AneBundleEnd`                | M1    |
| 0x03 | `conv2d`                    | 4B  | `AneConv`                     | M1    |
| 0x03 (op_flags=0x10) | `conv2d.relu`   | 8B | `AneConv`+`AneActivationReLU` | M2 |
| 0x03 (op_flags=0x20) | `conv2d.gelu`   | 8B | `AneConv`+`AneActivationGELU` | M2 |
| 0x04 | `dconv2d`                   | 4B  | `AneDepthwiseConv`            | M1    |
| 0x05 | `matmul`                    | 4B  | `AneMatMul`                   | M1    |
| 0x06 | `relu`                      | 4B  | `AneActivationReLU`           | M1    |
| 0x07 | `pool_max`                  | 4B  | `AnePoolMax`                  | M1    |
| 0x08 | `conv1d`                    | 8B  | `AneConv`                     | M2    |
| 0x09 | `dma_load`                  | 4B  | `AneDmaLoad`                  | M1    |
| 0x0A | `dma_store`                 | 4B  | `AneDmaStore`                 | M1    |
| 0x0B | `conv3d`                    | 8B  | `AneConv`                     | M2    |
| 0x0C | `conv_depthwise_expanded`   | 8B  | `AneDepthwiseConv`            | M2    |
| 0x0D | `conv_transposed`           | 8B  | `AneConv`                     | M2    |
| 0x0E | `conv_grouped`              | 8B  | `AneConv`                     | M2    |
| 0x0F | `conv2d_dilated`            | 8B  | `AneConv`                     | M2    |

## Why this is hard

Apple has the **most aggressive non-disclosure posture** of any vendor in
the ML-accelerator space. Compared to peers:

- NVIDIA SASS is undocumented but extensively reversed (decuda, NervanaSys,
  envytools, and the constant work behind ghidra-cuda).
- AMD GCN/RDNA/CDNA has full LLVM backends in-tree.
- Intel Xe / Gen has an open ISA reference.
- Google TPU has academic ISCA papers describing the microarchitecture even
  though `libtpu` itself is closed.

For the ANE there is **none of that**. There is no ISA reference, no
in-tree LLVM backend, no academic teardown that publishes encodings, and
the IR submitted by Core ML / Espresso is opaque even to most Apple
engineers outside the ANE compiler team. As a result this module starts
from a much smaller knowledge base than its sister repos and will remain
speculative until one of the validation paths in `PLAN.md` matures.

## Public reverse-engineering references

This module draws on (and acknowledges) the following community RE work.
None of these provide a complete ISA; treat them as starting points. See
[`docs/REFERENCES.md`](docs/REFERENCES.md) for the full citation graph.

- **tinygrad / geohot's ANE exploration** — early-stage probing of the
  `H11ANEInterface` userspace surface on macOS, attempts at running Core
  ML workloads via direct ANE submission.
- **Matthijs Hollemans — `hollance/neural-engine`** — long-running GitHub
  repository and blog series ("Apple Neural Engine: A Look Inside") that
  catalogs what Core ML exposes about the ANE and how various model
  operations route to it.
- **Asahi Linux** — peripheral reversing around the ANE block.
- **Apple's public Core ML and `coremltools` documentation** — useful for
  understanding the *graph* layer that lowers to the ANE.

## Building

Requires Java 21+ and Gradle 8.5+.

```bash
export GHIDRA_INSTALL_DIR=/path/to/ghidra_12.0.4_PUBLIC
gradle buildExtension
```

This produces `dist/ghidra_<version>_ghidra-ane.zip`. Install via
**File → Install Extensions** in Ghidra.

### Verify SLEIGH compilation

```bash
$GHIDRA_INSTALL_DIR/support/sleigh -a data/languages
```

The specs compile to a valid `.sla` per generation but only decode the
36 speculative opcodes in `docs/opcodes.csv` explicitly. Everything else
falls through to `unk_bundle`.

### Run tests

```bash
python3 -m pytest tests/ -v
bash scripts/ci_test.sh
```

## How to contribute a generation

1. Recover encoding evidence (Core ML / Espresso compiler output,
   `.mlmodelc` payloads, ANE driver string-mining, sample binaries).
2. Update `docs/opcodes.csv` and `docs/ENCODING.md` with new findings,
   keeping the `UNVALIDATED-<key>` source markers until you have round-trip
   evidence.
3. Refine the relevant topic .sinc files
   (`ane_conv.sinc`, `ane_matmul.sinc`, ...).
4. Update `AneAnalyzer.java` to add annotation passes (layer
   reconstruction, DMA descriptors, sync flags, etc.).
5. `bash scripts/validate_sleigh.sh` and `python3 -m pytest tests/`.

## Related repositories

- [ghidra-cuda](https://github.com/xpu-forge/ghidra-cuda) — NVIDIA SASS
- [ghidra-amdgpu](https://github.com/xpu-forge/ghidra-amdgpu) — AMD RDNA/CDNA
- [ghidra-intelgpu](https://github.com/xpu-forge/ghidra-intelgpu) — Intel Gen9–Xe2
- [ghidra-applegpu](https://github.com/xpu-forge/ghidra-applegpu) — Apple AGX GPU (**not** the ANE)
- [ghidra-tpu](https://github.com/xpu-forge/ghidra-tpu) — Google TPU

## Licence

AGPL-3.0-or-later. Copyright (c) 2026 Christopher Wright.

Free for academic, personal, and open-source use: use it, modify it, and
redistribute it, provided you release your changes under the same licence.
This includes running it as a network service — the AGPL's section 13 applies.

If you cannot or do not wish to comply with the AGPL — for example, to use
this module inside a proprietary product — a separate commercial licence is
available. Contact the copyright holder at cwright7101@gmail.com or via
https://github.com/cwright7101.

Contributions are welcome; see [CONTRIBUTING.md](CONTRIBUTING.md). Note that
contributors are asked to grant an additional licensing right so that the
commercial option above can continue to be offered.
