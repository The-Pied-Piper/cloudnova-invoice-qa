"""List prices and FX rates: `Decimal` constants copied as the briefing prints them."""

from decimal import Decimal

from cloudnova.domain.reference_data import FX_RATES, LIST_PRICES


def test_list_prices_are_the_briefings_per_seat_per_month_usd_prices() -> None:
    assert dict(LIST_PRICES) == {
        "starter": Decimal("49"),
        "pro": Decimal("99"),
        "enterprise": Decimal("299"),
    }


def test_fx_rates_are_the_briefings_with_usd_at_one() -> None:
    assert dict(FX_RATES) == {
        "USD": Decimal("1"),
        "EUR": Decimal("1.08"),
        "GBP": Decimal("1.27"),
    }


def test_every_value_is_a_decimal_printed_as_in_the_briefing() -> None:
    assert [str(price) for price in LIST_PRICES.values()] == ["49", "99", "299"]
    assert [str(rate) for rate in FX_RATES.values()] == ["1", "1.08", "1.27"]
    for value in [*LIST_PRICES.values(), *FX_RATES.values()]:
        assert isinstance(value, Decimal)


def test_annual_invoices_bill_ten_months_reconciles_the_worked_example() -> None:
    # Row 1: Starter, 100 seats, annual, EUR, no discount, amount 52,920.00.
    months_billed = 10
    amount = LIST_PRICES["starter"] * 100 * months_billed * FX_RATES["EUR"]

    assert amount == Decimal("52920.00")
