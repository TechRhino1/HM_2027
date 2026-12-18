"""Pure broker deal accounting shared by the journal and close events."""
from math import fsum, isclose


def total(deals, field):
    return fsum(float(getattr(d, field, 0) or 0) for d in deals)


def net_pnl(deals):
    return fsum(total(deals, field) for field in ("profit", "swap", "commission", "fee"))


def position_fills(deals):
    """Order fills, retaining the first entry and only a fully closed last exit."""
    ordered = sorted(deals, key=lambda d: (d.time, getattr(d, "time_msc", 0)))
    entries = [d for d in ordered if d.entry == 0]
    exits = [d for d in ordered if d.entry in (1, 3)]
    opened = total(entries, "volume")
    reduced = total(exits, "volume")
    entry = entries[0] if entries else None
    # A bounded history can contain exits alone. Keep legacy close-only
    # reconciliation for these, but never close a known partial reduction.
    closed = bool(exits) and (not entries or isclose(opened, reduced, abs_tol=1e-9))
    return entry, exits[-1] if closed else None, opened or reduced, entries, exits
