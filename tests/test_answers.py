"""Checks on the 12 answers. Expected answers come from a separate pandas pass over the raw file, not from the SQL."""
import pandas as pd
import pytest


@pytest.fixture(scope="session")
def answers(out):
    return pd.read_csv(out / "answers.csv")


@pytest.mark.parametrize("number,expected", [
    (1, "316981"),
    (2, "Bengaluru 32123771.74; Mumbai 29164027.49; Gurugram 17017372.66; Hyderabad 16815852.52"),
    (3, "16.89"),
    (4, "night 475.08; day 575.3"),
    (5, "night 80.31; day 66.58"),
    (6, "night -21.52; day 97.17"),
    (7, "Hyderabad -52.14"),
    (8, "85.72"),
    (9, "night 2.72; day 1.81"),
    (10, "3702"),
    (11, "102224"),
    (12, "free_delivery 0.7467; control 0.6501; lift % 14.85"),
])
def test_answer(answers, number, expected):
    row = answers.iloc[number - 1]
    assert row.question.startswith(f"{number}. ")
    assert row.answer == expected


def test_all_12_have_a_question_an_answer_and_a_query(answers):
    assert len(answers) == 12
    assert answers.notna().all(axis=None)
