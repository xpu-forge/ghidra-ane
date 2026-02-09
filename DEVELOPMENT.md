# Development guide — ghidra-ane

## Prerequisites

- Ghidra 12.0.4+ unpacked locally; set `GHIDRA_INSTALL_DIR` before building.
- JDK 21 (Temurin recommended).
- Gradle 8.5+ (Ghidra's `buildExtension.gradle` brings its own toolchain
  configuration, but a top-level Gradle install is convenient).
- Python 3.12+ for scripts/tests.

## Layout reminders

The Sleigh module follows Ghidra's standard `Ghidra/Processors/<Name>/`
convention, flattened into this repo's `data/languages/`. Per-generation
slaspecs `@include` the shared `ane_base.sinc`.

When adding a new generation:

1. Add a `<language>` entry to `data/languages/ane.ldefs`.
2. Add a new `ane_<gen>.slaspec` that `@include`s `ane_base.sinc`.
3. Re-run `sleigh -a data/languages` to confirm the spec compiles.
4. Update `README.md` table and `AneAnalyzer.canAnalyze` if needed.

## Common Gradle tasks

```bash
gradle buildExtension       # produces dist/*.zip for Ghidra install
gradle clean                # remove build/ and dist/
gradle test                 # JUnit tests (none yet)
```

## SLEIGH iteration loop

```bash
# Compile in place to see syntax errors quickly:
$GHIDRA_INSTALL_DIR/support/sleigh data/languages/ane_v1.slaspec

# Compile all variants:
$GHIDRA_INSTALL_DIR/support/sleigh -a data/languages

# After edits, rebuild the extension and reinstall via Ghidra UI:
gradle buildExtension
```

## Command-buffer caveat

SLEIGH models one mnemonic per address; ANE programs are structured as
command buffers describing layer operations rather than a conventional
linear instruction stream. Two viable strategies:

1. **Bundle-as-instruction** — treat each command-buffer entry as one
   composite instruction with sub-operations (preferred once the entry
   width is established).
2. **Slot-by-slot with bundle-start/end pcodeops** (current scaffold
   approach) — emit `AneBundleStart` / `AneBundleEnd` pcodeops at packet
   boundaries so downstream analyzers can reassemble layer descriptors.

## Recovering encodings

Useful artifacts to mine:

- `.mlmodelc` directories produced by `coremlc` from `.mlmodel` /
  `.mlpackage` sources — the `model.espresso.net` / `.shape` /
  `.weights` files plus any ANE-specific blob.
- The AppleNeuralEngine and ANEServices kexts (macOS) — string-mining and
  IOKit surface inspection.
- The `H11ANEInterface` userspace framework on macOS.
- Public RE work:
  - geohot / tinygrad's ANE exploration in `tinygrad/runtime/ops_clang.py`
    and related issues / PRs.
  - Matthijs Hollemans's `hollance/neural-engine` GitHub repo and blog
    posts ("Apple Neural Engine: A Look Inside" series).
  - Asahi Linux mailing list / wiki notes touching on ANE peripherals.
- Core ML profiler traces — operation names and approximate cycle counts.

## CI

`.github/workflows/ci.yml` runs on push/PR:

- Python lint (black/flake8/isort) — currently lenient (`|| true`).
- Java build via `gradle buildExtension`.
- `sleigh -a data/languages` to validate the SLEIGH module.
- Pytest for `tests/`.
- Trivy filesystem scan.

`.github/workflows/release.yml` runs on `v*` tags and creates a GitHub
release with the extension ZIP and SHA256SUMS.
