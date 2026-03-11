#!/bin/bash
set -uo pipefail

# ===== Configuration =====
OPENSEARCH_URL="${OPENSEARCH_URL:-https://localhost:9200}"
OPENSEARCH_USER="${OPENSEARCH_USER:-admin}"
OPENSEARCH_PASSWORD="${OPENSEARCH_PASSWORD:-${OPENSEARCH_PASSWORD:-OpenTrade2025Secure}}"
REDIS_HOST="${REDIS_HOST:-localhost}"
REDIS_PORT="${REDIS_PORT:-6379}"
ENGINE_URL="${ENGINE_URL:-http://localhost:8080}"
PIPELINE_URL="${PIPELINE_URL:-http://localhost:8081}"
FRONTEND_URL="${FRONTEND_URL:-http://localhost:3000}"

CURL_OPTS="-sk --connect-timeout 3 --max-time 5"
EXIT_CODE=0

# ===== Helpers =====
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[0;33m'
NC='\033[0m'

print_header() {
    printf "\n%-30s %-12s %-12s %s\n" "SERVICE" "STATUS" "RESP TIME" "DETAILS"
    printf "%-30s %-12s %-12s %s\n" "------------------------------" "------------" "------------" "----------------------------------------"
}

print_status() {
    local service="$1"
    local status="$2"
    local resp_time="$3"
    local details="$4"

    if [ "$status" = "UP" ]; then
        printf "%-30s ${GREEN}%-12s${NC} %-12s %s\n" "$service" "$status" "$resp_time" "$details"
    elif [ "$status" = "DEGRADED" ]; then
        printf "%-30s ${YELLOW}%-12s${NC} %-12s %s\n" "$service" "$status" "$resp_time" "$details"
        EXIT_CODE=1
    else
        printf "%-30s ${RED}%-12s${NC} %-12s %s\n" "$service" "$status" "$resp_time" "$details"
        EXIT_CODE=1
    fi
}

measure_time() {
    local start end elapsed
    start=$(date +%s%N)
    eval "$@" >/dev/null 2>&1
    local rc=$?
    end=$(date +%s%N)
    elapsed=$(( (end - start) / 1000000 ))
    echo "${elapsed}ms"
    return $rc
}

# ===== Checks =====
echo "=== Open Trade - Health Check ==="
echo "Timestamp: $(date -u '+%Y-%m-%d %H:%M:%S UTC')"
print_header

# --- OpenSearch Cluster ---
OS_TIME=$(measure_time curl ${CURL_OPTS} -u "${OPENSEARCH_USER}:${OPENSEARCH_PASSWORD}" "${OPENSEARCH_URL}/_cluster/health")
OS_RESPONSE=$(curl ${CURL_OPTS} -u "${OPENSEARCH_USER}:${OPENSEARCH_PASSWORD}" "${OPENSEARCH_URL}/_cluster/health" 2>/dev/null)
if [ $? -eq 0 ] && [ -n "$OS_RESPONSE" ]; then
    OS_STATUS=$(echo "$OS_RESPONSE" | python3 -c "import sys,json; d=json.load(sys.stdin); print(d.get('status','unknown'))" 2>/dev/null || echo "unknown")
    OS_NODES=$(echo "$OS_RESPONSE" | python3 -c "import sys,json; d=json.load(sys.stdin); print(d.get('number_of_nodes',0))" 2>/dev/null || echo "?")
    OS_SHARDS=$(echo "$OS_RESPONSE" | python3 -c "import sys,json; d=json.load(sys.stdin); print(d.get('active_shards',0))" 2>/dev/null || echo "?")

    if [ "$OS_STATUS" = "green" ]; then
        print_status "OpenSearch Cluster" "UP" "$OS_TIME" "status=${OS_STATUS}, nodes=${OS_NODES}, shards=${OS_SHARDS}"
    elif [ "$OS_STATUS" = "yellow" ]; then
        print_status "OpenSearch Cluster" "DEGRADED" "$OS_TIME" "status=${OS_STATUS}, nodes=${OS_NODES}, shards=${OS_SHARDS}"
    else
        print_status "OpenSearch Cluster" "DOWN" "$OS_TIME" "status=${OS_STATUS}, nodes=${OS_NODES}"
    fi
else
    print_status "OpenSearch Cluster" "DOWN" "-" "Cannot connect to ${OPENSEARCH_URL}"
fi

# --- OpenSearch Node 1 ---
N1_TIME=$(measure_time curl ${CURL_OPTS} -u "${OPENSEARCH_USER}:${OPENSEARCH_PASSWORD}" "${OPENSEARCH_URL}/_nodes/opensearch-node1/stats/jvm")
OS_N1=$(curl ${CURL_OPTS} -u "${OPENSEARCH_USER}:${OPENSEARCH_PASSWORD}" "${OPENSEARCH_URL}/_nodes/opensearch-node1/stats/jvm" 2>/dev/null)
if [ $? -eq 0 ] && [ -n "$OS_N1" ]; then
    HEAP_PCT=$(echo "$OS_N1" | python3 -c "
import sys,json
d=json.load(sys.stdin)
nodes=d.get('nodes',{})
for n in nodes.values():
    print(n.get('jvm',{}).get('mem',{}).get('heap_used_percent',0))
    break
" 2>/dev/null || echo "?")
    print_status "  opensearch-node1" "UP" "$N1_TIME" "heap_used=${HEAP_PCT}%"
else
    print_status "  opensearch-node1" "DOWN" "-" ""
fi

# --- OpenSearch Node 2 ---
N2_TIME=$(measure_time curl ${CURL_OPTS} -u "${OPENSEARCH_USER}:${OPENSEARCH_PASSWORD}" "${OPENSEARCH_URL}/_nodes/opensearch-node2/stats/jvm")
OS_N2=$(curl ${CURL_OPTS} -u "${OPENSEARCH_USER}:${OPENSEARCH_PASSWORD}" "${OPENSEARCH_URL}/_nodes/opensearch-node2/stats/jvm" 2>/dev/null)
if [ $? -eq 0 ]; then
    HEAP_PCT2=$(echo "$OS_N2" | python3 -c "
import sys,json
d=json.load(sys.stdin)
nodes=d.get('nodes',{})
for n in nodes.values():
    print(n.get('jvm',{}).get('mem',{}).get('heap_used_percent',0))
    break
" 2>/dev/null || echo "?")
    if [ -n "$HEAP_PCT2" ] && [ "$HEAP_PCT2" != "?" ]; then
        print_status "  opensearch-node2" "UP" "$N2_TIME" "heap_used=${HEAP_PCT2}%"
    else
        print_status "  opensearch-node2" "DOWN" "-" "Node not found in cluster"
    fi
else
    print_status "  opensearch-node2" "DOWN" "-" ""
fi

# --- Redis ---
REDIS_TIME=$(measure_time redis-cli -h "${REDIS_HOST}" -p "${REDIS_PORT}" ping)
REDIS_PING=$(redis-cli -h "${REDIS_HOST}" -p "${REDIS_PORT}" ping 2>/dev/null)
if [ "$REDIS_PING" = "PONG" ]; then
    REDIS_INFO=$(redis-cli -h "${REDIS_HOST}" -p "${REDIS_PORT}" info memory 2>/dev/null)
    REDIS_MEM=$(echo "$REDIS_INFO" | grep "used_memory_human" | cut -d: -f2 | tr -d '\r')
    REDIS_KEYS=$(redis-cli -h "${REDIS_HOST}" -p "${REDIS_PORT}" dbsize 2>/dev/null | awk '{print $2}')
    print_status "Redis" "UP" "$REDIS_TIME" "memory=${REDIS_MEM:-?}, keys=${REDIS_KEYS:-?}"
else
    # Try via docker
    REDIS_TIME=$(measure_time docker exec ot-redis redis-cli ping)
    DOCKER_PING=$(docker exec ot-redis redis-cli ping 2>/dev/null)
    if [ "$DOCKER_PING" = "PONG" ]; then
        REDIS_MEM=$(docker exec ot-redis redis-cli info memory 2>/dev/null | grep "used_memory_human" | cut -d: -f2 | tr -d '\r')
        print_status "Redis" "UP" "$REDIS_TIME" "memory=${REDIS_MEM:-?} (via docker)"
    else
        print_status "Redis" "DOWN" "-" "Cannot connect to ${REDIS_HOST}:${REDIS_PORT}"
    fi
fi

# --- Trading Engine ---
ENGINE_TIME=$(measure_time curl ${CURL_OPTS} "${ENGINE_URL}/health")
ENGINE_RESP=$(curl ${CURL_OPTS} "${ENGINE_URL}/health" 2>/dev/null)
if [ $? -eq 0 ] && [ -n "$ENGINE_RESP" ]; then
    print_status "Trading Engine" "UP" "$ENGINE_TIME" "${ENGINE_URL}/health"
else
    print_status "Trading Engine" "DOWN" "-" "Cannot connect to ${ENGINE_URL}"
fi

# --- Data Pipeline ---
PIPELINE_TIME=$(measure_time curl ${CURL_OPTS} "${PIPELINE_URL}/health")
PIPELINE_RESP=$(curl ${CURL_OPTS} "${PIPELINE_URL}/health" 2>/dev/null)
if [ $? -eq 0 ] && [ -n "$PIPELINE_RESP" ]; then
    print_status "Data Pipeline" "UP" "$PIPELINE_TIME" "${PIPELINE_URL}/health"
else
    print_status "Data Pipeline" "DOWN" "-" "Cannot connect to ${PIPELINE_URL}"
fi

# --- Frontend ---
FRONTEND_TIME=$(measure_time curl ${CURL_OPTS} -o /dev/null "${FRONTEND_URL}")
FRONTEND_RESP=$(curl ${CURL_OPTS} -o /dev/null -w "%{http_code}" "${FRONTEND_URL}" 2>/dev/null)
if [ "$FRONTEND_RESP" = "200" ]; then
    print_status "Frontend" "UP" "$FRONTEND_TIME" "${FRONTEND_URL}"
else
    print_status "Frontend" "DOWN" "-" "HTTP ${FRONTEND_RESP:-timeout} at ${FRONTEND_URL}"
fi

# --- Prometheus ---
PROM_TIME=$(measure_time curl ${CURL_OPTS} "http://localhost:9090/-/healthy")
PROM_RESP=$(curl ${CURL_OPTS} -o /dev/null -w "%{http_code}" "http://localhost:9090/-/healthy" 2>/dev/null)
if [ "$PROM_RESP" = "200" ]; then
    print_status "Prometheus" "UP" "$PROM_TIME" "http://localhost:9090"
else
    print_status "Prometheus" "DOWN" "-" "HTTP ${PROM_RESP:-timeout}"
fi

# --- Grafana ---
GRAF_TIME=$(measure_time curl ${CURL_OPTS} "http://localhost:3001/api/health")
GRAF_RESP=$(curl ${CURL_OPTS} -o /dev/null -w "%{http_code}" "http://localhost:3001/api/health" 2>/dev/null)
if [ "$GRAF_RESP" = "200" ]; then
    print_status "Grafana" "UP" "$GRAF_TIME" "http://localhost:3001"
else
    print_status "Grafana" "DOWN" "-" "HTTP ${GRAF_RESP:-timeout}"
fi

# ===== Summary =====
echo ""
if [ $EXIT_CODE -eq 0 ]; then
    echo -e "${GREEN}All services healthy.${NC}"
else
    echo -e "${RED}One or more services are unhealthy!${NC}"
fi

exit $EXIT_CODE
