# Zippto Night Owl

Do Zippto's midnight-to-4 AM orders make or lose money? India AI Open Round 2, Data Analyst (Build).

## Run it

1. Put the dataset zip from the challenge page in `data/raw/`, named `1797833337810-zippto_night_owl_v1.1.zip`. The raw data is not in this repo.
2. `pip install -r requirements.txt`
3. `python build.py` rebuilds everything in `data/clean/`
4. `python -m pytest -q` checks the results

## Data quality

The cleaning is in [sql/01_clean.sql](sql/01_clean.sql). It turns 340,249 raw rows into 316,981 delivered orders, one row each, in `data/clean/orders.parquet`. The table below is `data/clean/data_quality.csv`.

| Step | Issue | Fix | Rows affected | Rows before | Rows after |
|---|---|---|---|---|---|
| 1 | UTC timestamps mixed with IST | Add 5:30 to stamps ending in Z | 102,224 | 340,249 | 340,249 |
| 2 | City spelled 13 ways | Map to the 4 city names | 102,359 | 340,249 | 340,249 |
| 3 | Duplicate rows | Keep one row per order_id and status | 3,702 | 340,249 | 336,547 |
| 4 | Test orders | Drop rows flagged is_test | 900 | 336,547 | 335,647 |
| 5 | Cancelled orders | Drop status CANCELLED | 8,661 | 335,647 | 326,986 |
| 6 | Refunds as negative rows | Remove -R from the id and add the amount to its order | 10,005 | 326,986 | 316,981 |
| 7 | Refund dated in the other day/night period | Count the refund under the order time | 4,303 | 316,981 | 316,981 |

- **Time and city come first.** Copies of an order can differ in both, so some duplicates only match once both are fixed.
- **The UTC shift decides what counts as night.** Night is 00:00 to 04:00 IST, so an order stamped 18:32 UTC was really placed at 00:02 IST.
- **A refund belongs to its order.** It counts in the period when the order was placed, not when the refund was issued.
- **Each removed row is counted once.** Rows affected are counted after the earlier steps, so a test order that was also a duplicate appears only in step 3.
