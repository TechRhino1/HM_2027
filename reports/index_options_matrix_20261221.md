# December 2026 options study

Each row is a separate ₹300,000 simulation. Net and drawdown in rupees exclude unknown outcomes. Vol uses twice the five-minute average one-minute high–low range with a 3.5% floor. Confirm requires rising option premium and volume at or above the prior four-minute average.

## 29 and 31 December

|Rule|Confirm|Exit|Train N|Train net|Train unknown|Test N|Wins|Correct direction|Test net|Test unknown|Drawdown|Stress net|
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| drift | False | fixed | 0 | 0 | 0 | 14 | 8 | 7/14 | -1687 | 1 | 2180 | -3155 |
| drift | False | vol | 50 | -9080 | 6 | 34 | 11 | 14/34 | -9154 | 2 | 10833 | -10249 |
| drift | False | trail | 50 | -9309 | 5 | 36 | 12 | 17/36 | -8943 | 3 | 10642 | -11788 |
| drift | True | fixed | 0 | 0 | 0 | 5 | 0 | 0/5 | -3604 | 2 | 3604 | -3960 |
| drift | True | vol | 35 | -8231 | 6 | 25 | 7 | 12/25 | -11215 | 3 | 12446 | -12696 |
| drift | True | trail | 37 | -7286 | 6 | 26 | 8 | 13/26 | -10303 | 4 | 11533 | -11851 |
| breakout | False | fixed | 0 | 0 | 0 | 4 | 1 | 1/4 | -1888 | 0 | 1888 | -2080 |
| breakout | False | vol | 28 | -6730 | 7 | 30 | 9 | 16/30 | -9843 | 0 | 9843 | -11982 |
| breakout | False | trail | 29 | -3992 | 7 | 30 | 10 | 16/30 | -9041 | 0 | 9041 | -10881 |
| breakout | True | fixed | 0 | 0 | 0 | 1 | 0 | 0/1 | -857 | 0 | 857 | -911 |
| breakout | True | vol | 22 | -8332 | 5 | 22 | 6 | 12/22 | -8472 | 1 | 8472 | -9923 |
| breakout | True | trail | 22 | -7136 | 5 | 22 | 7 | 12/22 | -8124 | 1 | 8124 | -9575 |
| sweep | False | fixed | 0 | 0 | 0 | 7 | 2 | 2/7 | -2996 | 0 | 3407 | -3668 |
| sweep | False | vol | 11 | -9367 | 6 | 18 | 4 | 7/18 | -6799 | 0 | 8008 | -9517 |
| sweep | False | trail | 11 | -8302 | 6 | 18 | 4 | 7/18 | -7121 | 0 | 8008 | -9858 |
| sweep | True | fixed | 0 | 0 | 0 | 0 | 0 | 0/0 | 0 | 0 | 0 | 0 |
| sweep | True | vol | 0 | 0 | 0 | 1 | 0 | 1/1 | -15 | 0 | 15 | -110 |
| sweep | True | trail | 0 | 0 | 0 | 1 | 0 | 1/1 | -15 | 0 | 15 | -110 |
| pullback | False | fixed | 0 | 0 | 0 | 2 | 1 | 1/2 | -41 | 0 | 91 | -137 |
| pullback | False | vol | 15 | -1567 | 3 | 14 | 5 | 6/14 | -3149 | 1 | 3742 | -3931 |
| pullback | False | trail | 15 | -1152 | 3 | 14 | 6 | 6/14 | -3119 | 1 | 3624 | -3997 |
| pullback | True | fixed | 0 | 0 | 0 | 0 | 0 | 0/0 | 0 | 0 | 0 | 0 |
| pullback | True | vol | 3 | -287 | 0 | 3 | 2 | 2/3 | 1264 | 1 | 533 | 1128 |
| pullback | True | trail | 3 | -287 | 0 | 3 | 2 | 2/3 | 481 | 1 | 533 | 296 |
| fade | False | fixed | 0 | 0 | 0 | 6 | 2 | 2/6 | -2148 | 0 | 2560 | -2415 |
| fade | False | vol | 20 | -12719 | 6 | 22 | 3 | 5/22 | -13515 | 1 | 13869 | -13645 |
| fade | False | trail | 27 | -8511 | 7 | 25 | 6 | 7/25 | -12379 | 1 | 12411 | -13909 |
| fade | True | fixed | 0 | 0 | 0 | 0 | 0 | 0/0 | 0 | 0 | 0 | 0 |
| fade | True | vol | 1 | -1464 | 3 | 1 | 0 | 1/1 | -559 | 1 | 559 | -591 |
| fade | True | trail | 2 | -1607 | 2 | 1 | 1 | 1/1 | 6 | 1 | 0 | -60 |

