# Apple Neural Engine — Speculative Encoding Reference

> **UNVALIDATED. EVERY FIELD WIDTH, FIELD POSITION, AND OPCODE VALUE IN THIS
> DOCUMENT IS A GUESS.** Apple publishes no ANE ISA. There is no public
> reference disassembler. The encoding model below is derived from indirect
> evidence published by community RE projects (chiefly
> [`hollance/neural-engine`](https://github.com/hollance/neural-engine) and
> [tinygrad's `extra/accel/ane`](https://github.com/tinygrad/tinygrad)). Treat
> everything as a working hypothesis pending a validation oracle.

## Why this is unvalidated

Compare ANE to its peers:

| Accelerator     | ISA reference | Open assembler/disasm | Status |
|-----------------|---------------|------------------------|--------|
| Intel Xe / Gen  | Public PRM    | `iga64` (IGC)          | Fully documented |
| AMD GCN/RDNA    | Public ISA    | LLVM in-tree           | Fully documented |
| NVIDIA SASS     | Undocumented  | extensive community RE | Partially documented |
| Google TPU      | Academic refs | Limited (`libtpu` closed) | Partially documented |
| **Apple ANE**   | **None**      | **None**               | **Effectively black box** |

Apple has the most aggressive non-disclosure posture of any vendor in the
ML-accelerator space. There is no LLVM backend, no academic teardown that
publishes encodings, and the IR submitted by Core ML / Espresso is opaque
even to most Apple engineers outside the ANE compiler team.

This document captures what the public RE community has *inferred* — not
what Apple has *confirmed*.

## Speculative model

The model encoded in `data/languages/ane_*.slaspec` is:

```
 ANE command-buffer entry (32 bits, little-endian) — UNVALIDATED
 31                    24 23                    16 15                     8 7                      0
 +------------------------+------------------------+------------------------+------------------------+
 |        desc_idx        |        reserved        |        op_flags        |         opcode         |
 |        [31:24]         |        [23:16]         |        [15:8]          |          [7:0]         |
 +------------------------+------------------------+------------------------+------------------------+
```

| Bits   | Field      | Description (UNVALIDATED)                                        |
|--------|------------|------------------------------------------------------------------|
| [7:0]  | opcode     | Primitive selector. M1 binds 0x00..0x0A; 0x10..0xFF = unknown.   |
| [15:8] | op_flags   | Bundle framing flags (bundle_start, bundle_end, barrier, sync).  |
| [23:16]| reserved   | Reserved / version / chip-revision bits.                         |
| [31:24]| desc_idx   | Descriptor-table index. Real arguments live in the descriptor.   |

### Why 32 bits

Tinygrad's `ane.py` exploration code reads command buffers from the
`H11ANEInterface` userspace surface and reports 4-byte aligned entries.
Hollemans independently describes ANE programs as "lists of layer descriptor
references". A 32-bit word per entry is the minimal plausible width that
fits a one-byte opcode + flag byte + reserved byte + index byte. Real
generations may use a wider entry (64- or 128-bit) — this is a starting
point, not a fixed conclusion.

### Why a descriptor index instead of inline operands

Every public RE source agrees that ANE primitives reference *descriptors*
(typed structures of shape, stride, dtype, padding, fused activation, ...)
rather than carrying operands inline. Whether the entry encodes the
descriptor address, an index into an on-chip descriptor table, or a hash
into a slab allocator is not known. We model it as an 8-bit table index
purely to keep the M1 scaffold testable.

## Speculative opcode set (M1)

Opcodes 0x00..0x0F are reserved for the M1 explicit set. Everything else
falls through to the `unk_bundle` catch-all so the disassembler still emits
*something* for every word.

| Hex  | Mnemonic              | Pcodeop family              | Source citation       |
|------|-----------------------|------------------------------|------------------------|
| 0x00 | `nop`                 | `AneNop`                    | UNVALIDATED-hollance   |
| 0x01 | `bundle_start`        | `AneBundleStart`            | UNVALIDATED-tinygrad   |
| 0x02 | `bundle_end`          | `AneBundleEnd`              | UNVALIDATED-tinygrad   |
| 0x03 | `conv2d`              | `AneConv`                   | UNVALIDATED-hollance   |
| 0x04 | `dconv2d`             | `AneDepthwiseConv`          | UNVALIDATED-hollance   |
| 0x05 | `matmul`              | `AneMatMul`                 | UNVALIDATED-tinygrad   |
| 0x06 | `relu`                | `AneActivationReLU`         | UNVALIDATED-hollance   |
| 0x07 | `pool_max`            | `AnePoolMax`                | UNVALIDATED-hollance   |
| 0x09 | `dma_load`            | `AneDmaLoad`                | UNVALIDATED-tinygrad   |
| 0x0A | `dma_store`           | `AneDmaStore`               | UNVALIDATED-tinygrad   |

Opcode `0x08` is reserved for `pool_avg` (declared pcodeop, no constructor
in M1 to avoid claiming a slot we can't justify).

## What we know we don't know

1. **Real bundle width.** 32 bits is the minimal plausible value, not a
   confirmed one. ANEv4 (M3/M4) is plausibly wider.
2. **Real opcode count.** Apple's `Espresso::ANEProgram` IR enumerates on
   the order of 40-60 layer primitives; the current 10 are the most common.
3. **Real flag bits.** `op_flags` is a byte but its bit assignments are
   pure guesswork. Hollemans mentions "bundle markers" without bit detail.
4. **Real descriptor layout.** No public source has published a byte-exact
   descriptor decode. We model them as 8-bit indices into an opaque table.
5. **Per-generation drift.** ANEv1 (A11) and ANEv4 (M4) almost certainly
   differ — wider buffers, more dtypes, possibly a different opcode space.
   M1 uses the same topic .sinc set for all four; refine when evidence
   forces a fork.

## Validation plan (blocked)

The canonical loop documented in the intelgpu sister project —
**unknown bytes → reference disassembler → match → fix SLEIGH** — does not
work for ANE because step 2 has no public tool. Validation is blocked
until one of:

- An Apple-internal disassembler / encoder reference becomes available.
- The tinygrad ANE harness matures into a round-trip "compile → submit →
  observe output → compare" oracle.
- A community project publishes a byte-exact ANE program corpus with
  human-annotated decodes.

Until then, every constructor added to this module is a hypothesis.

## References

See [`REFERENCES.md`](REFERENCES.md) for the full citation list.
