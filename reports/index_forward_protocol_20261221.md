# Indian index options · forward experiment 1

## Decision and scope

Keep HM's existing 15-minute confirmed paper account as the comparison. The new Performance panel uses 27 independent shadow accounts. Each starts at ₹3,00,000, with one simultaneous lot, planned risk of ₹1,500 and a ₹3,000 daily gross loss budget. Actual simulated losses can exceed planned stops when prices jump. Never pool these correlated simulations or apply their results to personal settings, model training, notifications or orders.

## Why test these rules?

- [SEBI's FY25 derivatives study](https://www.sebi.gov.in/sebi_data/attachdocs/jul-2025/1751900271726.pdf#page=6) measures outcomes after transaction costs. HM records verified net results, estimated fees, extra slippage and peak-to-trough drawdown separately.
- [Gao et al.](https://www.sciencedirect.com/science/article/pii/S0304405X18301351) study intraday momentum on US ETF data. [Cont, Kukanov and Stoikov](https://arxiv.org/abs/1011.6402) link changes in order flow and market depth to price changes in US equities. They motivate testing time and liquidity conditions. HM measures a top-of-book quantity imbalance, a simpler signal than their order-flow measure. Neither study establishes an Indian option buying edge.
- [Bailey et al. on false discoveries](https://academic.oup.com/jrssig/article/18/6/22/7038278) motivate locking the rules before the next session and requiring independent review. Comparing many related rules can produce chance winners.

## Protocol

Use fresh, original Upstox index proposals only. Skip conflicting CE and PE within each simultaneous horizon and exit batch. Require increased volume, 30–70% absolute delta, spread at most 0.8%, a classified nonvolatile regime and a delta-scaled volatility range at least twice the estimated spread, slippage and fee burden. This range is a cost screen, never a forecast of net gains. Use the smallest spread, then lowest planned risk and deterministic trial ID. The case is locked before the next eligible fill. Exit methods use the same execution engine and archived quotes as the benchmark.

1. Trend acceleration requires a confirmed breakout matching the index trend and positive signed impulse.
2. Pullback recovery tests aggressive entries near the recent range boundary with improving momentum, positive bid depth imbalance and signed trend of at least 0.2.
3. Regime switch uses recovery in ranges and trend acceleration in trends. Skip elevated volatility filter readings of 0.75 or higher.

Each rule runs for 5, 15 and 30 minutes with first-target, trailing and adaptive exits. Net uses simulated ask/bid fills with adverse 0.05% adjustments on each leg and estimated charges. Stress deducts another entry spread and 0.1% of exit value. Unresolved cases block further allocations until the next session. The rolling screen requires 60 verified observations over the last 30 active sessions, no unresolved outcomes in that window, positive cumulative net and stress totals and three consecutive profitable ten-session blocks under stress. These are exploratory thresholds, not statistical proof. Review fresh independent sessions before changing any recommendations. Showing “Ready for independent review” has no effect on execution.

## Historical checks

[Replay](index_experiment_replay_20261221.csv) uses historical December 21 cepe-1 trials only. All 27 shadow accounts encountered a quote gap before completing a verified trade. This tests the automatic pause. No estimate of strategy returns can be made from the replay.

[Additional candle tests](dynamic_options_20261221.csv) reuse the [previous study's](index_options_review_20261221.md) data and split. These are exploratory sensitivity tests on previously inspected sessions. No order-book simulation is implied. Run python -m tools.research.index_monthly_study --dynamic with and without --weekly against the local cache. Compare 30-minute path efficiency with five-minute momentum, switch between continuation and failed breakouts by efficiency, and test pullbacks when the recent mean range contracts. Each has two volume settings and three stops across two expiry pairs. The CSV stop label atr means twice the average one-minute high-low range with a 3.5% floor.

Of 36 variants, 30 lost money in the later period, three were flat and three were positive. All 18 nearer-expiry tests lost. A volume-confirmed monthly quiet pullback earned ₹1,264 on three completed trades with one unresolved and ₹1,128 under stress. It overlaps the earlier pullback sample. Do not count it as independent confirmation. Nearer-expiry aligned momentum with confirmation and a trailing stop lost ₹5,939 on 28 completed cases, despite 14 correct directions. Profitable option exits require more than a correct directional call.
