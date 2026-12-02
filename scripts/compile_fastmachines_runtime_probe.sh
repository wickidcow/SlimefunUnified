#!/usr/bin/env bash
# Compile the dormant shared-host adapter and its actual lifecycle tests.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export FASTMACHINES_RUNTIME_ADAPTER=1
exec bash "$ROOT/scripts/compile_fastmachines_probe.sh"
