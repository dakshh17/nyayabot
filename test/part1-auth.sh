#!/usr/bin/env bash
set -uo pipefail
cd /home/claude/nyayabot
export $(grep -v '^#' .env | xargs)

PASS=0
FAIL=0
declare -a RESULTS

check() {
  local name="$1" expected="$2" actual="$3"
  if [ "$expected" == "$actual" ]; then
    PASS=$((PASS+1))
    RESULTS+=("PASS | $name | expected=$expected actual=$actual")
  else
    FAIL=$((FAIL+1))
    RESULTS+=("FAIL | $name | expected=$expected actual=$actual")
  fi
}

check_contains() {
  local name="$1" haystack="$2" needle="$3"
  if echo "$haystack" | grep -q "$needle"; then
    PASS=$((PASS+1))
    RESULTS+=("PASS | $name | found: $needle")
  else
    FAIL=$((FAIL+1))
    RESULTS+=("FAIL | $name | NOT found: $needle | got: $(echo "$haystack" | head -c 200)")
  fi
}

echo "### Resetting DB for a clean test run ###"
psql "postgresql://postgres:testpass123@localhost:5432/nyayabot_test" -c "TRUNCATE query_logs, embeddings, chunks, documents, refresh_tokens, users CASCADE;" > /dev/null

echo "### Starting server ###"
node test/run-with-mock-llm.mjs > /tmp/server.log 2>&1 &
SERVER_PID=$!
for i in $(seq 1 20); do
  curl -s http://localhost:4001/health > /dev/null 2>&1 && break
  sleep 0.5
done

echo "### Running tests ###"

