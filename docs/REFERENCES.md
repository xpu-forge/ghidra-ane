# References

The ANE has no official ISA reference. This document collects the public
reverse-engineering work this module draws on. None of these sources
publish a complete encoding; each contributes a piece of indirect evidence.

## Primary sources

### Matthijs Hollemans — `hollance/neural-engine`

- Repository: https://github.com/hollance/neural-engine
- Blog series: "Apple Neural Engine: A Look Inside" (multiple posts).
- Contributions to this module:
  - Inventory of layer primitives that route to the ANE (conv, dconv,
    matmul, pool, activation, elementwise, reshape).
  - Observation that programs are command buffers referencing layer
    descriptors, not linear instructions.
  - Notes on activation fusion behavior of the MAC unit.
- Cited as `UNVALIDATED-hollance` in `docs/opcodes.csv`.

### geohot / tinygrad — `extra/accel/ane`

- Repository: https://github.com/tinygrad/tinygrad
- Path of interest: `extra/accel/ane/` (and historical paths under
  `tinygrad/runtime/`).
- Contributions to this module:
  - Direct submission to ANE via `H11ANEInterface` on macOS, including
    raw command-buffer issue.
  - Observation that bundles wrap groups of descriptor references.
  - DMA descriptor presence (external↔on-chip staging).
- Cited as `UNVALIDATED-tinygrad` in `docs/opcodes.csv`.

### Asahi Linux

- Project: https://asahilinux.org
- Wiki / mailing list: https://github.com/AsahiLinux/docs
- Contributions to this module:
  - Power, clock, and interrupt controller surface around the ANE block
    (informs the `register` address space modeling).
  - Confirmation that ANE is a discrete hardware block separate from AGX.

## Tertiary sources

### Apple Core ML / `coremltools`

- Documentation: https://developer.apple.com/documentation/coreml
- Open-source: https://github.com/apple/coremltools
- Contributions:
  - Graph-level vocabulary (layer types, dtype enum, padding modes) that
    descriptor fields presumably encode.
  - `Espresso::ANEProgram` mentions in symbol-mined kext strings (Hollemans
    discusses these).

### IOKit kext surface (string-mining)

- `AppleNeuralEngine.kext`
- `ANEServices.kext`
- `H11ANEInterface.framework`

These are closed Apple binaries; string-mining (`strings`, `class-dump`)
gives method names and IOConnect message selectors but no byte-level
encoding.

## What this module does NOT cite

- Any leaked or non-public Apple documentation.
- Any decompilation of Apple binaries (we use observed *behavior* from
  Hollemans and tinygrad, not their byte-level decompiled internals).

## Adding new citations

When adding an opcode or descriptor field, update `docs/opcodes.csv` with
the appropriate `source` column value (`UNVALIDATED-<citation_key>`) and
add the citation here if it is new. The `<citation_key>` should be:

- `hollance` for the Hollemans writeups
- `tinygrad` for tinygrad runtime work
- `asahi` for Asahi Linux notes
- `coreml` for Core ML / `coremltools` derived inferences

If Apple ever publishes an ANE ISA, drop the `UNVALIDATED-` prefix on the
relevant rows and add an Apple citation entry above.
