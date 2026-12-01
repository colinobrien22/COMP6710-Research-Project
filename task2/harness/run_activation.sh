#!/usr/bin/env bash

set -euo pipefail

RESULT_FILE="/tmp/comp6710-activation-result.json"
HARNESS_DIR="/tmp/comp6710-harness"
TEST_WORKSPACE="/tmp/comp6710-test-workspace"

rm -f "$RESULT_FILE"

USER_DATA_DIR=$(mktemp -d /tmp/comp6710-user-XXXXXX)
EXTENSIONS_DIR=$(mktemp -d /tmp/comp6710-ext-XXXXXX)

mkdir -p "$TEST_WORKSPACE"

trap 'rm -rf "$USER_DATA_DIR" "$EXTENSIONS_DIR"' EXIT

echo "[COMP6710] Starting VS Code activation test"

EXIT_CODE=0

timeout 90s xvfb-run -a -e /dev/stderr \
    /opt/vscode/code \
    --no-sandbox \
    --disable-gpu \
    --disable-updates \
    --disable-telemetry \
    --disable-workspace-trust \
    --skip-welcome \
    --skip-release-notes \
    --user-data-dir="$USER_DATA_DIR" \
    --extensions-dir="$EXTENSIONS_DIR" \
    --extensionDevelopmentPath=/workspace \
    --extensionTestsPath="$HARNESS_DIR/activation_test.js" \
    "$TEST_WORKSPACE" || EXIT_CODE=$?

echo "[COMP6710] VS Code exit code: $EXIT_CODE"

if [ ! -f "$RESULT_FILE" ]; then
    echo "[COMP6710] Activation result was not generated"
    exit 1
fi

cat "$RESULT_FILE"
echo

if [ "$EXIT_CODE" -ne 0 ]; then
    exit "$EXIT_CODE"
fi

node -e '
const fs = require("fs");
const result = JSON.parse(
    fs.readFileSync(process.argv[1], "utf8")
);

if (result.status === "Passed" && result.isActive === true) {
    console.log("[COMP6710] ACTIVATION_VERIFIED");
    process.exit(0);
}

console.error("[COMP6710] ACTIVATION_FAILED");
process.exit(1);
' "$RESULT_FILE"
