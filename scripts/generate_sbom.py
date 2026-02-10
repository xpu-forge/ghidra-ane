#!/usr/bin/env python3
"""Generate a CycloneDX SBOM for ghidra-ane.

Produces a minimal SBOM listing the project and its Ghidra SDK dependency.

Usage:
    python3 generate_sbom.py > dist/sbom.json
"""

import json
import sys


def generate_sbom():
    sbom = {
        "bomFormat": "CycloneDX",
        "specVersion": "1.4",
        "version": 1,
        "metadata": {
            "component": {
                "type": "application",
                "name": "ghidra-ane",
                "version": "0.2.0",
                "description": (
                    "Apple Neural Engine (ANEv1-v4) Processor Module for Ghidra "
                    "— SPECULATIVE: all instruction encodings are UNVALIDATED."
                ),
                "licenses": [{"license": {"id": "AGPL-3.0-or-later"}}],
            }
        },
        "components": [
            {
                "type": "framework",
                "name": "Ghidra",
                "version": "12.0.4",
                "description": "NSA Ghidra Software Reverse Engineering Framework",
                "licenses": [{"license": {"id": "Apache-2.0"}}],
                "purl": "pkg:github/NationalSecurityAgency/ghidra@12.0.4",
            }
        ],
    }
    return sbom


if __name__ == "__main__":
    json.dump(generate_sbom(), sys.stdout, indent=2)
    print()
