# Demo gate audit - 18 December 2026

Decisions from 17:04:56 UTC through 2026-12-18T17:13:34Z. Repeated scans are not separate trade opportunities. The gate table applies restored v3 to all registered symbols. Unscanned symbols have no fresh main-scanner strategy observations.

USDCAD prior (mean R, sample count) = (-0.0002, 90). Demo observations (count, mean R) = (0, 0). Dynamic entry requires at least zero R.

## AUDUSD

0 recorded style evaluations.

- **SCALP** STYLE_HOLDOUT_GATE: AUDUSD SCALP engine holdout -0.244R over 26 trades (needs >= +0.015R over >= 25)
- **DAY_TRADING** STYLE_HOLDOUT_GATE: AUDUSD DAY_TRADING engine holdout -0.031R over 80 trades (needs >= +0.015R over >= 25)
- **SWING** STYLE_TRAIN_GATE: AUDUSD SWING lost on the train window (-0.147R over 20 trades) before its holdout +0.114R
- **H4_SWING** STYLE_HOLDOUT_GATE: AUDUSD H4_SWING engine holdout +0.186R over 15 trades (needs >= +0.015R over >= 25)

## BTCUSD

16 recorded style evaluations.

- **SCALP** STYLE_HOLDOUT_GATE: BTCUSD SCALP engine holdout -0.066R over 758 trades (needs >= +0.020R over >= 10)
  - Observed {'TREND_PULLBACK': 3, 'TREND_FOLLOWING': 1}. Latest SELL TREND_FOLLOWING NO_TRADE Risk/Reward >= 1.5, Positive Expected Value, Volatility Spike Circuit Breaker, Calibrated Win Prob >= 50%, Honest Base Rate + 5%, history does not support break-even at this RR
- **DAY_TRADING** STYLE_HOLDOUT_GATE: BTCUSD DAY_TRADING engine holdout -0.040R over 68 trades (needs >= +0.020R over >= 10)
  - Observed {'TREND_FOLLOWING': 6}. Latest BUY TREND_FOLLOWING NO_TRADE Positive Expected Value, Calibrated Win Prob >= 50%, Honest Base Rate + 5%, MTF_LADDER_AGAINST: M1-D1 score -32 for BUY, p_used 0.250 < P_BE 0.265 + margin 0.030
- **SWING** STYLE_HOLDOUT_GATE: BTCUSD SWING engine holdout +0.220R over 7 trades (needs >= +0.020R over >= 10)
  - Observed {'TREND_FOLLOWING': 4}. Latest BUY TREND_FOLLOWING NO_TRADE Positive Expected Value, Calibrated Win Prob >= 50%, Macro MTF Alignment, Honest Base Rate + 5%, MTF_LADDER_AGAINST: M1-D1 score -32 for BUY, p_used 0.169 < P_BE 0.170 + margin 0.030
- **H4_SWING** STYLE_HOLDOUT_GATE: BTCUSD H4_SWING engine holdout +0.577R over 6 trades (needs >= +0.020R over >= 10)
  - Observed {'TREND_PULLBACK': 1}. Latest SELL TREND_PULLBACK NO_TRADE Positive Expected Value, Calibrated Win Prob >= 50%, Honest Base Rate + 5%, p_used 0.290 < P_BE 0.286 + margin 0.030

## CA60

0 recorded style evaluations.

- **SCALP** STYLE_HOLDOUT_GATE: CA60 SCALP has no engine holdout evidence
- **DAY_TRADING** STYLE_HOLDOUT_GATE: CA60 DAY_TRADING has no engine holdout evidence
- **SWING** STYLE_HOLDOUT_GATE: CA60 SWING has no engine holdout evidence
- **H4_SWING** STYLE_HOLDOUT_GATE: CA60 H4_SWING has no engine holdout evidence

## CHN50

0 recorded style evaluations.

