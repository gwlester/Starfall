#!/usr/bin/env bash
# Build the Lambda package: Infrastructure/build/lambda.zip (the server code, its data files, and the one library
# the Lambda needs that its runtime lacks: cryptography, for ARM64 Linux and Python 3.14). boto3 is in the runtime.
set -euo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
server="$here/../Server"
out="$here/build"
rm -rf "$out/lambda" "$out/lambda.zip"
mkdir -p "$out/lambda"
pip install --quiet --target "$out/lambda" --platform manylinux_2_28_aarch64 --platform manylinux_2_17_aarch64 --platform manylinux2014_aarch64 --implementation cp \
    --python-version 3.14 --only-binary=:all: "cryptography>=46" "cffi>=2.0.0"
(cd "$server" && cp -r app engine aws data "$out/lambda/")
find "$out/lambda" -name __pycache__ -type d -prune -exec rm -rf {} +
rm -rf "$out/lambda/app/static" 2>/dev/null || true
(cd "$out/lambda" && zip -qr9 "$out/lambda.zip" .)
echo "$out/lambda.zip ($(du -h "$out/lambda.zip" | cut -f1))"
