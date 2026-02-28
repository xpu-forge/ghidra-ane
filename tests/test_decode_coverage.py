"""Tests for the speculative decode-coverage tool.

These tests verify the plumbing (CSV loading, bundle walking, file analysis).
They do NOT validate that the speculative ANE opcode table is correct.
"""

import csv
import os
import struct
import sys

import pytest

TEST_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(TEST_DIR)
SCRIPTS_DIR = os.path.join(PROJECT_DIR, "scripts")

sys.path.insert(0, SCRIPTS_DIR)
from decode_coverage import (  # noqa: E402
    load_opcode_table,
    walk_bundles,
    analyze_file,
)


class TestOpcodeTable:
    """Verify opcode table loading from docs/opcodes.csv."""

    def test_opcode_table_loads(self, opcodes_csv_path):
        table = load_opcode_table(opcodes_csv_path)
        assert len(table) > 0, "Opcode table should not be empty"

    def test_opcode_table_has_m1_set(self, opcodes_csv_path):
        table = load_opcode_table(opcodes_csv_path)
        # M1 speculative constructors (all UNVALIDATED).
        for opc in [0x00, 0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x09, 0x0A]:
            assert opc in table, f"M1 opcode 0x{opc:02X} missing from table"

    def test_opcode_table_has_m2_conv_set(self, opcodes_csv_path):
        table = load_opcode_table(opcodes_csv_path)
        # M2 expanded conv constructors (all UNVALIDATED).
        for opc in [0x08, 0x0B, 0x0C, 0x0D, 0x0E, 0x0F]:
            assert opc in table, f"M2 opcode 0x{opc:02X} missing from table"

    def test_opcode_table_has_m3_set(self, opcodes_csv_path):
        table = load_opcode_table(opcodes_csv_path)
        # M3 matmul + activation + pool + elementwise expansion
        # (all UNVALIDATED).
        m3_opcodes = [
            # matmul family
            0x11, 0x12, 0x13,
            # activation family
            0x20, 0x21, 0x22, 0x23, 0x24, 0x25,
            # pool family
            0x26, 0x27, 0x28,
            # elementwise family
            0x30, 0x31, 0x32, 0x33, 0x34, 0x35, 0x36, 0x37,
        ]
        for opc in m3_opcodes:
            assert opc in table, f"M3 opcode 0x{opc:02X} missing from table"

    def test_all_opcodes_are_unvalidated(self, opcodes_csv_path):
        """Every row in opcodes.csv MUST carry an UNVALIDATED-* source tag.

        The ANE has no public reference disassembler. If a row ever lands
        without UNVALIDATED-* tagging it would mis-represent the speculative
        status of this module.
        """
        with open(opcodes_csv_path, newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                if not row.get("opcode_hex", "").startswith("0x"):
                    continue
                source = row.get("source", "")
                assert source.startswith("UNVALIDATED-"), (
                    f"opcode {row['opcode_hex']} ({row.get('mnemonic')}) "
                    f"has source={source!r}; expected UNVALIDATED-*"
                )

    def test_opcode_table_matches_csv(self, opcodes_csv_path):
        table = load_opcode_table(opcodes_csv_path)
        with open(opcodes_csv_path, newline="") as f:
            reader = csv.DictReader(f)
            csv_count = sum(
                1 for row in reader if row.get("opcode_hex", "").startswith("0x")
            )
        assert len(table) == csv_count

    def test_nonexistent_csv_returns_empty(self):
        assert load_opcode_table("/nonexistent/path.csv") == {}


class TestBundleWalking:
    """Test bundle walking logic."""

    def test_single_bundle(self, make_bundle):
        data = make_bundle(0x03, desc_idx=7)
        bundles = list(walk_bundles(data, 0, len(data)))
        assert len(bundles) == 1
        pos, opcode = bundles[0]
        assert pos == 0
        assert opcode == 0x03

    def test_multiple_bundles(self, make_bundle):
        data = make_bundle(0x01) + make_bundle(0x03) + make_bundle(0x02)
        bundles = list(walk_bundles(data, 0, len(data)))
        assert len(bundles) == 3
        assert [opc for _, opc in bundles] == [0x01, 0x03, 0x02]

    def test_unaligned_tail_ignored(self, make_bundle):
        data = make_bundle(0x03) + b"\xAB\xCD"  # 2 extra bytes
        bundles = list(walk_bundles(data, 0, len(data)))
        assert len(bundles) == 1


class TestSyntheticCoverage:
    """End-to-end coverage on synthetic raw programs."""

    @pytest.fixture
    def opcode_table(self, opcodes_csv_path):
        return load_opcode_table(opcodes_csv_path)

    def test_known_program_is_fully_covered(self, synthetic_ane_program,
                                             opcode_table):
        result = analyze_file(synthetic_ane_program, opcode_table)
        assert result is not None
        name, total, decoded, unknown = result
        assert total == 6
        assert decoded == 6, f"expected full coverage, got {decoded}/{total}"
        assert unknown == set()

    def test_unknown_program_has_unknowns(self, synthetic_unknown_program,
                                          opcode_table):
        result = analyze_file(synthetic_unknown_program, opcode_table)
        assert result is not None
        name, total, decoded, unknown = result
        assert total == 4
        assert decoded == 1  # only conv2d (0x03) matches
        assert 0x10 in unknown
        assert 0x42 in unknown
        assert 0xAA in unknown


class TestEmptyFile:
    """Edge case: empty / undersized files."""

    def test_empty_file(self, tmp_path, opcodes_csv_path):
        p = tmp_path / "empty.ane"
        p.write_bytes(b"")
        table = load_opcode_table(opcodes_csv_path)
        result = analyze_file(str(p), table)
        assert result is not None
        _, total, decoded, _ = result
        assert total == 0
        assert decoded == 0
