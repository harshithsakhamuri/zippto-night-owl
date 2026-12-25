"""Reads a typed question by its words: which metric, split by what, and over which orders."""
import re

# The first metric whose words appear wins, so "GMV per order" is an order value and not GMV.
METRICS = {
    "repeat_rate": ("Repeat rate", "{:.2f}%", r"(?:night |day )?repeat(?: rate)?|(?:percent of )?(?:night |day )?customers (?:who )?(?:placed|with) (?:2|two) or more"),
    "on_time": ("On-time", "{:.2f}%", r"(?:percent of (?:night |day )?orders (?:are |were )?(?:delivered )?)?on.?time(?: rate)?(?: percent)?"),
    "order_value": ("Average order value", "Rs {:,.2f}", r"aov|(?:average )?order value|average order|(?:gmv|sales) per (?:night |day )?order"),
    "gmv": ("GMV", "Rs {:,.0f}", r"(?:total )?(?:gmv|sales)"),
    "margin_before_store": ("Margin per order before store cost", "Rs {:,.2f}", r"margin (?:per (?:night |day )?order )?before (?:the )?(?:night )?store(?: costs?)?"),
    "total_margin": ("Total margin", "Rs {:,.0f}", r"total (?:night |day )?(?:margin|profit|loss)(?! per (?:night |day )?order)|(?:loses?|makes?(?= (?:the )?most (?:money|profit))) (?:the )?most(?!(?: money| profit)?(?: per)? (?:night |day )?orders?)(?: money| profit)?"),
    "margin": ("Margin per order", "Rs {:,.2f}", r"(?:average |contribution )*margins?|make or lose money|profit|profitable|(?:make |makes )?(?:a )?loss|loses?(?!(?: the)?(?: most)? (?:night |day )?orders)(?: (?:the )?most)?(?: money)?|make money"),
    "orders": ("Orders", "{:,.0f}", r"(?:how many |number of |total )?(?:delivered )?(?:night |day )?orders?|busy|busiest"),
}
SPLITS = {
    "city": r"city|cities",
    "store_id": r"stores?",
    "hour_band": r"hour bands?",
    "hour": r"hours?",
    "week": r"weeks?",
    "experiment_group": r"(?:experiment )?groups?",
}
SPLIT_BY = r"by|per|each|every|which|what|compare(?! weeks? \d)|busiest|best|worst"
VALUES = {
    "period": {"night": r"(?:mid)?nights?(?:[- ]to[- ]4 ?am)?", "day": r"(?<!by )day(?:time)?"},
    "city": {"Bengaluru": r"bengaluru|bangalore|blr", "Gurugram": r"gurugram|gurgaon", "Hyderabad": r"hyderabad|hyd", "Mumbai": r"mumbai|bombay"},
    "experiment_group": {"control": r"control(?: group)?|paid(?: delivery)?", "free_delivery": r"free(?:[- ]delivery)?(?: group)?"},
}
STORE = r"s(?:ben|gur|hyd|mum)0\d"
WEEKS = r"weeks? (\d+)(?: ?(-|to|and|vs|with) ?(?:week )?(\d+))?"
SAME_AS = {"weekly": "by week", "hourly": "by hour", "first week": "week 1", "last week": "week 8", "lost": "lose", "%": " percent ", "percentage": "percent"}
# Words that change nothing in a question. After these and the words above, nothing may be left over.
FILLER = (
    r"what(?! day| night)|is|are|was|were|do|does|did|the|at|by|in|of|for|during|on|show|me|compare|have|has|had|with(?= free| paid)|there|vs|versus|or|from|since launch|"
    r"negative|and(?! orders)|per (?:night |day )?order|orders?(?! and (?!of|for|night|day))"
)
RANKING = r"most|least|lowest|highest|best|worst"
FOLLOW_UP = r"(?:what about|how about|and|only)\b"


def has(words, text):
    return re.search(rf"\b(?:{words})\b", text)


def read(question, previous=None):
    """Return the metric, the column to split by (or None) and the values wanted per column. None if it cannot be answered.
    A follow-up, such as "what about Mumbai?", keeps whatever it does not change of the previous answer."""
    text = question.lower()
    for words, meaning in SAME_AS.items():
        text = text.replace(words, meaning)
    text = " ".join(text.split())
    new_metric = next((name for name, (_, _, words) in METRICS.items() if has(words, text)), None)
    follow_up = previous and (new_metric is None or re.match(FOLLOW_UP, text))
    if follow_up:
        text = re.sub(f"^{FOLLOW_UP}", "", text)
    metric = new_metric or (previous[0] if previous else None)
    if metric is None:
        return None
    # A word that was not understood could change the meaning, as in "excluding Hyderabad", so the question is turned down.
    split_words = rf"(?:{SPLIT_BY}) (?:{'|'.join(SPLITS.values())})"
    value_words = [words for values in VALUES.values() for words in values.values()]
    understood = "|".join([METRICS[metric][2], split_words, *value_words, STORE, WEEKS, FILLER, RANKING])
    if re.search(r"\w", re.sub(rf"\b(?:{understood})\b", "", text)):
        return None
    splits = re.findall(rf"\b{split_words}\b", text)
    if len(splits) > 1 or (has(RANKING, text) and not splits):
        return None  # two splits at once, or a ranking of something this box does not split by, as in "highest GMV day"
    wanted = {column: [value for value, words in values.items() if has(words, text)] for column, values in VALUES.items()}
    wanted["store_id"] = [store.upper() for store in re.findall(STORE, text)]
    if weeks := has(WEEKS, text):
        first, last = sorted([int(weeks[1]), int(weeks[3] or weeks[1])])
        wanted["week"] = [first, last] if weeks[2] in ("and", "vs", "with") else list(range(first, last + 1))
    split = next((column for column, words in SPLITS.items() if has(f"(?:{SPLIT_BY}) (?:{words})", text)), None)
    # Naming two cities, both groups, two stores or two weeks asks for a comparison.
    if split is None:
        split = next((column for column in ["city", "experiment_group", "store_id"] if len(wanted[column]) > 1), None)
    if split is None and weeks and weeks[2] in ("and", "vs", "with"):
        split = "week"
    wanted = {column: values for column, values in wanted.items() if values}
    if follow_up:
        if not (new_metric or split or wanted):
            return None
        _, old_split, old_wanted = previous
        # "By city" replaces "in Mumbai", and "in Mumbai" replaces "by city".
        wanted = {column: values for column, values in old_wanted.items() if column != split} | wanted
        if split is None and len(wanted.get(old_split, [])) != 1:
            split = old_split
    return metric, split, wanted
