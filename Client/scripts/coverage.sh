#!/usr/bin/env bash
# The client's test coverage: the unit tests and every click-through test (5 parts at once), merged into one report in
# Client/coverage/index.html. Fails when a test fails or when lines, branches or functions are not over 90%.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
OUT="$PWD/coverage"
rm -rf "$OUT"
mkdir -p "$OUT/raw"
SF_COVERAGE=1 npm run build --silent >"$OUT/build.log" 2>&1
pids=()
SF_COVERAGE="$OUT/raw/unit" npx vitest --run --coverage >"$OUT/unit.log" 2>&1 & pids+=($!)
for i in 1 2 3 4 5; do
	SF_COVERAGE="$OUT/raw/e2e$i" SF_E2E_PORT=$((8301 + i * 10)) npx playwright test --shard=$i/5 --output="$OUT/results$i" \
		>"$OUT/e2e$i.log" 2>&1 & pids+=($!)
done
failed=0
for p in "${pids[@]}"; do wait "$p" || failed=1; done
grep -hE "^ +(Tests +)?[0-9]+ (passed|failed)|^ +[0-9]+\) " "$OUT"/*.log || true
node scripts/coverage-report.js || failed=1
npm run build --silent >"$OUT/build.log" 2>&1          # the normal build again, without source maps
exit $failed
