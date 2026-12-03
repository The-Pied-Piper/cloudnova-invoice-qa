"""The Postgres adapter: cleaned invoices, rejects and embeddings in pgvector."""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

import psycopg
from pgvector import Vector as PgVector
from pgvector.psycopg import register_vector
from psycopg.conninfo import conninfo_to_dict
from psycopg.rows import class_row
from psycopg.types.json import Jsonb

from cloudnova.application.errors import (
    DatabaseUnreachable,
    InvalidConnectionString,
    StoreFailure,
)
from cloudnova.application.ports import NearestInvoices, Vector
from cloudnova.domain.invoice import (
    BillingCycle,
    Currency,
    Invoice,
    PaymentMethod,
    Plan,
    Region,
    Rejection,
    Status,
)

CONNECT_TIMEOUT_SECONDS = 10

# Account names are matched with the database's `lower()` on both sides. The
# in-memory store folds case with Python's `casefold`, which differs for a few
# letters (for example `ß`); the 200 account names in the export are plain ASCII,
# so both rules give the same result on this data.
_ACCOUNT_MATCH = "lower(account_name) = lower(%s)"

_FAILURE_MESSAGE = "the database could not complete the operation"

_COLUMNS = (
    "row_number",
    "raw_values",
    "invoice_id",
    "account_id",
    "account_name",
    "contact_email",
    "region",
    "industry",
    "plan",
    "billing_cycle",
    "seats",
    "currency",
    "amount",
    "discount_pct",
    "status",
    "payment_method",
    "signup_date",
    "invoice_date",
    "churned",
    "csat_score",
    "support_tickets",
    "amount_usd",
    "mrr_usd",
    "recognised_usd",
)


@dataclass(frozen=True, slots=True)
class _Row:
    """One row of the invoices table; the fields follow `_COLUMNS`."""

    row_number: int
    raw_values: dict[str, str]
    invoice_id: str
    account_id: str
    account_name: str
    contact_email: str | None
    region: str
    industry: str | None
    plan: str
    billing_cycle: str
    seats: int
    currency: str
    amount: Decimal
    discount_pct: Decimal
    status: str
    payment_method: str | None
    signup_date: date
    invoice_date: date
    churned: bool
    csat_score: int | None
    support_tickets: int
    amount_usd: Decimal
    mrr_usd: Decimal
    recognised_usd: Decimal


_SELECT = f"SELECT {', '.join(_COLUMNS)} FROM invoices"


