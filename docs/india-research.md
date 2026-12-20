# HM India AI

Open Markets → India AI or #/markets/lab. The new route reads /api/markets/india-lab. Existing equity, institutional and F&O screens retain their legacy scores. Their signals are independent of the India AI qualification checks.

## Operating the recorder

For a temporary local preview while an older HM process is active, run npm run build:india from frontend, then python -B -m tools.research.india_preview from the project root. Open http://127.0.0.1:8512/. This separate dashboard serves only the India AI component and its read-only snapshot. It does not handle HM sign-in or trading requests. It closes when HM starts serving the new endpoint. A writer lock protects the handover. The preview is local to this computer and has no separate login.

Company-specific headlines received before a decision are paired with the later simulated outcome. The research panel compares the Brier error of the original estimate with a version conditioned on the headline direction over the same observations. No headline can qualify a strategy by itself. Market-wide stories remain context. The worker reports fees that erased gross gains separately from stop and time exits.

The next dashboard backend start loads the paper worker with the existing markets recorder. Set HM_INDIA_LAB=0 before startup to disable it. The worker has no broker order client. Keep one dashboard writer per data directory. Reads of the snapshot never trigger fills or model training.

The worker checks weekday sessions from 08:50 through 16:00 IST. The watchlist is saved before 09:15 when available. During regular sessions the screen runs in batches about every five minutes, rotating through shortlisted option chains. Provider latency can extend these times. Candidate exits use a conservative 15:20 cutoff. Unknown or closed market status blocks new executable simulations. Special sessions and venue-specific closing rules need independent verification before relying on coverage.

Run python -B -m tools.research.india_intraday for a one-month research comparison on ten symbols or append space-separated NSE symbols. The daily research job uses the current watchlist. Install the optional dependencies from requirements-india-research.txt into the research environment to include both extra classifiers. Use python -B -m jarvis.markets.india_lab for a one-shot scan only when the dashboard worker is stopped. Snapshots, archived inputs, SQLite journals and daily reports stay in the ignored data/india_lab directory. The Gemini integration uses HM’s existing background provider and sends only public titles. No credentials belong in this directory.

## Optional quote bridge

An external read-only adapter can atomically replace data/india_lab/books.json with a JSON object keyed by NSE:SYMBOL for shares or NSE:SYMBOL:DD-Mon-YYYY:STRIKE:CE for calls. Use PE for puts, BSE for BSE contracts and omit trailing decimal zeros. Each value needs kind set to live, ts as exchange Unix seconds, bid, ask, bid_qty and ask_qty in units. Report any delay in delay_sec. Never relabel delayed quotes or a receipt timestamp as live. The bridge supplies quotes only. It does not log into a broker. Live options still need current chain analytics.

## What qualifies

The screen compares weekly strength with a sector median, recent volume and volatility. It reports quote gaps. All watchlist snapshots are observational. The research ledger keeps delayed one-share marks apart from executable, fresh-book evidence. Positions need a later quote with enough size on every leg. A missed exit is a gap and never a zero-profit close. Open marks are excluded from closed results.

The first 150 completed fresh simulations across at least 20 sessions are the historical collection period. The next 50 require at least 20 more sessions. The versioned rule uses the smoothed prior frequency of positive net results within each regime. Each forecast uses only earlier observations. See india_validation.py for the three chronological windows, clustered confidence bound, probability improvement, stressed costs and drawdown limits. A failed qualification blocks confirmations. Requalification after suspension needs a new forward sample. Recordings from legacy midpoint trades and bar replays never qualify. A version change requires incrementing VERSION before collecting a new series.

The exploratory bar study approximates VWAP from typical price and volume. It uses next-bar opens, a 1.5 ATR stop, 2R target, adverse ordering for ambiguous bars and 10 basis points of friction per side plus estimated charges. Multiple outcomes can overlap. Do not add the strategy rows as portfolio P&L. The fee model follows the [published intraday schedule](https://zerodha.com/charges/) checked in December 2026. Update it for broker changes. Options scenarios use the chain forward, IV shocks of ±5 percentage points and a flat IV case. These are sensitivity estimates, not available execution prices.

## Verification

Run python -B -m pytest tests/markets and run npm test plus npm run build inside frontend. Verify the date, coverage, delayed count and latest research timestamp in the UI. If no strategy qualifies, inspect the evidence counts and reasons. Inspect missing exits and stale feeds before evaluating any performance claim.
