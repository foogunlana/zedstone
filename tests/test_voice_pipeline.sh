#!/bin/bash
# Verify voice pipeline components are configured correctly
set -e

VOICE_URL="${VOICE_SERVER_URL:-http://localhost:8000}"
PASS=0
FAIL=0

check() {
  local desc="$1"
  local result="$2"
  if [ "$result" = "true" ]; then
    echo "  ✓ $desc"
    PASS=$((PASS + 1))
  else
    echo "  ✗ $desc"
    FAIL=$((FAIL + 1))
  fi
}

echo "========================================"
echo "  Voice Pipeline Configuration Checks"
echo "========================================"
echo ""

# Voice Server health
echo "Voice Server:"
HEALTH_STATUS=$(curl -s -o /dev/null -w '%{http_code}' $VOICE_URL/health 2>/dev/null || echo "000")
check "Voice Server is running (/health)" "$([ "$HEALTH_STATUS" = "200" ] && echo true || echo false)"

# Environment variables
echo ""
echo "API Keys:"
check "DEEPGRAM_API_KEY is set" "$([ -n "$DEEPGRAM_API_KEY" ] && echo true || echo false)"
check "ELEVENLABS_API_KEY is set" "$([ -n "$ELEVENLABS_API_KEY" ] && echo true || echo false)"
check "GEMINI_API_KEY is set" "$([ -n "$GEMINI_API_KEY" ] && echo true || echo false)"
check "ANTHROPIC_API_KEY is set" "$([ -n "$ANTHROPIC_API_KEY" ] && echo true || echo false)"
check "TWILIO_ACCOUNT_SID is set" "$([ -n "$TWILIO_ACCOUNT_SID" ] && echo true || echo false)"
check "TWILIO_AUTH_TOKEN is set" "$([ -n "$TWILIO_AUTH_TOKEN" ] && echo true || echo false)"

# Deepgram API key validation
echo ""
echo "Deepgram:"
if [ -n "$DEEPGRAM_API_KEY" ]; then
  DG_STATUS=$(curl -s -o /dev/null -w '%{http_code}' \
    -H "Authorization: Token $DEEPGRAM_API_KEY" \
    "https://api.deepgram.com/v1/projects" 2>/dev/null || echo "000")
  check "Deepgram API key is valid" "$([ "$DG_STATUS" = "200" ] && echo true || echo false)"
else
  echo "  ⊘ Skipped (no API key)"
fi

# ElevenLabs API key validation
echo ""
echo "ElevenLabs:"
if [ -n "$ELEVENLABS_API_KEY" ]; then
  EL_STATUS=$(curl -s -o /dev/null -w '%{http_code}' \
    -H "xi-api-key: $ELEVENLABS_API_KEY" \
    "https://api.elevenlabs.io/v1/voices" 2>/dev/null || echo "000")
  check "ElevenLabs API key is valid" "$([ "$EL_STATUS" = "200" ] && echo true || echo false)"
else
  echo "  ⊘ Skipped (no API key)"
fi

# Twilio configuration
echo ""
echo "Twilio:"
if [ -n "$TWILIO_ACCOUNT_SID" ] && [ -n "$TWILIO_AUTH_TOKEN" ]; then
  TW_STATUS=$(curl -s -o /dev/null -w '%{http_code}' \
    -u "$TWILIO_ACCOUNT_SID:$TWILIO_AUTH_TOKEN" \
    "https://api.twilio.com/2010-04-01/Accounts/$TWILIO_ACCOUNT_SID.json" 2>/dev/null || echo "000")
  check "Twilio credentials are valid" "$([ "$TW_STATUS" = "200" ] && echo true || echo false)"

  # Check for phone numbers
  PHONE_COUNT=$(curl -s \
    -u "$TWILIO_ACCOUNT_SID:$TWILIO_AUTH_TOKEN" \
    "https://api.twilio.com/2010-04-01/Accounts/$TWILIO_ACCOUNT_SID/IncomingPhoneNumbers.json" 2>/dev/null \
    | python3 -c "import sys,json; d=json.load(sys.stdin); print(len(d.get('incoming_phone_numbers',[])))" 2>/dev/null || echo "0")
  check "At least 1 Twilio phone number configured" "$([ "$PHONE_COUNT" -gt 0 ] && echo true || echo false)"
else
  echo "  ⊘ Skipped (no credentials)"
fi

echo ""
echo "========================================"
echo "  Results: $PASS passed, $FAIL failed"
echo "========================================"

if [ $FAIL -gt 0 ]; then
  exit 1
fi
