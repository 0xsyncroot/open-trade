#!/bin/bash
set -euo pipefail

echo "=== Open Trade - Development Setup ==="

# Check prerequisites
command -v docker >/dev/null 2>&1 || { echo "Error: docker is required but not installed."; exit 1; }
command -v docker compose >/dev/null 2>&1 || { echo "Error: docker compose is required but not installed."; exit 1; }

# Create .env from example if not exists
if [ ! -f .env ]; then
    cp .env.example .env
    echo "Created .env from .env.example - please review and update values."
fi

# Set vm.max_map_count for OpenSearch (required on Linux)
if [ "$(uname)" = "Linux" ]; then
    CURRENT_MAP_COUNT=$(sysctl -n vm.max_map_count 2>/dev/null || echo "0")
    if [ "$CURRENT_MAP_COUNT" -lt 262144 ]; then
        echo "Setting vm.max_map_count=262144 for OpenSearch (requires sudo)..."
        sudo sysctl -w vm.max_map_count=262144
    fi
fi

echo "Starting infrastructure services..."
docker compose up -d opensearch-node1 opensearch-node2 redis

echo "Waiting for OpenSearch cluster to be ready..."
until docker compose exec opensearch-node1 curl -sk https://localhost:9200 -u admin:${OPENSEARCH_PASSWORD:-OpenTrade2025Secure} >/dev/null 2>&1; do
    printf "."
    sleep 5
done
echo " OpenSearch is ready."

# Apply index templates
echo "Applying OpenSearch index templates..."
TEMPLATES=$(python3 -c "
import json, sys
with open('config/opensearch-index-templates.json') as f:
    data = json.load(f)
for t in data['index_templates']:
    name = t['name']
    body = json.dumps({'index_patterns': t['index_patterns'], 'template': t['template']})
    print(f'{name}|{body}')
" 2>/dev/null || true)

if [ -n "$TEMPLATES" ]; then
    while IFS='|' read -r name body; do
        docker compose exec -T opensearch-node1 curl -sk -X PUT \
            "https://localhost:9200/_index_template/$name" \
            -u admin:${OPENSEARCH_PASSWORD:-OpenTrade2025Secure} \
            -H "Content-Type: application/json" \
            -d "$body" >/dev/null 2>&1 && echo "  Applied: $name" || echo "  Warning: Failed to apply $name"
    done <<< "$TEMPLATES"
fi

echo "Starting remaining services..."
docker compose up -d

echo ""
echo "=== Setup Complete ==="
echo "Services:"
echo "  Frontend:              http://localhost:3000"
echo "  Trading Engine API:    http://localhost:8080"
echo "  Data Pipeline API:     http://localhost:8081"
echo "  OpenSearch:            https://localhost:9200"
echo "  OpenSearch Dashboards: http://localhost:5601"
echo "  Prometheus:            http://localhost:9090"
echo "  Grafana:               http://localhost:3001"
