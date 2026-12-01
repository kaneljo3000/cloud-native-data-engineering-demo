#!/bin/bash
# Smoke test: health, login, list, edit and restore a customer, and the login gate.
# Usage: ./test-api.sh [base-url]     (default http://localhost:8000)

set -euo pipefail
API_URL="${1:-http://localhost:8000}"
DEMO_USER="${DEMO_USER:-demo}"
DEMO_PASSWORD="${DEMO_PASSWORD:-classic-demo}"
JSON='Content-Type: application/json'

step() { echo "- $1"; }
code() { curl -s -o /dev/null -w '%{http_code}' "$@"; }
field() { python3 -c "import json,sys; print(json.load(sys.stdin)$1)"; }

echo "Testing ClassicApp at ${API_URL}"

step "health"
curl --fail --silent --show-error --retry 15 --retry-all-errors --retry-delay 2 \
    "${API_URL}/api/health" | field "['status']" | grep -qx ok

step "customers are locked without a token (expect 401)"
[ "$(code "${API_URL}/api/customers")" = "401" ]

step "wrong password is rejected (expect 401)"
[ "$(code -X POST -H "${JSON}" -d '{"username":"demo","password":"wrong"}' "${API_URL}/api/login")" = "401" ]

step "login"
TOKEN="$(curl --fail --silent --show-error -X POST -H "${JSON}" \
    -d "{\"username\":\"${DEMO_USER}\",\"password\":\"${DEMO_PASSWORD}\"}" "${API_URL}/api/login" | field "['token']")"
AUTH="Authorization: Bearer ${TOKEN}"

step "list customers"
COUNT="$(curl --fail --silent --show-error -H "${AUTH}" "${API_URL}/api/customers" | python3 -c 'import json,sys; print(len(json.load(sys.stdin)))')"
[ "${COUNT}" -gt 0 ] || { echo "No customers found. Is the database loaded?" >&2; exit 1; }
echo "  ${COUNT} customers"

step "edit customer 103, then restore it"
ORIGINAL="$(curl --fail --silent --show-error -H "${AUTH}" "${API_URL}/api/customers/103" | field "['city']")"
curl --fail --silent --show-error -X PUT -H "${AUTH}" -H "${JSON}" -d '{"city":"Smoke Test City"}' \
    "${API_URL}/api/customers/103" | field "['city']" | grep -qx "Smoke Test City"
curl --fail --silent --show-error -X PUT -H "${AUTH}" -H "${JSON}" -d "{\"city\":\"${ORIGINAL}\"}" \
    "${API_URL}/api/customers/103" >/dev/null

echo "All checks passed. Open ${API_URL} in a browser."
