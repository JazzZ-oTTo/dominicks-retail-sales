# Current verified results

Release: `jw10014-20261213-v1`. Values below come from the current result files. Sales are nominal USD over all observed weeks, not annual chain revenue.

## Category totals

| Category | Rows | Stores | UPCs | Weeks | Selling units | Nominal USD |
| --- | --- | --- | --- | --- | --- | --- |
| coo | 13179322 | 93 | 1126 | 388 | 62256181 | 123828335.1216156641 |
| sdr | 17476933 | 93 | 1720 | 390 | 297652512 | 483049971.4687104013 |

## Common observed store-week support

| Category | Store-week pairs | Units | Nominal USD |
| --- | --- | --- | --- |
| sdr | 31680 | 290141780 | 470967092.1403770676 |
| coo | 31680 | 60656970 | 120879680.5216156641 |

## Metadata quality

| Category | Unmatched rows | Matched rows with missing description |
| --- | --- | --- |
| sdr | 0 | 0 |
| coo | 0 | 124 |

## Top five UPCs by sales in each category

### sdr

| UPC | Description | Size | Units | Nominal USD |
| --- | --- | --- | --- | --- |
| 420 | PEPSI COLA CANS | 24/12O | 4009463 | 24375228.5300000000 |
| 450 | COKE CLASSIC CANS | 24/12O | 2561707 | 15465534.2800000000 |
| 1200000017 | PEPSI COLA CANS | 24/12O | 2162892 | 12543180.5000000000 |
| 1200000230 | PEPSI COLA N/R | 2 LT | 10042521 | 11422991.1099999997 |
| 451 | DIET COKE CANS | 24/12O | 1701468 | 10399993.8800000000 |

### coo

| UPC | Description | Size | Units | Nominal USD |
| --- | --- | --- | --- | --- |
| 4400000551 | NABISCO CHIPS AHOY | 18 OZ | 3015123 | 7249209.0000000000 |
| 4400000720 | NABISCO OREO SANDWIC | 20 OZ | 2835229 | 7073525.6966666668 |
| 4400000516 | NABISCO  OREO CRM SA | 16 OZ | 1134831 | 2818613.2900000000 |
| 4400000527 | NABISCO FIG NEWTONS | 16 OZ | 805335 | 2098373.3300000000 |
| 1470001110 | SALERNO BUTTER COOKI | 16 OZ | 841943 | 1952570.4900000000 |

## Paired price comparisons

| Category | Eligible store-UPC groups | Low-price mean units | High-price mean units |
| --- | --- | --- | --- |
| sdr | 45216 | 37.06190417067285 | 9.751505078607531 |
| coo | 25865 | 10.225487821838998 | 4.8134675216948715 |

## Paired promotion comparisons

| Category | Code | Paired groups | Coded-week mean units | Paired blank-week mean units |
| --- | --- | --- | --- | --- |
| coo | B | 59820 | 8.85086201555726 | 3.198358011602074 |
| coo | C | 1913 | 66.63639135737934 | 7.979321455392143 |
| coo | S | 28128 | 20.657253831986043 | 4.435522157599659 |
| sdr | B | 84243 | 29.234013304789908 | 8.014048654044641 |
| sdr | C | 11508 | 61.2337198364424 | 12.809746793175888 |
| sdr | S | 79622 | 31.043385798806387 | 8.473989931020801 |

Blank SALE means unknown promotion reporting status. Pairing aligns store and UPC identity, not seasonality or demand. These are descriptive associations.

## Execution

Full pipeline: `application_1788279331828_16644`, 584.0477616786957 seconds after Spark initialization. All 11 audited YARN applications succeeded.

| Executors | Three query trials (s) | Median (s) |
| --- | --- | --- |
| 1 | 543.602642, 478.454604, 544.618591 | 543.602642 |
| 2 | 267.734683, 261.841971, 290.390460 | 267.734683 |
| 4 | 169.404690, 153.630109, 153.291153 | 153.630109 |

Each trial is a fresh application over the raw CSV workload. Do not label these timings as a curated-only query or a complete end-to-end pipeline time. OS/HDFS cache state and shared-cluster contention were not controlled.
