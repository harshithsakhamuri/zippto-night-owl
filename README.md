# Zippto Night Owl

Do Zippto's midnight-to-4 AM orders make or lose money? India AI Open Round 2, Data Analyst (Build).

**They lose money: Rs 21.52 per order since launch, while a day order makes Rs 97.17.**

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

## Margins

[sql/02_margins.sql](sql/02_margins.sql) works out the margin of every order since launch (28 September 2026). The averages are in `data/clean/margins.csv`.

| Rs per order | Night | Day |
|---|---|---|
| GMV | 475.08 | 575.30 |
| Discount | 10.84 | 11.73 |
| Delivery fee | 11.58 | 15.00 |
| **Net revenue**: 22% of (GMV - discount) + delivery fee | 113.71 | 138.99 |
| Rider cost | 58.00 | 34.81 |
| Packaging | 7.00 | 7.00 |
| **Margin before night store cost** | 48.71 | 97.17 |
| Night store cost | 70.23 | 0.00 |
| **Contribution margin** | **-21.52** | **97.17** |

Contribution margin per order by hour band (IST) and city, in Rs:

| Hour band | Bengaluru | Mumbai | Gurugram | Hyderabad | All |
|---|---|---|---|---|---|
| 00:00-02:00 | -1.94 | -9.30 | -50.99 | -52.46 | -21.49 |
| 02:00-04:00 | -1.34 | -9.70 | -49.84 | -51.35 | -21.60 |
| **Night** | **-1.77** | **-9.41** | **-50.65** | **-52.14** | **-21.52** |
| 04:00-12:00 | 97.70 | 97.62 | 98.12 | 96.94 | 97.61 |
| 12:00-17:00 | 99.50 | 98.39 | 99.33 | 98.11 | 98.88 |
| 17:00-22:00 | 96.97 | 97.74 | 98.04 | 97.99 | 97.58 |
| 22:00-24:00 | 88.85 | 90.41 | 90.26 | 91.37 | 90.02 |
| **Day** | **96.98** | **97.14** | **97.63** | **97.14** | **97.17** |

- **Night orders pay for themselves but not for the store.** Each one makes Rs 48.71 before the night store cost, which is Rs 70.23 per order.
- **Order volume separates the cities.** Before the store cost, a night order makes Rs 47.68 to Rs 49.65 in every city. A night store costs Rs 2,300 a night everywhere: Rs 51.16 per order in Bengaluru, but Rs 101.80 in Hyderabad, which gets about half as many night orders.
- **No store cost is left out.** All 16 night stores had orders on all 56 nights, so sharing each Rs 2,300 over that night's orders covers the full cost.
- **This table cannot rank the night hours.** Every order of a store-night carries the same share, whether it came in a busy hour or a quiet one.
- **Refunds make both worse.** The cost sheet leaves them out. Taking back the 22% earned on refunded goods gives Rs -24.36 at night and Rs 94.88 by day. Goods that cannot be resold would cost more.

## The 12 answers

The queries are in [sql/03_answers.sql](sql/03_answers.sql). `data/clean/answers.csv` holds each question in full with its answer and its query. Money is in Rs, and questions 2 to 9 and 12 cover orders since launch.

| # | Question | Answer |
|---|---|---|
| 1 | Delivered orders after cleaning, all 16 weeks | 316,981 |
| 2 | Net GMV by city, ranked | Bengaluru 32,123,772; Mumbai 29,164,027; Gurugram 17,017,373; Hyderabad 16,815,853 |
| 3 | Share of orders that are night orders | 16.89% |
| 4 | Average order value | Night 475.08, day 575.30 |
| 5 | On-time orders | Night 80.31%, day 66.58% |
| 6 | Contribution margin per order | Night -21.52, day 97.17 |
| 7 | City with the most negative margin per night order | Hyderabad, -52.14 |
| 8 | Night customers who placed 2 or more night orders | 85.72% |
| 9 | Refunded GMV as a share of GMV | Night 2.72%, day 1.81% |
| 10 | Duplicate order rows removed | 3,702 |
| 11 | Raw rows stamped in UTC | 102,224 |
| 12 | Night orders per assigned user | Free delivery 0.7467, control 0.6501, lift 14.85% |

On-time looks better at night because the promise is longer, 15 minutes against 10 by day. It does not mean night deliveries are faster.
