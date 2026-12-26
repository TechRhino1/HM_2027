# Adaptive exit study · 26 December 2026

## Decision

Keep the new exits in paper mode. No symbol, style, strategy and direction qualified in both historical periods. No matched forward cohort has matured. Existing demo rules continue to manage positions. The new engine never issues entries or reversals.

## Paired scanner study

The source is scanner run 83ad02283d4b with MT5 M5 bars. The earlier window covers 10 January–16 June 2026 and the later window covers 19 June–19 December 2026, subject to data availability. The scanner already used these periods. These are retrospective diagnostics. The earlier 25-trade tick experiment used different entries, including dedicated forward strategies. Its results cannot be transferred to these scanner cohorts.

[Summary by symbol, period and method](summary.csv) · [Exclusions](excluded.json) · [Strategy screens](screens.json) · [Conditional estimates](forecasts.json)

- 7,904 input records. 3,111 training and 4,207 later entries replayed. 586 excluded because M5 coverage was insufficient, the exit was in the entry bar, or a gap occurred.
- A trade's original entry-to-stop distance defines 1R. The baseline uses the archived P&L in R. An overlay may exit earlier, never extend a position. Bid bars are used for long exits and ask approximations for shorts. The actual exit bar is excluded. Stops precede targets inside ambiguous bars. Changed stops start on subsequent bars. Gap stops fill at the worse open.
- Early exits use the executable price move less the larger of 0.01R and one median spread in risk units. Stress deducts this allowance again from each outcome, including baseline. These are cost proxies. Historical commissions, swap, fill queues and broker stop rejection are not reconstructed on changed fills.
- The reported totals sum overlapping scanner opportunities across styles. They are not a capital-constrained account return. There is no extra credit for hypothetical new entries after an early exit. Aggregate drawdown is computed in entry order. Use the results to prioritize research only.
- Baseline, break-even at 0.5R and 1R, 0.2R lock at 0.5R, 0.5R lock at 1R, half-risk stop, staged protection, volatility and structure trailing, invalidation, and the combined rule share the same entries. Invalidation looks for a break below recent directional closes with adverse momentum, or an ageing position with poor progress.
- The later-period aggregate was −152.51R for baseline, −137.79R for the early 0.2R lock and −326.73R for the combined rule. None was profitable in aggregate. The 0.2R lock had a positive stressed total on EURJPY, GER40, SOLUSD and UK100. SOLUSD worsened versus its baseline. All four lacked a positive lower bound on improvement.
- The historical estimates group the first observation in each symbol, style, direction, profit zone and momentum state per trade. Frequencies use additive smoothing. Fields are suppressed below 30 training or 20 later observations, above 10 percentage points of frequency drift, 0.20R of mean drift or 60 minutes of median drift. These are exploratory reference estimates. Monitoring uses sampled prices and local ATR, so these estimates require independent calibration before use.

## Forward observation

The local dashboard shows the **Open positions** paper panel. The independent Windows observer uses completed five-minute bars, a 12-bar breakout or failed breakout, above-median tick volume and a subsequent fresh quote. It simulates a two-ATR stop, 2R target and one-hour maximum subject to rollover. Re-entries and reversals within one hour are separately labelled. Each symbol holds at most one probe. The first interval uses sampled quotes. Later bars use spread estimates. Stale data, missing paths and interrupted observation can leave outcomes unverified. Results use a modeled cost reserve. These probes never qualify a scanner or dedicated demo strategy.

The demo monitor separately records nine virtual alternatives on actual managed positions in shadow_exits under adaptive_v1_ names. These are sampled price-R diagnostics. Partial positions, late starts and gaps are incomplete. Before release, match entries to broker net fills, exclude incomplete paths and audit actual costs and slippage. The historical screen requires at least 60 training and 40 later observations. An independent matched demo cohort needs at least 40 observations. Each period needs 15 active days, positive stressed R, no worse drawdown, and positive average daily paired improvement less 3.5 standard errors. This is a conservative screening heuristic, not proof of profitability. Only independently reviewed fixed protective locks can enter the empty release registry. The existing broker clamp and spread guards still apply.

To reproduce from the project root with Python 3.12, run `python -B -m tools.research.adaptive_replay` then `python -B -m tools.research.adaptive_models`. A supervised Windows demo launch starts `python -B -m tools.research.adaptive_forward --watch` when the observer is stale. The observer has a single-instance lock. It makes no order requests.
