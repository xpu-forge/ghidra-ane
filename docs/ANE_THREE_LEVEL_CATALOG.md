# ANE pipeline — three encoding levels and the oracle picture

ANE work has historically been described as "no public oracle exists." That
framing was too coarse. The pipeline has **three distinct encoding levels**;
oracles exist for the first two on this host (`coremlc` for level 1,
`ANECompiler.framework` symbol exports for level 2) and only the third
(actual ANE bytecode) remains gated on deeper RE.

## The three levels

```
CoreML .mlmodel / .mlpackage
       │
       │ coremlc compile
       ▼
[1]  Espresso layer JSON          ← `model.espresso.net`, human-readable
       │                            captured by `scripts/ane_compile_oracle.py`
       │ (Espresso runtime, on-device)
       │
       │ Espresso decides per-layer compute unit (CPU / GPU / ANE);
       │ for ANE-eligible layers it lowers to ANECompiler layer descs
       ▼
[2]  ANECompiler layer descriptors ← `_ANEC<Op>LayerDescInitialize` etc.
       │                              symbol-exported by ANECompiler.framework
       │                              documented in
       │                              `docs/ANE_OPS_FROM_FRAMEWORK.md`
       │
       │ _ANECCompile / _ANECCompileOffline
       ▼
[3]  ANE bytecode                  ← never written to disk in the normal flow;
                                     submitted via XPC to ANEServices →
                                     kernel driver → ANE silicon
```

This module's SLEIGH grammar targets **level 3**. The current
`docs/opcodes.csv` is speculative because no level-3 corpus has been
captured here. Levels 1 and 2 are both *now* documented authoritatively.

## Level 1 — Espresso layer types (oracle: `coremlc`)

`coremlc` is shipped with Xcode and runs locally on any macOS host:

```sh
xcrun coremlc compile model.mlmodel /tmp/out
cat /tmp/out/model.mlmodelc/model.espresso.net  # human-readable JSON
```

`scripts/ane_compile_oracle.py` automates this across a set of
synthesised single-op CoreML models built via `coremltools`'s
`NeuralNetworkBuilder` (activation × 7+, convolution, inner_product,
batchnorm, softmax_nd, pooling, concat_nd, reshape_static, padding,
elementwise_add, upsample_nearest, transpose, argmax).

The committed snapshot is `tests/corpus/espresso_layers.json`. As of the
last refresh on macOS 15 with `coremltools` 9.0:

  13 unique Espresso layer types from 20 synthesised models:
    activation, batchnorm, convolution, elementwise, general_concat,
    general_padding, inner_product, pool, reshape, softmax_nd, topk,
    transpose, upsample

The catalog also records the parameter-key schema per layer type
(`by_layer_type[T].fields`) and which synthesised op produced each type
(`by_op_tag[T].layers[]`), so the gap between high-level CoreML ops and
Espresso layer names is visible row-by-row.

Tests: `tests/test_espresso_layer_catalog.py` verifies the committed
snapshot is well-formed and covers a fixed floor of expected types. The
opt-in `test_oracle_refresh_matches_committed` (set `RUN_ANE_ORACLE=1`)
re-runs the driver and asserts no committed type has disappeared.

## Level 2 — ANECompiler layer types (oracle: `ANECompiler.framework`)

50 authoritative op names extracted statically from the framework's
exported symbols (a private system framework) — see `docs/ANE_OPS_FROM_FRAMEWORK.md` for the
full catalog and reproducible extraction recipe (`xcrun dyld_info
-exports …`).

These are Apple's compiler-side names; they are PascalCase and partially
overlap with level 1's lowercase Espresso names (e.g. Espresso
`convolution` → ANECompiler `Conv`; Espresso `inner_product` →
ANECompiler `Linear`). The two are NOT in 1:1 correspondence — Espresso
emits more layer types than ANECompiler accepts (CPU/GPU fallback ops
have no ANE form), and ANECompiler exposes some ops (e.g. `SDPA`, `NMS`,
`TopK`) that the corpus doesn't currently exercise at level 1.

## Level 3 — ANE bytecode (no oracle yet)

The ANE-instruction byte stream that the kernel driver executes is
ephemeral in the normal flow: produced in-process by `_ANECCompile`
inside the loading process, handed to the driver via XPC, never
serialised to disk. To capture it we'd need one of:

1. **Programmatic `_ANECCompileOffline`**: `dlopen(ANECompiler)`, build
   an `ANECConvLayerDesc` (etc.) by calling
   `_ANECConvLayerDescInitialize`, then call `_ANECCompileOffline` on
   it. This requires reverse-engineering the function signatures (no
   public headers); a follow-up task. Single-op inputs would isolate
   per-op encoding patterns, exactly mirroring the rvv / amdgpu strong
   validation approach.
2. **ANEServices XPC interception**: hook `ANEServicesDeviceOpen`/Submit
   calls. More invasive (needs entitlements / SIP-aware tooling).
3. **Dynamic trace via Instruments' Neural Engine instrument**: shows
   what's running but not the binary stream.

## Cross-reference matrix

Where ghidra-ane's current `docs/opcodes.csv` lines map to Apple-level
names (best-effort mapping; current names were derived speculatively
from community RE before either Apple oracle was available here):

| `opcodes.csv` mnemonic | Espresso (level 1) | ANECompiler (level 2) |
|------------------------|---------------------|------------------------|
| `conv2d` | `convolution` | `Conv` |
| `matmul` | `inner_product` | `Linear` or `MatrixMult` |
| `add` / `mul` | `elementwise` | `ElementWise` or `ScaledElementWise` |
| `relu` / `sigmoid` / `gelu` / `tanh` | `activation` (with `non_linearity` field) | `Neuron` (with sub-type) |
| `softmax` | `softmax_nd` | `Softmax` |
| `concat` | `general_concat` | `Concat` |
| `pool*` | `pool` (with `mode` field) | `Pool` |
| `reshape` | `reshape` | `Reshape` |
| `pad*` | `general_padding` | `Pad` |
| `flatten` | `flatten` | `Flatten` |
| `transpose` | `transpose` | `Transpose` |
| `bundle_start` / `bundle_end` | (no equivalent) | (likely `GOC` / `RingBufferWriter`?) |
| (no current mnemonic) | `batchnorm` | (no direct — fused into `Conv` desc or `Neuron` on ANE) |
| (no current mnemonic) | `load_constant` | (no equivalent — a weights ref) |
| (no current mnemonic) | `upsample` | `Resample` / `Resize` / `ResizeAs` |
| (no current mnemonic) | `expand_dims` / `squeeze` / `split_nd` / `gather_nd` / `topk` / `get_shape` | various PascalCase analogues |

## What this enables

- A **regression gate**: any future change to ghidra-ane that drops an
  op covered by an Apple oracle gets flagged by the test rather than
  silently shipped.
- A **coverage compass**: rather than guessing what ANE ops exist,
  ghidra-ane's `opcodes.csv` can be expanded against the union of
  levels 1 and 2 (using PascalCase for naming consistency with Apple's
  own catalog).
- A **next-step roadmap**: programmatic `_ANECCompileOffline` is the
  one bounded RE step left to unlock level 3 byte oracle.
