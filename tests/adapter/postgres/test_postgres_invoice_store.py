"""The Postgres adapter, against a real pgvector database of its own."""

import datetime
from collections.abc import Callable
from decimal import Decimal

import psycopg
import pytest
from conftest import RowFactory
from database import clean_database, drop_vector_extension
from store_contract import InvoiceStoreContract, make_invoice, vector_at

from cloudnova.adapter.postgres import PostgresInvoiceStore
from cloudnova.application.errors import ApplicationError, DatabaseUnreachable
from cloudnova.application.ports import InvoiceStore, Vector
from cloudnova.domain.invoice import (
    BillingCycle,
    Currency,
    Invoice,
    Plan,
    Problem,
    Region,
    Rejection,
    Status,
)

SIZE = 8
SECRET = "s3cr3tpw-9876"


@pytest.fixture
def database_url() -> str:
    return clean_database()


@pytest.fixture
def invoices(raw_row: RowFactory) -> list[Invoice]:
    names = ["Acme Ltd", "Globex", "Acme Ltd", "Globex", "Acme Ltd", "Initech Corp"]
    return [make_invoice(raw_row, n, name) for n, name in enumerate(names, 1)]


@pytest.fixture
def vectors(invoices: list[Invoice]) -> list[Vector]:
    return [vector_at(0.1 * n, SIZE) for n, _ in enumerate(invoices, 1)]


def rejection() -> Rejection:
    return Rejection(
        row_number=9,
        raw_values={"invoice_id": "INV-9", "region": "ANZ"},
        problems=(Problem(field="region", value="ANZ", expected="one of NA, EMEA"),),
    )


def scalar(url: str, query: str) -> object:
    with psycopg.connect(url) as conn:
        row = conn.execute(query.encode()).fetchone()
    assert row is not None
    return row[0]


def sorted_by_row(store: InvoiceStore) -> list[Invoice]:
    return sorted(store.all_invoices(), key=lambda invoice: invoice.row_number)


class TestPostgresInvoiceStore(InvoiceStoreContract):
    @pytest.fixture
    def store(self, database_url: str) -> InvoiceStore:
        return PostgresInvoiceStore(database_url=database_url, vector_size=SIZE)


def test_money_comes_back_as_decimal_dates_as_date_and_codes_as_their_enums(
    database_url: str, invoices: list[Invoice], vectors: list[Vector]
) -> None:
    store = PostgresInvoiceStore(database_url=database_url, vector_size=SIZE)
    store.replace_all(invoices, vectors, [])

    invoice = sorted_by_row(store)[0]

    for money in (invoice.amount, invoice.amount_usd, invoice.mrr_usd):
        assert type(money) is Decimal
    assert type(invoice.recognised_usd) is Decimal
    assert type(invoice.discount_pct) is Decimal
    assert type(invoice.invoice_date) is datetime.date
    assert type(invoice.signup_date) is datetime.date
    assert invoice.invoice_date == datetime.date(2026, 1, 16)
    assert invoice.region is Region.LATAM
    assert invoice.plan is Plan.STARTER
    assert invoice.billing_cycle is BillingCycle.ANNUAL
    assert invoice.currency is Currency.EUR
    assert invoice.status is Status.PENDING
    assert invoice.payment_method is None
    assert invoice.amount == Decimal("52920.00")
    assert invoice.amount_usd == Decimal("49000.00")


def test_the_invoices_table_holds_the_typed_values_the_raw_values_and_the_vector(
    database_url: str, invoices: list[Invoice], vectors: list[Vector]
) -> None:
    PostgresInvoiceStore(database_url=database_url, vector_size=SIZE).replace_all(
        invoices, vectors, []
    )

    with psycopg.connect(database_url) as conn:
        rows = conn.execute(
            "SELECT invoice_id, row_number, raw_values, amount_usd, recognised_usd, "
            "mrr_usd, vector_dims(embedding) FROM invoices ORDER BY row_number"
        ).fetchall()
        with_vector = conn.execute("SELECT count(embedding) FROM invoices").fetchone()

    assert [row[0] for row in rows] == [i.invoice_id for i in invoices]
    assert [row[1] for row in rows] == [1, 2, 3, 4, 5, 6]
    assert rows[0][2] == dict(invoices[0].raw_values)
    assert rows[0][3:6] == (
        invoices[0].amount_usd,
        invoices[0].recognised_usd,
        invoices[0].mrr_usd,
    )
    assert {row[6] for row in rows} == {SIZE}
    assert with_vector == (6,)


def test_a_rejection_is_stored_with_its_row_number_raw_values_and_reasons(
    database_url: str, invoices: list[Invoice], vectors: list[Vector]
) -> None:
    PostgresInvoiceStore(database_url=database_url, vector_size=SIZE).replace_all(
        invoices, vectors, [rejection()]
    )

    with psycopg.connect(database_url) as conn:
        rows = conn.execute(
            "SELECT row_number, raw_values, reasons FROM rejects"
        ).fetchall()

    assert rows == [
        (
            9,
            {"invoice_id": "INV-9", "region": "ANZ"},
            [{"field": "region", "value": "ANZ", "expected": "one of NA, EMEA"}],
        )
    ]


