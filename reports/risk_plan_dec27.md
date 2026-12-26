# HM profit research and review plan · 27 December 2026

## Decision

Keep demo sizing, entries and exits unchanged. The 26 automated closes since 19 December 06:12 UTC netted $5.99 after fees. Gold momentum contributed $27.46, BTC $3.09, Gold Asia −$9.83, SOL −$9.45, GER40 −$2.00 and main scanner −$3.28. Manual and unrealized results are separate. This short interval cannot establish an edge.

## Replay

Run `python -B -m tools.research.risk_review`. See [all comparisons](risk_review_dec27.csv). R means one unit of original stop risk. The full five-minute sample starts 10 January 2026 and ends on 18 December for gold and 20 December for BTC. The three entry periods split at 1 May and 13 October UTC. One-minute results from 13 October overlap the final period and check sensitivity to resolution only.

| Instrument and method | Trades | Stressed R | Worst drawdown R | Early / middle / late stressed R |
|---|---:|---:|---:|---|
|Gold reference|1034|11.91|22.81|6.81 / 2.21 / 2.88|
|Gold six-hour confirmation and lock|943|17.83|17.28|7.68 / −2.57 / 12.72|
|Gold skip volatility shocks|976|14.83|22.69|4.36 / 5.93 / 4.54|
|BTC reference|267|8.97|14.08|−5.93 / 14.73 / 0.17|
|BTC volume, extension and lock|172|14.18|7.28|1.44 / 8.89 / 3.86|
|BTC high activity|107|25.93|6.74|−3.51 / 18.34 / 11.11|

Reference uses completed H1 bars, normal sessions, spread limits and a fixed bracket with timed exit. Each simulation has one slot. Bid/ask estimates use recorded candle spreads plus 0.02R reserved and another entry spread under stress. Stops take precedence on ambiguous candles. The M5 lock uses the next opening price to check placement. Missing execution paths are excluded. Signal history uses completed bars across closures, unlike the continuous 48-hour BTC session audit. Trades near a period boundary belong to their entry period.

The cooler scenarios reduce exposure by the prior 120-bar median ATR divided by current ATR, capped at one. Fractional size is hypothetical. The active scenarios require volume at least the previous 20-bar median. Weekly paired resampling with 5,000 draws estimates the 95% range of stressed differences against reference. Every full-sample interval includes zero. Historical selection, overlapping periods and broker execution differences limit inference.

## Forward work

- Continue the existing tick trials under [the original protocol](momentum_forward_protocol_dec26.md). Do not combine their results with other observers.
- Independently observe gold only when 20-bar ATR is at most 1.5 times its prior 120-bar median. Observe BTC only when the final H1 tick volume reaches its previous 20-bar median. Each compares with its own unfiltered fixed-bracket reference. No additional lock, order routing or automatic qualification. The second observer uses `python -B -m tools.research.risk_shadow` and a separate file lock. Check it through `python -B -m tools.research.momentum_forward --status`. It runs independently of HM and may need relaunch after reboot.
- Review each new experiment after both arms reach 60 closes over at least 30 trading dates after the last interrupted path. Require positive stressed performance and improvement over reference in both halves, no worse drawdown and a positive lower weekly paired interval. Require a second independent sample before considering deployment. Record skipped wins as well as avoided losses.
- Gold Asia has only three matched shadow sessions. Earlier exits returned a summed +0.364% versus −0.990% at the scheduled exit. Continue the paired replay to 60 sessions before judging it. SOL’s 2026 historical baseline fell from +3.83R to −0.55R without its largest winner. Retain the original stop and avoid increasing exposure. Track financing and time held separately.

## Evidence behind the hypotheses

[Moreira and Muir](https://www.nber.org/papers/w22208) motivate testing lower exposure during higher volatility. [Cederburg and colleagues](https://www.sciencedirect.com/science/article/pii/S0304405X2030132X) show why out-of-sample checks matter. [Bitcoin intraday time series momentum](https://onlinelibrary.wiley.com/doi/10.1111/fire.12290) motivates testing activity filters. These studies do not validate the specific broker, thresholds or instruments used here.
