#!/usr/bin/env bash
set -euo pipefail

BASE_URL="${EVACFACTORY_BASE_URL:-http://127.0.0.1:8000}"

step() {
  echo "[predemo] $1"
}

step "1/6 Health check"
curl -fsS "${BASE_URL}/api/v1/health" | grep -q '"status":"ok"' || { echo "FAIL: health check"; exit 1; }

step "2/6 List models"
curl -fsS "${BASE_URL}/api/v1/models" >/dev/null || { echo "FAIL: /models"; exit 1; }

step "3/6 Fetch sample item"
ITEM_ID=$(python -c "import json; d=json.load(open('data/samples/INDEX.json')); print(d['item_ids'][0])")
curl -fsS "${BASE_URL}/api/v1/items/${ITEM_ID}" | grep -q "${ITEM_ID}" || { echo "FAIL: GET /items/${ITEM_ID}"; exit 1; }

step "4/6 Manual score check"
curl -fsS -X POST "${BASE_URL}/api/v1/items/${ITEM_ID}/score" \
  -H "Content-Type: application/json" \
  -d '{"answer":"Cannot be determined"}' | grep -q '"gold"' || { echo "FAIL: POST /score"; exit 1; }

step "5/6 Proof endpoint"
curl -fsS "${BASE_URL}/api/v1/items/${ITEM_ID}/proof" | grep -q '"oracle"' || { echo "FAIL: GET /proof"; exit 1; }

step "6/6 Results summary"
curl -fsS "${BASE_URL}/api/v1/results/summary" | grep -q '"by_skill_band"' || { echo "FAIL: GET /results/summary"; exit 1; }

echo "[predemo] ALL CHECKS PASSED"
