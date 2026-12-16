"""Block until HiveServer2 accepts a query (it takes ~1-2 minutes after `docker compose up`)."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hive_client import connect  # noqa: E402

TIMEOUT_S = 300
start = time.time()
while True:
    try:
        conn = connect(database="default")
        cur = conn.cursor()
        cur.execute("SELECT 1")
        cur.fetchall()
        conn.close()
        print(f"HiveServer2 is up after {time.time() - start:.0f}s")
        break
    except Exception as exc:  # noqa: BLE001
        if time.time() - start > TIMEOUT_S:
            sys.exit(f"HiveServer2 did not come up within {TIMEOUT_S}s: {exc}")
        print("waiting for HiveServer2 ...", flush=True)
        time.sleep(10)