# --- Health check ---
HEALTH=$(curl -s http://localhost:4001/health)
check_contains "health check reports db connected" "$HEALTH" '"db":"connected"'

# --- Security headers ---
HEADERS=$(curl -sD - -o /dev/null http://localhost:4001/health)
check_contains "helmet: X-Content-Type-Options present" "$HEADERS" "x-content-type-options: nosniff"
check_contains "helmet: X-Frame-Options present" "$HEADERS" "x-frame-options"
check_contains "helmet: CSP present" "$HEADERS" "content-security-policy"
check_contains "helmet: HSTS present" "$HEADERS" "strict-transport-security"

# --- CORS ---
CORS_OK=$(curl -sD - -o /dev/null -H "Origin: http://localhost:5173" http://localhost:4001/health)
check_contains "CORS: allowed origin reflected" "$CORS_OK" "access-control-allow-origin: http://localhost:5173"
CORS_BAD=$(curl -sD - -o /dev/null -H "Origin: http://evil-attacker.com" http://localhost:4001/health)
if echo "$CORS_BAD" | grep -qi "access-control-allow-origin: http://evil-attacker.com"; then
  FAIL=$((FAIL+1)); RESULTS+=("FAIL | CORS: disallowed origin rejected | origin was reflected!")
else
  PASS=$((PASS+1)); RESULTS+=("PASS | CORS: disallowed origin rejected | not reflected")
fi

# --- Signup ---
SIGNUP1=$(curl -s -w "\n%{http_code}" -X POST http://localhost:4001/api/auth/signup \
  -H "Content-Type: application/json" -c /tmp/cookies_alice.txt \
  -d '{"email":"alice@test.com","password":"correcthorsebattery"}')
SIGNUP1_CODE=$(echo "$SIGNUP1" | tail -1)
SIGNUP1_BODY=$(echo "$SIGNUP1" | head -n -1)
check "signup: valid user gets 201" "201" "$SIGNUP1_CODE"
check_contains "signup: response contains accessToken" "$SIGNUP1_BODY" "accessToken"
ALICE_TOKEN=$(echo "$SIGNUP1_BODY" | node -e "let d='';process.stdin.on('data',c=>d+=c);process.stdin.on('end',()=>console.log(JSON.parse(d).accessToken))")

# --- Signup validation (weak password) ---
SIGNUP_WEAK=$(curl -s -w "\n%{http_code}" -X POST http://localhost:4001/api/auth/signup \
  -H "Content-Type: application/json" -d '{"email":"weak@test.com","password":"short"}')
check "signup: weak password rejected (400)" "400" "$(echo "$SIGNUP_WEAK" | tail -1)"

# --- Signup validation (bad email) ---
SIGNUP_BADEMAIL=$(curl -s -w "\n%{http_code}" -X POST http://localhost:4001/api/auth/signup \
  -H "Content-Type: application/json" -d '{"email":"not-an-email","password":"correcthorsebattery"}')
check "signup: invalid email rejected (400)" "400" "$(echo "$SIGNUP_BADEMAIL" | tail -1)"

# --- Duplicate signup ---
SIGNUP_DUP=$(curl -s -w "\n%{http_code}" -X POST http://localhost:4001/api/auth/signup \
  -H "Content-Type: application/json" -d '{"email":"alice@test.com","password":"correcthorsebattery"}')
check "signup: duplicate email rejected (409)" "409" "$(echo "$SIGNUP_DUP" | tail -1)"

# --- SQL injection attempt in login email ---
SQLI=$(curl -s -w "\n%{http_code}" -X POST http://localhost:4001/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"alice@test.com'"'"' OR 1=1 --","password":"correcthorsebattery"}')
SQLI_CODE=$(echo "$SQLI" | tail -1)
check "SQL injection in email: rejected by validation (400)" "400" "$SQLI_CODE"

# --- Login: wrong password ---
LOGIN_WRONG=$(curl -s -w "\n%{http_code}" -X POST http://localhost:4001/api/auth/login \
  -H "Content-Type: application/json" -d '{"email":"alice@test.com","password":"wrongpassword123"}')
check "login: wrong password rejected (401)" "401" "$(echo "$LOGIN_WRONG" | tail -1)"

# --- Login: correct ---
LOGIN_OK=$(curl -s -w "\n%{http_code}" -X POST http://localhost:4001/api/auth/login \
  -H "Content-Type: application/json" -c /tmp/cookies_alice.txt \
  -d '{"email":"alice@test.com","password":"correcthorsebattery"}')
check "login: correct credentials (200)" "200" "$(echo "$LOGIN_OK" | tail -1)"

# --- Protected route without token ---
NOAUTH=$(curl -s -w "\n%{http_code}" -X POST http://localhost:4001/api/query \
  -H "Content-Type: application/json" -d '{"question":"What is Article 15A?"}')
check "query without auth: rejected (401)" "401" "$(echo "$NOAUTH" | tail -1)"

# --- Protected route with invalid token ---
BADTOKEN=$(curl -s -w "\n%{http_code}" -X GET http://localhost:4001/api/auth/me \
  -H "Authorization: Bearer garbage.invalid.token")
check "protected route with garbage token: rejected (401)" "401" "$(echo "$BADTOKEN" | tail -1)"

# --- /me with valid token ---
ME=$(curl -s -w "\n%{http_code}" -X GET http://localhost:4001/api/auth/me \
  -H "Authorization: Bearer $ALICE_TOKEN")
check "me: valid token returns 200" "200" "$(echo "$ME" | tail -1)"
check_contains "me: returns alice's email" "$(echo "$ME" | head -n -1)" "alice@test.com"

# --- Login rate limiting: 6 rapid wrong-password attempts, 6th should be limited ---
for i in 1 2 3 4 5; do
  curl -s -o /dev/null -X POST http://localhost:4001/api/auth/login \
    -H "Content-Type: application/json" -d '{"email":"ratelimit-test@test.com","password":"wrongpassword"}'
done
RL6=$(curl -s -w "\n%{http_code}" -X POST http://localhost:4001/api/auth/login \
  -H "Content-Type: application/json" -d '{"email":"ratelimit-test@test.com","password":"wrongpassword"}')
check "login rate limit: 6th attempt blocked (429)" "429" "$(echo "$RL6" | tail -1)"

echo "SERVER_PID=$SERVER_PID" > /tmp/test_state.txt
echo "ALICE_TOKEN=$ALICE_TOKEN" >> /tmp/test_state.txt

echo "### PART 1 RESULTS ###"
for r in "${RESULTS[@]}"; do echo "$r"; done
echo "### PART 1 SUMMARY: $PASS passed, $FAIL failed ###"
