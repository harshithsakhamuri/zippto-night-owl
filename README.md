# Zippto Night Owl

Do Zippto's midnight-to-4 AM orders make or lose money? India AI Open Round 2, Data Analyst (Build).

**They lose money: Rs 21.52 per order since launch, while a day order makes Rs 97.17.**

Free night delivery made it worse. It brought 14.85% more night orders and cut the night margin per user (before store cost) by 30.96%. By weeks 7 and 8 the extra orders had faded to nothing measurable.

**What to do.** Charge everyone the Rs 25 night fee now: the waiver cost about Rs 263,000 of night margin in 8 weeks. The fee alone still leaves a loss, so then test six night stores instead of 16 for four weeks. With both, the same 8 weeks would have made about Rs 145,000 after refunds, instead of losing Rs 714,893, if half the orders of the closed stores moved to an open one. If none moved, they would about break even. Two things decide whether that profit is real, so confirm them first: a closed store must stop costing Rs 2,300 a night, and suppliers must carry 78% of refunds and discounts, as the cost sheet assumes ([how](#what-would-make-nights-pay)).

**Read** the [one-page CFO memo](report/cfo_memo.pdf) or the [full report](report/report.pdf).

**[Open the dashboard](https://zippto-night-orders.streamlit.app/)**, no login needed. If it is asleep, press the wake-up button and give it a minute.

[![The dashboard: filters, orders by hour, margin per night and day order, and the plan that would fix the loss](docs/dashboard.png)](https://zippto-night-orders.streamlit.app/)

| Part | Findings | Code | Results |
|---|---|---|---|
| Data quality | [Data quality](#data-quality) | [01_clean.sql](sql/01_clean.sql), [08_cleaning_checks.sql](sql/08_cleaning_checks.sql) | [data_quality.csv](data/clean/data_quality.csv), [cleaning_mistakes.csv](data/clean/cleaning_mistakes.csv) |
| Unit economics | [Margins](#margins) | [02_margins.sql](sql/02_margins.sql) | [margins.csv](data/clean/margins.csv), [break_even.csv](data/clean/break_even.csv) |
| 12 questions | [The 12 answers](#the-12-answers) | [03_answers.sql](sql/03_answers.sql) | [answers.csv](data/clean/answers.csv) |
| Experiment | [Experiment](#experiment-free-night-delivery) | [04_experiment.sql](sql/04_experiment.sql) | [experiment.csv](data/clean/experiment.csv), [waiver_cost.csv](data/clean/waiver_cost.csv) |
| Fee and store plans | [What would make nights pay?](#what-would-make-nights-pay) | [07_store_plans.sql](sql/07_store_plans.sql) | [store_plans.csv](data/clean/store_plans.csv), [closing_risk.csv](data/clean/closing_risk.csv), [who_pays.csv](data/clean/who_pays.csv) |
| Bonus questions | [Bonus questions](#bonus-questions) | [05_bonus.sql](sql/05_bonus.sql), [ask.py](ask.py) | [forecast.csv](data/clean/forecast.csv), [day_orders.csv](data/clean/day_orders.csv), [repeat_rate.csv](data/clean/repeat_rate.csv) |
| Dashboard | [Dashboard](#dashboard) | [app.py](app.py), [06_dashboard.sql](sql/06_dashboard.sql) | [Live page](https://zippto-night-orders.streamlit.app/) |

## Run it

1. Put the dataset zip from the challenge page in `data/raw/`, named `1797833337810-zippto_night_owl_v1.1.zip`. The raw data is not in this repo.
2. `pip install -r requirements.txt`, with Python 3.12
3. `python build.py` rebuilds everything in `data/clean/`
4. `python -m pytest -q` checks the results. [One file](tests/test_against_pandas.py) works everything out a second time in pandas from the raw data: the margin of every order, and the dashboard's figures for all 3,780 choices of one city or all, one hour band or all, one group or both, and any range of weeks. GitHub runs the same tests on every push: it downloads the organisers' raw data, checks that the file is the right one and rebuilds everything. Without the raw data, the tests check the committed results and run the cleaning and margin SQL on [made-up orders](tests/test_made_up_orders.py) with known answers
5. `streamlit run app.py` opens the dashboard

## Dashboard

[app.py](app.py) has one row of filters (city, hour band, week and experiment group) and nine tabs. The overview shows orders by hour, the margin per night and day order, what free delivery cost, a plan that could fix the loss, and orders, GMV, average order value, margin per order, repeat rate and on-time %, for night and for day, with the change from the first to the last week. The next tabs show the weekly trend of any metric, the margin build-up, and a drill-down from city to store to hour to single orders by clicking cards. The figures there follow the filters, except the cost of free delivery and the plan. The last five always cover all users and weeks: the experiment, [plans](#what-would-make-nights-pay) with another fee, fewer stores and a store cost that only partly stops, the [forecast](#bonus-questions), the 12 answers with their queries and the data checks, and typed questions. Every table can be downloaded as CSV. A button next to the title switches between a dark and a light theme, for that visitor only; it reloads the page, which clears the filters. The look is set in [style.css](style.css), [theme.js](theme.js) and `.streamlit/config.toml`. The queries behind the filtered figures are in [metrics.py](metrics.py). It reads only `data/clean/`, so it does not need the raw data. A [scheduled job](.github/workflows/keep_awake.yml) opens the page every 6 hours so that it does not fall asleep.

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

**Are the fixes right?** The raw data can answer that itself ([08_cleaning_checks.sql](sql/08_cleaning_checks.sql)).

| Check | Rows checked | Rows that pass |
|---|---|---|
| An entry logged by both systems has the same second once the UTC stamp is fixed | 1,547 | 1,547 |
| A refund finds its order once -R is removed, exactly 6 hours before it | 10,005 | 10,005 |
| A removed duplicate equals the kept row in every column once city and time are fixed | 3,702 | 3,702 |
| A night order was placed after the launch | 29,343 | 29,343 |

**What would each mistake have done?**

| Mistake | Delivered orders | Night orders | Night share | Margin per night order, Rs |
|---|---|---|---|---|
| **None, as published** | **316,981** | **29,343** | **16.89%** | **-21.52** |
| UTC times read as IST | 316,981 | 23,876 | 13.76% | -34.11 |
| Duplicate rows kept | 320,442 | 29,673 | 16.90% | -20.73 |
| Only identical rows removed | 319,394 | 29,565 | 16.89% | -20.99 |
| Test orders kept | 317,851 | 29,422 | 16.89% | -21.61 |
| Cancelled orders kept | 325,642 | 30,596 | 17.12% | -18.67 |
| 23 November, which has only refunds, counted as a night | 316,981 | 29,343 | 16.89% | -22.78 |

Reading the UTC times as IST does the most harm. It also leaves a clue: 3,413 orders would fall between midnight and 4 AM before night delivery existed.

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
- **Hyderabad loses the most per order, Gurugram the most in total**: Rs 265,380 over the 8 weeks, against Rs 263,896 in Hyderabad, Rs 84,422 in Mumbai and Rs 17,816 in Bengaluru.
- **No store cost is left out.** All 16 night stores had orders on all 56 nights, so sharing each Rs 2,300 over that night's orders covers the full cost.
- **This table cannot rank the night hours.** Every order of a store-night carries the same share, whether it came in a busy hour or a quiet one.
- **No order was placed between 04:00 and 06:00.** The 04:00-12:00 band really starts at 06:00.
- **Refunds make both worse.** The cost sheet leaves them out. Taking back the 22% earned on refunded goods gives Rs -24.36 at night and Rs 94.88 by day. Goods that cannot be resold would cost more.

**What would it take to break even?** One change at a time, with everything else as it was:

| Now, then needed | Bengaluru | Mumbai | Gurugram | Hyderabad | All |
|---|---|---|---|---|---|
| Orders per store and night | 45.0 to 46.6 | 40.1 to 47.9 | 23.4 to 48.2 | 22.6 to 46.3 | 32.7 to 47.2 |
| Average order value, Rs | 477 to 485 | 473 to 516 | 471 to 702 | 478 to 715 | 475 to 573 |
| Average delivery fee, Rs | 11.75 to 13.51 | 11.33 to 20.74 | 11.38 to 62.04 | 11.89 to 64.03 | 11.58 to 33.10 |
| Store-nights that lost money | 126 of 224 | 182 of 224 | 224 of 224 | 223 of 224 | 755 of 896 |

Bengaluru is 4% short of the orders it needs. Gurugram and Hyderabad need more than twice as many.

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

Question 10: 17 of the duplicates are copies of test orders, so the count is 3,685 if test orders are dropped first.

On-time looks better at night because the promise is longer, 15 minutes against 10 by day. Night deliveries are slower: 28.35% arrive within 10 minutes, against 66.58% by day.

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

- **More orders, but no clear sign of more customers.** Conversion and order value moved no more than chance allows. The extra orders came from night customers ordering more often: 3.47 times each, against 3.07.
- **The extra orders do not pay for the waiver.** It would need 66% more night orders to break even (61.99 / 37.26). It brought 15%. Day orders do not seem to make up for it: over night and day together a free-delivery user brought in Rs 7.47 less, though that result is only a hint ([why](#could-this-be-wrong)).
- **The waiver cost about Rs 263,000 in 8 weeks**: Rs 12.48 for each of the 21,098 users who had it, with a 95% interval of Rs 228,000 to Rs 299,000.
- **The fair measure is margin before store cost.** The stores cost the same with or without the waiver. Sharing that cost over orders charges the free-delivery group more just for ordering more. Its extra orders also shrink the control group's share, so a night order would do worse than Rs -8.31 if the waiver ended.

**Why did it lose money?** It gave away more in fees than the extra orders earned.

| For the 21,098 users who had it | Rs per user | Rs in all |
|---|---|---|
| Delivery fees given up on orders they would have placed anyway | -16.25 | -342,911 |
| Margin of the extra orders | 3.60 | 75,917 |
| Small differences in baskets and discounts | 0.18 | 3,746 |
| **Change in night margin before store cost** | **-12.48** | **-263,248** |

**Which night orders lose the most?** Small baskets and stacked discounts.

| Margin per order, Rs | Free orders | Free, before store cost | Free, after | Rs 25, before store cost | Rs 25, after |
|---|---|---|---|---|---|
| Basket under Rs 300 | 3,371 | -14.27 | -85.18 | 10.83 | -59.16 |
| Basket of Rs 300 or more | 12,383 | 51.29 | -18.69 | 76.05 | 5.66 |
| With the NIGHT15 code | 2,837 | 25.15 | -45.24 | 51.44 | -18.80 |
| Without a code | 12,917 | 39.92 | -30.21 | 64.34 | -5.97 |

If free delivery ever returns, it needs a minimum basket and should not combine with a code.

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
- **There is no sign of a habit.** 2.19% of free-delivery users ordered at night in both of the last two weeks, against 2.20% of control users (p = 0.965).

### Could this be wrong?

The main results hold. These are the ways they could fail, and what the data says.

| Before launch | Free delivery | Control | p-value |
|---|---|---|---|
| Users in the group | 21,098 | 20,902 | 0.339 |
| Orders per user | 3.4076 | 3.4141 | 0.826 |
| Average order, Rs | 575.71 | 577.87 | 0.138 |
| Users who had ordered, % | 86.82 | 85.77 | 0.002 |
| Days since signup | 253.62 | 256.57 | 0.009 |

- **The groups are close, but not a perfect match.** The sample ratio is fine: the group sizes fit a coin flip (chi-square test, p = 0.339), and the city mix is even. The last two rows differ more than a fair draw usually gives. Both gaps are small, and giving the groups the same mix on these two makes the lift 14.89%, almost no change.
- **The unit is the user.** Users, not orders, were drawn into the groups, so the intervals count users. Drawing the users again 1,000 times gives almost the same intervals ([test](tests/test_experiment.py)).
- **The service was the same.** 80.36% of the free-delivery group's night orders came on time, against 80.26% in the control group.
- **A small lasting lift could be missed.** Weeks 7-8 would only reliably show a lift above 8.5%, and week 8 alone one above 10.7% (the minimum detectable effect). Both are far from the 66% the waiver needed.
- **Nine results were tested at once.** The main ones (p < 0.001) hold easily. The Rs -7.47 over night and day does not: its p-value of 0.020 times nine is 0.18, so it is a hint, not a finding.
- **It covers 8 weeks and only the fee.** The waiver never stopped, so nobody knows whether these users will keep ordering once they have to pay. Night delivery itself was not tested, because both groups had it.

## What would make nights pay?

[sql/07_store_plans.sql](sql/07_store_plans.sql) replays the same 8 weeks with fewer night stores, and with the Rs 25 fee for everyone. Each row is a scenario, not a forecast. The stores with the fewest night orders close first. The dashboard's What if tab tries any other plan.

| Night fee | Night stores | Orders of closed stores that move to an open one | Rs over 8 weeks | After refunds | 95% interval after refunds |
|---|---|---|---|---|---|
| Free for half, as it ran | All 16 | | **-631,513** | -714,893 | none, it was counted |
| Rs 25 for all | All 16 | | -368,029 | -446,021 | -500,154 to -391,888 |
| Free for half | 3 in Bengaluru, 3 in Mumbai | Half | 40,301 | -8,285 | -32,392 to 15,823 |
| Rs 25 for all | 4 in Bengaluru, 4 in Mumbai | | 69,344 | 16,110 | -27,292 to 59,512 |
| Rs 25 for all | 3 in Bengaluru, 3 in Mumbai | None | 55,827 | 16,364 | -18,825 to 51,554 |
| Rs 25 for all | 3 in Bengaluru, 3 in Mumbai | Half | **191,386** | 145,037 | 106,382 to 183,693 |
| Rs 25 for all | 3 in Bengaluru, 3 in Mumbai | All | 326,944 | 273,710 | 230,308 to 317,112 |

- **Ending the waiver is the best-supported step.** Its cost was measured; what users do once it ends is an estimate from the control group. It is not enough alone: the fee for all still loses Rs 368,029, because Gurugram and Hyderabad would sell about 21 orders per store and night and need 38 to 40 after refunds.
- **Closing stores is the untested step.** With six stores and the fee, nights about break even after refunds if no order moves, and the interval includes a small loss. They clearly make money if half move.
- **Bengaluru already pays with four stores** once everyone pays the fee: Rs 46,640 after refunds. Closing one there is better only if more than about 7% of its orders move.
- **Orders may well move.** Night customers are not tied to a store: only 25.07% of their next night orders went to the same store as the one before, which is what chance gives with four stores in a city. That was with all four open, so closing one still needs a trial.
- **One store each in Gurugram and Hyderabad could pay**, if about a quarter of the other stores' orders moved to it. That is also worth a trial, not a promise.
- **Pausing nights could cost day orders.** With the fee, nights in Gurugram and Hyderabad would still lose about Rs 462,000. Their 3,143 night customers bring in Rs 984,436 by day, so pausing backfires only if they give up 47% of that, or 35% if only 89% of the store cost stops.
- **What this assumes.** Every user would order like the control group, which paid the fee. A closed store saves its whole Rs 2,300 a night (the next table relaxes this). The open stores can handle the extra orders: with half of them moving, Bengaluru would average 50 per store and night, and the most any store has handled in one night is 66. The intervals cover chance between users, not these assumptions.

**Sensitivity 1: how much of the store cost must really stop?** For the six stores with the fee, after refunds:

| Orders of closed stores that move | Result if all of it stops, Rs | Must stop to break even | Must stop to beat the fee alone |
|---|---|---|---|
| None | 16,364 | 99% | 64% |
| Half | 145,037 | 89% | 54% |
| All | 273,710 | 79% | 44% |

**Sensitivity 2: who pays for refunds and discounts?** The cost sheet charges Zippto only 22% of them, as if the supplier carried the rest. If Zippto carries them in full, six stores still beat 16, but they mostly stop making money. The amounts are in Rs over 8 weeks, after refunds.

| Zippto pays | Fee, 16 stores | Six stores, none move | Half move | All move |
|---|---|---|---|---|
| **22% of both, as in the cost sheet** | **-446,021** | **16,364** | **145,037** | **273,710** |
| Refunds in full | -722,540 | -123,547 | -19,288 | 84,970 |
| Discounts in full | -679,741 | -99,709 | 11,863 | 123,435 |
| Both in full | -956,259 | -239,621 | -152,463 | -65,305 |

## Bonus questions

The first two queries are in [sql/05_bonus.sql](sql/05_bonus.sql).

**Do night customers order more during the day too?** No. They place as many day orders as everyone else, and as many as before night delivery started.

| Day orders per user | Users | Before launch | Since launch |
|---|---|---|---|
| Night customers | 8,968 | 3.4539 | 3.4391 +/- 0.0631 |
| Other customers | 33,032 | 3.3991 | 3.4373 +/- 0.0331 |

This table alone cannot show cause, because customers chose to order at night. The experiment can, but its answer is open: free delivery raised night orders by 0.0966 per user, while day orders moved by 0.0326, with an interval of -0.0260 to 0.0912. Extra night orders may add a few day orders, replace a few, or do neither.

**Did nights take orders from the day?** No sign of it. Day orders moved in line in stores that open at night and stores that do not. The gap of 0.48 orders a day, +/- 1.30, could be chance.

| Day orders per store and day | Stores | Before launch | Since launch | Change |
|---|---|---|---|---|
| Open at night | 16 | 91.46 | 92.38 | +0.93 |
| Closed at night | 12 | 91.24 | 91.68 | +0.44 |

**Do night customers come back out of habit?** There is no sign of it. 85.72% ordered at night more than once, but that is what chance gives.

| Since launch | Night customers | Night orders each | Ordered 2 or more times | Expected by chance |
|---|---|---|---|---|
| All | 8,968 | 3.27 | 85.72% | 85.68% |
| Free delivery | 4,542 | 3.47 | 88.11% | 87.79% |
| Control | 4,426 | 3.07 | 83.26% | 83.13% |

"By chance" means that the same number of orders came at random, at one steady rate for every night customer (a Poisson distribution). The repeat rate is high because 8 weeks is a long time, not because one night order leads to the next. This shows no extra pull; it cannot prove that nobody has a habit.

**How many night orders will the next 4 weeks bring?** About 3,570 a week, or 14,280 from 23 November to 20 December 2026, if stores and fees stay as they are.

| Night orders a week | Bengaluru | Mumbai | Gurugram | Hyderabad | All |
|---|---|---|---|---|---|
| Forecast | 1,211 | 1,105 | 642 | 613 | 3,570 |
| Low | 1,088 | 1,030 | 595 | 549 | 3,354 |
| High | 1,334 | 1,179 | 689 | 676 | 3,786 |

- **Method.** Orders have been level since week 4 (3,560, 3,538, 3,637, 3,567, 3,538), so the forecast is the average of weeks 5 to 8.
- **Range.** Weeks 1 to 4 were used in the same way to forecast weeks 5 to 8. The largest weekly miss sets the range: 6% for the total, 7% to 10% for a single city. It is a tested miss, not a 95% interval. Every test forecast was too high, because weeks 1 to 4 held the launch burst.
- **Demand alone will not fix the loss.** 3,570 orders a week are 32 per store and night (16 stores, 7 nights). A store needs about 47 to cover its Rs 2,300 (2,300 / 48.71). Bengaluru comes closest, at 43.

**Ask the data.** The Ask tab takes a typed question, such as "Which city has the lowest margin?" or "Night orders by week in Mumbai". [ask.py](ask.py) looks for the words it knows: a metric, a city, store, hour, week or group to split by, and which orders to count. The tab says how it read the question and shows the SQL behind the answer. If any word is left that it does not know, as in "margin excluding Hyderabad", it turns the question down instead of guessing. A follow-up such as "what about Mumbai?", "by week" or "only week 8" keeps the rest of the question before it.
