"""Checks on the experiment. Expected figures come from a separate pandas pass over the raw file, not from the SQL."""
import zipfile

import duckdb
import numpy as np
import pandas as pd
import pytest

import build


@pytest.fixture(scope="session")
def experiment(out):
    return pd.read_csv(out / "experiment.csv").set_index("metric")


def test_one_row_per_metric(experiment):
    assert len(experiment) == 34


# Each line: free delivery, control, difference, 95% interval (low, high), lift %, p-value
@pytest.mark.parametrize("metric,expected", [
    ("users", [21098, 20902, 196, -205.6805, 597.6805, 0.94, 0.3389]),
    ("ordered before launch %", [86.8187, 85.7669, 1.0517, 0.3939, 1.7096, 1.23, 0.0017]),
    ("orders before launch per user", [3.4076, 3.4141, -0.0065, -0.0648, 0.0517, -0.19, 0.8257]),
    ("AOV before launch", [575.7114, 577.8675, -2.156, -5.0043, 0.6922, -0.37, 0.1379]),
    ("days since signup", [253.6172, 256.5688, -2.9516, -5.1614, -0.7419, -1.15, 0.0088]),
    ("users in Bengaluru %", [34.3871, 34.0589, 0.3282, -0.5793, 1.2357, 0.96, 0.4784]),
    ("users in Mumbai %", [30.273, 29.9206, 0.3524, -0.5249, 1.2298, 1.18, 0.4311]),
    ("users in Gurugram %", [17.6747, 18.1705, -0.4958, -1.2295, 0.2378, -2.73, 0.1853]),
    ("users in Hyderabad %", [17.6652, 17.85, -0.1848, -0.9158, 0.5462, -1.04, 0.6203]),
    ("delivery fee per night order", [0, 25, -25, -25, -25, -100, 0]),
    ("night conversion %", [21.5281, 21.175, 0.3531, -0.4307, 1.1369, 1.67, 0.3773]),
    ("night orders per user", [0.7467, 0.6501, 0.0966, 0.067, 0.1262, 14.85, 0]),
    ("night orders per user, same mix of users", [0.7475, 0.6506, 0.0969, 0.0672, 0.1266, 14.89, 0]),
    ("night orders per night customer", [3.4685, 3.0703, 0.3982, 0.3292, 0.4673, 12.97, 0]),
    ("AOV per night order", [475.5359, 474.5427, 0.9932, -4.2066, 6.193, 0.21, 0.7081]),
    ("margin per night order before store cost", [37.2584, 61.9853, -24.7269, -25.8681, -23.5857, -39.89, 0]),
    ("margin per night order", [-32.9137, -8.3149, -24.5987, -26.1694, -23.0281, -295.84, 0]),
    ("night margin per user before store cost", [27.8211, 40.2984, -12.4774, -14.1554, -10.7993, -30.96, 0]),
    ("night and day margin per user before store cost", [364.3706, 371.8357, -7.465, -13.772, -1.158, -2.01, 0.0203]),
    ("day orders per user", [3.4539, 3.4213, 0.0326, -0.026, 0.0912, 0.95, 0.2752]),
    ("on-time % of night orders", [80.3605, 80.2561, 0.1045, -0.8094, 1.0183, 0.13, 0.8227]),
    ("night orders per user, week 1", [0.1084, 0.0794, 0.029, 0.0222, 0.0358, 36.57, 0]),
    ("night orders per user, week 2", [0.1003, 0.0789, 0.0214, 0.0149, 0.028, 27.19, 0]),
    ("night orders per user, week 3", [0.0954, 0.0851, 0.0103, 0.0037, 0.0169, 12.05, 0.0023]),
    ("night orders per user, week 4", [0.0904, 0.079, 0.0114, 0.0051, 0.0177, 14.42, 0.0004]),
    ("night orders per user, week 5", [0.0883, 0.0801, 0.0082, 0.0019, 0.0145, 10.19, 0.0112]),
    ("night orders per user, week 6", [0.0917, 0.0815, 0.0102, 0.0038, 0.0166, 12.51, 0.0017]),
    ("night orders per user, week 7", [0.088, 0.0819, 0.0061, -0.0003, 0.0125, 7.47, 0.0619]),
    ("night orders per user, week 8", [0.0842, 0.0843, 0, -0.0063, 0.0063, -0.03, 0.994]),
    ("night orders per user, weeks 1-2", [0.2087, 0.1583, 0.0505, 0.0399, 0.061, 31.9, 0]),
    ("night orders per user, weeks 7-8", [0.1722, 0.1661, 0.0061, -0.0038, 0.016, 3.67, 0.2287]),
    ("night margin per user before store cost, weeks 1-2", [7.8058, 9.7502, -1.9444, -2.6037, -1.2852, -19.94, 0]),
    ("night margin per user before store cost, weeks 7-8", [6.3564, 10.3576, -4.0012, -4.6381, -3.3643, -38.63, 0]),
    ("ordered at night in both week 7 and week 8 %", [2.1945, 2.2007, -0.0062, -0.2867, 0.2742, -0.28, 0.9653]),
])
def test_metric(experiment, metric, expected):
    columns = ["free_delivery", "control", "difference", "ci_low", "ci_high", "lift_pct", "p_value"]
    assert list(experiment.loc[metric, columns]) == expected


