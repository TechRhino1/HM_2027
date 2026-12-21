"""Personal index decisions and a separate, one-lot simulated portfolio."""
from .option_lab import clock, read, size

INDEX = ("NIFTY", "SENSEX")
PAPER = dict(capital=300000, risk=1500, daily=3000)


def confirmed(row):
    return (row["style"] == "confirmed"
            and row["regime"] == ("up" if row["side"] == "CE" else "down")
            and row["x"]["pressure"] > 0 and row["x"]["volume"] > 0)


def personal_choice(db, now):
    """One active index entry across strikes and horizons. Fail closed on disagreement."""
    rows = read(db, """SELECT body FROM trials WHERE state IN ('pending','open')
        AND start BETWEEN ? AND ? AND (k GLOB 'NSE:NIFTY:*' OR k GLOB 'BSE:SENSEX:*')
        AND json_extract(body,'$.mode')='forward'
        AND json_extract(body,'$.stream')='live'
        AND json_extract(body,'$.expires')>?
        AND (json_extract(body,'$.selected')=1 OR json_extract(body,'$.policy')='adaptive')""",
        (now-60, now, now))
    rows = [r for r in rows if "net" not in r]
    if len({r["side"] for r in rows}) > 1:
        return None, "CE and PE disagree"
    if db.execute("""SELECT 1 FROM trades WHERE json_extract(body,'$.status')='entered'
        AND json_extract(body,'$.symbol') IN ('NIFTY','SENSEX') LIMIT 1""").fetchone():
        return None, "An index position is already open"
    eligible = [r for r in rows if r.get("buy") and r.get("lots") and confirmed(r)]
    if not eligible:
        return None, "No validated, affordable confirmation"
    return max(eligible, key=lambda r: (r["grade"], r["start"], r["id"]))["id"], ""


def portfolio(rows, now):
    """Chronological 15-minute comparison. Never choose using subsequent fills or returns."""
    from itertools import groupby
    equity = PAPER["capital"]
    busy = loss = count = wins = gaps = conflicts = 0
    day = None
    current = None
    for start, batch in groupby(rows, key=lambda r: r["start"]):
        if start > now:
            break
        if start < busy:
            continue
        if clock(start).date() != day:
            day, loss = clock(start).date(), 0
        options = list(batch)
        if len({r["side"] for r in options}) > 1:
            conflicts += 1
            busy = start + 60
            continue
        choices = [r for r in options if confirmed(r) and
                   size(r, dict(PAPER, capital=equity), loss=loss) >= 1]
        if not choices:
            continue
        r = min(choices, key=lambda r: (r["x"]["spread"], r["risk"], r["id"]))
        # Reserve one slot until the horizon ends, even after an early stop.
        busy = r["deadline"] + 10
        if r["state"] == "closed" and r["end"] <= now:
            equity += r["net"]
            loss += max(0, -r["net"])
            count += 1
            wins += int(r["net"] > 0)
        elif r["state"] == "gap":
            gaps += 1
            # Outcome unknown. Stop allocating until the next session.
            loss = PAPER["daily"]
        elif r["state"] in ("pending", "open"):
            current = r["k"]
        elif r["state"] == "missed":
            busy = r["expires"]
    return dict(**PAPER, closed=count, wins=wins, gaps=gaps, conflicts=conflicts,
                current=current, net=round(equity-PAPER["capital"], 2))


def paper_report(db, now):
    rows = read(db, """SELECT body FROM trials WHERE start<=?
        AND (k GLOB 'NSE:NIFTY:*' OR k GLOB 'BSE:SENSEX:*')
        AND json_extract(body,'$.source')='Upstox/indices'
        AND json_extract(body,'$.mode')='forward' AND json_extract(body,'$.stream')='live'
        AND json_extract(body,'$.role')='original' AND json_extract(body,'$.horizon')=15
        AND json_extract(body,'$.policy')='adaptive' ORDER BY start,id""", (now,))
    return portfolio(rows, now)


if __name__ == "__main__":
    import sqlite3
    import time
    from .india_lab import directory

    db = sqlite3.connect((directory() / "options-v1.sqlite").as_uri() + "?mode=ro", uri=True)
    try:
        print(paper_report(db, time.time()))
    finally:
        db.close()
