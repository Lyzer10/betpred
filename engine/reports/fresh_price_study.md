# Fresh Betpawa price study (task 31)

Test A, history (114,051 legs): gain +0.00169 (+0.00105 to +0.00232): PASS.

Live: 445 matches, 3,981 legs, 27 days; 852 legs where the live method sees value.

| Method | Test B gain, all legs | Test C gain, value legs | Passes |
|---|---:|---:|---|
| N1 | +0.00183 (-0.00056 to +0.00397) | +0.00510 (-0.00029 to +0.01056) | no |
| N2 | +0.00125 (-0.00210 to +0.00458) | +0.00533 (-0.00317 to +0.01347) | no |

**Decision: KEEP C**

Value legs: live method said 65.8%, N1 64.0%, N2 62.1%, won 62.9%; return -1.3% per unit.

## Slips rebuilt on the live days (reported, not deciding)

Fair = win chance at Betpawa's own price with the margin removed. Archived prices are each match's last published ones.

| Method | Tier | Slips | Legs | Odds | Said | Fair | Won | Expected return at fair | Actual return |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| C | safe | 25 | 3.0 | 2.53 | 45.5% | 36.9% | 44.0% (11) | -6.6% | +11.4% |
| C | medium | 23 | 4.2 | 3.54 | 33.2% | 25.5% | 26.1% (6) | -9.9% | -8.2% |
| C | big | 22 | 5.0 | 8.09 | 14.9% | 10.7% | 0.0% (0) | -13.2% | -100.0% |
| N1 | safe | 25 | 3.1 | 2.54 | 44.4% | 36.8% | 44.0% (11) | -6.5% | +11.6% |
| N1 | medium | 23 | 4.3 | 3.53 | 31.9% | 25.6% | 26.1% (6) | -9.5% | -8.0% |
| N1 | big | 22 | 5.6 | 8.07 | 13.8% | 10.8% | 18.2% (4) | -12.8% | +45.9% |
| N2 | safe | 25 | 2.2 | 2.51 | 38.4% | 38.4% | 56.0% (14) | -3.6% | +40.6% |
| N2 | medium | 23 | 3.0 | 3.52 | 27.0% | 27.0% | 34.8% (8) | -5.0% | +22.5% |
| N2 | big | 22 | 4.0 | 8.04 | 11.6% | 11.6% | 9.1% (2) | -6.9% | -27.2% |

## Cost per bet type at Betpawa (no results needed)

| Bet type | Legs | Fair p x odds - 1 | Said | Fair | Won |
|---|---:|---:|---:|---:|---:|
| away_1up | 363 | -7.1% | 50.9% | 50.3% | 51.5% |
| away_win | 445 | -2.0% | 32.7% | 33.1% | 33.3% |
| double_12 | 443 | -3.7% | 76.5% | 76.9% | 77.7% |
| double_1x | 433 | -5.5% | 66.5% | 66.1% | 66.1% |
| double_x2 | 444 | -7.5% | 55.9% | 56.0% | 55.6% |
| home_1up | 363 | -5.0% | 59.7% | 59.5% | 58.7% |
| home_win | 445 | -2.0% | 44.0% | 43.9% | 44.3% |
| over_0.5 | 158 | -1.9% | 92.4% | 92.0% | 89.2% |
| over_1.5 | 442 | -2.2% | 80.9% | 80.5% | 78.3% |
| over_2.5 | 445 | -3.8% | 59.2% | 58.4% | 55.7% |
