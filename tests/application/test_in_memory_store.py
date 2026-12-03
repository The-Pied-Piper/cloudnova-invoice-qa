"""The in-memory invoice store passes the invoice store contract."""

import pytest
from fakes import InMemoryInvoiceStore
from store_contract import InvoiceStoreContract

from cloudnova.application.ports import InvoiceStore


class TestInMemoryInvoiceStore(InvoiceStoreContract):
    @pytest.fixture
    def store(self) -> InvoiceStore:
        return InMemoryInvoiceStore()
