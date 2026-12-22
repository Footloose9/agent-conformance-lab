#!/usr/bin/env bash
# Runs only within the workflow's ephemeral network namespace.
set -euo pipefail
candidate=$1
out=$2
cd "$candidate"
test "$(id -u)" -ne 0
test -z "$(ip route show default)"
test -z "$(ip -6 route show default)"
test "$(git rev-parse HEAD)" = 52ecc50e7541ca1a016fdcce30ff6139673fba6d
test "$(git rev-parse 'HEAD^{tree}')" = 0035653ef90918f6c8b53116233c6a9b41703636
test "$(node --version)" = v24.24.0
test "$(pnpm --version)" = 11.29.1
test "$(node -p "require('./node_modules/@agentclientprotocol/sdk/package.json').version")" = 2.15.0
test "$(node -p "require('./node_modules/@openclaw/fs-safe/package.json').version")" = 0.29.0
{
  echo "candidate=$(git rev-parse HEAD)"
  echo "tree=$(git rev-parse 'HEAD^{tree}')"
  echo "node=$(node --version)"
  echo "pnpm=$(pnpm --version)"
  echo "sdk=2.15.0"
  echo "fs-safe=0.29.0"
  echo "lockfile=$(sha256sum pnpm-lock.yaml | cut -d' ' -f1)"
  echo "network_default_route=absent"
  echo "uid=$(id -u)"
} | tee "$out/identity.txt"

pnpm run build | tee "$out/build.txt"
pnpm run build:test | tee "$out/build-test.txt"
pnpm run typecheck | tee "$out/typecheck.txt"

for suite in cli-flags opaque-config runtime-model-controls session-mode-preference; do
  file="dist-test/test/$suite.test.js"
  test -s "$file"
  node --test --test-reporter=tap "$file" 2>&1 | tee "$out/$suite.tap"
  count=$(awk '/^# tests [0-9]+$/ {print $3}' "$out/$suite.tap")
  passed=$(awk '/^# pass [0-9]+$/ {print $3}' "$out/$suite.tap")
  test "$count" -gt 0
  test "$passed" -eq "$count"
  for state in fail cancelled skipped todo; do
    grep -qx "# $state 0" "$out/$suite.tap"
  done
  printf '%s\t%s\n' "$suite" "$count" | tee -a "$out/summary.tsv"
done
git diff --exit-code
echo "PASS: four scoped maintained test suites, locked source unchanged"
