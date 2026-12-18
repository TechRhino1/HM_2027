# HM demo hourly monitoring

The baseline excludes positions entered before 18 December 2026 at 10:49:19 UTC. Use broker position IDs to count completed positions once. Report cumulative net realized USD separately from open positions.

## Baseline at 2026-12-18 11:20:28 UTC

MT5 demo verified. Engine PID 3204. No new positions open or closed. Realized net $0.00. Profitability undetermined. The three earlier positions had protective stops and a combined floating gain of $0.54. No post-restart losses to investigate.
## 2026-12-18 14:22:37 UTC

MT5 demo verified. HM logged a clean shutdown at 11:55:34 UTC. No Python engine or port 8501 listener. Automatic approval review blocked the earlier relaunch due to a usage limit. Monitoring gap since baseline. Broker history shows zero new open or completed positions, zero partial fills and $0 realized net for the cohort. No new losses to investigate. Three older positions remain protected with broker stops. Floating USD by symbol was SOLUSD -0.11, GOLD +11.17 and NZDUSD -0.84, totaling +10.22. No profitability verdict yet.

## 2026-12-18 15:21:15 UTC

Demo verified. HM remains offline (terminal64 only). Cohort 888999 since 10:49:19 UTC has zero opens, partial fills or closes, net USD 0.00. Profitability unknown. Older NZDUSD 2413544324 closed by broker stop 0.53403 at 0.53402 from 0.53562, one entry and exit of 0.012, net -1.92 with zero costs and swap, excluded. Older SOLUSD 2413533300 (0.18) -1.46 and GOLD 2413541713 (0.01) +16.64 remain protected, floating +15.18 combined with zero booked. No cohort losses.

## 2026-12-18 16:20:43 UTC

MT5 demo verified. HM remains offline, terminal64 only. Magic 888999 since 10:49:19 UTC has no new opens, partial fills or closes, USD 0.00 realized net. Profitability undetermined. Older SOLUSD 2413533300 -2.56 and GOLD 2413541713 +5.94 remain protected, combined floating +3.38 and zero booked. Prior NZDUSD closure excluded. No new losses.

## 2026-12-18 17:05:33 UTC

User-requested demo restart at 17:04:56 UTC, PID 13064. Verified MT5 demo before and after. Dashboard HTTP 200, decisions resumed. No cohort activity before restart, zero new positions or partials, realized USD 0.00. Older protected SOLUSD -3.64 and GOLD +3.39 combined -0.25 floating. Prior NZDUSD broker stop matches journal initial stop 0.53403, exit one point lower. Keep prior baseline and separate restart time.

## 2026-12-18 17:13:51 UTC - manual gate audit

MT5 demo, magic 888999. USDJPY 2414083045 opened 17:05:46 UTC via FT_UJST before rollback, 0.025 at 161.697, protected, floating -0.43. No new closures or partials, net USD 0.00. Older GOLD 2413541713 closed at protected stop +3.49 net. Older SOLUSD -3.38 floating. Empty NO_REPLAY v4 replaced via governed rollback to verified v3. See demo_gate_audit_20261218.md. 53 tests passed.

## 2026-12-18 17:45:17 UTC

MT5 demo verified. HM PID 13064, dashboard HTTP 200 and decisions updated 17:45:23 UTC. Magic 888999 since 10:49:19 UTC has zero closes, wins or losses, USD 0.00 net. Protected USDJPY 2414083045 (0.025) floating -0.51, one entry, nothing booked and no partial fills. Older SOLUSD 2413533300 short 0.18 from 55.04 exited in full at broker stop 57.54, -4.50 net with zero commission, fee and swap. All three older positions now closed, combined -2.93 including GOLD +3.49 and NZDUSD -1.92, excluded. No cohort losses to investigate. Profitability undetermined.

## 2026-12-18 17:57:59 UTC - requested restart

HM_start demo launched 17:57:03 UTC PID 10044. MT5 demo verified, tunnel disabled. Watchdog, position monitor, dashboard and fresh decisions verified. No new positions or closes since this restart. Prior USDJPY carry forward test 2414083045 protected, floating USD -1.24, no booked P&L. Original monitoring cohort net USD 0.00 closed, no losses. Older SOLUSD -4.50 excluded. No new crypto trades. BTCUSD and XAUUSD each had five NO_TRADE decisions, four apiece failed base rate even before costs. EURUSD session closed. All three are fallback symbols blocked for deployment. ETHUSD and SOLUSD short samples, ETHBTC missing evidence. USDCAD failed dynamic selection. Hourly monitor updated to distinguish this restart and crypto.

## 2026-12-18 18:45:57 UTC

MT5 demo verified. HM PID 12212 after requested restart at 17:57:03 UTC, dashboard active, USDCAD selected. Cohort 888999 reports no closed fills, USD 0.00 realized, zero partials. Pre-restart forward-test USDJPY 2414083045 remains protected at -1.72 floating, excluded from main scanner. Reviewing post-restart decisions separately; no observed new main-scanner fills. Profitability remains undetermined.

## 2026-12-18 19:41:57 UTC

MT5 demo verified. HM PID 12212 healthy, dashboard responded and active scanner universe is USDCAD. Cohort has zero new closes/partial fills and realized net USD 0.00. Position 2414083045 is the pre-restart USDJPY_H1_SUPERTREND_CARRY forward test, protected, -0.79 floating, excluded from main scanner. Deployment gate still refuses XAUUSD, BTCUSD, ETHUSD, SOLUSD and ETHBTC for the reported evidence/sample reasons. USDCAD is dynamically selected on its matching SWING train prior but needs a qualifying base-rate setup. No cohort losses to investigate. Profitability undetermined.
Fresh USDCAD decisions from 18:45:57 to 19:41:09 UTC: 125 WAIT and 44 NO_TRADE records were tagged probability_block=base_rate, plus 21 other NO_TRADE records. No fresh decisions for BTCUSD, ETHUSD, SOLUSD or ETHBTC, consistent with deployment exclusions.
