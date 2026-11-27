# Apple's authoritative ANE op catalog (extracted from `ANECompiler.framework`)

**Status:** authoritative for operation **NAMES** (Apple's own symbols);
unaltered for opcode **BYTES** (the encoding mapping is still speculative).
This file is the strongest reference we have for the ANE op namespace and
supersedes guesses from earlier community RE catalogs.

## Extraction recipe (reproducible)

Run on any macOS host with Xcode's command-line tools installed:

```sh
FW=/System/Library/PrivateFrameworks/ANECompiler.framework/ANECompiler
xcrun dyld_info -exports "$FW" | grep -oE '_ANEC[A-Z][A-Za-z0-9]+LayerDescInitialize' \
  | sed -E 's/_ANEC(.*)LayerDescInitialize/\1/' | sort -u
xcrun dyld_info -exports "$FW" | grep -oE '_ANECValidate[A-Z][A-Za-z0-9]+Layer\b' \
  | sed -E 's/_ANECValidate(.*)Layer/\1/' | sort -u
```

On macOS 15 the framework binary itself is only resident in
`/System/Library/dyld/dyld_shared_cache_arm64e`; `dyld_info` reads from the
shared cache transparently.

Two ANECompiler export sets surface the catalog:

- `_ANEC<Op>LayerDescInitialize` — the per-op layer-descriptor constructors
  the compiler hands to the kernel driver. 45 ops.
- `_ANECValidate<Op>Layer` — the per-op input validators run before compile.
  Adds 5 ops the LayerDesc set omits: `ArgMinMax`, `Broadcast`, `CrossProduct`,
  `ElementWise`, `GlobalArgMinMax`.

**Snapshot:** macOS 15, Xcode default toolchain.

## The 50 operation names

Grouped by intuitive category. Categories are this document's organisation,
not Apple's — the symbols don't carry one.

### Convolution / matrix / linear (5)
- `Conv` — generic convolution (1D/2D/3D inferred from layer descriptor)
- `CrossCorrelation` — Conv variant without kernel flip
- `Linear` — fully-connected / `y = Wx + b`
- `MatrixMult` — generic matmul
- `AffineTransform` — `y = Ax + b` on tensors (affine layer)

### Element-wise / activation (3)
- `ElementWise` — generic element-wise (validate-only catalog entry)
- `ScaledElementWise` — element-wise with per-channel scale (the LayerDesc form)
- `Neuron` — activation kernel (ReLU / sigmoid / tanh / gelu / etc. as a sub-type inside the descriptor)

### Normalisation (5)
- `InstanceNorm`
- `L2Norm`
- `LayerNorm`
- `LRN` — local-response normalisation
- `MinMaxNorm`

### Reduction / pooling / sort (6)
- `Pool` — max / average / Lp pooling
- `Reduction` — sum / mean / max / min / prod / argmax across dims
- `ArgMinMax` — index-of-extremum (validate-only)
- `GlobalArgMinMax` — global-tensor extremum index (validate-only)
- `Sort`
- `TopK`

### Attention / specialised (2)
- `SDPA` — scaled-dot-product-attention (transformer kernel)
- `NMS` — non-maximum suppression (detection)

### Spatial layout / pixel ops (8)
- `BatchToSpace`
- `SpaceToBatch`
- `ChannelToSpace`
- `SpaceToChannel`
- `PixelShuffle`
- `PixelUnshuffle`
- `Resample`
- `Resize` / `ResizeAs`

### Shape / index / data movement (12)
- `Concat`
- `Broadcast` (validate-only)
- `Flatten`
- `Unflatten`
- `Reshape`
- `Transpose`
- `Pad`
- `Tile`
- `Gather`
- `Shape`
- `InputView` — view/no-op input adapter
- `DynamicSlice` — runtime-indexed slice
- `CropResize` — fused crop + resize (RoI-style)

### Compiler infrastructure (5)
- `GOC` / `DynamicGOC` — graph operator collection (compiler-side group)
- `RingBufferWriter` — streaming I/O sink
- `Dropout` — train-time only
- `Random` — RNG kernel
- `CrossProduct` — tensor cross product (validate-only)

## Gap vs the current ghidra-ane catalog

The current `docs/opcodes.csv` lists 36 lowercased speculative names
(`nop`, `bundle_start`, `conv2d`, `add`, `mul`, …) derived from tinygrad +
Hollemans writeups. NONE of those literal strings appear in Apple's symbol
table — the naming conventions don't overlap. Roughly:

| ghidra-ane current name | Likely Apple equivalent | Notes |
|-------------------------|-------------------------|-------|
| `conv2d` | `Conv` | Apple's `Conv` is rank-generic; 2D-ness is a desc field |
| `matmul` | `MatrixMult` | |
| `add` / `mul` | `ElementWise` or `ScaledElementWise` | Apple folds binary ops into one validator |
| `relu` / `sigmoid` / `gelu` | `Neuron` | activation type is a `Neuron` sub-field |
| `softmax` | `Softmax` | exact match (case differs) |
| `concat` | `Concat` | |
| `reshape` / `flatten` / `transpose` / `pad` | as named | |
| `pool*` | `Pool` | mode is a desc field |
| `bundle_start` / `bundle_end` | (no Apple equivalent) | likely tinygrad's framing, may map to `GOC` / `RingBufferWriter` |

Several Apple ops have **no current ghidra-ane equivalent at all** —
notable candidates for new SLEIGH constructors (still speculative on bytes):
`SDPA`, `NMS`, `TopK`, `LayerNorm`, `InstanceNorm`, `L2Norm`,
`PixelShuffle`/`PixelUnshuffle`, `CropResize`, `DynamicSlice`, `Gather`,
`Tile`, `Resize`/`ResizeAs`, `Resample`, `Random`, `RingBufferWriter`,
`GOC` / `DynamicGOC`.

## What this catalog does NOT give us

- **Opcode byte encoding.** The symbols name operations; they do not pin
  any bit layout. Mapping `Conv` → opcode `0xNN` still requires either:
  - calling `_ANECCompile` / `_ANECCompileOffline` programmatically on a
    known input and inspecting the produced compiler output, OR
  - dynamic-trace RE of the ANEServices XPC submission path.
- **Sub-op enumerations.** `Neuron`'s activation type, `Pool`'s mode,
  `Reduction`'s reducer, etc. are sub-fields inside the layer descriptor
  and require descriptor-struct RE to enumerate.
- **Per-revision differences.** Apple's `_ANECGetDeviceProperty` exposes
  device tiers (A11 ANEv1 through M4 ANEv4-ish); whether the op set
  differs per revision is not visible from exports alone.

## Suggested next steps

1. **Land a `docs/opcodes_apple.csv`** that mirrors `docs/opcodes.csv`'s
   schema but uses Apple's names and tags every row `APPLE-SYMBOL-EXPORT`
   instead of `UNVALIDATED-tinygrad`. Cross-reference each row to the
   existing speculative entry where one exists; the rest go in as
   coverage gaps.
2. **Programmatic-`_ANECCompileOffline` oracle.** Write a tiny driver
   (Objective-C or `dlopen` + `CFDictionaryRef` from Python via PyObjC)
   that compiles a minimal CoreML model containing one of each op, then
   dumps the resulting blob. Diffing single-op outputs would isolate
   per-op encoding patterns. Highest-leverage RE step; bounded.
3. **`Espresso.framework` ObjC class enumeration.** The Mach-O exports
   only show C-level symbols (5 `EspressoBrick*` infrastructure
   symbols); the per-op Espresso brick classes are likely ObjC and live
   in `__objc_classname__`. `class-dump` or `nm -gU` on the framework
   inside the shared cache would surface them and may name additional
   non-ANE-targeted ops (CPU / GPU fallback path).

## License / source note

This file contains operation NAMES extracted from the exported symbol
table of a private system framework on the local machine, for
interoperability /
reverse-engineering documentation. The framework binary itself is not
redistributed; the extraction recipe is included so any reader on macOS
can reproduce the catalog from their own Apple-supplied framework.
