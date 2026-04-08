#!/bin/bash
set -e

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo "========================================="
echo "  Zedstone - Phone-Based AI Language Tutor"
echo "========================================="
echo ""

# Check for --test flag
TEST_MODE=false
if [ "$1" = "--test" ]; then
  TEST_MODE=true
  echo -e "${YELLOW}Running in test mode (verification checks only)${NC}"
  echo ""
fi

# Required environment variables
REQUIRED_VARS=(
  "TWILIO_ACCOUNT_SID"
  "TWILIO_AUTH_TOKEN"
  "DEEPGRAM_API_KEY"
  "ELEVENLABS_API_KEY"
  "GEMINI_API_KEY"
  "ANTHROPIC_API_KEY"
  "DATABASE_URL"
)

echo "Checking environment variables..."
MISSING=0
for VAR in "${REQUIRED_VARS[@]}"; do
  if [ -z "${!VAR}" ]; then
    echo -e "  ${RED}✗ $VAR is not set${NC}"
    MISSING=1
  else
    echo -e "  ${GREEN}✓ $VAR${NC}"
  fi
done

if [ $MISSING -eq 1 ]; then
  echo ""
  echo -e "${RED}Missing required environment variables. Create a .env file or export them.${NC}"
  echo ""
  echo "Example .env:"
  echo "  TWILIO_ACCOUNT_SID=AC..."
  echo "  TWILIO_AUTH_TOKEN=..."
  echo "  DEEPGRAM_API_KEY=..."
  echo "  ELEVENLABS_API_KEY=..."
  echo "  GEMINI_API_KEY=..."
  echo "  ANTHROPIC_API_KEY=..."
  echo "  DATABASE_URL=postgresql://..."
  exit 1
fi

echo ""

# Install App Server dependencies
echo "Installing App Server dependencies..."
cd app-server
if [ ! -d "node_modules" ]; then
  npm install
else
  echo "  node_modules exists, skipping install (run 'npm install' to update)"
fi
cd ..

# Install Voice Server dependencies
echo "Installing Voice Server dependencies..."
cd voice-server
if [ ! -d ".venv" ]; then
  python3 -m venv .venv
fi
source .venv/bin/activate
pip install -q -r requirements.txt
cd ..

echo ""

# Run database migrations
echo "Running database migrations..."
cd app-server
npx drizzle-kit push
cd ..

echo ""

# Seed persona data
echo "Seeding persona data..."
cd app-server
npx tsx src/db/seed.ts
cd ..

echo ""

if [ "$TEST_MODE" = true ]; then
  echo "========================================="
  echo "  Running Verification Checks"
  echo "========================================="
  echo ""

  # Check App Server
  echo "Checking App Server..."
  cd app-server
  npx tsx -e "
    import { db } from './src/db/index.js';
    import { personas } from './src/db/schema.js';
    const result = await db.select().from(personas);
    console.log('  Personas in DB: ' + result.length);
    if (result.length === 5) {
      console.log('  ✓ All 5 personas seeded');
    } else {
      console.log('  ✗ Expected 5 personas');
      process.exit(1);
    }
    process.exit(0);
  " 2>/dev/null || echo -e "  ${RED}✗ Database check failed${NC}"
  cd ..

  # Check feature list
  echo ""
  echo "Feature list status:"
  python3 -c "
import json
with open('feature_list.json') as f:
    data = json.load(f)
total = len(data)
passing = sum(1 for f in data if f['passes'])
phases = {}
for f in data:
    p = f['phase']
    if p not in phases:
        phases[p] = {'total': 0, 'passing': 0}
    phases[p]['total'] += 1
    if f['passes']:
        phases[p]['passing'] += 1
print(f'  Total: {passing}/{total} features passing ({100*passing//total}%)')
print()
for p in sorted(phases.keys()):
    s = phases[p]
    status = '✓' if s['passing'] == s['total'] else '○'
    print(f'  Phase {p}: {s[\"passing\"]}/{s[\"total\"]} {status}')
"

  echo ""
  echo -e "${GREEN}Verification complete.${NC}"
  exit 0
fi

# Start servers
echo "========================================="
echo "  Starting Servers"
echo "========================================="
echo ""

APP_SERVER_PORT=${APP_SERVER_PORT:-3000}
VOICE_SERVER_PORT=${VOICE_SERVER_PORT:-8000}

# Start App Server in background
echo "Starting App Server on port $APP_SERVER_PORT..."
cd app-server
npx tsx src/index.ts &
APP_PID=$!
cd ..

# Wait for App Server to be ready
echo "Waiting for App Server..."
for i in {1..10}; do
  if curl -s http://localhost:$APP_SERVER_PORT/api/health > /dev/null 2>&1; then
    echo -e "  ${GREEN}✓ App Server ready${NC}"
    break
  fi
  sleep 1
done

# Start Voice Server in background
echo "Starting Voice Server on port $VOICE_SERVER_PORT..."
cd voice-server
source .venv/bin/activate
python main.py &
VOICE_PID=$!
cd ..

# Wait for Voice Server to be ready
echo "Waiting for Voice Server..."
for i in {1..10}; do
  if curl -s http://localhost:$VOICE_SERVER_PORT/health > /dev/null 2>&1; then
    echo -e "  ${GREEN}✓ Voice Server ready${NC}"
    break
  fi
  sleep 1
done

echo ""
echo "========================================="
echo -e "  ${GREEN}Zedstone is running!${NC}"
echo "========================================="
echo ""
echo "  App Server:   http://localhost:$APP_SERVER_PORT"
echo "  Voice Server:  http://localhost:$VOICE_SERVER_PORT"
echo "  Twilio Number: (check your Twilio console)"
echo ""
echo "  Logs:"
echo "    App Server:   app-server.log"
echo "    Voice Server: voice-server.log"
echo ""
echo "  To stop: kill $APP_PID $VOICE_PID"
echo ""

# Wait for both processes
wait
