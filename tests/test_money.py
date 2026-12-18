import pytest

from app.money import format_cents, parse_amount_to_cents


@pytest.mark.parametrize(
    ("text", "cents"),
    [
        ("1200.75", 120075),
        ("300", 30000),
        ("5800.5", 580050),
        ("0.01", 1),
        ("9999999999.99", 999999999999),
    ],
)
def test_valid_amounts(text, cents):
    assert parse_amount_to_cents(text) == cents


@pytest.mark.parametrize(
    "text",
    ["1.234", "-5", "0", "0.00", "", "abc", "1e3", "NaN", "1,200.75", " 5", "5\n", "+5", ".5", "5."]
    + ["12345678901", "٣"],  # 11 digits; an Arabic digit
)
def test_invalid_amounts(text):
    with pytest.raises(ValueError):
        parse_amount_to_cents(text)


@pytest.mark.parametrize(("cents", "text"), [(1325125, "13251.25"), (30000, "300.00"), (5, "0.05")])
def test_format_cents(cents, text):
    assert format_cents(cents) == text
