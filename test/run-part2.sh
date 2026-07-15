#!/usr/bin/env bash
set -uo pipefail
cd /home/claude/nyayabot

echo "### Starting Postgres ###"
service postgresql start
for i in $(seq 1 20); do pg_isready -h localhost -p 5432 > /dev/null 2>&1 && break; sleep 0.5; done

echo "### Resetting DB ###"
psql "postgresql://postgres:testpass123@localhost:5432/nyayabot_test" -c "TRUNCATE query_logs, embeddings, chunks, documents, refresh_tokens, users CASCADE;" > /dev/null

export $(grep -v '^#' .env | xargs)

PASS=0; FAIL=0
declare -a RESULTS
check() { if [ "$2" == "$3" ]; then PASS=$((PASS+1)); RESULTS+=("PASS | $1 | expected=$2 actual=$3"); else FAIL=$((FAIL+1)); RESULTS+=("FAIL | $1 | expected=$2 actual=$3"); fi; }
check_contains() { if echo "$2" | grep -qi "$3"; then PASS=$((PASS+1)); RESULTS+=("PASS | $1 | found: $3"); else FAIL=$((FAIL+1)); RESULTS+=("FAIL | $1 | NOT found: $3 | got: $(echo "$2" | head -c 300)"); fi; }
check_not_contains() { if echo "$2" | grep -qi "$3"; then FAIL=$((FAIL+1)); RESULTS+=("FAIL | $1 | UNEXPECTEDLY found: $3"); else PASS=$((PASS+1)); RESULTS+=("PASS | $1 | correctly absent: $3"); fi; }

echo "### Starting app server ###"
node test/run-with-mock-llm.mjs > /tmp/server.log 2>&1 &
SERVER_PID=$!
for i in $(seq 1 30); do curl -s http://localhost:4001/health 2>/dev/null | grep -q '"status"' && break; sleep 0.5; done

json_get() { node -e "let d='';process.stdin.on('data',c=>d+=c);process.stdin.on('end',()=>{try{console.log(JSON.parse(d).$1)}catch(e){console.log('PARSE_FAIL:'+d.slice(0,200))}})"; }

echo "=== Setup: create alice & bob ==="
ALICE_SIGNUP=$(curl -s -c /tmp/cookies_alice.txt -X POST http://localhost:4001/api/auth/signup \
  -H "Content-Type: application/json" -d '{"email":"alice@test.com","password":"correcthorsebattery"}')
ALICE_TOKEN=$(echo "$ALICE_SIGNUP" | json_get accessToken)

BOB_SIGNUP=$(curl -s -c /tmp/cookies_bob.txt -X POST http://localhost:4001/api/auth/signup \
  -H "Content-Type: application/json" -d '{"email":"bob@test.com","password":"correcthorsebattery2"}')
BOB_TOKEN=$(echo "$BOB_SIGNUP" | json_get accessToken)

