#!/bin/bash
# Verify a specific feature from feature_list.json
# Usage: bash tests/verify_feature.sh <feature_id>

if [ -z "$1" ]; then
  echo "Usage: bash tests/verify_feature.sh <feature_id>"
  echo ""
  echo "Examples:"
  echo "  bash tests/verify_feature.sh 10     # Check feature #10"
  echo "  bash tests/verify_feature.sh all    # Show all features summary"
  echo "  bash tests/verify_feature.sh phase 3 # Show all Phase 3 features"
  exit 1
fi

FEATURE_FILE=".harness/zedstone/feature_list.json"

if [ ! -f "$FEATURE_FILE" ]; then
  echo "Error: $FEATURE_FILE not found"
  exit 1
fi

if [ "$1" = "all" ]; then
  python3 -c "
import json
with open('$FEATURE_FILE') as f:
    data = json.load(f)
total = len(data)
passing = sum(1 for f in data if f['passes'])
print(f'Total: {passing}/{total} features passing ({100*passing//total if total else 0}%)')
print()
for f in data:
    status = '✓' if f['passes'] else '○'
    print(f'  [{status}] #{f[\"id\"]:3d} (Phase {f[\"phase\"]}) {f[\"description\"][:70]}')
"
  exit 0
fi

if [ "$1" = "phase" ]; then
  if [ -z "$2" ]; then
    echo "Usage: bash tests/verify_feature.sh phase <phase_number>"
    exit 1
  fi
  python3 -c "
import json, sys
phase = int(sys.argv[1])
with open('$FEATURE_FILE') as f:
    data = json.load(f)
features = [f for f in data if f['phase'] == phase]
if not features:
    print(f'No features found for Phase {phase}')
    sys.exit(1)
passing = sum(1 for f in features if f['passes'])
print(f'Phase {phase}: {passing}/{len(features)} features passing')
print()
for f in features:
    status = '✓' if f['passes'] else '○'
    print(f'  [{status}] #{f[\"id\"]:3d} {f[\"description\"]}')
    if not f['passes']:
        print(f'        Verify: {f[\"verification\"]}')
" "$2"
  exit 0
fi

# Show specific feature
python3 -c "
import json, sys
feature_id = int(sys.argv[1])
with open('$FEATURE_FILE') as f:
    data = json.load(f)
feature = next((f for f in data if f['id'] == feature_id), None)
if not feature:
    print(f'Feature #{feature_id} not found')
    sys.exit(1)

status = '✓ PASSING' if feature['passes'] else '○ NOT PASSING'
print(f'Feature #{feature[\"id\"]}: {status}')
print(f'Phase:       {feature[\"phase\"]}')
print(f'Category:    {feature[\"category\"]}')
print(f'Description: {feature[\"description\"]}')
print()
print('Steps:')
for i, step in enumerate(feature['steps'], 1):
    print(f'  {i}. {step}')
print()
print(f'Verification: {feature[\"verification\"]}')
" "$1"
