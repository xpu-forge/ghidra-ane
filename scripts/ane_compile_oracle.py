#!/usr/bin/env python3
"""ANE compile-oracle driver — extracts the authoritative Espresso layer
catalog by running CoreML models through Apple's own ``coremlc`` compiler
and parsing the resulting ``model.espresso.net`` JSON.

This is the **level-1 (Espresso) oracle** for ANE work. Three encoding
levels are in play:

  level 1  Espresso layer JSON     (this script captures these)
  level 2  ANECompiler layer types (extracted statically from framework
                                    symbol exports — see
                                    docs/ANE_OPS_FROM_FRAMEWORK.md)
  level 3  ANE bytecode            (generated on-device at load time;
                                    requires programmatic
                                    _ANECCompileOffline RE to capture)

The Espresso level is what user-space coremlc emits, and it pins each
high-level CoreML op's Espresso layer-type name and the parameter schema
it carries. Cross-referencing against the current speculative
``docs/opcodes.csv`` shows where ghidra-ane's catalog uses wrong names or
misses real layer types entirely.

Run with:

    python3 scripts/ane_compile_oracle.py [--out tests/corpus/espresso_layers.json]

Requirements: macOS with Xcode (for ``xcrun coremlc``) and the
``coremltools`` pip package (for synthesising single-op models).
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

try:
    import numpy as np
except ImportError:
    print("error: need numpy (pip install numpy)", file=sys.stderr)
    sys.exit(2)

try:
    import coremltools as ct
    from coremltools.models import MLModel, datatypes
    from coremltools.models.neural_network import NeuralNetworkBuilder
except ImportError:
    print("error: need coremltools (pip install coremltools)", file=sys.stderr)
    sys.exit(2)


# ---------------------------------------------------------------------------
# coremlc runner
# ---------------------------------------------------------------------------

def coremlc_compile(mlmodel_path: Path, outdir: Path) -> Path:
    """Run ``xcrun coremlc compile`` and return the path to the
    ``model.espresso.net`` JSON inside the resulting .mlmodelc bundle."""
    outdir.mkdir(parents=True, exist_ok=True)
    res = subprocess.run(
        ["xcrun", "coremlc", "compile", str(mlmodel_path), str(outdir)],
        capture_output=True, text=True, timeout=120,
    )
    if res.returncode != 0:
        raise RuntimeError(
            f"coremlc failed for {mlmodel_path.name}: {res.stderr.strip() or res.stdout.strip()}"
        )
    candidates = list(outdir.rglob("model.espresso.net"))
    if not candidates:
        raise RuntimeError(f"no model.espresso.net produced for {mlmodel_path.name}")
    return candidates[0]


def parse_espresso_net(path: Path) -> list[dict]:
    """Return the list of layer dicts from a model.espresso.net JSON."""
    with path.open() as f:
        return json.load(f).get("layers", [])


# ---------------------------------------------------------------------------
# Single-op model synthesis
# ---------------------------------------------------------------------------

def _new_builder(input_shape, output_shape=None):
    """Create a 1-input/1-output NeuralNetworkBuilder."""
    inputs = [("input", datatypes.Array(*input_shape))]
    outputs = [("output", datatypes.Array(*(output_shape or input_shape)))]
    return NeuralNetworkBuilder(inputs, outputs, disable_rank5_shape_mapping=True)


def _save(b: NeuralNetworkBuilder, name: str, tmp: Path) -> Path:
    p = tmp / f"{name}.mlmodel"
    MLModel(b.spec).save(str(p))
    return p


def synth_single_op_models(tmp: Path) -> dict[str, Path]:
    """Build minimal one-layer CoreML models per high-level op. Returns
    {tag -> .mlmodel path}. Each is small enough to compile in <2s. Every
    op is wrapped individually so one failure does not block the rest."""
    out: dict[str, Path] = {}

    def attempt(tag: str, fn):
        try:
            out[tag] = fn()
        except Exception as e:  # noqa: BLE001
            print(f"  skip {tag}: {e}", file=sys.stderr)

    # ---- activation family (one example per non-linearity) -----------------
    # Pre-Rank5 CoreML wants NCHW; use (channels, h, w) which becomes
    # (1, C, H, W) inside the engine for spatial ops, or just (C,) for
    # rank-1 outputs.
    activations = [
        ("RELU", None),
        ("SIGMOID", None),
        ("TANH", None),
        ("LEAKYRELU", [0.1]),
        ("ELU", [1.0]),
        ("THRESHOLDEDRELU", [0.5]),
        ("SOFTPLUS", None),
        ("SOFTSIGN", None),
        ("LINEAR", [1.0, 0.0]),
    ]
    for nl, params in activations:
        def make(nl=nl, params=params):
            b = _new_builder((1, 4, 4))
            kwargs = {"params": params} if params is not None else {}
            b.add_activation(
                name=f"act_{nl.lower()}", non_linearity=nl,
                input_name="input", output_name="output", **kwargs,
            )
            return _save(b, f"act_{nl.lower()}", tmp)
        attempt(f"activation_{nl.lower()}", make)

    # ---- convolution (needs rank-4 NCHW input) ----------------------------
    def make_conv():
        b = _new_builder((1, 1, 8, 8), (1, 4, 6, 6))
        b.add_convolution(
            name="conv2d", kernel_channels=1, output_channels=4,
            height=3, width=3, stride_height=1, stride_width=1,
            border_mode="valid", groups=1,
            W=np.ones((3, 3, 1, 4), dtype=np.float32),
            b=np.zeros(4, dtype=np.float32), has_bias=True,
            input_name="input", output_name="output",
        )
        return _save(b, "conv2d", tmp)
    attempt("convolution_3x3", make_conv)

    # ---- inner product / dense --------------------------------------------
    def make_inner():
        b = _new_builder((8,), (4,))
        b.add_inner_product(
            name="dense", W=np.ones((4, 8), dtype=np.float32),
            b=np.zeros(4, dtype=np.float32), has_bias=True,
            input_channels=8, output_channels=4,
            input_name="input", output_name="output",
        )
        return _save(b, "dense", tmp)
    attempt("inner_product", make_inner)

    # ---- batchnorm ---------------------------------------------------------
    def make_bn():
        b = _new_builder((4, 8, 8))
        b.add_batchnorm(
            name="bn", channels=4,
            gamma=np.ones(4, dtype=np.float32),
            beta=np.zeros(4, dtype=np.float32),
            mean=np.zeros(4, dtype=np.float32),
            variance=np.ones(4, dtype=np.float32),
            input_name="input", output_name="output",
        )
        return _save(b, "bn", tmp)
    attempt("batchnorm", make_bn)

    # ---- softmax (use _nd which accepts arbitrary rank) -------------------
    def make_softmax():
        b = _new_builder((4,))
        b.add_softmax_nd(name="sm", input_name="input", output_name="output", axis=-1)
        return _save(b, "sm", tmp)
    attempt("softmax_nd", make_softmax)

    # ---- pooling (max + average) — needs rank-4 NCHW ---------------------
    for ptype in ("MAX", "AVERAGE"):
        def make_pool(ptype=ptype):
            b = _new_builder((1, 1, 8, 8), (1, 1, 4, 4))
            b.add_pooling(
                name=f"pool_{ptype.lower()}", height=2, width=2,
                stride_height=2, stride_width=2, layer_type=ptype,
                padding_type="VALID", input_name="input", output_name="output",
            )
            return _save(b, f"pool_{ptype.lower()}", tmp)
        attempt(f"pool_{ptype.lower()}", make_pool)

    # ---- concat (2 inputs, channel axis via add_concat_nd) ----------------
    def make_concat():
        inputs = [
            ("a", datatypes.Array(1, 4, 4)),
            ("bb", datatypes.Array(1, 4, 4)),
        ]
        outputs = [("output", datatypes.Array(2, 4, 4))]
        bld = NeuralNetworkBuilder(inputs, outputs, disable_rank5_shape_mapping=True)
        bld.add_concat_nd(name="cat", input_names=["a", "bb"], output_name="output", axis=0)
        return _save(bld, "cat", tmp)
    attempt("concat_nd", make_concat)

    # ---- reshape -----------------------------------------------------------
    def make_reshape():
        b = _new_builder((4, 4), (16,))
        b.add_reshape_static(
            name="rs", input_name="input", output_name="output",
            output_shape=(16,),
        )
        return _save(b, "rs", tmp)
    attempt("reshape_static", make_reshape)

    # ---- padding -----------------------------------------------------------
    def make_pad():
        b = _new_builder((1, 4, 4), (1, 8, 8))
        b.add_padding(
            name="pad", left=2, right=2, top=2, bottom=2,
            input_name="input", output_name="output",
            padding_type="constant", value=0.0,
        )
        return _save(b, "pad", tmp)
    attempt("padding", make_pad)

    # ---- elementwise (add two inputs) -------------------------------------
    def make_ew():
        inputs = [
            ("a", datatypes.Array(4,)),
            ("bb", datatypes.Array(4,)),
        ]
        outputs = [("output", datatypes.Array(4,))]
        bld = NeuralNetworkBuilder(inputs, outputs, disable_rank5_shape_mapping=True)
        bld.add_elementwise(name="ew_add", input_names=["a", "bb"], output_name="output", mode="ADD")
        return _save(bld, "ew", tmp)
    attempt("elementwise_add", make_ew)

    # ---- upsample ----------------------------------------------------------
    def make_up():
        b = _new_builder((1, 4, 4), (1, 8, 8))
        b.add_upsample(
            name="up", scaling_factor_h=2, scaling_factor_w=2,
            input_name="input", output_name="output", mode="NN",
        )
        return _save(b, "up", tmp)
    attempt("upsample_nearest", make_up)

    # ---- transpose ---------------------------------------------------------
    def make_transpose():
        b = _new_builder((2, 3, 4), (4, 3, 2))
        b.add_transpose(name="tr", axes=(2, 1, 0), input_name="input", output_name="output")
        return _save(b, "tr", tmp)
    attempt("transpose", make_transpose)

    # ---- argmax ------------------------------------------------------------
    def make_argmax():
        b = _new_builder((4,), (1,))
        b.add_argmax(name="am", input_name="input", output_name="output", axis=-1)
        return _save(b, "am", tmp)
    attempt("argmax", make_argmax)

    return out


# ---------------------------------------------------------------------------
# System-shipped models (real Apple-compiled corpus, no synthesis needed)
# ---------------------------------------------------------------------------

SYSTEM_CANDIDATES = [
    "/System/Library/PrivateFrameworks/TuriCore.framework/Versions/A/Resources/resnet-16.mlmodel",
    "/System/Library/Frameworks/CreateML.framework/Versions/A/Resources/SNVGGEmbeddingExtractor8.mlmodel",
    "/System/Library/Frameworks/CreateMLComponents.framework/Versions/A/Resources/PretrainedSTGCN.mlmodel",
]


def system_models() -> list[Path]:
    return [Path(p) for p in SYSTEM_CANDIDATES if Path(p).exists()]


# ---------------------------------------------------------------------------
# Catalog
# ---------------------------------------------------------------------------

def schema_of(layer: dict) -> list[str]:
    """Return the sorted list of parameter keys for a layer, minus the
    inputs/outputs/name/debug bits (which are not part of the op's
    parametric schema)."""
    skip = {"name", "debug_info", "top", "bottom", "weights"}
    return sorted(k for k in layer if k not in skip)


def display_source(src: Path, tmp_root: Path) -> str:
    """Path recorded in the catalog for a model.

    Models synthesised under the run's temporary directory are recorded as
    ``<tmpdir>/...`` so the committed snapshot holds no host-specific path.
    """
    try:
        return "<tmpdir>/" + src.relative_to(tmp_root).as_posix()
    except ValueError:
        return str(src)


def build_catalog(models: dict[str, Path], tmp_compile: Path) -> dict:
    """Compile every model and return:

        {
          'by_op_tag': { tag: { 'layer_types': [...], 'layers': [...] } },
          'by_layer_type': { type: { 'count': N, 'fields': {...} } },
          'union_layer_types': [sorted list],
        }
    """
    by_op_tag: dict[str, dict] = {}
    by_layer_type: dict[str, dict] = {}

    for tag, src in models.items():
        outdir = tmp_compile / tag
        try:
            net = coremlc_compile(src, outdir)
        except Exception as e:
            print(f"  skip {tag}: {e}", file=sys.stderr)
            continue
        layers = parse_espresso_net(net)
        by_op_tag[tag] = {
            "source": display_source(src, tmp_compile.parent),
            "layer_count": len(layers),
            "layer_types": sorted({l.get("type", "") for l in layers}),
            "layers": [{"type": l.get("type", ""), "fields": schema_of(l)} for l in layers],
        }
        for l in layers:
            t = l.get("type", "")
            entry = by_layer_type.setdefault(t, {"count": 0, "fields": {}})
            entry["count"] += 1
            for k in schema_of(l):
                entry["fields"][k] = entry["fields"].get(k, 0) + 1

    # Normalise the field histograms to sorted lists.
    for t, e in by_layer_type.items():
        e["fields"] = sorted(e["fields"].items(), key=lambda kv: (-kv[1], kv[0]))

    return {
        "by_op_tag": by_op_tag,
        "by_layer_type": by_layer_type,
        "union_layer_types": sorted(by_layer_type),
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", default="tests/corpus/espresso_layers.json",
                   help="output JSON path (default: %(default)s)")
    p.add_argument("--no-synthesis", action="store_true",
                   help="skip single-op synthesis (use with --with-system)")
    p.add_argument("--with-system", action="store_true",
                   help="also catalog the system-shipped .mlmodel files; off by "
                        "default so the committed snapshot holds only "
                        "synthesised models")
    args = p.parse_args(argv)

    if shutil.which("xcrun") is None:
        print("error: xcrun not in PATH (need Xcode command-line tools)", file=sys.stderr)
        return 2

    tmp = Path(tempfile.mkdtemp(prefix="ane_oracle_"))
    try:
        models: dict[str, Path] = {}
        if args.with_system:
            for sm in system_models():
                models[f"system::{sm.stem}"] = sm
        if not args.no_synthesis:
            synth_dir = tmp / "synth"
            synth_dir.mkdir()
            for tag, path in synth_single_op_models(synth_dir).items():
                models[f"synth::{tag}"] = path
        if not models:
            print("error: no models to compile", file=sys.stderr)
            return 1

        print(f"compiling {len(models)} model(s) via coremlc ...", file=sys.stderr)
        catalog = build_catalog(models, tmp / "compiled")

        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with out_path.open("w") as f:
            json.dump(catalog, f, indent=2, sort_keys=True)

        print(f"\nwrote {out_path}", file=sys.stderr)
        print(f"  models compiled: {len(catalog['by_op_tag'])}", file=sys.stderr)
        print(f"  unique Espresso layer types: {len(catalog['union_layer_types'])}", file=sys.stderr)
        print("  layer types observed:", file=sys.stderr)
        for t in catalog["union_layer_types"]:
            e = catalog["by_layer_type"][t]
            print(f"    {t:30}  count={e['count']:4}", file=sys.stderr)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
