"""Chronological replay. Default in-memory output cannot change deployment or paper history."""

import argparse
import gzip
import json
import sqlite3
import tempfile
from pathlib import Path
from contextlib import closing
from collections import Counter

from jarvis.markets import option_lab as lab
from jarvis.markets.data import store


def run(db, source):
    snapshots = []
    with closing(
        sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)
    ) as con:
        for row in con.execute("SELECT payload FROM chain_snapshots ORDER BY ts"):
            c = json.loads(gzip.decompress(row[0]))
            if c["prov"].get("fetched_at"):
                snapshots.append(c)
    count = Counter()
    for c in sorted(snapshots, key=lambda c: c["prov"]["fetched_at"]):
        t = c["prov"]["fetched_at"]
        quotes = lab.snapshot(c, t)
        count["snapshots"] += 1
        count["book observations"] += len(quotes)
        count["fresh under 10s"] += sum(lab.valid(q, t) for q in quotes)
        # Replaying older snapshots twice must never advance newer open positions.
        if t <= lab.get(db, "replayed", 0):
            continue
        lab.ingest(db, quotes, t, mode="history")
        lab.put(db, "replayed", t)
    db.commit()
    return dict(
        counts=dict(count),
        states=dict(db.execute("SELECT state,count(*) FROM trials GROUP BY state")),
        variants=db.execute("SELECT count(DISTINCT family) FROM trials").fetchone()[0],
        days=len({lab.clock(c["prov"]["fetched_at"]).date() for c in snapshots}),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=Path(store._path()))
    with tempfile.TemporaryDirectory() as tmp, closing(lab.connect(Path(tmp))) as db:
        print(json.dumps(run(db, parser.parse_args().archive), indent=2))
