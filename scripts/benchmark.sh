#!/usr/bin/env bash
# Quick benchmark using curl + parallel requests
# Usage: ./scripts/benchmark.sh [base_url]

set -euo pipefail

BASE_URL="${1:-http://localhost:8000}"
TOTAL=500
CONCURRENT=50

echo "=== Distributed Rate Limiter Benchmark ==="
echo "Target: $BASE_URL"
echo "Total requests: $TOTAL | Concurrency: $CONCURRENT"
echo ""

# Health check
echo "--- Health Check ---"
curl -s "$BASE_URL/health" | python3 -m json.tool
echo ""

# Sequential latency test (10 requests)
echo "--- Single-request Latency (10 samples) ---"
TIMES=()
for i in $(seq 1 10); do
    T=$(curl -o /dev/null -s -w '%{time_total}' "$BASE_URL/api/resource" \
        -H "X-API-Key: bench-latency-$i")
    TIMES+=("$T")
    printf "  Request %2d: %s s\n" "$i" "$T"
done
echo ""

# Throughput test with unique keys (all should succeed)
echo "--- Throughput Test ($TOTAL requests, $CONCURRENT concurrent, unique keys) ---"
START=$(date +%s%N)
SUCCESS=0
FAILED=0
for i in $(seq 1 "$TOTAL"); do
    echo "curl -o /dev/null -s -w '%{http_code}' '$BASE_URL/api/resource' -H 'X-API-Key: bench-$i'"
done | xargs -P "$CONCURRENT" -I {} bash -c '{}' 2>/dev/null | while read -r code; do
    echo "$code"
done > /tmp/bench_results.txt
SUCCESS=$(grep -c "200" /tmp/bench_results.txt || true)
FAILED=$(grep -c "429" /tmp/bench_results.txt || true)
END=$(date +%s%N)
ELAPSED_MS=$(( (END - START) / 1000000 ))

echo "  Duration: ${ELAPSED_MS}ms"
echo "  200 OK:   $SUCCESS"
echo "  429 Limited: $FAILED"
if [ "$ELAPSED_MS" -gt 0 ]; then
    RPS=$(( SUCCESS * 1000 / ELAPSED_MS ))
    echo "  Throughput: ~${RPS} req/s"
fi
echo ""

# Rate limit enforcement test (single key, should hit limit)
echo "--- Rate Limit Enforcement (200 requests, single key) ---"
OK=0
LIMITED=0
for i in $(seq 1 200); do
    CODE=$(curl -o /dev/null -s -w '%{http_code}' "$BASE_URL/api/resource" \
        -H "X-API-Key: burst-test")
    if [ "$CODE" = "200" ]; then
        OK=$((OK + 1))
    elif [ "$CODE" = "429" ]; then
        LIMITED=$((LIMITED + 1))
    fi
done
echo "  Allowed (200): $OK"
echo "  Rate-limited (429): $LIMITED"
echo ""

echo "=== Benchmark Complete ==="