## 22 and 24 December

|Rule|Confirm|Exit|Train N|Train net|Train unknown|Test N|Wins|Correct direction|Test net|Test unknown|Drawdown|Stress net|
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| drift | False | fixed | 1 | 663 | 0 | 21 | 5 | 6/21 | -9139 | 0 | 9596 | -9377 |
| drift | False | vol | 20 | 122 | 6 | 43 | 13 | 18/43 | -11248 | 0 | 12924 | -12382 |
| drift | False | trail | 20 | 701 | 6 | 46 | 16 | 23/46 | -10464 | 0 | 11612 | -13554 |
| drift | True | fixed | 1 | 663 | 0 | 25 | 7 | 10/25 | -8691 | 0 | 8691 | -8403 |
| drift | True | vol | 15 | -2445 | 6 | 21 | 3 | 8/21 | -15352 | 3 | 15352 | -16340 |
| drift | True | trail | 16 | -2621 | 6 | 22 | 3 | 8/22 | -15282 | 3 | 15282 | -16368 |
| breakout | False | fixed | 0 | 0 | 0 | 12 | 5 | 6/12 | -1748 | 0 | 3033 | -2184 |
| breakout | False | vol | 13 | -4665 | 2 | 26 | 11 | 15/26 | -5983 | 1 | 7202 | -7493 |
| breakout | False | trail | 14 | -4701 | 2 | 28 | 12 | 16/28 | -5241 | 1 | 6808 | -6890 |
| breakout | True | fixed | 0 | 0 | 0 | 9 | 2 | 3/9 | -4531 | 0 | 4531 | -4876 |
| breakout | True | vol | 12 | -4056 | 2 | 22 | 8 | 13/22 | -6794 | 1 | 8303 | -7855 |
| breakout | True | trail | 13 | -4984 | 2 | 22 | 7 | 13/22 | -7020 | 1 | 8382 | -8079 |
| sweep | False | fixed | 0 | 0 | 0 | 9 | 2 | 3/9 | -3980 | 0 | 4298 | -4322 |
| sweep | False | vol | 3 | -2427 | 2 | 21 | 5 | 8/21 | -7152 | 0 | 8040 | -8591 |
| sweep | False | trail | 3 | -2427 | 2 | 21 | 4 | 8/21 | -7507 | 0 | 8395 | -8945 |
| sweep | True | fixed | 0 | 0 | 0 | 0 | 0 | 0/0 | 0 | 0 | 0 | 0 |
| sweep | True | vol | 0 | 0 | 0 | 1 | 0 | 1/1 | -606 | 0 | 606 | -640 |
| sweep | True | trail | 0 | 0 | 0 | 1 | 0 | 1/1 | -606 | 0 | 606 | -640 |
| pullback | False | fixed | 0 | 0 | 0 | 4 | 1 | 1/4 | -1222 | 0 | 1256 | -1366 |
| pullback | False | vol | 7 | -2799 | 1 | 17 | 6 | 7/17 | -4084 | 1 | 4091 | -4761 |
| pullback | False | trail | 7 | -2799 | 1 | 17 | 6 | 7/17 | -3193 | 1 | 3867 | -3947 |
| pullback | True | fixed | 0 | 0 | 0 | 1 | 0 | 0/1 | -422 | 0 | 422 | -463 |
| pullback | True | vol | 1 | -599 | 0 | 2 | 0 | 0/2 | -1555 | 1 | 1555 | -1606 |
| pullback | True | trail | 1 | -599 | 0 | 2 | 0 | 0/2 | -1555 | 1 | 1555 | -1606 |
| fade | False | fixed | 1 | 281 | 0 | 13 | 3 | 4/13 | -5368 | 0 | 6343 | -5932 |
| fade | False | vol | 6 | -4278 | 2 | 25 | 5 | 6/25 | -11706 | 1 | 11835 | -13425 |
| fade | False | trail | 10 | -2703 | 2 | 26 | 7 | 8/26 | -10222 | 2 | 10350 | -13068 |
| fade | True | fixed | 0 | 0 | 0 | 2 | 0 | 1/2 | -1198 | 0 | 1198 | -1260 |
| fade | True | vol | 2 | -618 | 1 | 5 | 1 | 2/5 | -1672 | 0 | 1672 | -1933 |
| fade | True | trail | 2 | -713 | 1 | 5 | 2 | 2/5 | -1176 | 0 | 1176 | -1438 |
