# Risk Assessment

## Overview

ghidra-ane is a Ghidra processor module that adds **speculative** Apple
Neural Engine disassembly support. It processes binary input (raw ANE
program bytes, currently imported as raw-binary) within Ghidra's sandboxed
JVM environment.

**Special risk note unique to this module:** every SLEIGH constructor is
`UNVALIDATED`. A user reading disassembly from this module MAY MISTAKE
SPECULATIVE OUTPUT FOR GROUND TRUTH. See "Information disclosure" below.

## Risk Categories

### Input Processing (Low Risk)
- **Raw-binary import**: No custom binary parser or loader yet; users
  import as raw binary with an explicit `ANE:LE:64:vN` language ID.
- **Instruction decoding**: SLEIGH-based decoding is sandboxed within
  Ghidra's framework. Unknown opcodes fall through to `unk_bundle`
  catch-all constructors that emit an opaque `EspressoIntrinsic` pcodeop.

### Supply Chain (Low Risk)
- **No external dependencies**: Build depends only on Ghidra SDK.
- **No network access**: The module operates entirely offline.
- **Pinned Ghidra version**: CI and release download a fixed Ghidra
  release and check its SHA-256; build reproducibility has not been verified.
- **SBOM provided**: CycloneDX SBOM and SHA256SUMS in release artifacts.

### Information Disclosure (Medium Risk — MODULE-SPECIFIC)
- **Speculative output**: Disassembly from this module is a working
  hypothesis, not verified ground truth. Analysts MUST cross-check any
  decoded primitive against external evidence before drawing conclusions.
- **No telemetry or data collection**: The module does not phone home.
- **Local processing only**: All analysis runs on the local machine.

## Mitigations

1. **UNVALIDATED labelling at every layer.** Every opcode entry in
   `docs/opcodes.csv` carries a `source="UNVALIDATED-<key>"` column.
   ENCODING.md leads with a bold UNVALIDATED warning. DEVELOPMENT.md
   explicitly states no validation oracle exists.
2. **Catch-all over claim.** Opcodes outside the M1 set fall through to a
   labeled `unk_bundle` constructor rather than being silently named.
3. **Ghidra JVM sandbox** provides memory safety guarantees for
   import and decoding.
4. **No native code or JNI** in the module.

## Outstanding risks

- An analyst could publish ANE analysis derived from this module without
  flagging it as speculative. The module README, ENCODING.md, and every
  opcode row attempt to make the unvalidated status hard to miss.
- A future opcode landing in the M1 set may turn out wrong once validation
  becomes possible. The risk is contained because the M1 set is small
  (10 constructors) and clearly demarcated.
