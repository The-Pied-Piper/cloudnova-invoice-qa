"""Shared fixtures."""

from pathlib import Path
from typing import TYPE_CHECKING, Protocol

import pytest

if TYPE_CHECKING:
    from cloudnova.domain.invoice import RawRow


class RowFactory(Protocol):
    """Builds a raw row: row 1 of the export with the named columns replaced."""

    def __call__(self, row_number: int = 1, **overrides: str) -> RawRow: ...


@pytest.fixture(scope="session")
def repo_root() -> Path:
    """The repository root, the folder that holds `tests/`."""
    return Path(__file__).resolve().parent.parent


ROW_1_VALUES = {
    "invoice_id": "INV-104380",
    "account_id": "ACC-8389",
    "account_name": "Initech Corp",
    "contact_email": "billing@initech.com",
    "region": "LATAM",
    "industry": "Education",
    "plan": "STARTER",
    "billing_cycle": "yearly",
    "seats": "100",
    "currency": "EUR",
    "amount": "52920.00",
    "discount_pct": "0",
    "status": "awaiting",
    "payment_method": "",
    "signup_date": "06/23/2023",
    "invoice_date": "01/16/2026",
    "churned": "N",
    "csat_score": "5",
    "support_tickets": "0",
}


@pytest.fixture
def raw_row() -> RowFactory:
    """Build a raw row: row 1 of the export, with the named columns replaced.

    `raw_row(row_number=3, status="void")` is row 3 with the status `void`.
    """

    from cloudnova.domain.invoice import RawRow

    def build(row_number: int = 1, **overrides: str) -> RawRow:
        unknown = set(overrides) - set(ROW_1_VALUES)
        assert not unknown, f"not columns of the export: {sorted(unknown)}"
        return RawRow(row_number=row_number, values={**ROW_1_VALUES, **overrides})

    return build
