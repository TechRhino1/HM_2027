"""Isolated control experiment. Generated paths are never written to market journals."""

import json
import tempfile
from pathlib import Path
from datetime import datetime
from contextlib import closing
from collections import Counter
from jarvis.markets import option_lab as lab


def exercise():
    counts = Counter()
    variants = set()
    policies = set()
    now = datetime(2026, 12, 21, 9, 30, tzinfo=lab.IST).timestamp()
    with tempfile.TemporaryDirectory() as tmp, closing(lab.connect(Path(tmp))) as db:
        for side in ("CE", "PE"):
            sign = 1 if side == "CE" else -1
            for style in ("aggressive", "confirmed"):
                series = []
                for i, move in enumerate(
                    (0, 2, 3, 6, 5 if style == "aggressive" else 9)
                ):
                    series.append(
                        dict(
                            k="TEST:" + side,
                            symbol="FIXTURE",
                            side=side,
                            venue="NSE",
                            spot=25000 + sign * move,
                            ts=now + i - 4,
                            spot_ts=now + i - 4,
                            source="generated",
                            kind="live",
                            strike=25000,
                            expiry="22-Dec-2026",
                            index=True,
                            lot=50,
                            bid=99.9,
                            ask=100,
                            bq=250,
                            aq=100,
                            oi=1000,
                            volume=2000 + i,
                            iv=14,
                            remaining=86400,
                            skew=1,
                        )
                    )
                trials = lab.propose(db, series, now, style, "history", "original", {})
                for trial in trials:
                    (variants if trial["policy"] in lab.EXITS else policies).add(
                        trial["family"]
                    )
                    for path in ("rise", "fall", "flat", "reversal", "missing", "late"):
                        r = trial.copy()
                        step = 2 if r["age"] == 2 else 10
                        for offset in range(step, int(r["deadline"] - now) + 1, step):
                            t = now + offset
                            value = (
                                {
                                    "rise": min(65, offset / 3),
                                    "fall": -min(50, offset / 4),
                                    "flat": 0,
                                    "reversal": min(offset / 3, 50 - offset / 4)
                                    if offset < 300
                                    else -25,
                                    "missing": 0,
                                    "late": 0,
                                }[path]
                                if offset > step
                                else 0
                            )
                            q = dict(
                                series[-1],
                                ts=t,
                                spot_ts=t,
                                bid=99.9 + value,
                                ask=100 + value,
                                spot=25000 + sign * value * 3,
                            )
                            if path == "late" or (
                                path == "missing" and 20 <= offset <= 120
                            ):
                                q = None
                            lab.advance(db, r, q, t)
                            if r["state"] == "missed":
                                break
                        counts[r["state"]] += 1
                        if path == "late":
                            assert r["state"] == "missed"
                        elif path == "missing":
                            assert r["state"] == "gap"
                        else:
                            assert r["state"] == "closed" and r["stress"] < r["r"]
                            assert (
                                r["labels"]["tp1"]
                                >= r["labels"]["tp2"]
                                >= r["labels"]["tp3"]
                            )
                            if path == "rise":
                                assert r["net"] > 0
                            if path in ("flat", "fall"):
                                assert r["net"] < 0
    assert len(variants) == 72 and len(policies) == 96
    return dict(
        source="generated controls only",
        primary=len(variants),
        single_lot=len(policies),
        cases=sum(counts.values()),
        states=dict(counts),
    )


if __name__ == "__main__":
    print(json.dumps(exercise()))
