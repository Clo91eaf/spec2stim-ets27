# Round outcomes and per-property formal status (main runs 1-3)

## Spec2Stim: 56 rounds

| Round outcome | Rounds | Share | Where (design, run#round) |
|---|---|---|---|
| normal | 50 | 89.3% |  |
| type error (compiler) | 2 | 3.6% | mips_cpu r2#2, mips_cpu r3#1 |
| declaration clash (compiler) | 1 | 1.8% | fetch_tag r1#2 |
| solver timeout | 1 | 1.8% | mips_cpu r2#3 |
| no transaction | 1 | 1.8% | sdram_controller r2#1 |
| elaboration (bounds check) | 1 | 1.8% | weight_bank r2#1 |

Per-property outcomes (21608 properties):

| Status | Properties | Share |
|---|---|---|
| covered | 20286 | 93.88% |
| covered (0 transactions) | 7 | 0.03% |
| unknown (timeout) | 1198 | 5.54% |
| unreachable | 117 | 0.54% |

## Direct SVA: 160 rounds

| Round outcome | Rounds | Share | Where (design, run#round) |
|---|---|---|---|
| normal | 131 | 81.9% |  |
| solver timeout | 9 | 5.6% | mips_cpu r1#10, mips_cpu r1#19, stride_detector r1#8, stride_detector r3#2, stride_detector r3#3, weight_bank r3#1, weight_bank r3#3, weight_bank r3#4, weight_bank r3#6 |
| parse/elaboration (JasperGold) | 7 | 4.4% | mips_cpu r1#2, mips_cpu r1#4, mips_cpu r1#6, mips_cpu r1#7, mips_cpu r1#18, stride_detector r1#3, async_fifo r3#2 |
| initialisation pre-check | 4 | 2.5% | mips_cpu r1#12, mips_cpu r1#17, fetch_tag r3#21, stride_detector r3#13 |
| vacuous | 4 | 2.5% | stride_detector r1#6, stride_detector r1#9, weight_bank r1#2, stride_detector r3#27 |
| undetermined | 4 | 2.5% | weight_bank r1#1, weight_bank r3#2, weight_bank r3#5, weight_bank r3#7 |
| output format | 1 | 0.6% | stride_detector r3#16 |

Per-property outcomes (59020 properties):

| Status | Properties | Share |
|---|---|---|
| covered | 50929 | 86.29% |
| covered (vacuous) | 3426 | 5.80% |
| undetermined | 1241 | 2.10% |
| unknown (timeout) | 3076 | 5.21% |
| unreachable | 348 | 0.59% |