- **SCALP** STYLE_HOLDOUT_GATE: CHN50 SCALP has no engine holdout evidence
- **DAY_TRADING** STYLE_HOLDOUT_GATE: CHN50 DAY_TRADING has no engine holdout evidence
- **SWING** STYLE_HOLDOUT_GATE: CHN50 SWING has no engine holdout evidence
- **H4_SWING** STYLE_HOLDOUT_GATE: CHN50 H4_SWING has no engine holdout evidence

## ETHBTC

0 recorded style evaluations.

- **SCALP** STYLE_HOLDOUT_GATE: ETHBTC SCALP has no engine holdout evidence
- **DAY_TRADING** STYLE_HOLDOUT_GATE: ETHBTC DAY_TRADING has no engine holdout evidence
- **SWING** STYLE_HOLDOUT_GATE: ETHBTC SWING has no engine holdout evidence
- **H4_SWING** STYLE_HOLDOUT_GATE: ETHBTC H4_SWING has no engine holdout evidence

## ETHUSD

0 recorded style evaluations.

- **SCALP** STYLE_HOLDOUT_GATE: ETHUSD SCALP engine holdout -0.113R over 164 trades (needs >= +0.020R over >= 10)
- **DAY_TRADING** STYLE_HOLDOUT_GATE: ETHUSD DAY_TRADING engine holdout -0.022R over 52 trades (needs >= +0.020R over >= 10)
- **SWING** STYLE_HOLDOUT_GATE: ETHUSD SWING engine holdout -0.227R over 9 trades (needs >= +0.020R over >= 10)
- **H4_SWING** STYLE_HOLDOUT_GATE: ETHUSD H4_SWING engine holdout +0.498R over 6 trades (needs >= +0.020R over >= 10)

## EURJPY

0 recorded style evaluations.

- **SCALP** STYLE_HOLDOUT_GATE: EURJPY SCALP has no engine holdout evidence
- **DAY_TRADING** STYLE_HOLDOUT_GATE: EURJPY DAY_TRADING has no engine holdout evidence
- **SWING** STYLE_HOLDOUT_GATE: EURJPY SWING has no engine holdout evidence
- **H4_SWING** STYLE_HOLDOUT_GATE: EURJPY H4_SWING has no engine holdout evidence

## EURUSD

5 recorded style evaluations.

- **SCALP** STYLE_HOLDOUT_GATE: EURUSD SCALP engine holdout -0.137R over 155 trades (needs >= +0.015R over >= 25)
  - Observed {'no strategy': 1}. Latest None None None PROFILE_SESSION_WINDOW: EURUSD trades 07:00-17:00 UTC only; session window closed
- **DAY_TRADING** STYLE_HOLDOUT_GATE: EURUSD DAY_TRADING engine holdout -0.044R over 88 trades (needs >= +0.015R over >= 25)
  - Observed {'no strategy': 1}. Latest None None None PROFILE_SESSION_WINDOW: EURUSD trades 07:00-17:00 UTC only; session window closed
- **SWING** STYLE_TRAIN_GATE: EURUSD SWING lost on the train window (-0.095R over 33 trades) before its holdout +0.022R
  - Observed {'no strategy': 1}. Latest None None None PROFILE_SESSION_WINDOW: EURUSD trades 07:00-17:00 UTC only; session window closed
- **H4_SWING** STYLE_HOLDOUT_GATE: EURUSD H4_SWING engine holdout +0.053R over 18 trades (needs >= +0.015R over >= 25)
  - Observed {'no strategy': 1}. Latest None None None PROFILE_SESSION_WINDOW: EURUSD trades 07:00-17:00 UTC only; session window closed

## GBPJPY

0 recorded style evaluations.

- **SCALP** STYLE_HOLDOUT_GATE: GBPJPY SCALP has no engine holdout evidence
- **DAY_TRADING** STYLE_HOLDOUT_GATE: GBPJPY DAY_TRADING has no engine holdout evidence
- **SWING** STYLE_HOLDOUT_GATE: GBPJPY SWING has no engine holdout evidence
- **H4_SWING** STYLE_HOLDOUT_GATE: GBPJPY H4_SWING has no engine holdout evidence

