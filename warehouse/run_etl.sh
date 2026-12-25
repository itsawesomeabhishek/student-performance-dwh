#!/usr/bin/env bash
# Runs the HiveQL layers in order inside the hiveserver2 container and records the run in dw.etl_runs.
# Usage: warehouse/run_etl.sh   (stack must be up: docker compose up -d)
set -uo pipefail
cd "$(dirname "$0")/.."
export MSYS_NO_PATHCONV=1 # Git Bash on Windows would rewrite /opt/hql into a Windows path

bl() {
  docker compose exec -T hiveserver2 beeline -u jdbc:hive2://localhost:10000 \
    --silent=true --showHeader=false --outputformat=tsv2 "$@"
}

start=$(date +%s)
status=success
for layer in 10_staging 20_warehouse 30_marts 90_checks; do
  echo ">> $layer"
  if ! bl -f "/opt/hql/$layer.hql" > /dev/null; then
    status="failed at $layer"
    break
  fi
done

failed_checks=-1
if [ "$status" = success ]; then
  failed_checks=$(bl -e "SELECT count(*) FROM dw.etl_checks WHERE NOT passed" | tr -d '[:space:]')
  bl -e "SELECT check_name, observed, expected, passed FROM dw.etl_checks"
  [ "$failed_checks" = 0 ] || status="checks failed"
fi
seconds=$(( $(date +%s) - start ))

bl -e "CREATE TABLE IF NOT EXISTS dw.etl_runs (finished_at TIMESTAMP, status STRING, seconds INT, failed_checks INT) STORED AS ORC;
       INSERT INTO dw.etl_runs SELECT current_timestamp(), '$status', $seconds, $failed_checks;" > /dev/null

echo "ETL $status in ${seconds}s"
[ "$status" = success ]
