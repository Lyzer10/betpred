# League x market gates

Rules pre-registered in PROJECT.md (task 1) before any result was computed. Test seasons 2024/25+
plus every settled live published prediction (monthly re-check).
FAIL = removed from that league's slip legs; INSUFFICIENT = fewer than 300 legs (kept, flagged).

| League | Market | n | Status | Slope (95% CI) | Level gap (95% CI) | lowest bin z | Lifted legs / z | Log loss vs bookmaker (95% CI) |
|---|---|---:|---|---|---|---:|---|---|
| Premier League | home_1up | 870 | **PASS** | 1.215 (0.963, 1.468) | -0.0003 (-0.0327, +0.0320) | -1.86 | 140 / 0.25 | -0.0001 (-0.0041, +0.0033) |
| Premier League | away_1up | 878 | **PASS** | 1.083 (0.833, 1.333) | +0.0064 (-0.0268, +0.0368) | -0.54 | 147 / -0.28 | -0.0008 (-0.0045, +0.0031) |
| Premier League | over_0.5 | 50 | INSUFFICIENT | | | | | |
| Premier League | over_1.5 | 864 | **PASS** | 0.723 (0.025, 1.42) | -0.0050 (-0.0298, +0.0194) | -1.71 | 17 / - | +0.0002 (-0.0017, +0.0021) |
| Premier League | over_2.5 | 879 | **FAIL** | 0.682 (0.213, 1.152) | -0.0212 (-0.0533, +0.0109) | -1.8 | 85 / -2.76 ✗ | +0.0014 (-0.0015, +0.0040) |
| Premier League | under_2.5 | 879 | **PASS** | 0.682 (0.213, 1.152) | +0.0212 (-0.0059, +0.0542) | -1.59 | 30 / - | +0.0014 (-0.0013, +0.0041) |
| Premier League | under_3.5 | 879 | **PASS** | 0.522 (0.037, 1.007) | +0.0352 (+0.0043, +0.0663) | -1.26 | 22 / - | +0.0012 (-0.0011, +0.0036) |
| Premier League | home_win | 879 | **PASS** | 1.07 (0.862, 1.278) | -0.0203 (-0.0529, +0.0102) | -1.48 | 69 / -1.18 | -0.0004 (-0.0039, +0.0034) |
| Premier League | away_win | 879 | **PASS** | 1.024 (0.814, 1.235) | +0.0028 (-0.0274, +0.0323) | -1.12 | 87 / 0.02 | -0.0028 (-0.0066, +0.0009) |
| Premier League | double_1x | 820 | **PASS** | 1.007 (0.779, 1.234) | -0.0040 (-0.0360, +0.0269) | -1.49 | 93 / 0.8 | -0.0031 (-0.0074, +0.0009) |
| Premier League | double_x2 | 870 | **PASS** | 1.055 (0.845, 1.265) | +0.0197 (-0.0147, +0.0524) | -0.65 | 110 / -0.32 | -0.0003 (-0.0039, +0.0033) |
| Premier League | double_12 | 872 | **PASS** | 0.746 (-0.012, 1.505) | -0.0196 (-0.0480, +0.0100) | -2.59 | 1 / - | -0.0012 (-0.0034, +0.0006) |
| La Liga | home_1up | 881 | **PASS** | 0.996 (0.779, 1.212) | +0.0000 (-0.0329, +0.0333) | -0.89 | 118 / 0.03 | -0.0007 (-0.0040, +0.0027) |
| La Liga | away_1up | 893 | **PASS** | 0.923 (0.706, 1.139) | -0.0059 (-0.0385, +0.0238) | -1.74 | 47 / - | +0.0011 (-0.0013, +0.0035) |
| La Liga | over_0.5 | 195 | INSUFFICIENT | | | | | |
| La Liga | over_1.5 | 871 | **PASS** | 1.517 (0.96, 2.074) | +0.0312 (+0.0057, +0.0602) | -1.33 | 23 / - | +0.0045 (+0.0011, +0.0077) |
| La Liga | over_2.5 | 894 | **PASS** | 0.934 (0.674, 1.193) | +0.0128 (-0.0150, +0.0440) | -0.72 | 74 / -0.01 | +0.0005 (-0.0027, +0.0037) |
| La Liga | under_2.5 | 894 | **PASS** | 0.934 (0.674, 1.193) | -0.0128 (-0.0431, +0.0195) | -0.94 | 74 / -0.31 | +0.0005 (-0.0028, +0.0037) |
| La Liga | under_3.5 | 893 | **PASS** | 0.938 (0.674, 1.202) | +0.0073 (-0.0191, +0.0338) | -1.36 | 0 / - | +0.0003 (-0.0022, +0.0026) |
| La Liga | home_win | 893 | **PASS** | 1.029 (0.846, 1.211) | +0.0053 (-0.0236, +0.0336) | -1.68 | 259 / 0.16 | -0.0031 (-0.0076, +0.0017) |
| La Liga | away_win | 894 | **PASS** | 0.926 (0.744, 1.108) | +0.0049 (-0.0218, +0.0321) | -1.44 | 83 / -0.88 | +0.0001 (-0.0048, +0.0052) |
| La Liga | double_1x | 811 | **FAIL** | 0.914 (0.715, 1.114) | -0.0053 (-0.0356, +0.0239) | -1.76 | 235 / -2.12 ✗ | +0.0004 (-0.0050, +0.0062) |
| La Liga | double_x2 | 882 | **PASS** | 1.027 (0.843, 1.211) | -0.0056 (-0.0342, +0.0232) | -1.67 | 101 / 0.1 | -0.0032 (-0.0079, +0.0014) |
| La Liga | double_12 | 885 | **PASS** | 1.544 (1.021, 2.067) | +0.0092 (-0.0193, +0.0359) | -0.98 | 31 / - | -0.0027 (-0.0047, -0.0010) |
| Serie A | home_1up | 883 | **PASS** | 1.127 (0.92, 1.335) | -0.0300 (-0.0615, +0.0031) | -1.94 | 47 / - | -0.0012 (-0.0039, +0.0018) |
| Serie A | away_1up | 885 | **PASS** | 0.928 (0.736, 1.119) | +0.0035 (-0.0320, +0.0375) | -1.65 | 288 / -0.71 | -0.0004 (-0.0045, +0.0037) |
| Serie A | over_0.5 | 168 | INSUFFICIENT | | | | | |
| Serie A | over_1.5 | 884 | **PASS** | 1.22 (0.393, 2.048) | -0.0049 (-0.0324, +0.0240) | -2.07 | 86 / 0.93 | +0.0008 (-0.0020, +0.0037) |
| Serie A | over_2.5 | 885 | **PASS** | 0.963 (0.394, 1.532) | +0.0136 (-0.0194, +0.0448) | -1.38 | 0 / - | +0.0004 (-0.0018, +0.0026) |
| Serie A | under_2.5 | 885 | **PASS** | 0.963 (0.394, 1.532) | -0.0136 (-0.0468, +0.0206) | -2.32 | 40 / - | +0.0004 (-0.0017, +0.0026) |
| Serie A | under_3.5 | 885 | **PASS** | 1.335 (0.78, 1.89) | +0.0018 (-0.0270, +0.0298) | -1.59 | 81 / -0.86 | +0.0006 (-0.0018, +0.0035) |
| Serie A | home_win | 885 | **PASS** | 1.078 (0.899, 1.258) | +0.0049 (-0.0257, +0.0329) | -0.88 | 0 / - | -0.0031 (-0.0076, +0.0016) |
| Serie A | away_win | 885 | **PASS** | 1.045 (0.873, 1.218) | +0.0163 (-0.0123, +0.0464) | -0.48 | 216 / 1.28 | -0.0049 (-0.0099, -0.0002) |
| Serie A | double_1x | 807 | **PASS** | 0.991 (0.81, 1.172) | -0.0215 (-0.0522, +0.0079) | -2.47 | 187 / -1.48 | -0.0036 (-0.0094, +0.0024) |
| Serie A | double_x2 | 878 | **PASS** | 1.08 (0.898, 1.262) | -0.0049 (-0.0345, +0.0230) | -1.78 | 452 / -0.23 | -0.0027 (-0.0070, +0.0017) |
| Serie A | double_12 | 884 | **PASS** | 1.859 (0.983, 2.734) | +0.0205 (-0.0105, +0.0487) | -1.2 | 0 / - | +0.0026 (-0.0009, +0.0056) |
| Bundesliga | home_1up | 685 | **PASS** | 1.001 (0.752, 1.249) | -0.0377 (-0.0724, +0.0023) | -1.75 | 125 / -1.85 | +0.0029 (-0.0010, +0.0077) |
| Bundesliga | away_1up | 700 | **PASS** | 0.877 (0.642, 1.112) | +0.0026 (-0.0360, +0.0374) | -1.96 | 1 / - | +0.0013 (-0.0017, +0.0046) |
| Bundesliga | over_0.5 | 42 | INSUFFICIENT | | | | | |
| Bundesliga | over_1.5 | 641 | **PASS** | 0.851 (0.179, 1.522) | -0.0223 (-0.0532, +0.0073) | -2.14 | 30 / - | +0.0027 (-0.0006, +0.0062) |
| Bundesliga | over_2.5 | 704 | **PASS** | 1.356 (0.853, 1.859) | +0.0119 (-0.0244, +0.0476) | -0.89 | 27 / - | +0.0003 (-0.0025, +0.0030) |
| Bundesliga | under_2.5 | 704 | **PASS** | 1.356 (0.853, 1.859) | -0.0119 (-0.0482, +0.0227) | -0.88 | 0 / - | +0.0003 (-0.0025, +0.0030) |
| Bundesliga | under_3.5 | 704 | **PASS** | 1.386 (0.924, 1.848) | -0.0248 (-0.0577, +0.0102) | -1.45 | 0 / - | -0.0027 (-0.0070, +0.0020) |
| Bundesliga | home_win | 702 | **PASS** | 1.251 (1.003, 1.498) | -0.0258 (-0.0652, +0.0108) | -2.19 | 0 / - | +0.0009 (-0.0005, +0.0026) |
| Bundesliga | away_win | 704 | **PASS** | 0.998 (0.774, 1.221) | +0.0272 (-0.0072, +0.0636) | -0.97 | 0 / - | +0.0030 (-0.0006, +0.0065) |
| Bundesliga | double_1x | 653 | **PASS** | 0.998 (0.753, 1.244) | -0.0290 (-0.0673, +0.0059) | -1.65 | 60 / -1.7 | +0.0032 (-0.0002, +0.0066) |
| Bundesliga | double_x2 | 689 | **PASS** | 1.174 (0.935, 1.413) | +0.0226 (-0.0155, +0.0546) | -0.39 | 4 / - | -0.0003 (-0.0026, +0.0020) |
| Bundesliga | double_12 | 683 | **PASS** | 0.625 (-0.248, 1.499) | +0.0022 (-0.0263, +0.0329) | -1.0 | 0 / - | -0.0004 (-0.0034, +0.0026) |
| Ligue 1 | home_1up | 712 | **PASS** | 0.967 (0.742, 1.193) | -0.0226 (-0.0651, +0.0171) | -1.52 | 37 / - | -0.0025 (-0.0072, +0.0024) |
| Ligue 1 | away_1up | 717 | **FAIL** | 0.971 (0.709, 1.234) | -0.0492 (-0.0895, -0.0083) ✗ | -2.19 | 265 / -1.24 | +0.0046 (+0.0001, +0.0096) |
| Ligue 1 | over_0.5 | 44 | INSUFFICIENT | | | | | |
| Ligue 1 | over_1.5 | 706 | **PASS** | 0.77 (0.215, 1.326) | -0.0044 (-0.0429, +0.0308) | -1.08 | 0 / - | +0.0010 (-0.0006, +0.0028) |
| Ligue 1 | over_2.5 | 718 | **PASS** | 1.584 (0.95, 2.217) | -0.0090 (-0.0480, +0.0299) | -1.7 | 17 / - | +0.0023 (+0.0001, +0.0045) |
| Ligue 1 | under_2.5 | 718 | **PASS** | 1.584 (0.95, 2.217) | +0.0090 (-0.0285, +0.0454) | -1.56 | 10 / - | +0.0023 (+0.0000, +0.0046) |
| Ligue 1 | under_3.5 | 718 | **PASS** | 0.898 (0.433, 1.362) | -0.0158 (-0.0484, +0.0179) | -2.19 | 0 / - | +0.0008 (+0.0003, +0.0013) |
| Ligue 1 | home_win | 718 | **PASS** | 0.934 (0.735, 1.133) | +0.0336 (-0.0015, +0.0666) | -0.68 | 7 / - | +0.0020 (-0.0015, +0.0053) |
| Ligue 1 | away_win | 718 | **PASS** | 1.041 (0.815, 1.266) | -0.0136 (-0.0475, +0.0207) | -1.14 | 19 / - | +0.0006 (-0.0015, +0.0028) |
| Ligue 1 | double_1x | 678 | **PASS** | 1.082 (0.837, 1.326) | +0.0159 (-0.0198, +0.0481) | -1.79 | 0 / - | +0.0005 (-0.0017, +0.0027) |
| Ligue 1 | double_x2 | 708 | **PASS** | 0.924 (0.719, 1.128) | -0.0344 (-0.0705, +0.0002) | -1.89 | 44 / - | +0.0021 (-0.0010, +0.0051) |
| Ligue 1 | double_12 | 711 | **PASS** | 1.251 (0.369, 2.133) | +0.0204 (-0.0107, +0.0512) | -0.95 | 0 / - | +0.0008 (-0.0003, +0.0019) |