def test_replacing_again_replaces_the_rejects_too(
    database_url: str, invoices: list[Invoice], vectors: list[Vector]
) -> None:
    store = PostgresInvoiceStore(database_url=database_url, vector_size=SIZE)
    store.replace_all(invoices, vectors, [rejection()])

    store.replace_all(invoices[:1], vectors[:1], [])

    assert scalar(database_url, "SELECT count(*) FROM rejects") == 0
    assert scalar(database_url, "SELECT count(*) FROM invoices") == 1


def test_a_new_vector_size_needs_nothing_extra(
    database_url: str, invoices: list[Invoice], vectors: list[Vector]
) -> None:
    PostgresInvoiceStore(database_url=database_url, vector_size=SIZE).replace_all(
        invoices, vectors, []
    )
    wider = PostgresInvoiceStore(database_url=database_url, vector_size=384)

    wider.replace_all(invoices[:2], [vector_at(0.1, 384), vector_at(0.2, 384)], [])

    assert (
        scalar(database_url, "SELECT max(vector_dims(embedding)) FROM invoices") == 384
    )
    found = wider.nearest(vector_at(0.0, 384), 5)
    assert [i.invoice_id for i in found.invoices] == [
        invoices[0].invoice_id,
        invoices[1].invoice_id,
    ]


def test_a_database_that_was_never_ingested_reads_as_an_empty_store(
    database_url: str, invoices: list[Invoice]
) -> None:
    drop_vector_extension(database_url)
    store = PostgresInvoiceStore(database_url=database_url, vector_size=SIZE)

    assert store.all_invoices() == []
    assert store.nearest(vector_at(0.0, SIZE), 5).matched == 0
    assert (
        store.nearest(vector_at(0.0, SIZE), 5, account_name="Acme Ltd").invoices == ()
    )
    assert store.get_invoice(invoices[0].invoice_id) is None


def test_the_adapter_creates_the_extension_and_the_tables_itself(
    database_url: str, invoices: list[Invoice], vectors: list[Vector]
) -> None:
    drop_vector_extension(database_url)
    store = PostgresInvoiceStore(database_url=database_url, vector_size=SIZE)

    store.replace_all(invoices, vectors, [])

    assert sorted_by_row(store) == invoices


def duplicated(
    invoices: list[Invoice], vectors: list[Vector]
) -> tuple[list[Invoice], list[Vector]]:
    return [invoices[0], invoices[0]], [vectors[0], vectors[0]]


def too_short(
    invoices: list[Invoice], vectors: list[Vector]
) -> tuple[list[Invoice], list[Vector]]:
    return invoices[:2], [vectors[0], [0.5, 0.5, 0.5]]


@pytest.mark.parametrize("failing", [duplicated, too_short])
def test_a_write_that_fails_leaves_exactly_what_the_store_held(
    database_url: str,
    invoices: list[Invoice],
    vectors: list[Vector],
    failing: Callable[
        [list[Invoice], list[Vector]], tuple[list[Invoice], list[Vector]]
    ],
) -> None:
    store = PostgresInvoiceStore(database_url=database_url, vector_size=SIZE)
    store.replace_all(invoices[2:5], vectors[2:5], [rejection()])
    before = sorted_by_row(store)
    bad_invoices, bad_vectors = failing(invoices, vectors)

    with pytest.raises((psycopg.Error, ValueError)):
        store.replace_all(bad_invoices, bad_vectors, [])

    after = PostgresInvoiceStore(database_url=database_url, vector_size=SIZE)
    assert sorted_by_row(after) == before == invoices[2:5]
    assert scalar(database_url, "SELECT count(*) FROM rejects") == 1
    found = after.nearest(vector_at(0.0, SIZE), 10)
    assert found.matched == 3


UNREACHABLE = f"postgresql://someone:{SECRET}@127.0.0.1:1/nowhere"


def test_database_unreachable_is_an_application_error() -> None:
    assert issubclass(DatabaseUnreachable, ApplicationError)


@pytest.mark.parametrize(
    "operation", ["all_invoices", "nearest", "get_invoice", "replace_all"]
)
def test_an_unreachable_server_names_the_host_and_never_the_password(
    operation: str, invoices: list[Invoice], vectors: list[Vector]
) -> None:
    with pytest.raises(DatabaseUnreachable) as raised:
        store = PostgresInvoiceStore(database_url=UNREACHABLE, vector_size=SIZE)
        match operation:
            case "all_invoices":
                store.all_invoices()
            case "nearest":
                store.nearest(vector_at(0.0, SIZE), 5)
            case "get_invoice":
                store.get_invoice("INV-1")
            case _:
                store.replace_all(invoices, vectors, [])

    assert "127.0.0.1" in str(raised.value)
    assert SECRET not in str(raised.value)
