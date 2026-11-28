#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
export PYTHONPATH="$PWD/src"

python3 -m ipamctl.cli validate
python3 -m ipamctl.cli compile
python3 scripts/doctor.py
python3 -m unittest discover -s tests -p "test_*.py" -v

if command -v go >/dev/null 2>&1; then
  go run src/go_allocator/allocator.go 10.10.0.0/16 24
fi
if command -v rustc >/dev/null 2>&1; then
  rustc src/rust_cidr_trie/trie.rs -o /tmp/ipam_cidr_trie && /tmp/ipam_cidr_trie 10.10.2.45 && rm -f /tmp/ipam_cidr_trie
fi
if command -v node >/dev/null 2>&1; then
  node --experimental-strip-types src/ts_reconciler/reconciler.ts || true
fi