## Football-data-only leagues

Task-13 validation is retained unchanged; untested markets stay NOT_VALIDATED (blocked).

EREDIV: home_win=PASS, draw=NOT_VALIDATED, away_win=PASS, over_0.5=PASS, over_1.5=PASS, over_2.5=PASS, over_3.5=NOT_VALIDATED, under_2.5=NOT_VALIDATED, under_3.5=NOT_VALIDATED, btts_yes=NOT_VALIDATED, btts_no=NOT_VALIDATED, home_1up=NOT_VALIDATED, away_1up=NOT_VALIDATED, home_first=NOT_VALIDATED, away_first=NOT_VALIDATED, double_1x=PASS, double_x2=PASS, double_12=FAIL
JUPILER: home_win=PASS, draw=NOT_VALIDATED, away_win=PASS, over_0.5=PASS, over_1.5=PASS, over_2.5=PASS, over_3.5=NOT_VALIDATED, under_2.5=NOT_VALIDATED, under_3.5=NOT_VALIDATED, btts_yes=NOT_VALIDATED, btts_no=NOT_VALIDATED, home_1up=NOT_VALIDATED, away_1up=NOT_VALIDATED, home_first=NOT_VALIDATED, away_first=NOT_VALIDATED, double_1x=PASS, double_x2=PASS, double_12=PASS
PRIMEIRA: home_win=FAIL, draw=NOT_VALIDATED, away_win=PASS, over_0.5=PASS, over_1.5=PASS, over_2.5=PASS, over_3.5=NOT_VALIDATED, under_2.5=NOT_VALIDATED, under_3.5=NOT_VALIDATED, btts_yes=NOT_VALIDATED, btts_no=NOT_VALIDATED, home_1up=NOT_VALIDATED, away_1up=NOT_VALIDATED, home_first=NOT_VALIDATED, away_first=NOT_VALIDATED, double_1x=PASS, double_x2=PASS, double_12=PASS
SUPERLIG: home_win=PASS, draw=NOT_VALIDATED, away_win=PASS, over_0.5=PASS, over_1.5=PASS, over_2.5=PASS, over_3.5=NOT_VALIDATED, under_2.5=NOT_VALIDATED, under_3.5=NOT_VALIDATED, btts_yes=NOT_VALIDATED, btts_no=NOT_VALIDATED, home_1up=NOT_VALIDATED, away_1up=NOT_VALIDATED, home_first=NOT_VALIDATED, away_first=NOT_VALIDATED, double_1x=PASS, double_x2=PASS, double_12=PASS
