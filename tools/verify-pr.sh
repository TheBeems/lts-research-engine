#!/bin/sh
# One shared time budget, including scope selection and all child processes.
set -eu
exec "${PYTHON:-python}" -B tools/test_tiers.py merge "$@"
