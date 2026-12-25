# Week 2 Final Test Comparison (Frozen Models)

- **Primary model (chosen on validation):** `xgboost` (v1.0)
- **Ensemble weights (chosen on validation):** `0.3` GRU + `0.7` XGBoost
- **Test set size:** `4500` borrowers (`996` defaults, `22.13%`)

## Test Set Comparison Table
| Cutoff | Model | All PR-AUC | All Recall@10% | All Brier | NYL PR-AUC | NYL Recall@10% | NYL Brier |
| --- | --- | --- | --- | --- | --- | --- | --- |
| June | logistic_regression | 0.3911 | 0.2319 | 0.1597 | 0.2019 | 0.1041 | 0.1439 |
| June | xgboost | 0.4198 | 0.2390 | 0.1559 | 0.2488 | 0.1669 | 0.1405 |
| June | gru | 0.4152 | 0.2450 | 0.1561 | 0.2339 | 0.1562 | 0.1412 |
| June | ensemble | 0.4220 | 0.2400 | 0.1553 | 0.2497 | 0.1685 | 0.1403 |
| **July** (headline) | logistic_regression | 0.4155 | 0.2460 | 0.1569 | 0.1950 | 0.1311 | 0.1352 |
| **July** (headline) | xgboost | 0.4338 | 0.2500 | 0.1536 | 0.2339 | 0.1661 | 0.1324 |
| **July** (headline) | gru | 0.4342 | 0.2570 | 0.1530 | 0.2268 | 0.1731 | 0.1322 |
| **July** (headline) | ensemble | 0.4393 | 0.2490 | 0.1528 | 0.2346 | 0.1713 | 0.1320 |
| **August** (headline) | logistic_regression | 0.4389 | 0.2641 | 0.1532 | 0.1845 | 0.1212 | 0.1255 |
| **August** (headline) | xgboost | 0.4715 | 0.2751 | 0.1470 | 0.2373 | 0.1919 | 0.1212 |
| **August** (headline) | gru | 0.4639 | 0.2631 | 0.1486 | 0.2198 | 0.1758 | 0.1222 |
| **August** (headline) | ensemble | 0.4783 | 0.2721 | 0.1466 | 0.2349 | 0.1960 | 0.1211 |

## GRU 3-Seed Spread (Validation)
| Cutoff | PR-AUC (mean ± std) | Recall@10% (mean ± std) |
| --- | --- | --- |
| June | 0.4472 ± 0.0020 | 0.2626 ± 0.0009 |
| July | 0.4710 ± 0.0016 | 0.2697 ± 0.0013 |
| August | 0.4984 ± 0.0018 | 0.2811 ± 0.0005 |

## Group Error-Rate Check (August Primary Model, Top-10% Alert Threshold, Test Set)
### sex
| Group | N | Default Rate | Alert Rate | FPR | FNR | Brier |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 1766 | 0.2537 | 0.1076 | 0.0569 | 0.7433 | 0.1678 |
| 2 | 2734 | 0.2004 | 0.0951 | 0.0462 | 0.7099 | 0.1335 |

### age_group
| Group | N | Default Rate | Alert Rate | FPR | FNR | Brier |
| --- | --- | --- | --- | --- | --- | --- |
| <30 | 1414 | 0.2221 | 0.1174 | 0.0645 | 0.6975 | 0.1457 |
| 30-44 | 2275 | 0.2075 | 0.0857 | 0.0433 | 0.7521 | 0.1421 |
| 45+ | 811 | 0.2589 | 0.1097 | 0.0449 | 0.7048 | 0.1628 |

### education
| Group | N | Default Rate | Alert Rate | FPR | FNR | Brier |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 1580 | 0.2025 | 0.0690 | 0.0302 | 0.7781 | 0.1365 |
| 2 | 2086 | 0.2287 | 0.1179 | 0.0622 | 0.6939 | 0.1491 |
| 3 | 766 | 0.2572 | 0.1240 | 0.0668 | 0.7107 | 0.1714 |
| 4 | 20 | 0.0500 | 0.0000 | 0.0000 | 1.0000 | 0.0638 |
| 5 | 40 | 0.0250 | 0.0000 | 0.0000 | 1.0000 | 0.0494 |
| 6 | 8 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0207 |

### marriage
| Group | N | Default Rate | Alert Rate | FPR | FNR | Brier |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | 8 | 0.0000 | 0.2500 | 0.2500 | 0.0000 | 0.1529 |
| 1 | 2063 | 0.2414 | 0.1037 | 0.0473 | 0.7189 | 0.1550 |
| 2 | 2383 | 0.2052 | 0.0961 | 0.0523 | 0.7342 | 0.1406 |
| 3 | 46 | 0.1957 | 0.1087 | 0.0270 | 0.5556 | 0.1199 |
