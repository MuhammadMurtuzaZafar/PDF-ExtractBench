#!/usr/bin/env bash
# Runs every time the codespace starts.
set -euo pipefail
cd "$(dirname "$0")/.."

for _ in $(seq 30); do docker info > /dev/null 2>&1 && break; sleep 2; done
docker compose up -d --wait
echo "PDF-ExtractBench is running. Open port 3000 in the Ports tab."
