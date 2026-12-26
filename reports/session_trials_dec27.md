# Demo paper trials · Gold Asia and SOLUSD · 27 December 2026

HM_start in Windows demo mode checks both independent readers on startup and every minute. Each uses its own nonblocking Windows lock. A heartbeat older than 30 seconds prompts a launch attempt. The earlier volatility and volume research in risk_shadow remains separate and cannot qualify orders. The new session_forward reader never submits orders.

Run `python -B -m tools.research.session_forward --status` for session evidence and `python -B -m tools.research.momentum_forward --status` for the other experiments. State is local under data/forward_tests. Never pool the two readers, the old P1 logs or historical backtests.

## Rules fixed before new observations

- Gold Asia enters at a fresh ask in the broker's 01:00–01:30 window. Both paper arms use the same account-based stop. Compare the 03:00 executable bid against the 10:00 bid or earlier protective stop. Only complete pairs count. The three old pairs do not count. A 60-session review is informational. Activation requires the original 120-pair threshold, equal or better mean and worst percentage result, and standard deviation no greater than 60% of the control. Demo FT_GAS_03 retains normal broker protection and trailing. Only that tag can trigger an early session close. Paper brackets isolate timing and do not simulate discretionary monitor adjustments.
- SOLUSD uses the existing completed broker H4 EMA20/50 cross and ADX threshold. The candidate also requires agreement with EMA200 over 250 bars, spread no more than 10% of initial risk and spread plus five estimated daily financing charges no more than 20% of risk. The five-day estimate is an entry screen. Both arms retain the original stop and 4.5R target. Accrue adverse swap points at broker midnight without crediting favorable swaps. An unsupported swap convention blocks the candidate. The demo tag is FT_SOL_H4_C.
- One independent slot per arm. Prices use executable bid/ask sides. Deduct 0.02R for modeled costs and another entry spread under stress. R is initial price risk. More than 60 seconds between observed quotes while open invalidates the path and resets that symbol's comparison. Quote gaps can materially delay qualification, especially for long SOL holds.

## Release

The engine checks fresh evidence when opening a new demo trade. At least 60 completed trades per arm for SOL, 120 matched days for gold, and at least 30 distinct dates per arm are required. Candidate stressed net must be positive and beat the control in each chronological half, remain positive without its best trade and have no greater stressed drawdown. Mean paired daily improvement minus 2.58 estimated standard errors must be positive. This is a screening heuristic, not a statistical guarantee. A prior unresolved paper path blocks promotion.

The signed-in demo account must match the observer, with a connected terminal, correct evidence version, heartbeat within 30 seconds and quote within 15 seconds. Existing risk controls and user switches remain authoritative. Failed eligibility reverts future entries to baseline. Existing trades keep their entry rules. No live account is enabled.