## GBPUSD

0 recorded style evaluations.

- **SCALP** STYLE_HOLDOUT_GATE: GBPUSD SCALP engine holdout -0.044R over 203 trades (needs >= +0.015R over >= 25)
- **DAY_TRADING** STYLE_TRAIN_GATE: GBPUSD DAY_TRADING lost on the train window (-0.128R over 66 trades) before its holdout +0.081R
- **SWING** STYLE_TRAIN_GATE: GBPUSD SWING lost on the train window (-0.049R over 32 trades) before its holdout +0.043R
- **H4_SWING** STYLE_HOLDOUT_GATE: GBPUSD H4_SWING engine holdout -0.128R over 23 trades (needs >= +0.015R over >= 25)

## GER40

0 recorded style evaluations.

- **SCALP** STYLE_HOLDOUT_GATE: GER40 SCALP engine holdout +0.056R over 24 trades (needs >= +0.020R over >= 30)
- **DAY_TRADING** STYLE_HOLDOUT_GATE: GER40 DAY_TRADING engine holdout -0.075R over 17 trades (needs >= +0.020R over >= 30)
- **SWING** STYLE_HOLDOUT_GATE: GER40 SWING engine holdout +0.317R over 7 trades (needs >= +0.020R over >= 30)
- **H4_SWING** STYLE_HOLDOUT_GATE: GER40 H4_SWING has no engine holdout evidence

## NAS100

0 recorded style evaluations.

- **SCALP** STYLE_HOLDOUT_GATE: NAS100 SCALP engine holdout -0.028R over 144 trades (needs >= +0.020R over >= 30)
- **DAY_TRADING** STYLE_HOLDOUT_GATE: NAS100 DAY_TRADING engine holdout -0.054R over 87 trades (needs >= +0.020R over >= 30)
- **SWING** STYLE_HOLDOUT_GATE: NAS100 SWING engine holdout -0.119R over 24 trades (needs >= +0.020R over >= 30)
- **H4_SWING** STYLE_HOLDOUT_GATE: NAS100 H4_SWING engine holdout +0.036R over 15 trades (needs >= +0.020R over >= 30)

## NETH25

0 recorded style evaluations.

- **SCALP** STYLE_HOLDOUT_GATE: NETH25 SCALP has no engine holdout evidence
- **DAY_TRADING** STYLE_HOLDOUT_GATE: NETH25 DAY_TRADING has no engine holdout evidence
- **SWING** STYLE_HOLDOUT_GATE: NETH25 SWING has no engine holdout evidence
- **H4_SWING** STYLE_HOLDOUT_GATE: NETH25 H4_SWING has no engine holdout evidence

## NZDUSD

0 recorded style evaluations.

- **SCALP** STYLE_HOLDOUT_GATE: NZDUSD SCALP has no engine holdout evidence
- **DAY_TRADING** STYLE_HOLDOUT_GATE: NZDUSD DAY_TRADING engine holdout +0.011R over 88 trades (needs >= +0.015R over >= 25)
- **SWING** STYLE_TRAIN_GATE: NZDUSD SWING lost on the train window (-0.071R over 35 trades) before its holdout +0.092R
- **H4_SWING** STYLE_TRAIN_GATE: NZDUSD H4_SWING lost on the train window (-0.199R over 18 trades) before its holdout +0.188R

## SOLUSD

0 recorded style evaluations.

- **SCALP** STYLE_HOLDOUT_GATE: SOLUSD SCALP has no engine holdout evidence
- **DAY_TRADING** STYLE_TRAIN_GATE: SOLUSD DAY_TRADING lost on the train window (-0.084R over 46 trades) before its holdout +0.413R
- **SWING** STYLE_HOLDOUT_GATE: SOLUSD SWING engine holdout +0.035R over 8 trades (needs >= +0.020R over >= 10)
- **H4_SWING** STYLE_HOLDOUT_GATE: SOLUSD H4_SWING engine holdout -0.190R over 5 trades (needs >= +0.020R over >= 10)

