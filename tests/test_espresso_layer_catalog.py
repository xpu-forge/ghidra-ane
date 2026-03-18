"""Sanity / regression tests for the Espresso layer-type oracle.

The committed `tests/corpus/espresso_layers.json` is produced by
`scripts/ane_compile_oracle.py`, which runs Apple's own `coremlc`
compiler over a handful of synthesised single-op models. The JSON
pins, per Apple, what each high-level CoreML op compiles to at the
Espresso (level-1) layer of the ANE pipeline.

These tests:
1. Verify the catalog JSON is well-formed and present.
2. Assert it covers the layer types we expect on a properly-equipped
   macOS host with Xcode + coremltools.
3. Optionally re-run the driver (`RUN_ANE_ORACLE=1`) and compare against
   the committed snapshot — flagging both new layer types (drift towards
   broader coverage) and missing ones (regression / install gap).
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
CATALOG = REPO_ROOT / "tests" / "corpus" / "espresso_layers.json"
DRIVER = REPO_ROOT / "scripts" / "ane_compile_oracle.py"

# These layer types come from the most basic synthesised single-op
# models (activation, batchnorm, convolution, elementwise add, padding,
# inner product, upsample). They are the floor of what a healthy run
# reports.
EXPECTED_FLOOR = {
    "activation",
    "batchnorm",
    "convolution",
    "elementwise",
    "general_padding",
    "inner_product",
    "upsample",
}


def _have_xcrun_coremlc() -> bool:
    if shutil.which("xcrun") is None:
        return False
    try:
        subprocess.run(["xcrun", "coremlc", "--help"], check=False,
                       capture_output=True, timeout=20)
        return True
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return False


def _have_coremltools() -> bool:
    try:
        import coremltools  # noqa: F401
    except ImportError:
        return False
    return True


# ---------------------------------------------------------------------------
# Always-on: catalog well-formedness
# ---------------------------------------------------------------------------

def test_catalog_present():
    assert CATALOG.exists(), (
        f"vendored catalog missing at {CATALOG} — "
        f"regenerate with `python3 {DRIVER.relative_to(REPO_ROOT)}`"
    )


def test_catalog_well_formed():
    """The JSON must have the schema the driver promises."""
    with CATALOG.open() as f:
        cat = json.load(f)
    assert set(cat.keys()) >= {"by_op_tag", "by_layer_type", "union_layer_types"}, (
        f"catalog missing top-level keys: {set(cat.keys())}"
    )
    assert isinstance(cat["union_layer_types"], list)
    assert isinstance(cat["by_layer_type"], dict)
    assert isinstance(cat["by_op_tag"], dict)
    assert cat["union_layer_types"], "catalog reports zero layer types"
    # Every key in by_layer_type must appear in the union list.
    assert set(cat["by_layer_type"]) == set(cat["union_layer_types"])


def test_catalog_covers_expected_floor():
    """Committed catalog must include the basic types produced by the
    synthesised single-op models."""
    with CATALOG.open() as f:
        cat = json.load(f)
    union = set(cat["union_layer_types"])
    missing = EXPECTED_FLOOR - union
    assert not missing, (
        f"catalog missing expected floor layer types: {sorted(missing)} "
        f"(present: {sorted(union)})"
    )


# ---------------------------------------------------------------------------
# Opt-in: refresh + diff (slow, needs coremlc + coremltools)
# ---------------------------------------------------------------------------

@pytest.mark.skipif(
    os.environ.get("RUN_ANE_ORACLE") != "1",
    reason="set RUN_ANE_ORACLE=1 to re-run the live coremlc oracle",
)
@pytest.mark.skipif(
    not _have_xcrun_coremlc(),
    reason="xcrun coremlc not available (needs macOS + Xcode)",
)
@pytest.mark.skipif(
    not _have_coremltools(),
    reason="coremltools not installed (pip install coremltools)",
)
def test_oracle_refresh_matches_committed(tmp_path):
    """Run the driver fresh and compare against the committed catalog.
    New layer types are reported but do not fail; missing committed
    types fail — that's a regression."""
    fresh = tmp_path / "fresh.json"
    res = subprocess.run(
        [sys.executable, str(DRIVER), "--out", str(fresh)],
        capture_output=True, text=True, timeout=600,
    )
    assert res.returncode == 0, f"driver failed:\n{res.stdout}\n{res.stderr}"
    assert fresh.exists(), "driver completed without producing output"

    with CATALOG.open() as f:
        committed = set(json.load(f)["union_layer_types"])
    with fresh.open() as f:
        live = set(json.load(f)["union_layer_types"])

    missing = committed - live
    new = live - committed
    print(f"\ncommitted={len(committed)} live={len(live)} "
          f"missing={sorted(missing)} new={sorted(new)}")

    assert not missing, (
        f"live oracle is missing {len(missing)} committed layer types: "
        f"{sorted(missing)} (toolchain regression or install gap?)"
    )
    # 'new' is not a failure — it means the host's coremlc emits more
    # types than we'd previously committed; consider re-running the
    # driver and updating the catalog.
