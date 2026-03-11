#!/bin/bash
set -euo pipefail

# ===== Configuration =====
BACKUP_DIR="${BACKUP_DIR:-/root/develop/open-trade/backups}"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
BACKUP_PATH="${BACKUP_DIR}/${TIMESTAMP}"
OPENSEARCH_URL="${OPENSEARCH_URL:-https://localhost:9200}"
OPENSEARCH_USER="${OPENSEARCH_USER:-admin}"
OPENSEARCH_PASSWORD="${OPENSEARCH_PASSWORD:-${OPENSEARCH_PASSWORD:-OpenTrade2025Secure}}"
REDIS_CONTAINER="${REDIS_CONTAINER:-ot-redis}"
RETENTION_DAYS="${RETENTION_DAYS:-7}"

CURL_OPTS="-sk -u ${OPENSEARCH_USER}:${OPENSEARCH_PASSWORD}"

echo "=== Open Trade - Backup ==="
echo "Timestamp: ${TIMESTAMP}"
echo "Backup dir: ${BACKUP_PATH}"
echo ""

mkdir -p "${BACKUP_PATH}/opensearch" "${BACKUP_PATH}/redis"

# ===== OpenSearch Backup =====
echo "[1/4] Checking OpenSearch cluster health..."
HEALTH=$(curl ${CURL_OPTS} "${OPENSEARCH_URL}/_cluster/health?pretty" 2>/dev/null)
if [ $? -ne 0 ]; then
    echo "  ERROR: Cannot connect to OpenSearch at ${OPENSEARCH_URL}"
    echo "  Skipping OpenSearch backup."
    OS_BACKUP_OK=false
else
    echo "  Cluster status: $(echo "$HEALTH" | grep -o '"status" : "[^"]*"')"
    OS_BACKUP_OK=true
fi

if [ "$OS_BACKUP_OK" = true ]; then
    echo "[2/4] Registering snapshot repository..."
    curl ${CURL_OPTS} -X PUT "${OPENSEARCH_URL}/_snapshot/backup_repo" \
        -H "Content-Type: application/json" \
        -d "{
            \"type\": \"fs\",
            \"settings\": {
                \"location\": \"/usr/share/opensearch/data/backups\",
                \"compress\": true
            }
        }" 2>/dev/null || true
    echo ""

    echo "  Creating snapshot: backup_${TIMESTAMP}..."
    SNAP_RESULT=$(curl ${CURL_OPTS} -X PUT \
        "${OPENSEARCH_URL}/_snapshot/backup_repo/backup_${TIMESTAMP}?wait_for_completion=true" \
        -H "Content-Type: application/json" \
        -d "{
            \"indices\": \"open-trade-*\",
            \"ignore_unavailable\": true,
            \"include_global_state\": false
        }" 2>/dev/null)

    if echo "$SNAP_RESULT" | grep -q '"state":"SUCCESS"' 2>/dev/null; then
        echo "  OpenSearch snapshot completed successfully."
    else
        echo "  WARNING: Snapshot may have issues. Falling back to index export..."
        # Fallback: export index mappings and settings
        INDICES=$(curl ${CURL_OPTS} "${OPENSEARCH_URL}/_cat/indices/open-trade-*?h=index" 2>/dev/null | tr -d ' ')
        for INDEX in $INDICES; do
            echo "  Exporting mapping: ${INDEX}"
            curl ${CURL_OPTS} "${OPENSEARCH_URL}/${INDEX}/_mapping" 2>/dev/null \
                > "${BACKUP_PATH}/opensearch/${INDEX}_mapping.json"
            curl ${CURL_OPTS} "${OPENSEARCH_URL}/${INDEX}/_settings" 2>/dev/null \
                > "${BACKUP_PATH}/opensearch/${INDEX}_settings.json"
        done
    fi

    # Always export index templates
    echo "  Exporting index templates..."
    curl ${CURL_OPTS} "${OPENSEARCH_URL}/_index_template/open-trade-*" 2>/dev/null \
        > "${BACKUP_PATH}/opensearch/index_templates.json"

    # Export cluster settings
    curl ${CURL_OPTS} "${OPENSEARCH_URL}/_cluster/settings?pretty" 2>/dev/null \
        > "${BACKUP_PATH}/opensearch/cluster_settings.json"
fi

# ===== Redis Backup =====
echo ""
echo "[3/4] Backing up Redis data..."
if docker inspect "${REDIS_CONTAINER}" >/dev/null 2>&1; then
    # Trigger Redis BGSAVE
    docker exec "${REDIS_CONTAINER}" redis-cli BGSAVE >/dev/null 2>&1
    sleep 2

    # Copy the RDB dump file
    docker cp "${REDIS_CONTAINER}:/data/dump.rdb" "${BACKUP_PATH}/redis/dump.rdb" 2>/dev/null && \
        echo "  Redis RDB dump copied." || \
        echo "  WARNING: Could not copy Redis dump.rdb"

    # Copy AOF file if exists
    docker cp "${REDIS_CONTAINER}:/data/appendonly.aof" "${BACKUP_PATH}/redis/appendonly.aof" 2>/dev/null && \
        echo "  Redis AOF file copied." || \
        echo "  INFO: No AOF file found (this is normal if AOF dir-based)."

    # Copy AOF directory if exists (Redis 7+ uses appendonlydir)
    docker cp "${REDIS_CONTAINER}:/data/appendonlydir" "${BACKUP_PATH}/redis/appendonlydir" 2>/dev/null && \
        echo "  Redis AOF directory copied." || true
else
    echo "  WARNING: Redis container '${REDIS_CONTAINER}' not found. Skipping."
fi

# ===== Cleanup old backups =====
echo ""
echo "[4/4] Cleaning up backups older than ${RETENTION_DAYS} days..."
if [ -d "${BACKUP_DIR}" ]; then
    DELETED=$(find "${BACKUP_DIR}" -maxdepth 1 -type d -mtime +${RETENTION_DAYS} -not -path "${BACKUP_DIR}" 2>/dev/null)
    if [ -n "$DELETED" ]; then
        echo "$DELETED" | while read -r dir; do
            echo "  Removing: $(basename "$dir")"
            rm -rf "$dir"
        done
    else
        echo "  No old backups to remove."
    fi
fi

# ===== Summary =====
echo ""
BACKUP_SIZE=$(du -sh "${BACKUP_PATH}" 2>/dev/null | cut -f1)
echo "=== Backup Complete ==="
echo "  Location: ${BACKUP_PATH}"
echo "  Size: ${BACKUP_SIZE}"
echo ""
echo "To restore OpenSearch snapshot:"
echo "  curl -sk -X POST '${OPENSEARCH_URL}/_snapshot/backup_repo/backup_${TIMESTAMP}/_restore' \\"
echo "    -u admin:${OPENSEARCH_PASSWORD:-OpenTrade2025Secure} -H 'Content-Type: application/json' \\"
echo "    -d '{\"indices\": \"open-trade-*\", \"ignore_unavailable\": true}'"
echo ""
echo "To restore Redis:"
echo "  docker cp ${BACKUP_PATH}/redis/dump.rdb ${REDIS_CONTAINER}:/data/dump.rdb"
echo "  docker restart ${REDIS_CONTAINER}"