## UK100

0 recorded style evaluations.

- **SCALP** STYLE_HOLDOUT_GATE: UK100 SCALP engine holdout -0.266R over 18 trades (needs >= +0.020R over >= 30)
- **DAY_TRADING** STYLE_HOLDOUT_GATE: UK100 DAY_TRADING engine holdout -0.253R over 12 trades (needs >= +0.020R over >= 30)
- **SWING** STYLE_HOLDOUT_GATE: UK100 SWING engine holdout -0.429R over 2 trades (needs >= +0.020R over >= 30)
- **H4_SWING** STYLE_HOLDOUT_GATE: UK100 H4_SWING engine holdout +0.663R over 1 trades (needs >= +0.020R over >= 30)

## US30

0 recorded style evaluations.

- **SCALP** STYLE_HOLDOUT_GATE: US30 SCALP engine holdout -0.026R over 114 trades (needs >= +0.020R over >= 30)
- **DAY_TRADING** PROMOTION_RULE: US30 needs an 80% lower bound > 0R (has -0.1162) or DSR >= 0.5 (has 0.0) before it may start trading
- **SWING** STYLE_HOLDOUT_GATE: US30 SWING engine holdout -0.040R over 28 trades (needs >= +0.020R over >= 30)
- **H4_SWING** STYLE_HOLDOUT_GATE: US30 H4_SWING engine holdout -0.545R over 11 trades (needs >= +0.020R over >= 30)

## US500

0 recorded style evaluations.

- **SCALP** STYLE_HOLDOUT_GATE: US500 SCALP has no engine holdout evidence
- **DAY_TRADING** STYLE_HOLDOUT_GATE: US500 DAY_TRADING has no engine holdout evidence
- **SWING** STYLE_HOLDOUT_GATE: US500 SWING has no engine holdout evidence
- **H4_SWING** STYLE_HOLDOUT_GATE: US500 H4_SWING has no engine holdout evidence

## USDCAD

0 recorded style evaluations.

- **SCALP** STYLE_HOLDOUT_GATE: USDCAD SCALP engine holdout -0.130R over 4 trades (needs >= +0.015R over >= 25)
- **DAY_TRADING** PROMOTION_RULE: USDCAD needs an 80% lower bound > 0R (has -0.0538) or DSR >= 0.5 (has 0.0) before it may start trading
- **SWING** Passes deployment only
- **H4_SWING** STYLE_HOLDOUT_GATE: USDCAD H4_SWING engine holdout +0.215R over 16 trades (needs >= +0.015R over >= 25)

## USDCHF

0 recorded style evaluations.

- **SCALP** STYLE_HOLDOUT_GATE: USDCHF SCALP engine holdout -0.093R over 52 trades (needs >= +0.015R over >= 25)
- **DAY_TRADING** STYLE_TRAIN_GATE: USDCHF DAY_TRADING lost on the train window (-0.033R over 73 trades) before its holdout +0.102R
- **SWING** STYLE_HOLDOUT_GATE: USDCHF SWING engine holdout -0.126R over 30 trades (needs >= +0.015R over >= 25)
- **H4_SWING** STYLE_HOLDOUT_GATE: USDCHF H4_SWING engine holdout -0.010R over 14 trades (needs >= +0.015R over >= 25)

## USDJPY

0 recorded style evaluations.

- **SCALP** STYLE_HOLDOUT_GATE: USDJPY SCALP engine holdout -0.106R over 290 trades (needs >= +0.015R over >= 25)
- **DAY_TRADING** STYLE_HOLDOUT_GATE: USDJPY DAY_TRADING engine holdout -0.030R over 85 trades (needs >= +0.015R over >= 25)
- **SWING** STYLE_HOLDOUT_GATE: USDJPY SWING engine holdout -0.121R over 25 trades (needs >= +0.015R over >= 25)
- **H4_SWING** STYLE_HOLDOUT_GATE: USDJPY H4_SWING engine holdout -0.130R over 9 trades (needs >= +0.015R over >= 25)

