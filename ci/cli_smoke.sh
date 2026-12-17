#!/usr/bin/env bash
# CI-only smoke test of an installed followerdiff. Run with the network removed.
# FD = the installed console script, PY = the interpreter of the same venv.
set -euo pipefail
FD="${FD:?}"
PY="${PY:?}"
FX=tests/fixtures
OUT="$(mktemp -d)"

"$FD" --version
"$FD" account "$FX/export" --csv "$OUT/acct" --quiet
for name in fans mutuals not_following_back; do
  cmp "$OUT/acct/$name.csv" "examples/account_results/$name.csv"
done
"$FD" compare --a "$FX/list_a.csv" --b "$FX/list_b.txt" --csv "$OUT/compare.csv"
cmp "$OUT/compare.csv" examples/compare_result.csv
"$FD" list "$FX/html/following.html" > "$OUT/list.txt"
grep -qx test_eve "$OUT/list.txt"
if "$FD" list "$FX/list_b.txt" --csv "$OUT/compare.csv"; then
  echo "an existing CSV was overwritten without --force" >&2
  exit 1
fi
"$PY" -m followerdiff account "$FX/legacy" --quiet
(cd "$FX/export" && "$PY" -c "import pathlib, sys, zipfile
with zipfile.ZipFile(sys.argv[1], 'w') as z:
    for p in sorted(pathlib.Path('.').rglob('*.json')):
        z.write(p, p.as_posix())" "$OUT/export.zip")
"$FD" account "$OUT/export.zip" --quiet
echo "CLI smoke test: OK"
