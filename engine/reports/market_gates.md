# League x market gates

Rules pre-registered in PROJECT.md (task 1) before any result was computed. Test seasons 2024/25+
plus every settled live published prediction (monthly re-check).
FAIL = removed from that league's slip legs; INSUFFICIENT = fewer than 300 legs (kept, flagged).

| League | Market | n | Status | Slope (95% CI) | Level gap (95% CI) | lowest bin z | Lifted legs / z | Log loss vs bookmaker (95% CI) |
|---|---|---:|---|---|---|---:|---|---|
| Premier League | home_1up | 930 | **PASS** | 1.251 (1.006, 1.497) | -0.0020 (-0.0326, +0.0273) | -1.67 | 143 / 0.3 | -0.0006 (-0.0042, +0.0030) |
| Premier League | away_1up | 938 | **PASS** | 1.102 (0.859, 1.344) | +0.0038 (-0.0244, +0.0334) | -0.65 | 150 / -0.4 | -0.0010 (-0.0045, +0.0027) |
| Premier League | over_0.5 | 110 | INSUFFICIENT | | | | | |
| Premier League | over_1.5 | 924 | **PASS** | 0.653 (-0.022, 1.329) | +0.0011 (-0.0272, +0.0270) | -2.08 | 18 / - | +0.0010 (-0.0010, +0.0029) |
| Premier League | over_2.5 | 939 | **FAIL** | 0.684 (0.227, 1.141) | -0.0207 (-0.0520, +0.0106) | -1.67 | 87 / -2.8 ✗ | +0.0019 (-0.0007, +0.0045) |
| Premier League | under_2.5 | 939 | **PASS** | 0.684 (0.227, 1.141) | +0.0207 (-0.0105, +0.0521) | -1.15 | 34 / - | +0.0019 (-0.0006, +0.0046) |
| Premier League | under_3.5 | 939 | **PASS** | 0.474 (0.003, 0.945) | +0.0355 (+0.0037, +0.0637) | -1.22 | 27 / - | +0.0017 (-0.0005, +0.0040) |
| Premier League | home_win | 939 | **PASS** | 1.108 (0.904, 1.311) | -0.0208 (-0.0505, +0.0124) | -1.71 | 74 / -0.77 | -0.0009 (-0.0044, +0.0026) |
| Premier League | away_win | 939 | **PASS** | 1.018 (0.814, 1.222) | -0.0013 (-0.0307, +0.0291) | -1.23 | 88 / -0.13 | -0.0027 (-0.0060, +0.0008) |
| Premier League | double_1x | 880 | **PASS** | 1.002 (0.783, 1.222) | +0.0004 (-0.0280, +0.0298) | -1.25 | 96 / 0.86 | -0.0030 (-0.0066, +0.0009) |
| Premier League | double_x2 | 930 | **PASS** | 1.094 (0.889, 1.3) | +0.0202 (-0.0110, +0.0529) | -1.21 | 114 / -0.11 | -0.0008 (-0.0045, +0.0028) |
| Premier League | double_12 | 932 | **PASS** | 0.791 (0.058, 1.524) | -0.0241 (-0.0525, +0.0029) | -2.64 | 1 / - | -0.0010 (-0.0029, +0.0009) |
| La Liga | home_1up | 914 | **PASS** | 1.03 (0.816, 1.244) | +0.0039 (-0.0266, +0.0346) | -0.7 | 124 / 0.32 | -0.0012 (-0.0045, +0.0021) |
| La Liga | away_1up | 926 | **PASS** | 0.933 (0.72, 1.146) | -0.0075 (-0.0378, +0.0235) | -1.87 | 47 / - | +0.0010 (-0.0012, +0.0033) |
| La Liga | over_0.5 | 228 | INSUFFICIENT | | | | | |
| La Liga | over_1.5 | 904 | **PASS** | 1.607 (1.063, 2.152) | +0.0354 (+0.0107, +0.0606) | -1.54 | 23 / - | +0.0046 (+0.0014, +0.0078) |
| La Liga | over_2.5 | 927 | **PASS** | 0.966 (0.712, 1.221) | +0.0141 (-0.0149, +0.0445) | -0.25 | 81 / 0.37 | +0.0001 (-0.0029, +0.0029) |
| La Liga | under_2.5 | 927 | **PASS** | 0.966 (0.712, 1.221) | -0.0141 (-0.0421, +0.0144) | -1.0 | 76 / -0.32 | +0.0001 (-0.0030, +0.0030) |
| La Liga | under_3.5 | 926 | **PASS** | 0.951 (0.695, 1.206) | +0.0051 (-0.0225, +0.0312) | -2.02 | 2 / - | -0.0001 (-0.0023, +0.0024) |
| La Liga | home_win | 926 | **PASS** | 1.059 (0.878, 1.24) | +0.0044 (-0.0228, +0.0334) | -1.15 | 266 / 0.34 | -0.0038 (-0.0086, +0.0009) |
| La Liga | away_win | 927 | **PASS** | 0.944 (0.765, 1.124) | +0.0048 (-0.0215, +0.0328) | -1.14 | 86 / -0.91 | +0.0001 (-0.0044, +0.0056) |
| La Liga | double_1x | 844 | **FAIL** | 0.936 (0.741, 1.132) | -0.0051 (-0.0335, +0.0241) | -1.64 | 241 / -2.08 ✗ | +0.0004 (-0.0045, +0.0061) |
| La Liga | double_x2 | 915 | **PASS** | 1.058 (0.875, 1.241) | -0.0046 (-0.0327, +0.0251) | -1.77 | 104 / 0.36 | -0.0039 (-0.0087, +0.0006) |
| La Liga | double_12 | 918 | **PASS** | 1.521 (1.017, 2.026) | +0.0080 (-0.0200, +0.0338) | -0.88 | 34 / - | -0.0029 (-0.0047, -0.0011) |
| Serie A | home_1up | 913 | **PASS** | 1.093 (0.891, 1.296) | -0.0285 (-0.0606, +0.0043) | -1.88 | 47 / - | -0.0013 (-0.0041, +0.0018) |
| Serie A | away_1up | 915 | **PASS** | 0.876 (0.691, 1.062) | +0.0076 (-0.0244, +0.0404) | -1.58 | 294 / -0.89 | -0.0000 (-0.0043, +0.0041) |
| Serie A | over_0.5 | 198 | INSUFFICIENT | | | | | |
| Serie A | over_1.5 | 914 | **PASS** | 1.303 (0.511, 2.095) | -0.0052 (-0.0360, +0.0219) | -1.4 | 86 / 0.93 | +0.0004 (-0.0024, +0.0033) |
| Serie A | over_2.5 | 915 | **PASS** | 1.089 (0.543, 1.636) | +0.0160 (-0.0176, +0.0472) | -2.11 | 0 / - | +0.0005 (-0.0018, +0.0025) |
| Serie A | under_2.5 | 915 | **PASS** | 1.089 (0.543, 1.636) | -0.0160 (-0.0485, +0.0134) | -2.23 | 50 / 0.31 | +0.0005 (-0.0019, +0.0025) |
| Serie A | under_3.5 | 915 | **PASS** | 1.433 (0.905, 1.96) | -0.0007 (-0.0319, +0.0277) | -1.56 | 89 / -1.03 | +0.0009 (-0.0019, +0.0038) |
| Serie A | home_win | 915 | **PASS** | 1.044 (0.869, 1.218) | +0.0041 (-0.0232, +0.0310) | -0.88 | 0 / - | -0.0031 (-0.0079, +0.0018) |
| Serie A | away_win | 915 | **PASS** | 1.007 (0.839, 1.174) | +0.0157 (-0.0165, +0.0451) | -0.71 | 223 / 1.11 | -0.0040 (-0.0091, +0.0013) |
| Serie A | double_1x | 837 | **FAIL** | 0.951 (0.775, 1.126) | -0.0207 (-0.0505, +0.0099) | -3.1 ✗ | 189 / -1.25 | -0.0028 (-0.0084, +0.0037) |
| Serie A | double_x2 | 908 | **PASS** | 1.045 (0.868, 1.222) | -0.0040 (-0.0320, +0.0232) | -1.68 | 459 / -0.28 | -0.0028 (-0.0072, +0.0021) |
| Serie A | double_12 | 914 | **PASS** | 1.738 (0.896, 2.581) | +0.0194 (-0.0092, +0.0485) | -0.97 | 0 / - | +0.0025 (-0.0007, +0.0055) |
| Bundesliga | home_1up | 712 | **PASS** | 1.015 (0.77, 1.261) | -0.0341 (-0.0697, +0.0045) | -1.74 | 128 / -1.61 | +0.0027 (-0.0014, +0.0067) |
| Bundesliga | away_1up | 727 | **PASS** | 0.861 (0.631, 1.091) | +0.0003 (-0.0378, +0.0390) | -1.73 | 2 / - | +0.0015 (-0.0012, +0.0046) |
| Bundesliga | over_0.5 | 69 | INSUFFICIENT | | | | | |
| Bundesliga | over_1.5 | 668 | **PASS** | 0.842 (0.191, 1.492) | -0.0191 (-0.0496, +0.0119) | -2.25 | 30 / - | +0.0026 (-0.0006, +0.0060) |
| Bundesliga | over_2.5 | 731 | **PASS** | 1.266 (0.782, 1.751) | +0.0139 (-0.0242, +0.0480) | -0.6 | 27 / - | +0.0006 (-0.0020, +0.0036) |
| Bundesliga | under_2.5 | 731 | **PASS** | 1.266 (0.782, 1.751) | -0.0139 (-0.0476, +0.0225) | -1.3 | 1 / - | +0.0006 (-0.0021, +0.0033) |
| Bundesliga | under_3.5 | 731 | **PASS** | 1.333 (0.887, 1.779) | -0.0257 (-0.0587, +0.0071) | -1.42 | 1 / - | -0.0023 (-0.0064, +0.0019) |
| Bundesliga | home_win | 729 | **PASS** | 1.251 (1.008, 1.493) | -0.0216 (-0.0551, +0.0125) | -2.19 | 3 / - | +0.0007 (-0.0010, +0.0024) |
| Bundesliga | away_win | 731 | **PASS** | 1.007 (0.786, 1.228) | +0.0259 (-0.0065, +0.0575) | -1.07 | 1 / - | +0.0028 (-0.0006, +0.0063) |
| Bundesliga | double_1x | 680 | **PASS** | 1.01 (0.768, 1.252) | -0.0275 (-0.0622, +0.0064) | -1.56 | 62 / -1.45 | +0.0030 (-0.0001, +0.0065) |
| Bundesliga | double_x2 | 716 | **PASS** | 1.176 (0.941, 1.411) | +0.0185 (-0.0153, +0.0523) | -0.33 | 6 / - | -0.0005 (-0.0027, +0.0016) |
| Bundesliga | double_12 | 710 | **PASS** | 0.735 (-0.127, 1.597) | +0.0052 (-0.0258, +0.0364) | -0.97 | 0 / - | -0.0001 (-0.0032, +0.0027) |
| Ligue 1 | home_1up | 730 | **PASS** | 0.943 (0.722, 1.164) | -0.0259 (-0.0653, +0.0156) | -1.64 | 37 / - | -0.0026 (-0.0070, +0.0026) |
| Ligue 1 | away_1up | 735 | **FAIL** | 0.94 (0.683, 1.198) | -0.0450 (-0.0846, -0.0054) ✗ | -2.29 | 266 / -1.28 | +0.0041 (-0.0010, +0.0089) |
| Ligue 1 | over_0.5 | 62 | INSUFFICIENT | | | | | |
| Ligue 1 | over_1.5 | 724 | **PASS** | 0.686 (0.143, 1.229) | -0.0062 (-0.0424, +0.0282) | -0.98 | 0 / - | +0.0012 (-0.0003, +0.0028) |
| Ligue 1 | over_2.5 | 736 | **PASS** | 1.522 (0.904, 2.141) | -0.0145 (-0.0505, +0.0202) | -1.88 | 18 / - | +0.0022 (+0.0000, +0.0043) |
| Ligue 1 | under_2.5 | 736 | **PASS** | 1.522 (0.904, 2.141) | +0.0145 (-0.0244, +0.0516) | -2.06 | 10 / - | +0.0022 (-0.0000, +0.0042) |
| Ligue 1 | under_3.5 | 736 | **PASS** | 0.875 (0.415, 1.335) | -0.0096 (-0.0461, +0.0252) | -2.0 | 0 / - | +0.0007 (+0.0002, +0.0013) |
| Ligue 1 | home_win | 736 | **PASS** | 0.913 (0.718, 1.108) | +0.0326 (-0.0031, +0.0691) | -0.72 | 7 / - | +0.0020 (-0.0015, +0.0050) |
| Ligue 1 | away_win | 736 | **PASS** | 1.021 (0.8, 1.243) | -0.0113 (-0.0438, +0.0183) | -1.09 | 19 / - | +0.0005 (-0.0016, +0.0027) |
| Ligue 1 | double_1x | 696 | **PASS** | 1.057 (0.818, 1.296) | +0.0134 (-0.0230, +0.0464) | -1.89 | 0 / - | +0.0004 (-0.0016, +0.0024) |
| Ligue 1 | double_x2 | 726 | **FAIL** | 0.902 (0.701, 1.103) | -0.0333 (-0.0679, -0.0002) ✗ | -2.08 | 44 / - | +0.0021 (-0.0009, +0.0051) |
| Ligue 1 | double_12 | 729 | **PASS** | 1.172 (0.311, 2.034) | +0.0217 (-0.0092, +0.0527) | -0.79 | 0 / - | +0.0009 (-0.0002, +0.0019) |

