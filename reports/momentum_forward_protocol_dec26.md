# Gold and Bitcoin forward testing · 26 December 2026

Each symbol runs two independent paper positions at most, one per method. The reference is the original H1 signal with a fixed bracket and time exit. It is a controlled benchmark. Actual broker exits can differ because HM maintains additional protections and risk controls. Results from the generic M5 observer, historical study, manual desk and Gold Asia do not count here.

| Instrument | Candidate confirmation | Horizon | New demo tag |
|---|---|---|---|
| XAUUSD | 12-hour momentum and six-hour move agree | 3 hours | FT_GM6L_XAUUSD |
| BTCUSD | 48-hour momentum, tick volume at least 80% of the previous 20 hours’ median, directional last hour below 1R | 8 hours | FT_BMVL_BTCUSD |

Both methods use the existing symbol session and spread limits, a completed H1 signal above 1.5 times 20-bar ATR, and the first available fresh executable quote in the three-minute entry window. Risk R is the original stop distance. The stop starts at −1R and target at +2R. Candidate protection can lock +0.5R at the next five-minute boundary after +1R if the market still permits it. Demo execution retains existing emergency, time, gold minimum-lot and broker stop safeguards. A stop cannot guarantee a fill price.

The observer checks both sides of the book and consumes broker ticks in chronological order. Each result includes a 0.02R reserve above the bid/ask cost. The stress case charges another entry spread. These are modeled execution costs. A detected discontinuity over 60 seconds during an open path marks it incomplete and resets the validation comparison for that symbol. An offline feed cannot authorize promotion.

## Automatic demo eligibility

- At least 60 completed trades and 30 distinct UTC entry dates for **each** version, independently per symbol since the last interrupted trial.
- Candidate stressed profit must be positive in both chronological halves and exceed reference stressed profit in both. Candidate peak-to-trough stressed drawdown must be no larger than the reference.
- Daily stressed differences include zeros for dates without a fill on one side. Their mean minus 2.58 estimated standard errors must be positive. This is a screening heuristic. Correlation and repeated checks limit statistical confidence.
- The demo engine recomputes eligibility for new entries from current, versioned evidence bound to its demo account. The observation file must be at most 30 seconds old and the symbol quote at most 15 seconds old. Missing evidence leaves the existing rules in place. A failing confirmation while qualified skips the signal.
- The candidate shares the ordinary order slot, entry reservation, position sizing, retry and risk gates. There is no additional entry path. Open positions retain their original tags through closure, even if later evidence changes. Other strategies, including Gold Asia, use their existing rules.

The dashboard under Portfolio → Open positions shows the comparison. Read-only status is available with `python -B -m tools.research.momentum_forward --status`. The Windows demo launcher starts the observer when required. The existing hourly monitor reports material changes. No individual return is guaranteed.