## WTI

0 recorded style evaluations.

- **SCALP** STYLE_HOLDOUT_GATE: WTI SCALP has no engine holdout evidence
- **DAY_TRADING** STYLE_HOLDOUT_GATE: WTI DAY_TRADING has no engine holdout evidence
- **SWING** STYLE_HOLDOUT_GATE: WTI SWING has no engine holdout evidence
- **H4_SWING** STYLE_HOLDOUT_GATE: WTI H4_SWING has no engine holdout evidence

## XAGUSD

0 recorded style evaluations.

- **SCALP** STYLE_HOLDOUT_GATE: XAGUSD SCALP engine holdout -0.065R over 81 trades (needs >= +0.020R over >= 50)
- **DAY_TRADING** STYLE_HOLDOUT_GATE: XAGUSD DAY_TRADING engine holdout +0.134R over 36 trades (needs >= +0.020R over >= 50)
- **SWING** STYLE_HOLDOUT_GATE: XAGUSD SWING engine holdout -0.036R over 101 trades (needs >= +0.020R over >= 50)
- **H4_SWING** STYLE_HOLDOUT_GATE: XAGUSD H4_SWING engine holdout +0.048R over 22 trades (needs >= +0.020R over >= 50)

## XAUUSD

14 recorded style evaluations.

- **SCALP** STYLE_HOLDOUT_GATE: XAUUSD SCALP engine holdout +0.007R over 257 trades (needs >= +0.020R over >= 50)
  - Observed {'TREND_FOLLOWING': 5}. Latest BUY TREND_FOLLOWING NO_TRADE Positive Expected Value, Calibrated Win Prob >= 50%, Honest Base Rate + 5%, Microstructure in CHOP / Unstable Liquidity state: Microstructure is CHOPPY (frequent alternations with zero displacement)., MTF_LADDER_AGAINST: M1-D1 score -49 for BUY, p_used 0.290 < P_BE 0.293 + margin 0.030
- **DAY_TRADING** STYLE_HOLDOUT_GATE: XAUUSD DAY_TRADING engine holdout -0.185R over 48 trades (needs >= +0.020R over >= 50)
  - Observed {'TREND_FOLLOWING': 6}. Latest BUY TREND_FOLLOWING NO_TRADE Positive Expected Value, Calibrated Win Prob >= 50%, Macro MTF Alignment, Honest Base Rate + 5%, MTF_LADDER_AGAINST: M1-D1 score -49 for BUY, p_used 0.288 < P_BE 0.293 + margin 0.030
- **SWING** STYLE_HOLDOUT_GATE: XAUUSD SWING engine holdout -0.023R over 74 trades (needs >= +0.020R over >= 50)
  - Observed {'TREND_FOLLOWING': 1}. Latest SELL TREND_FOLLOWING NO_TRADE Positive Expected Value, AI Multi-Score Gate, Calibrated Win Prob >= 50%, Honest Base Rate + 5%, p_used 0.296 < P_BE 0.293 + margin 0.030
- **H4_SWING** STYLE_HOLDOUT_GATE: XAUUSD H4_SWING engine holdout -0.623R over 15 trades (needs >= +0.020R over >= 50)
  - Observed {'TREND_PULLBACK': 1}. Latest SELL TREND_PULLBACK NO_TRADE Positive Expected Value, AI Multi-Score Gate, Calibrated Win Prob >= 50%, Honest Base Rate + 5%, p_used 0.287 < P_BE 0.299 + margin 0.030

## Separate forward test

USDJPY H1 Supertrend Carry opened demo position position-4 at 17:05:46 UTC, before the evidence rollback. This order used the FT_UJST route. Its fill does not establish eligibility in the main scanner.