@pytest.mark.parametrize("metric,expected", [
    ("night orders per user", 6.51),
    ("night orders per user, week 8", 10.67),
    ("night orders per user, weeks 7-8", 8.53),
    ("night margin per user before store cost", 5.95),
])
def test_smallest_lift_each_comparison_would_notice(experiment, metric, expected):
    assert experiment.smallest_lift_pct[metric] == expected


def test_why_free_delivery_lost_money(out):
    # Rs per user, and for all 21,098 users who had it
    assert pd.read_csv(out / "waiver_cost.csv").values.tolist() == [
        [1, "delivery fees given up", -16.25, -342_911],
        [2, "margin of the extra orders", 3.60, 75_917],
        [3, "small differences in baskets and discounts", 0.18, 3_746],
        [4, "change in night margin before store cost", -12.48, -263_248],
    ]


@pytest.mark.parametrize("orders,delivery,expected", [
    # orders, average order value, margin per order before and after store cost, margin of all of them
    ("basket under Rs 300", "free", [3_371, 237.38, -14.27, -85.18, -287_134]),
    ("basket under Rs 300", "Rs 25", [2_930, 237.61, 10.83, -59.16, -173_345]),
    ("basket of Rs 300 or more", "free", [12_383, 540.37, 51.29, -18.69, -231_388]),
    ("basket of Rs 300 or more", "Rs 25", [10_659, 539.67, 76.05, 5.66, 60_353]),
    ("with the NIGHT15 code", "free", [2_837, 469.32, 25.15, -45.24, -128_352]),
    ("with the NIGHT15 code", "Rs 25", [2_480, 475.78, 51.44, -18.80, -46_621]),
    ("without a code", "free", [12_917, 476.90, 39.92, -30.21, -390_170]),
    ("without a code", "Rs 25", [11_109, 474.27, 64.34, -5.97, -66_371]),
])
def test_which_night_orders_lose_the_most(out, orders, delivery, expected):
    types = pd.read_csv(out / "night_order_types.csv")
    assert len(types) == 8
    assert types.set_index(["type", "delivery"]).loc[(orders, delivery)].tolist() == expected


# Each line: metric, what it adds up, what it divides by
@pytest.mark.skipif(not build.RAW_ZIP.exists(), reason="needs the raw data, which is not in the repo")
@pytest.mark.parametrize("metric,top,bottom", [
    ("night orders per user", "orders", "users"),
    ("night margin per user before store cost", "margin", "users"),
    ("margin per night order before store cost", "margin", "orders"),
])
def test_bootstrap_gives_the_same_interval(out, experiment, metric, top, bottom):
    """Draw the users of each group again 1,000 times: the middle 95% of the gaps should be the published interval."""
    orders = duckdb.read_parquet(out / "orders.parquet").df()
    night = orders[orders.is_night]
    margin = 0.22 * (night.gmv - night.discount) + night.delivery_fee - 58 - 7
    with zipfile.ZipFile(build.RAW_ZIP) as raw:
        assigned = pd.read_csv(raw.open("experiment_assignment.csv"), index_col="customer_id")
    assigned["users"] = 1
    assigned["orders"] = night.groupby("customer_id").size()
    assigned["margin"] = margin.groupby(night.customer_id).sum()
    groups = assigned.fillna(0).groupby("experiment_group")[[top, bottom]]
    free, control = groups.get_group("free_delivery"), groups.get_group("control")
    rng = np.random.default_rng(1)

    def redrawn_average(group):
        drawn = group.sample(frac=1, replace=True, random_state=rng)
        return drawn[top].sum() / drawn[bottom].sum()

    gaps = [redrawn_average(free) - redrawn_average(control) for _ in range(1000)]
    low, high = experiment.loc[metric, ["ci_low", "ci_high"]]
    assert np.percentile(gaps, [2.5, 97.5]) == pytest.approx([low, high], abs=(high - low) / 10)