class PostgresInvoiceStore:
    """The invoice store on a Postgres database with the pgvector extension."""

    def __init__(self, database_url: str, vector_size: int) -> None:
        self._database_url = database_url
        self._vector_size = vector_size
        self._connect().close()

    def replace_all(
        self,
        invoices: Sequence[Invoice],
        vectors: Sequence[Vector],
        rejections: Sequence[Rejection],
    ) -> None:
        """Replace all contents in one transaction, creating the tables anew."""
        if len(invoices) != len(vectors):
            raise ValueError("there must be one vector per invoice")
        try:
            placeholders = ", ".join(["%s"] * (len(_COLUMNS) + 1))
            with self._connect() as conn:
                conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
                register_vector(conn)
                conn.execute("DROP TABLE IF EXISTS invoices, rejects")
                conn.execute(
                    "CREATE TABLE invoices ("
                    "row_number integer NOT NULL, raw_values jsonb NOT NULL, "
                    "invoice_id text PRIMARY KEY, account_id text NOT NULL, "
                    "account_name text NOT NULL, contact_email text, "
                    "region text NOT NULL, industry text, plan text NOT NULL, "
                    "billing_cycle text NOT NULL, seats integer NOT NULL, "
                    "currency text NOT NULL, amount numeric NOT NULL, "
                    "discount_pct numeric NOT NULL, status text NOT NULL, "
                    "payment_method text, signup_date date NOT NULL, "
                    "invoice_date date NOT NULL, churned boolean NOT NULL, "
                    "csat_score integer, support_tickets integer NOT NULL, "
                    "amount_usd numeric NOT NULL, mrr_usd numeric NOT NULL, "
                    "recognised_usd numeric NOT NULL, "
                    f"embedding vector({int(self._vector_size)}) NOT NULL)".encode()
                )
                conn.execute(
                    "CREATE TABLE rejects (row_number integer PRIMARY KEY, "
                    "raw_values jsonb NOT NULL, reasons jsonb NOT NULL)"
                )
                conn.cursor().executemany(
                    f"INSERT INTO invoices ({', '.join(_COLUMNS)}, embedding) "
                    f"VALUES ({placeholders})".encode(),
                    [
                        (*_values(invoice), PgVector(list(vector)))
                        for invoice, vector in zip(invoices, vectors, strict=True)
                    ],
                )
                conn.cursor().executemany(
                    "INSERT INTO rejects (row_number, raw_values, reasons) "
                    "VALUES (%s, %s, %s)",
                    [
                        (
                            rejection.row_number,
                            Jsonb(dict(rejection.raw_values)),
                            Jsonb(
                                [
                                    {
                                        "field": problem.field,
                                        "value": problem.value,
                                        "expected": problem.expected,
                                    }
                                    for problem in rejection.problems
                                ]
                            ),
                        )
                        for rejection in rejections
                    ],
                )
        except (psycopg.Error, UnicodeError) as error:
            raise StoreFailure(_FAILURE_MESSAGE) from error

    def all_invoices(self) -> list[Invoice]:
        """Return every cleaned invoice, in row order."""
        try:
            with self._connect() as conn:
                if not _has_invoices_table(conn):
                    return []
                rows = (
                    conn.cursor(row_factory=class_row(_Row))
                    .execute(f"{_SELECT} ORDER BY row_number".encode())
                    .fetchall()
                )
            return [_invoice(row) for row in rows]
        except (psycopg.Error, UnicodeError) as error:
            raise StoreFailure(_FAILURE_MESSAGE) from error

    def nearest(
        self, vector: Vector, limit: int, account_name: str | None = None
    ) -> NearestInvoices:
        """Return up to `limit` invoices nearest by cosine distance, nearest first."""
        if limit < 0:
            raise ValueError("the limit must not be negative")
        try:
            where = "" if account_name is None else f" WHERE {_ACCOUNT_MATCH}"
            account = [] if account_name is None else [account_name]
            with self._connect() as conn:
                if not _has_invoices_table(conn):
                    return NearestInvoices(invoices=(), matched=0)
                register_vector(conn)
                counted = conn.execute(
                    f"SELECT count(*) FROM invoices{where}".encode(), account
                ).fetchone()
                query = (
                    f"{_SELECT}{where} ORDER BY embedding <=> %s, row_number LIMIT %s"
                )
                rows = (
                    conn.cursor(row_factory=class_row(_Row))
                    .execute(query.encode(), [*account, PgVector(list(vector)), limit])
                    .fetchall()
                )
            matched = 0 if counted is None else int(counted[0])
            return NearestInvoices(
                invoices=tuple(_invoice(row) for row in rows), matched=matched
            )
        except (psycopg.Error, UnicodeError) as error:
            raise StoreFailure(_FAILURE_MESSAGE) from error

    def get_invoice(self, invoice_id: str) -> Invoice | None:
        """Return one invoice by ID, or None if there is none."""
        try:
            with self._connect() as conn:
                if not _has_invoices_table(conn):
                    return None
                row = (
                    conn.cursor(row_factory=class_row(_Row))
                    .execute(f"{_SELECT} WHERE invoice_id = %s".encode(), [invoice_id])
                    .fetchone()
                )
            return None if row is None else _invoice(row)
        except (psycopg.Error, UnicodeError) as error:
            raise StoreFailure(_FAILURE_MESSAGE) from error

    def _connect(self) -> psycopg.Connection:
        try:
            return psycopg.connect(
                self._database_url, connect_timeout=CONNECT_TIMEOUT_SECONDS
            )
        except psycopg.OperationalError:
            # The driver's own text is dropped: it can quote the connection string.
            raise DatabaseUnreachable(_unreachable(self._database_url)) from None
        except psycopg.Error, UnicodeError:
            raise InvalidConnectionString(
                "the connection string cannot be used"
            ) from None


