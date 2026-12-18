import re

# [0-9], not \d: \d also matches digits of other alphabets.
AMOUNT = re.compile(r"([0-9]{1,10})(?:\.([0-9]{1,2}))?")


def parse_amount_to_cents(text: str) -> int:
    match = AMOUNT.fullmatch(text)
    if not match:
        raise ValueError("amount must be dollars with at most 2 decimals, like 1200.75")
    dollars, decimals = match.groups(default="")
    cents = int(dollars) * 100 + int(decimals.ljust(2, "0"))  # "5" means 50 cents
    if cents == 0:
        raise ValueError("amount must be more than zero")
    return cents


def format_cents(cents: int) -> str:
    return f"{cents // 100}.{cents % 100:02d}"
