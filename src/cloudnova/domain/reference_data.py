"""List prices and FX rates, copied as the briefing prints them."""

from decimal import Decimal
from types import MappingProxyType

# USD per seat per month.
LIST_PRICES: MappingProxyType[str, Decimal] = MappingProxyType(
    {
        "starter": Decimal("49"),
        "pro": Decimal("99"),
        "enterprise": Decimal("299"),
    }
)

# Units of the currency per one USD; USD itself is 1.
FX_RATES: MappingProxyType[str, Decimal] = MappingProxyType(
    {
        "USD": Decimal("1"),
        "EUR": Decimal("1.08"),
        "GBP": Decimal("1.27"),
    }
)
