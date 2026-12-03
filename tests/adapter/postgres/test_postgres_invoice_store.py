"""The Postgres adapter, against a real pgvector database of its own."""

import datetime
import traceback
from collections.abc import Callable
from dataclasses import replace
from decimal import Decimal

import psycopg
import pytest
from conftest import RowFactory
from database import UNPARSEABLE_URLS, clean_database, drop_vector_extension
from store_contract import InvoiceStoreContract, make_invoice, vector_at

from cloudnova.adapter.postgres import PostgresInvoiceStore
from cloudnova.application import errors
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


def with_nul(
    invoices: list[Invoice], vectors: list[Vector]
) -> tuple[list[Invoice], list[Vector]]:
    return [replace(invoices[0], account_name="Acme\x00Ltd")], vectors[:1]


@pytest.mark.parametrize("failing", [duplicated, too_short, with_nul])
def test_a_write_that_fails_raises_a_store_failure_and_leaves_what_the_store_held(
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

    with pytest.raises(errors.StoreFailure) as raised:
        store.replace_all(bad_invoices, bad_vectors, [])

    assert not isinstance(raised.value, psycopg.Error)
    assert str(raised.value)
    after = PostgresInvoiceStore(database_url=database_url, vector_size=SIZE)
    assert sorted_by_row(after) == before == invoices[2:5]
    assert scalar(database_url, "SELECT count(*) FROM rejects") == 1
    found = after.nearest(vector_at(0.0, SIZE), 10)
    assert found.matched == 3


def test_a_store_failure_is_an_application_error() -> None:
    assert issubclass(errors.StoreFailure, ApplicationError)


def test_a_different_number_of_vectors_than_invoices_is_a_callers_mistake(
    database_url: str, invoices: list[Invoice], vectors: list[Vector]
) -> None:
    store = PostgresInvoiceStore(database_url=database_url, vector_size=SIZE)
    store.replace_all(invoices[:2], vectors[:2], [])

    with pytest.raises(ValueError):
        store.replace_all(invoices[:3], vectors[:2], [])

    assert sorted_by_row(store) == invoices[:2]


UNREACHABLE = f"postgresql://someone:{SECRET}@127.0.0.1:1/nowhere"


def test_database_unreachable_is_an_application_error() -> None:
    assert issubclass(DatabaseUnreachable, ApplicationError)


def test_building_the_store_for_an_unreachable_server_raises_at_once(
    invoices: list[Invoice], vectors: list[Vector]
) -> None:
    with pytest.raises(DatabaseUnreachable) as raised:
        PostgresInvoiceStore(database_url=UNREACHABLE, vector_size=SIZE)

    assert "127.0.0.1" in str(raised.value)
    assert SECRET not in str(raised.value)


@pytest.mark.parametrize("url", ["postgresql://u:s3@cr3t@127.0.0.1:1/db"])
def test_a_password_with_an_at_sign_is_not_shown_as_the_host(url: str) -> None:
    with pytest.raises(DatabaseUnreachable) as raised:
        PostgresInvoiceStore(database_url=url, vector_size=SIZE)

    message = str(raised.value)
    assert "cannot be shown" in message
    assert "cr3t" not in message
    assert "s3" not in message


@pytest.mark.parametrize("url", UNPARSEABLE_URLS)
def test_a_connection_string_the_driver_refuses_gives_an_error_without_its_text(
    url: str,
) -> None:
    with pytest.raises(ApplicationError) as raised:
        PostgresInvoiceStore(database_url=url, vector_size=SIZE)

    assert not isinstance(raised.value, psycopg.Error)
    assert "s3cr3t" not in str(raised.value)
    assert "s3cr3t" not in repr(raised.value)


def everything_an_error_would_print(error: BaseException) -> str:
    """The message and the whole traceback, causes included."""
    return str(error) + "".join(traceback.format_exception(error))


@pytest.mark.parametrize(
    "url",
    [
        "postgresql://127.0.0.1:1/db?password=a@SeCrEt",
        "postgresql://u@127.0.0.1:1/db?password=SeCrEt@x",
        "postgresql://u:SeCrEt@127.0.0.1:1/db?application_name=SeCrEt@work",
        "postgresql://u:a@SeCrEt#x@127.0.0.1:1/db",
        "postgresql://u:a@SeCrEt:x@realhost.invalid/db",
        "postgresql://u:a@SeCrEt.com:5432@/db",
        "postgresql://u:a@SeCrEt.com/x@/db",
        "postgresql://u:@SeCrEt#@@127.0.0.1:1",
    ],
)
def test_no_part_of_a_password_is_ever_shown_as_the_host(url: str) -> None:
    with pytest.raises(ApplicationError) as raised:
        PostgresInvoiceStore(database_url=url, vector_size=SIZE)

    assert "SeCrEt" not in everything_an_error_would_print(raised.value)


def test_an_address_with_one_at_sign_names_its_host() -> None:
    # The address is held in a name so that the line that fails does not spell it.
    url = "postgresql://u:SeCrEt@127.0.0.1:1/db"

    with pytest.raises(DatabaseUnreachable) as raised:
        PostgresInvoiceStore(database_url=url, vector_size=SIZE)

    assert "127.0.0.1" in str(raised.value)
    assert "SeCrEt" not in everything_an_error_would_print(raised.value)


@pytest.mark.parametrize(
    ("url", "host"),
    [
        ("postgresql://u:pw@127.0.0.1:1/db", "127.0.0.1"),
        ("postgresql://u:pw@[::1]:1/db", "::1"),
        ("postgresql://127.0.0.1:1/db?password=a@SeCrEt", "127.0.0.1"),
        ("postgresql://u@127.0.0.1:1/db?password=SeCrEt@x", "127.0.0.1"),
    ],
)
def test_a_plain_address_names_its_host(url: str, host: str) -> None:
    with pytest.raises(DatabaseUnreachable) as raised:
        PostgresInvoiceStore(database_url=url, vector_size=SIZE)

    assert f"at host {host}" in str(raised.value)


@pytest.mark.parametrize(
    "url",
    [
        "host=127.0.0.1 port=1 password=SeCrEt",
        "postgresql://u:pa,SeCrEt.com/x@127.0.0.1:1/db",
        "postgresql://u:pw@127.0.0.1:1,127.0.0.2:1/db",
    ],
)
def test_any_other_connection_string_names_no_host(url: str) -> None:
    with pytest.raises(ApplicationError) as raised:
        PostgresInvoiceStore(database_url=url, vector_size=SIZE)

    assert "at host" not in str(raised.value)
    assert "SeCrEt" not in everything_an_error_would_print(raised.value)


def test_an_address_with_more_than_one_at_sign_names_no_host() -> None:
    # A password may hold `@`, and then the driver reads part of it as the host.
    url = "postgresql://u:a@SeCrEt.com@127.0.0.1:1/db"

    with pytest.raises(DatabaseUnreachable) as raised:
        PostgresInvoiceStore(database_url=url, vector_size=SIZE)

    message = str(raised.value)
    assert "cannot be shown" in message
    assert "127.0.0.1" not in message
    assert "SeCrEt" not in everything_an_error_would_print(raised.value)


@pytest.mark.parametrize(
    "url",
    [
        "postgresql://u:s3@cr3t@127.0.0.1:1/db",
        *UNPARSEABLE_URLS,
        "postgresql://u:s3cr3t@[::1/db",
        "sqlite://u:s3cr3t@x/db",
    ],
)
def test_nothing_an_error_would_print_holds_the_password(url: str) -> None:
    with pytest.raises(ApplicationError) as raised:
        PostgresInvoiceStore(database_url=url, vector_size=SIZE)

    shown = everything_an_error_would_print(raised.value)
    assert "s3cr3t" not in shown
    assert "cr3t" not in shown


@pytest.mark.parametrize(
    "url",
    [
        "postgresql://u:s3cr3t@db..example.com:5432/db",
        "postgresql://u:s3cr3t@.example.com:5432/db",
        "postgresql://u:s3cr3t@" + "a" * 70 + ":5432/db",
    ],
)
def test_a_host_name_that_cannot_be_looked_up_is_an_application_error(
    url: str,
) -> None:
    with pytest.raises(ApplicationError) as raised:
        PostgresInvoiceStore(database_url=url, vector_size=SIZE)

    assert "s3cr3t" not in everything_an_error_would_print(raised.value)


def test_text_the_database_cannot_take_is_a_store_failure(
    database_url: str, invoices: list[Invoice], vectors: list[Vector]
) -> None:
    store = PostgresInvoiceStore(database_url=database_url, vector_size=SIZE)
    store.replace_all(invoices, vectors, [])
    lone_surrogate = "\ud800"

    with pytest.raises(errors.StoreFailure):
        store.get_invoice(lone_surrogate)
    with pytest.raises(errors.StoreFailure):
        store.nearest(vector_at(0.0, SIZE), 3, account_name=lone_surrogate)
