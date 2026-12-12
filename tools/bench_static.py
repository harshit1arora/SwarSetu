import os, tempfile, time, statistics, json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.pop("DATABASE_URL", None)
os.environ.pop("VERCEL", None)
import server
from app import app
from unittest.mock import patch
from contextlib import closing
from backend import storage

with (
    tempfile.TemporaryDirectory() as td,
    patch.object(server, "DB", Path(td) / "sample.db"),
):
    server.init()
    with app.test_client() as c:
        times = []
        for _ in range(50):
            t = time.perf_counter()
            assert c.get("/style.css").status_code == 200
            times.append((time.perf_counter() - t) * 1000)
    with closing(storage.connect(server.DB)) as db:
        print(
            json.dumps(
                dict(
                    samples=50,
                    budget_hits=db.execute(
                        "SELECT COALESCE(SUM(hits),0) FROM limits"
                    ).fetchone()[0],
                    p50_ms=statistics.median(times),
                    p95_ms=sorted(times)[47],
                )
            )
        )