## Football-data-only leagues

Task-13 validation is retained unchanged; untested markets stay NOT_VALIDATED (blocked).

EREDIV: home_win=PASS, draw=NOT_VALIDATED, away_win=PASS, over_0.5=PASS, over_1.5=PASS, over_2.5=PASS, over_3.5=NOT_VALIDATED, under_2.5=NOT_VALIDATED, under_3.5=NOT_VALIDATED, btts_yes=NOT_VALIDATED, btts_no=NOT_VALIDATED, home_1up=NOT_VALIDATED, away_1up=NOT_VALIDATED, home_first=NOT_VALIDATED, away_first=NOT_VALIDATED, double_1x=PASS, double_x2=PASS, double_12=FAIL
JUPILER: home_win=PASS, draw=NOT_VALIDATED, away_win=PASS, over_0.5=PASS, over_1.5=PASS, over_2.5=PASS, over_3.5=NOT_VALIDATED, under_2.5=NOT_VALIDATED, under_3.5=NOT_VALIDATED, btts_yes=NOT_VALIDATED, btts_no=NOT_VALIDATED, home_1up=NOT_VALIDATED, away_1up=NOT_VALIDATED, home_first=NOT_VALIDATED, away_first=NOT_VALIDATED, double_1x=PASS, double_x2=PASS, double_12=PASS
PRIMEIRA: home_win=FAIL, draw=NOT_VALIDATED, away_win=PASS, over_0.5=PASS, over_1.5=PASS, over_2.5=PASS, over_3.5=NOT_VALIDATED, under_2.5=NOT_VALIDATED, under_3.5=NOT_VALIDATED, btts_yes=NOT_VALIDATED, btts_no=NOT_VALIDATED, home_1up=NOT_VALIDATED, away_1up=NOT_VALIDATED, home_first=NOT_VALIDATED, away_first=NOT_VALIDATED, double_1x=PASS, double_x2=PASS, double_12=PASS
SUPERLIG: home_win=PASS, draw=NOT_VALIDATED, away_win=PASS, over_0.5=PASS, over_1.5=PASS, over_2.5=PASS, over_3.5=NOT_VALIDATED, under_2.5=NOT_VALIDATED, under_3.5=NOT_VALIDATED, btts_yes=NOT_VALIDATED, btts_no=NOT_VALIDATED, home_1up=NOT_VALIDATED, away_1up=NOT_VALIDATED, home_first=NOT_VALIDATED, away_first=NOT_VALIDATED, double_1x=PASS, double_x2=PASS, double_12=PASS
