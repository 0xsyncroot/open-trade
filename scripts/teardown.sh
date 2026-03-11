#!/bin/bash
set -euo pipefail

echo "=== Open Trade - Teardown ==="

echo "Stopping all services..."
docker compose down

read -p "Remove volumes (all data will be lost)? [y/N] " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    docker compose down -v
    echo "All volumes removed."
fi

echo "Teardown complete."
