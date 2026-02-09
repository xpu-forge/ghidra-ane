# ghidra-ane

A Ghidra processor module for disassembling **Apple Neural Engine (ANE)**
accelerator binaries (ANEv1 through ANEv4).

**Status: scaffold.** The ANE is one of the *least* publicly documented
commercial accelerators shipping today. Apple has published no ISA, no
encoding tables, no microarchitecture reference, and no compiler IR
specification. This repository sets up the language module structure
(`.ldefs` / `.pspec` / `.cspec` / per-generation `.slaspec` skeletons) and
build pipeline so instruction tables can be filled in incrementally as
encodings are recovered. **It does not yet produce useful disassembly.**

## Not the GPU

The Apple Neural Engine is a *dedicated matrix / convolution accelerator
block* on Apple Silicon SoCs — a separate hardware unit from the AGX GPU.
If you are looking for the **AGX GPU** target, see the sister repo
[ghidra-applegpu](https://github.com/cwright7101/ghidra-applegpu). This
repo (`ghidra-ane`) targets the **Neural Engine only**.

The ANE was first introduced on A11 Bionic in 2017 and is present on
every shipping A- and M-series chip since. It is driven by Apple's
**Core ML / Espresso** framework, which lowers neural network graphs into
an opaque IR and submits command buffers through the `AppleNeuralEngine`
and `ANEServices` kernel extensions on macOS / iOS.

| Generation | SoCs                          | Variant ID         | Status   |
|------------|-------------------------------|--------------------|----------|
| ANEv1      | A11 / A12 / A13               | `ANE:LE:64:v1`     | Skeleton |
| ANEv2      | A14, M1                       | `ANE:LE:64:v2`     | Skeleton |
| ANEv3      | A15 / A16, M2                 | `ANE:LE:64:v3`     | Skeleton |
| ANEv4      | A17 / A18, M3 / M4 (16+ core) | `ANE:LE:64:v4`     | Skeleton |

The "generation" labels above are an informal grouping commonly used by
RE researchers; Apple itself does not publish a public revision number
for the ANE.

## What's here

```
ghidra-ane/
├── data/languages/          # SLEIGH module
│   ├── ane.ldefs            # variant registry
│   ├── ane.pspec            # processor spec
│   ├── ane.cspec            # compiler spec (placeholder ABI)
│   ├── ane_base.sinc        # shared address spaces, registers, pcodeops
│   ├── ane_v1.slaspec       # per-gen entry points (currently stubs)
│   ├── ane_v2.slaspec
│   ├── ane_v3.slaspec
│   └── ane_v4.slaspec
├── src/main/java/ane/
│   ├── AneAnalyzer.java     # post-disassembly analyzer (skeleton)
│   └── AneLoader.java       # binary loader (placeholder — raw import)
├── docs/                    # research notes, encoding tables (TBD)
├── scripts/                 # helper scripts (TBD)
├── tests/                   # SLEIGH compile tests (TBD)
└── build.gradle, ghidra.gradle, settings.gradle, extension.properties
```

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
from a much smaller knowledge base than its sister repos.

Specifically:

- The ANE is fed by command buffers describing layer operations (conv,
  matmul, pool, activation, elementwise, reshape), not a conventional
  linear instruction stream.
- Per-layer encoding fields, buffer descriptor layouts, scheduling rules,
  and synchronization primitives are all proprietary.
- The kernel-mode interface (`AppleNeuralEngine.kext`,
  `ANEServices.kext`) wraps everything in IOKit message dispatch, and the
  userspace `H11ANEInterface` framework is the only public-ish boundary.

## Public reverse-engineering references

This module draws on (and acknowledges) the following community RE work.
None of these provide a complete ISA; treat them as starting points.

- **tinygrad / geohot's ANE exploration** — early-stage probing of the
  H11ANE userspace interface on macOS, attempts at running Core ML
  workloads via direct ANE submission. See the tinygrad repo and the
  geohot ANE-related streams / commits.
- **Matthijs Hollemans — `hollance/neural-engine`** — long-running GitHub
  repository and blog series ("Apple Neural Engine: A Look Inside") that
  catalogs what Core ML exposes about the ANE and how various model
  operations route to it.
- **Asahi Linux** — the team reversing Apple Silicon for Linux has
  touched on ANE-adjacent peripherals (clock / power / interrupt
  controllers around the ANE block) even though full ANE driver work is
  not their focus.
- **Apple's public Core ML and `coremltools` documentation** — useful for
  understanding the *graph* layer that lowers to the ANE, even though
  the lowering itself is closed.

If you have additional public RE artifacts to cite, please open a PR
adding them here.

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

The current skeletons compile to a valid `.sla` but only emit
`unk_bundle` placeholder constructors.

## How to contribute a generation

1. Recover encoding evidence (Core ML / Espresso compiler output,
   `.mlmodelc` payloads, ANE driver string-mining, sample binaries).
2. Extend `ane_base.sinc` with shared opcodes / operands you observe.
3. Replace the `unk_bundle` placeholder in the relevant per-generation
   `ane_v*.slaspec` with real instruction / command-buffer constructors.
4. Update `AneAnalyzer.java` to add annotation passes (layer
   reconstruction, DMA descriptors, sync flags, etc.).
5. Add SLEIGH-compile tests under `tests/`.

## Related repositories

- [ghidra-cuda](https://github.com/cwright7101/ghidra-cuda) — NVIDIA SASS
- [ghidra-amdgpu](https://github.com/cwright7101/ghidra-amdgpu) — AMD RDNA/CDNA
- [ghidra-intelgpu](https://github.com/cwright7101/ghidra-intelgpu) — Intel Gen9–Xe2
- [ghidra-applegpu](https://github.com/cwright7101/ghidra-applegpu) — Apple AGX GPU (**not** the ANE)
- [ghidra-tpu](https://github.com/cwright7101/ghidra-tpu) — Google TPU

## License

AGPL-3.0-or-later. Copyright (c) 2026 Christopher Wright.
