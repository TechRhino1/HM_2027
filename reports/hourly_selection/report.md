# Hourly strategy comparison | 18 December 2026

Across 24 symbols, 530 of 576 combinations produced at least one observation. The 14 qualifying symbol periods produced 856 simulated trades with gross +7.50R, spread-adjusted -7.61R and double spread -25.70R. These sums assume equal risk and omit portfolio constraints. Zero fills on a rule are missing evidence.

The table shows only qualifying selections. The last column suggests a research priority based on the observed performance or the coverage of the training screen. A dash means no qualifying period.

|Instrument|Qualified periods|Trades|Net R|Double spread R|Next investigation|
|---|---:|---:|---:|---:|---|
|AUDUSD|0|0|-|-|Check execution costs|
|BTCUSD|0|0|-|-|Collect more independent periods|
|CA60|1|18|+1.89|-1.51|Check cost sensitivity|
|CHN50|0|0|-|-|Check execution costs|
|ETHBTC|0|0|-|-|Collect more qualifying observations|
|ETHUSD|0|0|-|-|Check execution costs|
|EURJPY|1|7|-2.08|-2.22|Reject selected rules. Review losing periods|
|EURUSD|0|0|-|-|Collect more independent periods|
|GBPJPY|2|47|-8.03|-10.15|Reject selected rules. Review losing periods|
|GBPUSD|2|39|-2.21|-5.06|Reject selected rules. Review losing periods|
|GER40|0|0|-|-|Collect more independent periods|
|NAS100|0|0|-|-|Collect more independent periods|
|NETH25|0|0|-|-|Check execution costs|
|NZDUSD|0|0|-|-|Check execution costs|
|SOLUSD|0|0|-|-|Collect more qualifying observations|
|UK100|0|0|-|-|Collect more independent periods|
|US30|2|134|-2.60|-6.37|Reject selected rules. Review losing periods|
|US500|0|0|-|-|Collect more independent periods|
|USDCAD|0|0|-|-|Check execution costs|
|USDCHF|0|0|-|-|Check execution costs|
|USDJPY|0|0|-|-|Collect more independent periods|
|WTI|0|0|-|-|Collect more independent periods|
|XAGUSD|3|57|-6.98|-8.97|Reject selected rules. Review losing periods|
|XAUUSD|3|554|+12.41|+8.57|Forward paper only. Middle period lost money|

## Methods and limits

Cached MT5 H1 bars from December 2025 through December 17, 2026. Each expanding training window precedes a test starting June 17, August 17 or October 17. Earlier project research already used these dates. Further confirmation requires new data.

Fade trades against a move beyond 1.8 rolling standard deviations. Channel follows a close outside the previous high or low range. Momentum follows a move larger than 1.5 times the 20-bar mean true range. Each uses 12 or 36 bars, 3 or 6 bars of exposure, and a prior spread limit of 5% or 15% of risk. Rule names give these settings in order.

Entry uses next open, 1R stop and 2R target, with 1R equal to 1.5 times mean true range. Stop wins ambiguous bars. Trading windows avoid scheduled New York rollover. Actual gaps can extend holds. Spread uses broker points with a typical fallback. Model excludes financing, commissions, latency, slippage, account sizing and concurrent risk limits. This is a research simulation outside the native scanner.

Rank by mean double-spread return less one sample standard error among rules with at least 40 training trades. Qualify only positive scores. Correlated trades and searching many rules make this a heuristic. In folds.csv use qualified=True for performance. Other rows show rejected candidates. In grid.csv values are means and period zero is initial training.

## Research basis

[Gao et al.](https://www.sciencedirect.com/science/article/pii/S0304405X18301351) studied intraday continuation in an equity ETF. The hourly rules here explore a different horizon. [Hudson and Urquhart](https://link.springer.com/article/10.1007/s10479-019-03357-1) found crypto rule performance varied by asset and period. [Bailey et al.](https://www.davidhbailey.com/dhbpapers/backtest-prob.pdf) explain the selection risk when comparing many strategies.