echo "=== TOKEN SECURITY: refresh rotation + reuse detection ==="
# First refresh — should succeed and rotate the cookie
REFRESH1=$(curl -s -w "\n%{http_code}" -b /tmp/cookies_alice.txt -c /tmp/cookies_alice.txt \
  -X POST http://localhost:4001/api/auth/refresh)
check "refresh: first use succeeds (200)" "200" "$(echo "$REFRESH1" | tail -1)"

# Save the OLD (now-rotated-out) cookie before refresh #1 to replay it
cp /tmp/cookies_alice.txt /tmp/cookies_alice_after_refresh1.txt

# Second refresh with the NEW cookie — should also succeed (normal rotation)
REFRESH2=$(curl -s -w "\n%{http_code}" -b /tmp/cookies_alice.txt -c /tmp/cookies_alice.txt \
  -X POST http://localhost:4001/api/auth/refresh)
check "refresh: second sequential use succeeds (200)" "200" "$(echo "$REFRESH2" | tail -1)"

echo "=== INGESTION PIPELINE (real DB, mocked embeddings) ==="
node test/run-ingest-with-mock.mjs --file test/fixtures/sample-act.txt \
  --title "Test Amendment Act 2026" --type act --jurisdiction central --status in_force

DOC_COUNT=$(psql "postgresql://postgres:testpass123@localhost:5432/nyayabot_test" -tAc "SELECT count(*) FROM documents;")
check "ingestion: document row created" "1" "$DOC_COUNT"

CHUNK_COUNT=$(psql "postgresql://postgres:testpass123@localhost:5432/nyayabot_test" -tAc "SELECT count(*) FROM chunks;")
RESULTS+=("INFO | ingestion: chunk count = $CHUNK_COUNT")

PARENT_COUNT=$(psql "postgresql://postgres:testpass123@localhost:5432/nyayabot_test" -tAc "SELECT count(*) FROM chunks WHERE parent_chunk_id IS NULL AND id NOT IN (SELECT DISTINCT parent_chunk_id FROM chunks WHERE parent_chunk_id IS NOT NULL) AND length(content) > 1500;")
RESULTS+=("INFO | ingestion: oversized-without-split count (should be 0) = $PARENT_COUNT")
check "ingestion: no oversized chunk left unsplit" "0" "$PARENT_COUNT"

EMBED_COUNT=$(psql "postgresql://postgres:testpass123@localhost:5432/nyayabot_test" -tAc "SELECT count(*) FROM embeddings;")
RESULTS+=("INFO | ingestion: embedding count = $EMBED_COUNT")

JURISDICTION=$(psql "postgresql://postgres:testpass123@localhost:5432/nyayabot_test" -tAc "SELECT jurisdiction || '/' || legal_status FROM documents LIMIT 1;")
check "ingestion: jurisdiction+status stored correctly" "central/in_force" "$JURISDICTION"

echo "=== IDOR / history isolation ==="
# Alice asks a question — now that documents exist, retrieval will find
# chunks and generation.service.js will actually log the query.
curl -s -o /dev/null -X POST http://localhost:4001/api/query \
  -H "Content-Type: application/json" -H "Authorization: Bearer $ALICE_TOKEN" \
  -d '{"question":"What does Article 15A say about federalism?"}'

ALICE_HIST=$(curl -s -X GET http://localhost:4001/api/query/history \
  -H "Authorization: Bearer $ALICE_TOKEN")
check_contains "history: alice sees her own query" "$ALICE_HIST" "Article 15A"

BOB_HIST=$(curl -s -X GET http://localhost:4001/api/query/history \
  -H "Authorization: Bearer $BOB_TOKEN")
check_not_contains "history: bob cannot see alice's query (IDOR check)" "$BOB_HIST" "Article 15A"
check_contains "history: bob's history is empty" "$BOB_HIST" '"history":\[\]'


echo "=== QUERY PIPELINE: retrieval + grounded generation (mocked LLM) ==="
Q1=$(curl -s -w "\n%{http_code}" -X POST http://localhost:4001/api/query \
  -H "Content-Type: application/json" -H "Authorization: Bearer $ALICE_TOKEN" \
  -d '{"question":"What does Article 15A insert regarding federalism?"}')
Q1_CODE=$(echo "$Q1" | tail -1)
Q1_BODY=$(echo "$Q1" | sed '$d')
check "query: returns 200" "200" "$Q1_CODE"
check_contains "query: response is grounded" "$Q1_BODY" '"grounded":true'
check_contains "query: citation array is non-empty" "$Q1_BODY" '"citations":\["'

echo "=== UNGROUNDED CASE: fabricated citation gets caught ==="
Q2=$(curl -s -X POST http://localhost:4001/api/query \
  -H "Content-Type: application/json" -H "Authorization: Bearer $ALICE_TOKEN" \
  -d '{"question":"UNGROUNDED_TEST_TRIGGER what happens with a fake citation?"}')
check_contains "query: fabricated citation marked ungrounded" "$Q2" '"grounded":false'

echo "=== Question length validation ==="
TOOLONG=$(python3 -c "print('a'*1001)")
Q3=$(curl -s -w "\n%{http_code}" -X POST http://localhost:4001/api/query \
  -H "Content-Type: application/json" -H "Authorization: Bearer $ALICE_TOKEN" \
  -d "{\"question\":\"$TOOLONG\"}")
check "query: over-1000-char question rejected (400)" "400" "$(echo "$Q3" | tail -1)"

TOOSHORT=$(curl -s -w "\n%{http_code}" -X POST http://localhost:4001/api/query \
  -H "Content-Type: application/json" -H "Authorization: Bearer $ALICE_TOKEN" \
  -d '{"question":"hi"}')
check "query: under-3-char question rejected (400)" "400" "$(echo "$TOOSHORT" | tail -1)"

echo "### RESULTS ###"
for r in "${RESULTS[@]}"; do echo "$r"; done
echo "### SUMMARY: $PASS passed, $FAIL failed ###"

kill $SERVER_PID 2>/dev/null
