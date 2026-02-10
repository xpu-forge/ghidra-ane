"""Pytest fixtures for the Apple Neural Engine Ghidra extension tests.

The ANE has no on-disk container format and no public reference disassembler,
so fixtures here synthesize raw bundle streams from our speculative opcode
table. Tests built on these fixtures verify pipeline plumbing, NOT decoding
correctness. ANE decoding is UNVALIDATED.
"""

import os
import struct

import pytest

TEST_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(TEST_DIR)
LANG_DIR = os.path.join(PROJECT_DIR, "data", "languages")
DOCS_DIR = os.path.join(PROJECT_DIR, "docs")
PROGRAM_DIR = os.path.join(PROJECT_DIR, "tests", "programs")


@pytest.fixture
def project_dir():
    """Absolute path to the repo root."""
    return PROJECT_DIR


@pytest.fixture
def lang_dir():
    """Absolute path to data/languages/."""
    return LANG_DIR


@pytest.fixture
def docs_dir():
    """Absolute path to docs/."""
    return DOCS_DIR


@pytest.fixture
def opcodes_csv_path():
    """Path to docs/opcodes.csv."""
    return os.path.join(DOCS_DIR, "opcodes.csv")


def _make_bundle(opcode, desc_idx=0, flags=0, reserved=0):
    """Pack a single 32-bit ANE bundle header in our speculative layout."""
    dw = (opcode & 0xFF) | ((flags & 0xFF) << 8) | \
         ((reserved & 0xFF) << 16) | ((desc_idx & 0xFF) << 24)
    return struct.pack("<I", dw)


@pytest.fixture
def synthetic_ane_program(tmp_path):
    """Generate a synthetic raw ANE program for testing.

    Contents (UNVALIDATED — all opcodes are speculative):
      - bundle_start (0x01)
      - conv2d (0x03)
      - relu (0x06)
      - pool_max (0x07)
      - bundle_end (0x02)
      - nop (0x00)
    """
    program = b''.join([
        _make_bundle(0x01, desc_idx=0),  # bundle_start [0]
        _make_bundle(0x03, desc_idx=1),  # conv2d [1]
        _make_bundle(0x06, desc_idx=2),  # relu [2]
        _make_bundle(0x07, desc_idx=3),  # pool_max [3]
        _make_bundle(0x02, desc_idx=0),  # bundle_end [0]
        _make_bundle(0x00),              # nop
    ])

    path = tmp_path / "synthetic.ane"
    with open(path, "wb") as f:
        f.write(program)
    return str(path)


@pytest.fixture
def synthetic_unknown_program(tmp_path):
    """Generate a synthetic program with mostly out-of-table opcodes.

    Exercises the catch-all `unk_bundle` constructor.
    """
    program = b''.join([
        _make_bundle(0x10),  # unknown
        _make_bundle(0x42),  # unknown
        _make_bundle(0xAA),  # unknown
        _make_bundle(0x03, desc_idx=0),  # one known (conv2d)
    ])
    path = tmp_path / "unknown.ane"
    with open(path, "wb") as f:
        f.write(program)
    return str(path)


@pytest.fixture
def make_bundle():
    """Expose the helper so tests can build custom streams."""
    return _make_bundle
