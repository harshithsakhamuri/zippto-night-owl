# Zippto Night Owl

Do Zippto's midnight-to-4 AM orders make or lose money? India AI Open Round 2, Data Analyst (Build).

**They lose money: Rs 21.52 per order since launch, while a day order makes Rs 97.17.**

Free night delivery made it worse. It brought 14.85% more night orders and cut the night margin per user (before store cost) by 30.96%. By weeks 7 and 8 the extra orders had faded to nothing measurable.

**[Open the dashboard](https://zippto-night-orders.streamlit.app/)**

## Run it

1. Put the dataset zip from the challenge page in `data/raw/`, named `1797833337810-zippto_night_owl_v1.1.zip`. The raw data is not in this repo.
2. `pip install -r requirements.txt`
3. `python build.py` rebuilds everything in `data/clean/`
4. `python -m pytest -q` checks the results
5. `streamlit run app.py` opens the dashboard

## Dashboard

**Live at [zippto-night-orders.streamlit.app](https://zippto-night-orders.streamlit.app/)**, no login needed.

[app.py](app.py) opens with the margin per night and day order, then shows orders, GMV, average order value, margin per order, repeat rate and on-time %, for night and for day, with the change from the first to the last week. Filter by city, hour band, week and experiment group; the figures follow the filters. Tabs below show the weekly trend of any metric, the margin build-up, a drill-down from city to store to hour to single orders by clicking cards, and the experiment, which always covers all users and weeks. Every table can be downloaded as CSV. The look is set in [style.css](style.css) and `.streamlit/config.toml`. It reads only `data/clean/`, so it does not need the raw data.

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

## Experiment: free night delivery

A random half of the users paid no delivery fee at night; the control group paid Rs 25. [sql/04_experiment.sql](sql/04_experiment.sql) compares the two groups over all 42,000 assigned users, including those who never ordered at night. The full table is `data/clean/experiment.csv`.

**Did it work?** Orders per user is the main measure; the others explain it.

| Since launch | Free delivery | Control | Difference | 95% interval | p-value |
|---|---|---|---|---|---|
| Users who ordered at night (conversion), % | 21.53 | 21.18 | 0.35 | -0.43 to 1.14 | 0.377 |
| Night orders per user (frequency) | 0.7467 | 0.6501 | 0.0966 | 0.0670 to 0.1262 | < 0.001 |
| Night orders per night customer | 3.47 | 3.07 | 0.40 | 0.33 to 0.47 | < 0.001 |
| Average night order (AOV), Rs | 475.54 | 474.54 | 0.99 | -4.21 to 6.19 | 0.708 |
| Margin per night order, Rs | -32.91 | -8.31 | -24.60 | -26.17 to -23.03 | < 0.001 |
| Margin per night order before store cost, Rs | 37.26 | 61.99 | -24.73 | -25.87 to -23.59 | < 0.001 |
| Night margin per user before store cost, Rs | 27.82 | 40.30 | -12.48 | -14.16 to -10.80 | < 0.001 |
| Night and day margin per user before store cost, Rs | 364.37 | 371.84 | -7.47 | -13.77 to -1.16 | 0.020 |
| Day orders per user | 3.4539 | 3.4213 | 0.0326 | -0.0260 to 0.0912 | 0.275 |

- **More orders, not more customers.** Conversion and order value moved no more than chance allows. The extra orders came from night customers ordering more often: 3.47 times each, against 3.07.
- **The extra orders do not pay for the waiver.** It would need 66% more night orders to break even (61.99 / 37.26). It brought 15%. Even with day orders counted, a free-delivery user brings in Rs 7.47 less margin.
- **The fair measure is margin before store cost.** The stores cost the same with or without the waiver. Sharing that cost over orders charges the free-delivery group more just for ordering more. Its extra orders also shrink the control group's share, so a night order would do worse than Rs -8.31 if the waiver ended.

**Did it last?** No. Most of the lift was novelty.

| Night orders per user | Free delivery | Control | Difference | 95% interval | Lift |
|---|---|---|---|---|---|
| Week 1 | 0.1084 | 0.0794 | 0.0290 | 0.0222 to 0.0358 | 36.57% |
| Week 2 | 0.1003 | 0.0789 | 0.0214 | 0.0149 to 0.0280 | 27.19% |
| Week 3 | 0.0954 | 0.0851 | 0.0103 | 0.0037 to 0.0169 | 12.05% |
| Week 4 | 0.0904 | 0.0790 | 0.0114 | 0.0051 to 0.0177 | 14.42% |
| Week 5 | 0.0883 | 0.0801 | 0.0082 | 0.0019 to 0.0145 | 10.19% |
| Week 6 | 0.0917 | 0.0815 | 0.0102 | 0.0038 to 0.0166 | 12.51% |
| Week 7 | 0.0880 | 0.0819 | 0.0061 | -0.0003 to 0.0125 | 7.47% |
| Week 8 | 0.0842 | 0.0843 | 0.0000 | -0.0063 to 0.0063 | -0.03% |
| **Weeks 1-2** | 0.2087 | 0.1583 | 0.0505 | 0.0399 to 0.0610 | 31.90% |
| **Weeks 7-8** | 0.1722 | 0.1661 | 0.0061 | -0.0038 to 0.0160 | 3.67% |

- **The fall is real.** The intervals of weeks 1-2 and weeks 7-8 do not overlap, and from week 7 on the lift cannot be told apart from zero.
- **The averages hide the trend.** The 14.85% mixes a strong start with a weak end, so it is not a forecast. Meanwhile the waiver became more expensive: it cut the night margin per user (before store cost) by 19.94% in weeks 1-2 and by 38.63% in weeks 7-8.

**Can it be trusted?** Yes, with the limits below.

| Before launch | Free delivery | Control | p-value |
|---|---|---|---|
| Users in the group | 21,098 | 20,902 | 0.339 |
| Orders per user | 3.4076 | 3.4141 | 0.826 |
| Average order, Rs | 575.71 | 577.87 | 0.138 |
| Users who had ordered, % | 86.82 | 85.77 | 0.002 |
| Days since signup | 253.62 | 256.57 | 0.009 |

- **The groups are close, but not a perfect match.** Group sizes fit a coin flip and the city mix is even. The last two rows differ more than a fair draw usually gives. Both gaps are small, and giving the groups the same mix on these two makes the lift 14.89%, almost no change.
- **The unit is the user.** Users, not orders, were drawn into the groups, so the intervals count users. Drawing the users again 1,000 times gives almost the same intervals ([test](tests/test_experiment.py)).
- **It covers 8 weeks and only the fee.** The waiver never stopped, so nobody knows whether these users will keep ordering once they have to pay. Night delivery itself was not tested, because both groups had it.

## Bonus questions

The queries are in [sql/05_bonus.sql](sql/05_bonus.sql).

**Do night customers order more during the day too?** No. They place as many day orders as everyone else, and as many as before night delivery started.

| Day orders per user | Users | Before launch | Since launch |
|---|---|---|---|
| Night customers | 8,968 | 3.4539 | 3.4391 +/- 0.0631 |
| Other customers | 33,032 | 3.3991 | 3.4373 +/- 0.0331 |

This table alone cannot show cause, because customers chose to order at night. The experiment can, but its answer is open: free delivery raised night orders by 0.0966 per user, while day orders moved by 0.0326, with an interval of -0.0260 to 0.0912. Extra night orders may add a few day orders, replace a few, or do neither.

**How many night orders will the next 4 weeks bring?** About 3,570 a week, or 14,280 from 23 November to 20 December 2026, if stores and fees stay as they are.

| Night orders a week | Bengaluru | Mumbai | Gurugram | Hyderabad | All |
|---|---|---|---|---|---|
| Forecast | 1,211 | 1,105 | 642 | 613 | 3,570 |
| Low | 1,088 | 1,030 | 595 | 549 | 3,354 |
| High | 1,334 | 1,179 | 689 | 676 | 3,786 |

- **Method.** Orders have been level since week 4 (3,560, 3,538, 3,637, 3,567, 3,538), so the forecast is the average of weeks 5 to 8.
- **Range.** Weeks 1 to 4 were used in the same way to forecast weeks 5 to 8. The largest weekly miss sets the range: 6% for the total, 7% to 10% for a single city. It is a tested miss, not a 95% interval. Every test forecast was too high, because weeks 1 to 4 held the launch burst.
- **Demand alone will not fix the loss.** 3,570 orders a week are 32 per store and night (16 stores, 7 nights). A store needs 48 to cover its Rs 2,300 (2,300 / 48.71). Bengaluru comes closest, at 43.
