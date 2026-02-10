"""Verify SLEIGH spec files exist and (optionally) compile.

The compile path is exercised only when GHIDRA_INSTALL_DIR is set in the
environment — CI sets it, local devs may not have Ghidra installed.

Reminder: passing tests confirm the SCAFFOLD compiles. They do NOT validate
that the speculative ANE encoding is correct.
"""

import os
import shutil
import subprocess

import pytest

TEST_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(TEST_DIR)
LANG_DIR = os.path.join(PROJECT_DIR, "data", "languages")

EXPECTED_SLASPECS = ["ane_v1", "ane_v2", "ane_v3", "ane_v4"]
EXPECTED_SINCS = [
    "ane_base",
    "ane_descriptor",
    "ane_conv",
    "ane_matmul",
    "ane_pool",
    "ane_activation",
    "ane_elementwise",
    "ane_dma",
    "ane_flow",
    "ane_misc",
]


class TestSpecFilesPresent:
    """Every expected .slaspec and .sinc exists."""

    @pytest.mark.parametrize("name", EXPECTED_SLASPECS)
    def test_slaspec_present(self, name):
        path = os.path.join(LANG_DIR, f"{name}.slaspec")
        assert os.path.isfile(path), f"missing {path}"

    @pytest.mark.parametrize("name", EXPECTED_SINCS)
    def test_sinc_present(self, name):
        path = os.path.join(LANG_DIR, f"{name}.sinc")
        assert os.path.isfile(path), f"missing {path}"

    def test_ldefs_present(self):
        assert os.path.isfile(os.path.join(LANG_DIR, "ane.ldefs"))

    def test_pspec_present(self):
        assert os.path.isfile(os.path.join(LANG_DIR, "ane.pspec"))

    def test_cspec_present(self):
        assert os.path.isfile(os.path.join(LANG_DIR, "ane.cspec"))


class TestUnvalidatedLabelling:
    """The README, ENCODING, and opcodes.csv must label everything UNVALIDATED."""

    def test_encoding_warns(self):
        path = os.path.join(PROJECT_DIR, "docs", "ENCODING.md")
        with open(path, encoding="utf-8") as f:
            head = f.read(4000)
        assert "UNVALIDATED" in head, "ENCODING.md must contain UNVALIDATED warning"

    def test_opcodes_csv_every_row_unvalidated(self):
        import csv
        path = os.path.join(PROJECT_DIR, "docs", "opcodes.csv")
        with open(path, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            rows = list(reader)
        assert rows, "opcodes.csv has no entries"
        for row in rows:
            assert "source" in row, "opcodes.csv must have a 'source' column"
            assert row["source"].startswith("UNVALIDATED-"), \
                f"row {row['opcode_hex']} not labelled UNVALIDATED"


@pytest.mark.skipif(
    not os.environ.get("GHIDRA_INSTALL_DIR")
    or not shutil.which(os.path.join(
        os.environ.get("GHIDRA_INSTALL_DIR", ""), "support", "sleigh")),
    reason="GHIDRA_INSTALL_DIR not set or sleigh tool not found",
)
class TestSleighCompile:
    """Compile each slaspec via Ghidra's sleigh CLI."""

    @pytest.mark.parametrize("spec", EXPECTED_SLASPECS)
    def test_compile(self, spec, tmp_path):
        ghidra = os.environ["GHIDRA_INSTALL_DIR"]
        sleigh = os.path.join(ghidra, "support", "sleigh")
        slaspec = os.path.join(LANG_DIR, f"{spec}.slaspec")
        sla = str(tmp_path / f"{spec}.sla")
        result = subprocess.run(
            [sleigh, slaspec, sla],
            capture_output=True,
            text=True,
            timeout=120,
        )
        assert result.returncode == 0, \
            f"{spec}.slaspec failed to compile:\nstdout={result.stdout}\nstderr={result.stderr}"
        assert os.path.isfile(sla), f"{spec}.sla not produced"
