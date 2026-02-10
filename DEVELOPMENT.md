# Development Guide

## Project Overview

Ghidra processor module for Apple Neural Engine (ANEv1–v4) bundle
disassembly and (eventually) decompilation.

> **No public reference disassembler exists for ANE. Validation is blocked
> until either internal Apple references or a tinygrad-style RE oracle
> becomes available.** Until then, every SLEIGH constructor in this module
> is a hypothesis labeled `UNVALIDATED` in `docs/opcodes.csv` and the
> ENCODING.md header.

**Project stats (M1):** 10 explicit speculative constructors + 1 catch-all
across 9 topic .sinc files, 4 architecture variants (v1–v4), 11
analysis/build scripts, 2 Java core classes (placeholder loader +
placeholder analyzer), 33 passing tests.

## Quick Start

```bash
export GHIDRA_INSTALL_DIR=/path/to/ghidra_12.0.4_PUBLIC
export JAVA_HOME=/path/to/jdk21

gradle buildExtension
python3 -m pytest tests/ -v
bash scripts/validate_sleigh.sh
```

## Build Commands

```bash
gradle buildExtension       # produces dist/*.zip for Ghidra install
gradle clean                # remove build/ and dist/
$GHIDRA_INSTALL_DIR/support/sleigh -a data/languages
python3 -m pytest tests/ -v
bash scripts/ci_test.sh
```

## Key Architecture Decisions

### 1. Speculative bundle model

ANE programs are not linear instruction streams. They are command-buffer
entries that name a layer primitive (conv, matmul, pool, activation,
elementwise, reshape, DMA) and reference an off-program descriptor
structure for the actual operand metadata.

The SLEIGH module models this as a **32-bit `bundle_hdr` token**:

```
 31              24 23              16 15               8 7                0
 +-----------------+-----------------+-----------------+------------------+
 |    desc_idx     |    reserved     |    op_flags     |      opcode      |
 +-----------------+-----------------+-----------------+------------------+
```

| Bits   | Field      | Notes (UNVALIDATED)                                  |
|--------|------------|------------------------------------------------------|
| [7:0]  | `opcode`   | Primitive selector. M1 set: 0x00..0x0A.             |
| [15:8] | `op_flags` | Bundle framing (start, end, barrier, sync).         |
| [23:16]| `reserved` | Reserved / version / chip rev.                      |
| [31:24]| `desc_idx` | Descriptor-table index.                             |

This is the smallest plausible width that fits "byte opcode + byte flags +
reserved byte + index byte". Real generations may use wider entries.

### 2. M1 explicit opcode set (UNVALIDATED)

| Hex  | Mnemonic        | File                 | Source citation        |
|------|-----------------|-----------------------|------------------------|
| 0x00 | `nop`           | `ane_flow.sinc`       | UNVALIDATED-hollance   |
| 0x01 | `bundle_start`  | `ane_flow.sinc`       | UNVALIDATED-tinygrad   |
| 0x02 | `bundle_end`    | `ane_flow.sinc`       | UNVALIDATED-tinygrad   |
| 0x03 | `conv2d`        | `ane_conv.sinc`       | UNVALIDATED-hollance   |
| 0x04 | `dconv2d`       | `ane_conv.sinc`       | UNVALIDATED-hollance   |
| 0x05 | `matmul`        | `ane_matmul.sinc`     | UNVALIDATED-tinygrad   |
| 0x06 | `relu`          | `ane_activation.sinc` | UNVALIDATED-hollance   |
| 0x07 | `pool_max`      | `ane_pool.sinc`       | UNVALIDATED-hollance   |
| 0x09 | `dma_load`      | `ane_dma.sinc`        | UNVALIDATED-tinygrad   |
| 0x0A | `dma_store`     | `ane_dma.sinc`        | UNVALIDATED-tinygrad   |

Opcodes `0x10..0xFF` fall through to the `unk_bundle` catch-all in
`ane_misc.sinc` so the disassembler still produces output for unrecognized
bytes rather than `UNKNOWN`.

### 3. Catch-all over claim

