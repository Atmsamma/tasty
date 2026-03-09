#!/usr/bin/env bash
# =============================================================================
# Tasty — Autonomous graph-building agent loop (bash runner)
#
# Inspired by Ralph (https://github.com/snarktank/ralph)
# Powered by Cortex (https://github.com/MikeSquared-Agency/cortex)
#
# This script runs tasty.py in a loop, giving each iteration a fresh
# Python process (mirroring Ralph's fresh-context-per-iteration pattern).
# The Cortex graph persists across iterations, growing richer over time.
#
# Usage:
#   ./tasty.sh --seed "Analyze this codebase" [--max-iterations 20]
#   ./tasty.sh --seed "Map the API" --source ./src --source ./docs
# =============================================================================

set -euo pipefail

# Defaults
MAX_ITERATIONS=50
SEED=""
SOURCES=()
CONFIG=""
VERBOSE=""
ITERATIONS_PER_RUN=5  # Each Python process runs this many iterations

# Parse arguments
while [[ $# -gt 0 ]]; do
    case "$1" in
        --seed|-s)
            SEED="$2"
            shift 2
            ;;
        --max-iterations|-n)
            MAX_ITERATIONS="$2"
            shift 2
            ;;
        --source|-p)
            SOURCES+=("$2")
            shift 2
            ;;
        --config|-c)
            CONFIG="$2"
            shift 2
            ;;
        --verbose|-v)
            VERBOSE="--verbose"
            shift
            ;;
        --iterations-per-run)
            ITERATIONS_PER_RUN="$2"
            shift 2
            ;;
        *)
            echo "Unknown argument: $1"
            exit 1
            ;;
    esac
done

if [[ -z "$SEED" ]]; then
    echo "Error: --seed is required"
    echo "Usage: ./tasty.sh --seed \"Your exploration directive\""
    exit 1
fi

# Build source args
SOURCE_ARGS=""
for src in "${SOURCES[@]:-"."}"; do
    SOURCE_ARGS="$SOURCE_ARGS --source $src"
done

# Config arg
CONFIG_ARG=""
if [[ -n "$CONFIG" ]]; then
    CONFIG_ARG="--config $CONFIG"
fi

# ─── Main Loop ───────────────────────────────────────────────────────────────
# Like Ralph's bash loop (ralph.sh), each outer iteration spawns a fresh
# Python process. This prevents context/memory bloat in the Python process
# while the Cortex graph persists and grows across all iterations.
# ─────────────────────────────────────────────────────────────────────────────

TOTAL_COMPLETED=0
OUTER_ITERATION=0

echo "============================================="
echo "  🍕 Tasty — Self-Building Graph Agent"
echo "============================================="
echo "  Seed: $SEED"
echo "  Max iterations: $MAX_ITERATIONS"
echo "  Iterations per run: $ITERATIONS_PER_RUN"
echo "============================================="
echo ""

while [[ $TOTAL_COMPLETED -lt $MAX_ITERATIONS ]]; do
    OUTER_ITERATION=$((OUTER_ITERATION + 1))
    REMAINING=$((MAX_ITERATIONS - TOTAL_COMPLETED))
    BATCH_SIZE=$((REMAINING < ITERATIONS_PER_RUN ? REMAINING : ITERATIONS_PER_RUN))

    echo ""
    echo "━━━ Outer loop $OUTER_ITERATION (total completed: $TOTAL_COMPLETED/$MAX_ITERATIONS) ━━━"
    echo "  Spawning fresh Python process for $BATCH_SIZE iterations..."
    echo ""

    # Spawn fresh process — like Ralph, each run has clean context
    # but the Cortex graph carries all the memory
    python tasty.py \
        --seed "$SEED" \
        $SOURCE_ARGS \
        $CONFIG_ARG \
        --max-iterations "$BATCH_SIZE" \
        $VERBOSE \
        || {
            EXIT_CODE=$?
            if [[ $EXIT_CODE -eq 1 ]]; then
                echo ""
                echo "  [No new discoveries — graph may be saturated]"
                echo "  Stopping outer loop."
                break
            elif [[ $EXIT_CODE -eq 130 ]]; then
                echo ""
                echo "  [Interrupted]"
                exit 130
            else
                echo ""
                echo "  [Error in iteration, exit code: $EXIT_CODE]"
                echo "  Continuing to next batch..."
            fi
        }

    TOTAL_COMPLETED=$((TOTAL_COMPLETED + BATCH_SIZE))
done

echo ""
echo "============================================="
echo "  🍕 Tasty Complete"
echo "  Total iterations: $TOTAL_COMPLETED"
echo "  View graph: http://localhost:9091/viz"
echo "============================================="
