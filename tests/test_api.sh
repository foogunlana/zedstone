#!/bin/bash
# Smoke tests for App Server API endpoints
set -e

BASE_URL="${APP_SERVER_URL:-http://localhost:3000}"
TEST_PHONE="+1555TEST$(date +%s)"
PASS=0
FAIL=0

check() {
  local desc="$1"
  local cmd="$2"
  local expected_status="$3"

  status=$(eval "$cmd" 2>/dev/null)
  if [ "$status" = "$expected_status" ]; then
    echo "  ✓ $desc"
    PASS=$((PASS + 1))
  else
    echo "  ✗ $desc (got $status, expected $expected_status)"
    FAIL=$((FAIL + 1))
  fi
}

echo "================================"
echo "  App Server API Smoke Tests"
echo "================================"
echo ""

# Health
echo "Health:"
check "GET /api/health returns 200" \
  "curl -s -o /dev/null -w '%{http_code}' $BASE_URL/api/health" \
  "200"

# Personas
echo ""
echo "Personas:"
check "GET /api/personas returns 200" \
  "curl -s -o /dev/null -w '%{http_code}' $BASE_URL/api/personas" \
  "200"

PERSONA_COUNT=$(curl -s $BASE_URL/api/personas | python3 -c "import sys,json; print(len(json.load(sys.stdin)))" 2>/dev/null || echo "0")
if [ "$PERSONA_COUNT" = "5" ]; then
  echo "  ✓ 5 personas present"
  PASS=$((PASS + 1))
else
  echo "  ✗ Expected 5 personas, got $PERSONA_COUNT"
  FAIL=$((FAIL + 1))
fi

check "GET /api/personas/marco returns 200" \
  "curl -s -o /dev/null -w '%{http_code}' $BASE_URL/api/personas/marco" \
  "200"

check "GET /api/personas/nonexistent returns 404" \
  "curl -s -o /dev/null -w '%{http_code}' $BASE_URL/api/personas/nonexistent" \
  "404"

# Learners
echo ""
echo "Learners:"
LEARNER_RESP=$(curl -s -w '\n%{http_code}' -X POST $BASE_URL/api/learners \
  -H 'Content-Type: application/json' \
  -d "{\"phone_number\":\"$TEST_PHONE\"}")
LEARNER_STATUS=$(echo "$LEARNER_RESP" | tail -1)
LEARNER_BODY=$(echo "$LEARNER_RESP" | sed '$d')

if [ "$LEARNER_STATUS" = "201" ]; then
  echo "  ✓ POST /api/learners creates learner (201)"
  PASS=$((PASS + 1))
  LEARNER_ID=$(echo "$LEARNER_BODY" | python3 -c "import sys,json; print(json.load(sys.stdin)['id'])" 2>/dev/null || echo "")
else
  echo "  ✗ POST /api/learners (got $LEARNER_STATUS)"
  FAIL=$((FAIL + 1))
  LEARNER_ID=""
fi

check "GET /api/learners/:phone returns 200" \
  "curl -s -o /dev/null -w '%{http_code}' '$BASE_URL/api/learners/$TEST_PHONE'" \
  "200"

check "GET /api/learners/nonexistent returns 404" \
  "curl -s -o /dev/null -w '%{http_code}' '$BASE_URL/api/learners/+19999999999'" \
  "404"

if [ -n "$LEARNER_ID" ]; then
  check "PUT /api/learners/:id updates learner" \
    "curl -s -o /dev/null -w '%{http_code}' -X PUT $BASE_URL/api/learners/$LEARNER_ID \
      -H 'Content-Type: application/json' \
      -d '{\"name\":\"Test User\",\"persona_id\":\"marco\"}'" \
    "200"

  # Sessions
  echo ""
  echo "Sessions:"
  SESSION_RESP=$(curl -s -w '\n%{http_code}' -X POST $BASE_URL/api/sessions \
    -H 'Content-Type: application/json' \
    -d "{\"learner_id\":\"$LEARNER_ID\"}")
  SESSION_STATUS=$(echo "$SESSION_RESP" | tail -1)
  SESSION_BODY=$(echo "$SESSION_RESP" | sed '$d')

  if [ "$SESSION_STATUS" = "201" ]; then
    echo "  ✓ POST /api/sessions creates session (201)"
    PASS=$((PASS + 1))
    SESSION_ID=$(echo "$SESSION_BODY" | python3 -c "import sys,json; print(json.load(sys.stdin)['id'])" 2>/dev/null || echo "")
  else
    echo "  ✗ POST /api/sessions (got $SESSION_STATUS)"
    FAIL=$((FAIL + 1))
  fi

  check "GET /api/sessions/learner/:learnerId returns 200" \
    "curl -s -o /dev/null -w '%{http_code}' $BASE_URL/api/sessions/learner/$LEARNER_ID" \
    "200"

  # Vocabulary
  echo ""
  echo "Vocabulary:"
  check "POST /api/vocabulary/learner/:id creates card" \
    "curl -s -o /dev/null -w '%{http_code}' -X POST $BASE_URL/api/vocabulary/learner/$LEARNER_ID \
      -H 'Content-Type: application/json' \
      -d '{\"italian_word\":\"ciao\",\"english_translation\":\"hello\",\"context\":\"greeting\"}'" \
    "201"

  check "GET /api/vocabulary/learner/:id returns 200" \
    "curl -s -o /dev/null -w '%{http_code}' $BASE_URL/api/vocabulary/learner/$LEARNER_ID" \
    "200"

  check "GET /api/vocabulary/learner/:id/due returns 200" \
    "curl -s -o /dev/null -w '%{http_code}' $BASE_URL/api/vocabulary/learner/$LEARNER_ID/due" \
    "200"

  # Errors
  echo ""
  echo "Error Patterns:"
  check "POST /api/errors/learner/:id logs error" \
    "curl -s -o /dev/null -w '%{http_code}' -X POST $BASE_URL/api/errors/learner/$LEARNER_ID \
      -H 'Content-Type: application/json' \
      -d '{\"error_type\":\"grammar\",\"description\":\"test error\"}'" \
    "201"

  check "GET /api/errors/learner/:id returns 200" \
    "curl -s -o /dev/null -w '%{http_code}' $BASE_URL/api/errors/learner/$LEARNER_ID" \
    "200"

  # Curriculum
  echo ""
  echo "Curriculum:"
  check "GET /api/curriculum/learner/:id/next returns 200" \
    "curl -s -o /dev/null -w '%{http_code}' $BASE_URL/api/curriculum/learner/$LEARNER_ID/next" \
    "200"

  check "POST /api/curriculum/learner/:id/generate creates curriculum" \
    "curl -s -o /dev/null -w '%{http_code}' -X POST $BASE_URL/api/curriculum/learner/$LEARNER_ID/generate \
      -H 'Content-Type: application/json' \
      -d '{\"level\":\"A1\",\"goals\":[\"travel\"]}'" \
    "201"

  check "POST /api/curriculum/learner/:id/complete advances curriculum" \
    "curl -s -o /dev/null -w '%{http_code}' -X POST $BASE_URL/api/curriculum/learner/$LEARNER_ID/complete" \
    "200"

  # Cleanup test data
  echo ""
  echo "Cleaning up test data..."
  curl -s -X DELETE "$BASE_URL/api/learners/$LEARNER_ID" > /dev/null 2>&1 || true
fi

echo ""
echo "================================"
echo "  Results: $PASS passed, $FAIL failed"
echo "================================"

if [ $FAIL -gt 0 ]; then
  exit 1
fi
