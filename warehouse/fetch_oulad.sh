#!/usr/bin/env bash
# Downloads OULAD (Open University Learning Analytics Dataset, CC BY 4.0, also on Kaggle) into
# warehouse/landing/oulad/<table>/ - one folder per table, as the Hive external tables expect.
set -euo pipefail
cd "$(dirname "$0")/landing"
url="https://archive.ics.uci.edu/static/public/349/open+university+learning+analytics+dataset.zip"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
curl -fsSL -o "$tmp/oulad.zip" "$url"
unzip -oq "$tmp/oulad.zip" -d "$tmp" -x OULAD.names
for t in courses assessments studentInfo studentRegistration studentAssessment studentVle; do
  mkdir -p "oulad/$t"
  mv "$tmp/$t.csv" "oulad/$t/"
done
echo "OULAD ready in $(pwd)/oulad"
