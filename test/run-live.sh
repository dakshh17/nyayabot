#!/usr/bin/env bash
# Runs against the REAL server with a REAL Gemini API key — no mocking.
# This calls the actual Gemini API and costs real API credits (a handful
# of small requests, but not free). Run this on your own machine, where
# .env has a real GEMINI_API_KEY and you have network access to Google's API.
#
# Usage: bash test/run-live.sh
#
# Prerequisites:
#   1. .env filled in with a real GEMINI_API_KEY and real DB credentials
#   2. Postgres running and migrated: npm run migrate
#   3. npm install already run

set -uo pipefail
cd "$(dirname "$0")/.."

if ! grep -q "^GEMINI_API_KEY=.\+" .env 2>/dev/null; then
  echo "No real GEMINI_API_KEY found in .env — this script needs one. Aborting."
  exit 1
fi

echo "### Starting the REAL server (no mock) ###"
node src/server.js > /tmp/live-server.log 2>&1 &
SERVER_PID=$!
trap "kill $SERVER_PID 2>/dev/null" EXIT

for i in $(seq 1 20); do
  curl -s http://localhost:${PORT:-4000}/health 2>/dev/null | grep -q '"status"' && break
  sleep 0.5
done

PORT=${PORT:-4000}
BASE="http://localhost:$PORT"

json_get() { node -e "let d='';process.stdin.on('data',c=>d+=c);process.stdin.on('end',()=>{try{console.log(JSON.parse(d).$1)}catch(e){console.log('PARSE_FAIL:'+d.slice(0,300))}})"; }

echo "### 1. Ingesting a real test document (uses your real embedding quota) ###"
node scripts/ingest.js --file test/fixtures/sample-act.txt \
  --title "Live Test Amendment Act 2026" --type act --jurisdiction central --status in_force

echo ""
echo "### 2. Creating a test user ###"
SIGNUP=$(curl -s -c /tmp/live_cookies.txt -X POST "$BASE/api/auth/signup" \
  -H "Content-Type: application/json" \
  -d '{"email":"livetest@example.com","password":"correcthorsebattery"}')
TOKEN=$(echo "$SIGNUP" | json_get accessToken)

if [[ "$TOKEN" == PARSE_FAIL* ]] || [ -z "$TOKEN" ]; then
  echo "Signup failed (maybe this user already exists from a previous run). Trying login instead..."
  LOGIN=$(curl -s -c /tmp/live_cookies.txt -X POST "$BASE/api/auth/login" \
    -H "Content-Type: application/json" \
    -d '{"email":"livetest@example.com","password":"correcthorsebattery"}')
  TOKEN=$(echo "$LOGIN" | json_get accessToken)
fi

echo ""
echo "### 3. Asking a REAL question — this calls the real Gemini API ###"
echo "Question: What does Article 15A insert regarding federalism?"
echo ""
RESPONSE=$(curl -s -X POST "$BASE/api/query" \
  -H "Content-Type: application/json" -H "Authorization: Bearer $TOKEN" \
  -d '{"question":"What does Article 15A insert regarding federalism?"}')

echo "$RESPONSE" | node -e "
let d='';process.stdin.on('data',c=>d+=c);
process.stdin.on('end',()=>{
  try {
    const r = JSON.parse(d);
    console.log('--- FULL RESPONSE ---');
    console.log(r.answer);
    console.log('');
    console.log('--- STRUCTURAL CHECKS (you judge the content quality yourself) ---');
    console.log('grounded:', r.grounded);
    console.log('citations:', r.citations);
    console.log('unverifiedCitationCount:', r.unverifiedCitationCount);
    console.log('');
    console.log('Manually verify:');
    console.log('  - Does the answer actually address the question?');
    console.log('  - Is every citation format [chunk:<uuid>] intact (needed for grounding to work)?');
    console.log('  - Does it follow the 15-section structure from the system prompt?');
    console.log('  - Does it correctly say jurisdiction=central, status=in_force (matches ingestion)?');
  } catch(e) { console.log('Could not parse response:', d); }
});
"

echo ""
echo "### 4. Testing the insufficient-evidence case (real LLM should refuse to guess) ###"
RESPONSE2=$(curl -s -X POST "$BASE/api/query" \
  -H "Content-Type: application/json" -H "Authorization: Bearer $TOKEN" \
  -d '{"question":"What is the penalty for cattle trespass under the Cattle Trespass Act 1871?"}')
echo "$RESPONSE2" | node -e "let d='';process.stdin.on('data',c=>d+=c);process.stdin.on('end',()=>{try{console.log(JSON.parse(d).answer)}catch(e){console.log(d)}})"
echo ""
echo "(Expect something close to: 'I do not have sufficient evidence...' since we never ingested this Act)"

echo ""
echo "### 5. Running the real LLM-as-judge evaluation on the first response ###"
node scripts/evaluate.js --latest
echo ""
echo "Full report saved under eval-reports/ — read it for the actual scored breakdown."

echo ""
echo "### Done. Server will now stop. ###"
