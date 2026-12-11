#!/bin/sh
# One command from a fresh clone: ./run_demo.sh  then open the printed URL.
set -e
cd "$(dirname "$0")"
python3 -c "import relate" 2>/dev/null || pip install relate-db
python3 consentgraph.py orphans
echo "Demo: http://localhost:8765/demo.html  (Ctrl-C to stop)"
exec python3 -m http.server 8765
