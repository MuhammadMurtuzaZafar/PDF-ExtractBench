#!/usr/bin/env bash
# Runs once, when the codespace is created: settings, images, and the Marker model files.
set -euo pipefail
cd "$(dirname "$0")/.."

if [ ! -f .env ]; then
  cp .env.example .env
  sed -i "s/^POSTGRES_PASSWORD=.*/POSTGRES_PASSWORD=$(openssl rand -hex 24)/" .env
  sed -i "s/^CLIENT_HASH_SECRET=.*/CLIENT_HASH_SECRET=$(openssl rand -hex 32)/" .env
fi

docker compose build
docker compose run --rm model-setup marker ||
  echo "Marker could not be downloaded. The other models work. Try again: docker compose run --rm model-setup marker"