# An address whose every part can be told apart with certainty: the user name and
# the password hold none of the characters that separate the parts of an address.
_PLAIN_ADDRESS = re.compile(
    r"""
    postgres(?:ql)?://
    (?: [A-Za-z0-9._~%-]+ (?: : [A-Za-z0-9._~%!$&'()*+;=-]* )? @ )?
    (?P<host> \[ [0-9A-Fa-f:.]+ \] | [A-Za-z0-9._-]+ )?
    (?: : [0-9]+ )?
    (?: / [^?#@]* )?
    (?: \? [^#]* )?
    """,
    re.VERBOSE,
)


def _unreachable(database_url: str) -> str:
    host = _host(database_url)
    if host is None:
        return "cannot reach the database; its host cannot be shown safely"
    return f"cannot reach the database at host {host}"


def _host(database_url: str) -> str | None:
    """The host to name in a message, or None when none is safe to show.

    A password may hold any character, and one that holds a separator (`@`, `:`,
    `/`, `?`, `#`, a comma) makes the driver read part of the password as the
    host. So a host is named only for a plain address, in which the password
    holds no separator and the host can be told apart with certainty, and only
    when the driver reads the same host. Every other connection string names none.
    """
    plain = _PLAIN_ADDRESS.fullmatch(database_url)
    if plain is None:
        return None
    host = (plain["host"] or "localhost").strip("[]")
    try:
        parsed = conninfo_to_dict(database_url).get("host")
    except psycopg.Error, ValueError:
        return None
    return host if (parsed or "localhost") == host else None


def _has_invoices_table(conn: psycopg.Connection) -> bool:
    row = conn.execute("SELECT to_regclass('invoices')").fetchone()
    return row is not None and row[0] is not None


def _values(invoice: Invoice) -> tuple[object, ...]:
    return (
        invoice.row_number,
        Jsonb(dict(invoice.raw_values)),
        invoice.invoice_id,
        invoice.account_id,
        invoice.account_name,
        invoice.contact_email,
        invoice.region.value,
        invoice.industry,
        invoice.plan.value,
        invoice.billing_cycle.value,
        invoice.seats,
        invoice.currency.value,
        invoice.amount,
        invoice.discount_pct,
        invoice.status.value,
        None if invoice.payment_method is None else invoice.payment_method.value,
        invoice.signup_date,
        invoice.invoice_date,
        invoice.churned,
        invoice.csat_score,
        invoice.support_tickets,
        invoice.amount_usd,
        invoice.mrr_usd,
        invoice.recognised_usd,
    )


def _invoice(row: _Row) -> Invoice:
    return Invoice(
        row_number=row.row_number,
        raw_values=row.raw_values,
        invoice_id=row.invoice_id,
        account_id=row.account_id,
        account_name=row.account_name,
        contact_email=row.contact_email,
        region=Region(row.region),
        industry=row.industry,
        plan=Plan(row.plan),
        billing_cycle=BillingCycle(row.billing_cycle),
        seats=row.seats,
        currency=Currency(row.currency),
        amount=row.amount,
        discount_pct=row.discount_pct,
        status=Status(row.status),
        payment_method=(
            None if row.payment_method is None else PaymentMethod(row.payment_method)
        ),
        signup_date=row.signup_date,
        invoice_date=row.invoice_date,
        churned=row.churned,
        csat_score=row.csat_score,
        support_tickets=row.support_tickets,
        amount_usd=row.amount_usd,
        mrr_usd=row.mrr_usd,
        recognised_usd=row.recognised_usd,
    )
