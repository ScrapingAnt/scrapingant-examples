#!/usr/bin/env bash
# Usage: ./run.sh <industry> "<plural label>"   e.g. ./run.sh ecommerce "online stores"
# Needs outbound HTTPS. Downloads the current Tranco list, picks the top 100, measures, draws charts.
set -euo pipefail
cd "$(dirname "$0")"
IND="${1:?industry folder under industries/}"
LABEL="${2:-$IND sites}"
DATE="$(date -u +%Y-%m-%d)"
OUT="results/$IND/$DATE"
mkdir -p "$OUT" .cache

python -B -m unittest discover -s tests

if [ ! -f .cache/top-1m.csv ]; then
  curl -fsSL https://tranco-list.eu/top-1m-id -o .cache/tranco-id.txt
  curl -fsSL https://tranco-list.eu/top-1m.csv.zip -o .cache/top-1m.csv.zip
  python -c "import zipfile;zipfile.ZipFile('.cache/top-1m.csv.zip').extractall('.cache')"
fi
python select_sites.py --candidates "industries/$IND/candidates.csv" --tranco .cache/top-1m.csv \
  --tranco-id "$(cat .cache/tranco-id.txt)" --n "${N:-100}" --out "$OUT/sites_selected.csv"
python measure.py --sites "$OUT/sites_selected.csv" --out "$OUT" ${MEASURE_ARGS:-}
python charts.py --run "$OUT" --industry "$LABEL" --date "$DATE"
echo "done: $OUT"
