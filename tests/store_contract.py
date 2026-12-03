"""The invoice store contract: tests any `InvoiceStore` must pass.

To run it against an adapter, subclass `InvoiceStoreContract` in a test module,
named `Test...`, and override the `store` fixture to return a new, empty store of
the adapter. Override `vector_size` if the adapter's vectors have another length.
"""

import math

import pytest
from conftest import RowFactory

from cloudnova.application.ports import InvoiceStore, Vector
from cloudnova.domain.cleaning import clean_row
from cloudnova.domain.invoice import Invoice, Rejection


def make_invoice(raw_row: RowFactory, number: int, account_name: str) -> Invoice:
    """Row 1 of the export as invoice `INV-1000nn` of the named account."""
    invoice = clean_row(
        raw_row(
            row_number=number,
            invoice_id=f"INV-{100000 + number}",
            account_name=account_name,
        )
    )
    assert isinstance(invoice, Invoice)
    return invoice


def vector_at(angle: float, size: int) -> Vector:
    """A unit vector turned `angle` radians from the first axis."""
    return [math.cos(angle), math.sin(angle)] + [0.0] * (size - 2)


class InvoiceStoreContract:
    @pytest.fixture
    def store(self) -> InvoiceStore:
        raise NotImplementedError("override `store` to build the adapter's store")

    @pytest.fixture
    def vector_size(self) -> int:
        return 8

    @pytest.fixture
    def invoices(self, raw_row: RowFactory) -> list[Invoice]:
        """Six invoices: 1, 3 and 5 are Acme Ltd, 2 and 4 Globex, 6 Initech Corp."""
        names = ["Acme Ltd", "Globex", "Acme Ltd", "Globex", "Acme Ltd", "Initech Corp"]
        return [make_invoice(raw_row, n, name) for n, name in enumerate(names, 1)]

    @pytest.fixture
    def vectors(self, invoices: list[Invoice], vector_size: int) -> list[Vector]:
        """Invoice n lies n * 0.1 radians from the query `vector_at(0.0, ...)`."""
        return [vector_at(0.1 * n, vector_size) for n, _ in enumerate(invoices, 1)]

    @pytest.fixture
    def query(self, vector_size: int) -> Vector:
        return vector_at(0.0, vector_size)

    def test_all_invoices_returns_what_was_stored(
        self, store: InvoiceStore, invoices: list[Invoice], vectors: list[Vector]
    ) -> None:
        store.replace_all(invoices, vectors, [])

        assert sorted(store.all_invoices(), key=lambda i: i.row_number) == invoices

    def test_an_empty_store_holds_no_invoices(self, store: InvoiceStore) -> None:
        assert store.all_invoices() == []

    def test_replacing_again_leaves_only_the_new_contents(
        self, store: InvoiceStore, invoices: list[Invoice], vectors: list[Vector]
    ) -> None:
        store.replace_all(invoices, vectors, [])

        store.replace_all(invoices[:2], vectors[:2], [])

        assert sorted(store.all_invoices(), key=lambda i: i.row_number) == invoices[:2]
        assert store.get_invoice(invoices[5].invoice_id) is None

    def test_replacing_with_nothing_empties_the_store(
        self, store: InvoiceStore, invoices: list[Invoice], vectors: list[Vector]
    ) -> None:
        store.replace_all(invoices, vectors, [])

        store.replace_all([], [], [])

        assert store.all_invoices() == []

    def test_replace_accepts_rejections(
        self,
        store: InvoiceStore,
        invoices: list[Invoice],
        vectors: list[Vector],
        raw_row: RowFactory,
    ) -> None:
        rejected = Rejection(
            row_number=7, raw_values=raw_row(row_number=7).values, problems=()
        )

        store.replace_all(invoices, vectors, [rejected])

        assert len(store.all_invoices()) == len(invoices)

    def test_nearest_returns_the_requested_number_nearest_first(
        self,
        store: InvoiceStore,
        invoices: list[Invoice],
        vectors: list[Vector],
        query: Vector,
    ) -> None:
        store.replace_all(invoices, vectors, [])

        found = store.nearest(query, 3)

        assert [i.invoice_id for i in found.invoices] == [
            "INV-100001",
            "INV-100002",
            "INV-100003",
        ]
        assert found.matched == 6

    def test_nearest_orders_by_cosine_distance_not_by_length(
        self, store: InvoiceStore, invoices: list[Invoice], vector_size: int
    ) -> None:
        # The same directions as the invoices' order, but the nearest one is the
        # shortest and the furthest one the longest: only the angle counts.
        lengths = [1.0, 50.0, 0.01, 7.0, 300.0, 2.0]
        vectors = [
            [x * length for x in vector_at(0.1 * n, vector_size)]
            for n, length in enumerate(lengths, 1)
        ]
        store.replace_all(invoices, vectors, [])

        found = store.nearest(vector_at(0.0, vector_size), 6)

        assert [i.row_number for i in found.invoices] == [1, 2, 3, 4, 5, 6]

    def test_asking_for_more_than_there_are_returns_all(
        self,
        store: InvoiceStore,
        invoices: list[Invoice],
        vectors: list[Vector],
        query: Vector,
    ) -> None:
        store.replace_all(invoices, vectors, [])

        found = store.nearest(query, 100)

        assert len(found.invoices) == 6
        assert found.matched == 6

    def test_a_limit_of_zero_returns_nothing_and_still_counts_the_matches(
        self,
        store: InvoiceStore,
        invoices: list[Invoice],
        vectors: list[Vector],
        query: Vector,
    ) -> None:
        store.replace_all(invoices, vectors, [])

        found = store.nearest(query, 0)

        assert found.invoices == ()
        assert found.matched == 6

    def test_a_limit_below_zero_is_refused(
        self,
        store: InvoiceStore,
        invoices: list[Invoice],
        vectors: list[Vector],
        query: Vector,
    ) -> None:
        store.replace_all(invoices, vectors, [])

        with pytest.raises(ValueError, match="limit"):
            store.nearest(query, -1)

    def test_nearest_of_an_empty_store_matches_nothing(
        self, store: InvoiceStore, query: Vector
    ) -> None:
        found = store.nearest(query, 5)

        assert found.invoices == ()
        assert found.matched == 0

    def test_an_account_name_in_another_case_searches_only_that_account(
        self,
        store: InvoiceStore,
        invoices: list[Invoice],
        vectors: list[Vector],
        query: Vector,
    ) -> None:
        store.replace_all(invoices, vectors, [])

        found = store.nearest(query, 2, account_name="aCME ltd")

        assert [i.invoice_id for i in found.invoices] == ["INV-100001", "INV-100003"]
        assert found.matched == 3

    def test_the_count_matched_is_the_accounts_count_not_the_limit(
        self,
        store: InvoiceStore,
        invoices: list[Invoice],
        vectors: list[Vector],
        query: Vector,
    ) -> None:
        store.replace_all(invoices, vectors, [])

        found = store.nearest(query, 1, account_name="GLOBEX")

        assert [i.invoice_id for i in found.invoices] == ["INV-100002"]
        assert found.matched == 2

    def test_an_unknown_account_matches_nothing(
        self,
        store: InvoiceStore,
        invoices: list[Invoice],
        vectors: list[Vector],
        query: Vector,
    ) -> None:
        store.replace_all(invoices, vectors, [])

        found = store.nearest(query, 5, account_name="No Such Account")

        assert found.invoices == ()
        assert found.matched == 0

    def test_one_invoice_by_id(
        self, store: InvoiceStore, invoices: list[Invoice], vectors: list[Vector]
    ) -> None:
        store.replace_all(invoices, vectors, [])

        assert store.get_invoice("INV-100004") == invoices[3]

    def test_an_unknown_id_gives_nothing(
        self, store: InvoiceStore, invoices: list[Invoice], vectors: list[Vector]
    ) -> None:
        store.replace_all(invoices, vectors, [])

        assert store.get_invoice("INV-999999") is None
