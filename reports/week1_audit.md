# Week 1 Data Audit

- **Rows:** 30000 | **Columns:** 25 | **Unique IDs:** 30000
- **Missing values:** 0 | **LIMIT_BAL <= 0:** 0
- **Default rate:** 22.1200% (6636 defaults / 23364 non-defaults)

## Chronological Month Mapping Verified
| Month | Status | Bill | Payment | Zero Bills | Negative Bills | Pay == Prev Bill | Pay == Same Bill |
| --- | --- | --- | --- | --- | --- | --- | --- |
| April | `PAY_6` | `BILL_AMT6` | `PAY_AMT6` | 4020 | 688 | - | - |
| May | `PAY_5` | `BILL_AMT5` | `PAY_AMT5` | 3506 | 655 | 4616 | 582 |
| June | `PAY_4` | `BILL_AMT4` | `PAY_AMT4` | 3195 | 675 | 4361 | 648 |
| July | `PAY_3` | `BILL_AMT3` | `PAY_AMT3` | 2870 | 655 | 4083 | 644 |
| August | `PAY_2` | `BILL_AMT2` | `PAY_AMT2` | 2506 | 669 | 4087 | 636 |
| September | `PAY_0` | `BILL_AMT1` | `PAY_AMT1` | 2008 | 590 | 4066 | 671 |

Notice how `PAY_AMT_t` matches `BILL_AMT_(t-1)` thousands of times per month (e.g., ID 1 has July bill=689 and August payment=689), confirming payment in month `t` pays the previous month's bill.

## Undocumented Codes
- **PAY codes observed:** `[-2, -1, 0, 1, 2, 3, 4, 5, 6, 7, 8]`
- **`-2`**: No consumption / inactive account for that billing cycle.
- **`0`**: Revolving credit / paid at least minimum due, not delinquent.
- **`EDUCATION` counts:** `{0: 14, 1: 10585, 2: 14030, 3: 4917, 4: 123, 5: 280, 6: 51}` (0, 5, 6 are undocumented/unknown).
- **`MARRIAGE` counts:** `{0: 54, 1: 13659, 2: 15964, 3: 323}` (0 is undocumented/unknown).

## Hand-Checked Borrowers (IDs 1, 2, 3)
### Borrower ID 1 (LIMIT_BAL=20000, default=1)
| Month | Status | Bill | Payment |
| --- | --- | --- | --- |
| April | -2 | 0 | 0 |
| May | -2 | 0 | 0 |
| June | -1 | 0 | 0 |
| July | -1 | 689 | 0 |
| August | 2 | 3102 | 689 |
| September | 2 | 3913 | 0 |

### Borrower ID 2 (LIMIT_BAL=120000, default=1)
| Month | Status | Bill | Payment |
| --- | --- | --- | --- |
| April | 2 | 3261 | 2000 |
| May | 0 | 3455 | 0 |
| June | 0 | 3272 | 1000 |
| July | 0 | 2682 | 1000 |
| August | 2 | 1725 | 1000 |
| September | -1 | 2682 | 0 |

### Borrower ID 3 (LIMIT_BAL=90000, default=0)
| Month | Status | Bill | Payment |
| --- | --- | --- | --- |
| April | 0 | 15549 | 5000 |
| May | 0 | 14948 | 1000 |
| June | 0 | 14331 | 1000 |
| July | 0 | 13559 | 1000 |
| August | 0 | 14027 | 1500 |
| September | 0 | 29239 | 1518 |
