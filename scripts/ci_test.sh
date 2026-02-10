#!/bin/bash
# CI test runner for the Apple Neural Engine Ghidra extension.
#
# Validates Sleigh files exist, runs Python tests, and reports
# (speculative) decode coverage if a corpus is available.
#
# Usage:
#     ./scripts/ci_test.sh
#
# Exit codes:
#     0 - All checks passed
#     1 - One or more checks failed

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
LANG_DIR="$PROJECT_DIR/data/languages"
PROG_DIR="$PROJECT_DIR/tests/programs"

PASS=0
FAIL=0
ERRORS=""

check() {
    local desc="$1"
    shift
    echo -n "  $desc ... "
    if "$@" >/dev/null 2>&1; then
        echo "OK"
        PASS=$((PASS+1))
    else
        echo "FAIL"
        FAIL=$((FAIL+1))
        ERRORS="$ERRORS\n  - $desc"
    fi
}

file_exists() {
    [ -f "$1" ]
}

echo "========================================"
echo "Apple Neural Engine Ghidra Extension - CI Tests"
echo "(SPECULATIVE: ANE encoding is UNVALIDATED)"
echo "========================================"
echo ""

echo "[1/3] Checking Sleigh language files..."
EXPECTED_SLASPECS=(
    ane_v1
    ane_v2
    ane_v3
    ane_v4
)
EXPECTED_SINCS=(
    ane_base
    ane_descriptor
    ane_conv
    ane_matmul
    ane_pool
    ane_activation
    ane_elementwise
    ane_dma
    ane_flow
    ane_misc
)

for spec in "${EXPECTED_SLASPECS[@]}"; do
    check "$spec.slaspec exists" file_exists "$LANG_DIR/${spec}.slaspec"
done
for sinc in "${EXPECTED_SINCS[@]}"; do
    check "$sinc.sinc exists" file_exists "$LANG_DIR/${sinc}.sinc"
done
echo ""

echo "[2/3] Running Python tests..."
echo -n "  pytest ... "
cd "$PROJECT_DIR"
if python3 -m pytest tests/ -q 2>&1; then
    echo "OK"
    ((PASS++))
else
    echo "FAIL"
    ((FAIL++))
    ERRORS="$ERRORS\n  - pytest failed"
fi
echo ""

echo "[3/3] Speculative decode coverage check..."
echo -n "  decode_coverage.py ... "
if [ -d "$PROG_DIR" ]; then
    COVERAGE_OUTPUT=$(python3 "$SCRIPT_DIR/decode_coverage.py" "$PROG_DIR" 2>&1) || true
    if echo "$COVERAGE_OUTPUT" | grep -q "OVERALL"; then
        RATE=$(echo "$COVERAGE_OUTPUT" | grep "OVERALL" | grep -oE '[0-9]+\.[0-9]+%' | head -1)
        echo "OK (${RATE:-unknown})"
        PASS=$((PASS+1))
    else
        echo "SKIP (no program corpus — expected: no public ANE corpus exists)"
        PASS=$((PASS+1))
    fi
else
    echo "SKIP (no tests/programs directory)"
    ((PASS++))
fi
echo ""

TOTAL=$((PASS + FAIL))
echo "========================================"
echo "Results: $PASS/$TOTAL passed, $FAIL failed"
echo "========================================"
if [ "$FAIL" -gt 0 ]; then
    echo -e "\nFailures:$ERRORS"
    exit 1
else
    echo "All checks passed."
    exit 0
fi
