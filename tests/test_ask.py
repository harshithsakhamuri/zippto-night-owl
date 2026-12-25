"""Checks on how the Ask tab reads a question."""
import pytest

import ask


@pytest.mark.parametrize("question,expected", [
    ("Do midnight-to-4 AM orders make or lose money?", ("margin", None, {"period": ["night"]})),
    ("Which city has the most negative margin per night order?", ("margin", "city", {"period": ["night"]})),
    ("Margin before store cost by hour", ("margin_before_store", "hour", {})),
    ("On-time % at night vs day", ("on_time", None, {"period": ["night", "day"]})),
    ("What % of night customers placed 2 or more night orders?", ("repeat_rate", None, {"period": ["night"]})),
    ("Weekly orders in Bangalore", ("orders", "week", {"city": ["Bengaluru"]})),
    ("AOV in weeks 5 to 8, free vs control", ("order_value", "experiment_group", {"experiment_group": ["control", "free_delivery"], "week": [5, 6, 7, 8]})),
    ("gmv of SHYD00 and SHYD01 last week", ("gmv", "store_id", {"store_id": ["SHYD00", "SHYD01"], "week": [8]})),
    ("What is the average order value of night orders and of day orders since launch?", ("order_value", None, {"period": ["night", "day"]})),
    ("Orders in weeks 1 and 8", ("orders", "week", {"week": [1, 8]})),
    ("What percentage of night orders were on time in Hyd?", ("on_time", None, {"period": ["night"], "city": ["Hyderabad"]})),
    ("Which city loses the most money at night?", ("total_margin", "city", {"period": ["night"]})),
    ("Total loss at night", ("total_margin", None, {"period": ["night"]})),
    ("Which city lost the most at night?", ("total_margin", "city", {"period": ["night"]})),
    ("Which city makes the most profit?", ("total_margin", "city", {})),
    ("What is the total night loss?", ("total_margin", None, {"period": ["night"]})),
    ("Total margin per city", ("total_margin", "city", {})),
    ("Which city loses the most per order at night?", ("margin", "city", {"period": ["night"]})),
    ("Which city loses the most money per night order?", ("margin", "city", {"period": ["night"]})),
    ("What is the best week for orders?", ("orders", "week", {})),
    ("Compare week 1 and week 8 orders", ("orders", "week", {"week": [1, 8]})),
    ("Compare week 1 with week 8 orders", ("orders", "week", {"week": [1, 8]})),
    ("Did the control group lose money at night?", ("margin", None, {"period": ["night"], "experiment_group": ["control"]})),
    ("Margin with paid delivery in weeks 1-2", ("margin", None, {"experiment_group": ["control"], "week": [1, 2]})),
])
def test_questions_it_can_answer(question, expected):
    assert ask.read(question) == expected


@pytest.mark.parametrize("question", [
    "", "hello", "What is the refund rate of orders?", "Net GMV by city", "Night orders per user", "Orders per night",
    "How many duplicate order rows were removed?", "How many orders will next week bring?",
    "What is the store cost per order?", "Margin excluding Hyderabad at night", "What is the margin if delivery is not free?",
    "How many orders in Delhi?", "Orders before launch", "Margin at 11 pm", "Average orders per week", "Orders with a loss",
    "How many delivered orders are there after cleaning (all 16 weeks)?", "What share of orders since launch are night orders?",
    "What % of orders are at night?", "Orders and margin by city", "GMV and AOV by city", "Orders by day", "Which day had the most orders?",
    "Highest GMV day", "Margin by city by week", "Which city makes the most orders at night?", "Which week makes the most orders?",
    "Which city loses the most orders?", "Which city lost orders?", "Total margin per order by city",
])
def test_questions_it_turns_down(question):
    assert ask.read(question) is None