The two-arm `unk_bundle` constructor in `ane_misc.sinc` matches any opcode
with `opcode_hi != 0`. Sleigh does not allow arbitrary `>=` comparisons in
constraint expressions, so we enumerate the 15 high-nibble values
(0x1..0xF) explicitly. This keeps the M1 set (`opcode_hi=0`) unambiguous
without claiming the rest of the opcode space.

### 4. No flow control, no calling convention

There is no observed branching ISA inside ANE programs. Control flow lives
on the CPU-side Core ML / Espresso runtime. The `.cspec` defines a
placeholder `__ane_kernel` prototype only so the decompiler has something
to bind to — it does NOT represent a real Apple ABI.

### 5. No public container format

Apple does not ship ANE programs in any standard object format (no
EM_CUDA / EM_AMDGPU / EM_INTELGT equivalent). `AneLoader.java` is a
no-op subclass of `RawBinaryLoader`; users import with the appropriate
`ANE:LE:64:vN` language manually.

## File Layout

See the table in [`README.md`](README.md#whats-here-m1).

## Adding a new (speculative) primitive

1. **Pick an opcode value.** Use `0x10..0xFF` for new speculation; keep
   `0x00..0x0F` reserved for the M1 explicit set unless you have
   crystalline RE evidence to claim a slot.
2. **Pick a topic .sinc** — conv ops in `ane_conv.sinc`, matmul in
   `ane_matmul.sinc`, etc.
3. **Write the constructor:**

```sleigh
:my_op  DescIdx  is opcode=0xNN & DescIdx & op_flags=0 & reserved=0 {
    MyPcodeop(desc_input, desc_output);
}
```

4. **Add the pcodeop** to `ane_base.sinc` (or `ane_descriptor.sinc`).
5. **Update `docs/opcodes.csv`** with the new row, ensuring
   `source="UNVALIDATED-<key>"`.
6. **Recompile:**
   `$GHIDRA_INSTALL_DIR/support/sleigh -a data/languages`
7. **Add a test fixture** in `tests/conftest.py` if the primitive is
   exercised in coverage tests.

## Validation oracle (blocked)

The canonical reversing loop documented in the intelgpu sister project
is:

```
unknown bytes
   |
   v
reference disassembler (iga64)
   |
   v
match encoding -> SLEIGH constructor
   |
   v
sleigh -a -> DumpUnknown.java headless
   |
   v
fixed-point: 0 unknown opcodes left
```

For ANE, **step 2 has no public tool**. The validation oracle can come
from one of:

1. **Apple internal references** — an ANE ISA reference or an ANE-aware
   disassembler shipped by Apple. There is no public indication that this
   will happen.
2. **Tinygrad round-trip RE harness** — if tinygrad's `extra/accel/ane`
   matures to the point of "compile a kernel → submit to ANE → read back
   bundles → byte-exact comparison against a model", that compile path
   becomes the oracle.
3. **Community corpus** — a published, byte-exact annotated corpus of
   ANE programs from `.mlmodelc` payloads would let the existing
   coverage tooling drive constructor decisions.

Until any of those exist, this module's output is SPECULATIVE. Tests
exercise the *pipeline*, not the encoding correctness.

## Debugging Tips

### Sleigh compilation errors

```bash
$GHIDRA_INSTALL_DIR/support/sleigh data/languages/ane_v1.slaspec data/languages/ane_v1.sla
```

Common issues:
- **"duplicate constructor"** — two constructors match the same bit
  pattern. The `unk_bundle` catch-all in `ane_misc.sinc` gates on
  `opcode_hi != 0` to avoid colliding with the M1 set; new M1 constructors
  must stay in `opcode_hi=0`.
- **`no viable alternative on GREATEQUAL`** — Sleigh constraints cannot
  use `>=`; enumerate values or use bitfield constraints.

### "Why is everything `unk_bundle`?"

You're not wrong — that is the expected behaviour for any real ANE
program until the M1 opcode hypothesis is replaced with real data. The
catch-all is intentional so the rest of the disassembler doesn't break.

## Commit Guidelines

- Run `python3 -m pytest tests/ -v` before committing
- Run `bash scripts/validate_sleigh.sh` before committing
