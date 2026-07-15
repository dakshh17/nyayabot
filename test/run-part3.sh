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

echo "### Starting app server ###"
node test/run-with-mock-llm.mjs > /tmp/server.log 2>&1 &
SERVER_PID=$!
for i in $(seq 1 30); do curl -s http://localhost:4001/health 2>/dev/null | grep -q '"status"' && break; sleep 0.5; done

json_get() { node -e "let d='';process.stdin.on('data',c=>d+=c);process.stdin.on('end',()=>{try{console.log(JSON.parse(d).$1)}catch(e){console.log('PARSE_FAIL')}})"; }

echo "=== Setup ==="
curl -s -c /tmp/cookies_theft.txt -X POST http://localhost:4001/api/auth/signup \
  -H "Content-Type: application/json" -d '{"email":"theft@test.com","password":"correcthorsebattery"}' > /dev/null

echo "=== TOKEN THEFT SIMULATION ==="
# Snapshot the ORIGINAL refresh cookie (as if an attacker stole it here)
cp /tmp/cookies_theft.txt /tmp/cookies_stolen.txt

# Legitimate user refreshes normally — this rotates the cookie, revoking the
# original token that was "stolen"
LEGIT_REFRESH=$(curl -s -w "\n%{http_code}" -b /tmp/cookies_theft.txt -c /tmp/cookies_theft.txt \
  -X POST http://localhost:4001/api/auth/refresh)
check "theft sim: legitimate refresh succeeds (200)" "200" "$(echo "$LEGIT_REFRESH" | tail -1)"

# Attacker now tries to use the STOLEN (now-revoked) original cookie
ATTACKER_REPLAY=$(curl -s -w "\n%{http_code}" -b /tmp/cookies_stolen.txt \
  -X POST http://localhost:4001/api/auth/refresh)
check "theft sim: replayed stolen token rejected (401)" "401" "$(echo "$ATTACKER_REPLAY" | tail -1)"

# The legitimate user's NEW (valid) token should now ALSO be dead, because
# reuse-detection revokes every session for the user, not just the stolen one
VICTIM_RETRY=$(curl -s -w "\n%{http_code}" -b /tmp/cookies_theft.txt \
  -X POST http://localhost:4001/api/auth/refresh)
check "theft sim: ALL sessions revoked after reuse detected (401 even for legit)" "401" "$(echo "$VICTIM_RETRY" | tail -1)"

echo "=== QUERY RATE LIMITING ==="
# Ingest so query() has something to retrieve against
node test/run-ingest-with-mock.mjs --file test/fixtures/sample-act.txt \
  --title "Rate Limit Test Act" --type act --jurisdiction central --status in_force > /dev/null

RL_SIGNUP=$(curl -s -c /tmp/cookies_rl.txt -X POST http://localhost:4001/api/auth/signup \
  -H "Content-Type: application/json" -d '{"email":"ratelimit2@test.com","password":"correcthorsebattery"}')
RL_TOKEN=$(echo "$RL_SIGNUP" | json_get accessToken)

for i in $(seq 1 20); do
  curl -s -o /dev/null -X POST http://localhost:4001/api/query \
    -H "Content-Type: application/json" -H "Authorization: Bearer $RL_TOKEN" \
    -d '{"question":"Rate limit probe question number '"$i"'"}'
done
RL21=$(curl -s -w "\n%{http_code}" -X POST http://localhost:4001/api/query \
  -H "Content-Type: application/json" -H "Authorization: Bearer $RL_TOKEN" \
  -d '{"question":"This is the 21st request, should be blocked"}')
check "query rate limit: 21st request in a minute blocked (429)" "429" "$(echo "$RL21" | tail -1)"

echo "=== SIGNUP RATE LIMITING (max 10/hour) ==="
for i in $(seq 1 9); do
  curl -s -o /dev/null -X POST http://localhost:4001/api/auth/signup \
    -H "Content-Type: application/json" -d "{\"email\":\"burst$i@test.com\",\"password\":\"correcthorsebattery\"}"
done
SIGNUP11=$(curl -s -w "\n%{http_code}" -X POST http://localhost:4001/api/auth/signup \
  -H "Content-Type: application/json" -d '{"email":"burst11@test.com","password":"correcthorsebattery"}')
check "signup rate limit: 11th signup in an hour blocked (429)" "429" "$(echo "$SIGNUP11" | tail -1)"

kill $SERVER_PID 2>/dev/null
sleep 1

echo "=== MIGRATION REVERSIBILITY ==="
psql "postgresql://postgres:testpass123@localhost:5432/nyayabot_test" -tAc "SELECT count(*) FROM pg_indexes WHERE indexname = 'idx_query_logs_user_created';" > /tmp/before_down.txt
BEFORE_DOWN=$(cat /tmp/before_down.txt)
check "migration: index exists before rollback" "1" "$BEFORE_DOWN"

node scripts/migrate.js down 0001
AFTER_DOWN=$(psql "postgresql://postgres:testpass123@localhost:5432/nyayabot_test" -tAc "SELECT count(*) FROM pg_indexes WHERE indexname = 'idx_query_logs_user_created';")
check "migration: index GONE after down migration" "0" "$AFTER_DOWN"

node scripts/migrate.js up 0001
AFTER_UP=$(psql "postgresql://postgres:testpass123@localhost:5432/nyayabot_test" -tAc "SELECT count(*) FROM pg_indexes WHERE indexname = 'idx_query_logs_user_created';")
check "migration: index RESTORED after re-applying up migration" "1" "$AFTER_UP"

echo "=== EVAL HARNESS END-TO-END ==="
node test/run-with-mock-llm.mjs > /tmp/server2.log 2>&1 &
SERVER_PID2=$!
for i in $(seq 1 30); do curl -s http://localhost:4001/health 2>/dev/null | grep -q '"status"' && break; sleep 0.5; done

EVAL_SIGNUP=$(curl -s -c /tmp/cookies_eval.txt -X POST http://localhost:4001/api/auth/signup \
  -H "Content-Type: application/json" -d '{"email":"evaltest@test.com","password":"correcthorsebattery"}')
EVAL_TOKEN=$(echo "$EVAL_SIGNUP" | json_get accessToken)
curl -s -o /dev/null -X POST http://localhost:4001/api/query \
  -H "Content-Type: application/json" -H "Authorization: Bearer $EVAL_TOKEN" \
  -d '{"question":"What does the Test Amendment Act say about delimitation?"}'
kill $SERVER_PID2 2>/dev/null
sleep 1

rm -f eval-reports/*.md 2>/dev/null
node test/run-eval-with-mock.mjs --latest
EVAL_REPORT_COUNT=$(ls eval-reports/*.md 2>/dev/null | wc -l)
check "eval: report file created" "1" "$EVAL_REPORT_COUNT"
if [ -f eval-reports/*.md ]; then
  REPORT_CONTENT=$(cat eval-reports/*.md 2>/dev/null | head -1)
fi

echo "### RESULTS ###"
for r in "${RESULTS[@]}"; do echo "$r"; done
echo "### SUMMARY: $PASS passed, $FAIL failed ###"
