"""The search tool: nearest invoices, the cap, an account filter, one invoice by ID."""

import re
from collections.abc import Mapping, Sequence

import pytest
from conftest import RowFactory
from fakes import FakeEmbedder, InMemoryInvoiceStore
from store_contract import make_invoice, vector_at

from cloudnova.application.ports import InvoiceStore, Vector
from cloudnova.application.search_tool import build_search_tool
from cloudnova.application.tool import JsonValue, Tool, ToolResult
from cloudnova.domain.invoice import Invoice

TOP_K = 200
LEDGER_SIZE = 1000
INITECH_INVOICES = 21


class AxisEmbedder(FakeEmbedder):
    """Every query lies on the first axis, and records the queries it was given."""

    def __init__(self) -> None:
        super().__init__()
        self.queries: list[str] = []

    def embed_query(self, text: str) -> Vector:
        self.queries.append(text)
        return vector_at(0.0, self.vector_size())


def account_of(number: int) -> str:
    if number <= INITECH_INVOICES:
        return "Initech Corp"
    if number <= INITECH_INVOICES + 4:
        return "Initech Holdings"
    return "Acme Ltd"


@pytest.fixture
def ledger(raw_row: RowFactory) -> list[Invoice]:
    """1,000 invoices INV-100001 to INV-101000; invoice n lies n * 0.001 radians
    from the query, so the nearest are in ascending order of number."""
    return [make_invoice(raw_row, n, account_of(n)) for n in range(1, LEDGER_SIZE + 1)]


@pytest.fixture
def store(ledger: list[Invoice]) -> InvoiceStore:
    store = InMemoryInvoiceStore()
    store.replace_all(
        ledger, [vector_at(0.001 * n, 8) for n in range(1, len(ledger) + 1)], []
    )
    return store


@pytest.fixture
def embedder() -> AxisEmbedder:
    return AxisEmbedder()


@pytest.fixture
def search(store: InvoiceStore, embedder: AxisEmbedder) -> Tool:
    return build_search_tool(store, embedder, TOP_K)


def ids(first: int, last: int) -> tuple[str, ...]:
    return tuple(f"INV-{100000 + n}" for n in range(first, last + 1))


def lines_of(result: ToolResult) -> list[str]:
    return result.text.splitlines()


def invoice_lines(result: ToolResult) -> list[str]:
    return [line for line in lines_of(result) if "INV-" in line]


def fields_of(invoice: Invoice) -> list[str]:
    """What the model is told about an invoice; money is decimal text."""
    return [
        invoice.invoice_id,
        invoice.account_name,
        invoice.invoice_date.isoformat(),
        invoice.status.value,
        invoice.plan.value,
        invoice.billing_cycle.value,
        str(invoice.seats),
        invoice.currency.value,
        str(invoice.amount),
        str(invoice.amount_usd),
        invoice.region.value,
        str(invoice.discount_pct),
        str(invoice.csat_score),
    ]


def test_the_tool_is_called_search_with_a_description_and_a_schema(
    search: Tool,
) -> None:
    assert search.name == "search"
    assert re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", search.name)
    assert search.description.strip()
    assert search.input_schema["type"] == "object"


def test_the_schema_has_four_described_inputs_and_requires_none_of_them(
    search: Tool,
) -> None:
    properties = search.input_schema["properties"]
    assert isinstance(properties, dict)
    assert set(properties) == {"query", "limit", "account_name", "invoice_id"}
    types = {
        name: value["type"]
        for name, value in properties.items()
        if isinstance(value, dict)
    }
    assert types == {
        "query": "string",
        "limit": "integer",
        "account_name": "string",
        "invoice_id": "string",
    }
    for value in properties.values():
        assert isinstance(value, dict)
        description = value["description"]
        assert isinstance(description, str)
        assert description.strip()
    assert search.input_schema.get("required", []) == []


def test_a_search_for_five_returns_the_five_nearest(
    search: Tool, embedder: AxisEmbedder, ledger: list[Invoice]
) -> None:
    result = search.function({"query": "most recent invoice", "limit": 5})

    assert result.invoice_ids == ids(1, 5)
    assert not result.is_error
    assert embedder.queries == ["most recent invoice"]
    assert lines_of(result)[0] == "Showing 5 of 1,000 invoices, nearest first"
    assert len(invoice_lines(result)) == 5


def test_each_invoice_is_one_line_in_nearest_first_order_with_its_cleaned_fields(
    search: Tool, ledger: list[Invoice]
) -> None:
    result = search.function({"query": "q", "limit": 3})

    found = invoice_lines(result)
    assert len(found) == 3
    for line, invoice in zip(found, ledger[:3], strict=True):
        for expected in fields_of(invoice):
            assert expected in line, f"{expected!r} missing from {line!r}"
    assert [line.split("INV-")[1][:6] for line in found] == [
        "100001",
        "100002",
        "100003",
    ]


def test_money_is_written_as_decimal_text(search: Tool) -> None:
    result = search.function({"query": "q", "limit": 1})

    assert "52920.00" in result.text
    assert "49000.00" in result.text


def test_the_request_line_names_the_query_and_the_number_of_results(
    search: Tool,
) -> None:
    result = search.function({"query": "refunded invoices", "limit": 5})

    assert result.request_line == 'query "refunded invoices", 5 results'


def test_a_request_above_the_cap_is_cut_to_the_cap_and_the_result_says_so(
    search: Tool,
) -> None:
    result = search.function({"query": "q", "limit": 500})

    assert result.invoice_ids == ids(1, 200)
    assert len(invoice_lines(result)) == 200
    assert lines_of(result)[0] == "Showing 200 of 1,000 invoices, nearest first"
    assert "cut" in result.text.lower()
    assert "500" in result.text
    assert "200" in result.text
    assert result.request_line == 'query "q", 500 results'
    assert not result.is_error


def test_a_request_within_the_cap_carries_no_cut_note(search: Tool) -> None:
    result = search.function({"query": "q", "limit": 200})

    assert len(result.invoice_ids) == 200
    assert "cut" not in result.text.lower()


def test_the_cap_is_the_one_the_tool_was_built_with(
    store: InvoiceStore, embedder: AxisEmbedder
) -> None:
    search = build_search_tool(store, embedder, 7)

    result = search.function({"query": "q", "limit": 50})

    assert result.invoice_ids == ids(1, 7)
    assert "cut" in result.text.lower()


def test_a_request_for_more_than_the_ledger_holds_returns_it_all(
    raw_row: RowFactory, embedder: AxisEmbedder
) -> None:
    invoices = [make_invoice(raw_row, n, "Acme Ltd") for n in range(1, 4)]
    store = InMemoryInvoiceStore()
    store.replace_all(invoices, [vector_at(0.1 * n, 8) for n in range(1, 4)], [])
    search = build_search_tool(store, embedder, TOP_K)

    result = search.function({"query": "q", "limit": 10})

    assert result.invoice_ids == ids(1, 3)
    assert lines_of(result)[0] == "Showing 3 of 3 invoices, nearest first"
    assert "cut" not in result.text.lower()


def test_an_account_name_in_another_case_searches_only_that_account(
    search: Tool,
) -> None:
    result = search.function(
        {"query": "refunds", "limit": 5, "account_name": "initech corp"}
    )

    assert result.invoice_ids == ids(1, 5)
    assert lines_of(result)[0] == "Initech Corp has 21 invoices; showing 5"
    assert result.request_line == 'query "refunds", account "initech corp", 5 results'
    assert not result.is_error


def test_a_request_for_more_than_the_account_has_shows_them_all(
    search: Tool,
) -> None:
    result = search.function(
        {"query": "most recent invoice", "limit": 30, "account_name": "Initech Corp"}
    )

    assert result.invoice_ids == ids(1, 21)
    assert lines_of(result)[0] == "Initech Corp has 21 invoices; showing 21"
    assert result.request_line == (
        'query "most recent invoice", account "Initech Corp", 30 results'
    )


def test_the_cap_applies_to_an_account_search_too(
    store: InvoiceStore, embedder: AxisEmbedder
) -> None:
    search = build_search_tool(store, embedder, 10)

    result = search.function(
        {"query": "q", "limit": 20, "account_name": "Initech Corp"}
    )

    assert result.invoice_ids == ids(1, 10)
    assert lines_of(result)[0] == "Initech Corp has 21 invoices; showing 10"
    assert "cut" in result.text.lower()


def test_a_name_that_matches_no_account_lists_the_names_containing_the_text(
    search: Tool,
) -> None:
    result = search.function({"query": "q", "limit": 5, "account_name": "INITECH"})

    assert result.invoice_ids == ()
    assert not result.is_error
    assert invoice_lines(result) == []
    corp = result.text.index("Initech Corp")
    holdings = result.text.index("Initech Holdings")
    assert corp < holdings
    assert "Acme Ltd" not in result.text


def test_a_name_that_no_account_contains_says_so(search: Tool) -> None:
    result = search.function({"query": "q", "limit": 5, "account_name": "zzz"})

    assert result.invoice_ids == ()
    assert not result.is_error
    assert "zzz" in result.text
    assert "no account" in result.text.lower()
    assert "Acme Ltd" not in result.text


def test_an_invoice_id_fetches_that_one_invoice_without_a_search(
    search: Tool, embedder: AxisEmbedder, ledger: list[Invoice]
) -> None:
    result = search.function({"invoice_id": "INV-100003"})

    assert result.invoice_ids == ("INV-100003",)
    assert not result.is_error
    assert embedder.queries == []
    (line,) = invoice_lines(result)
    for expected in fields_of(ledger[2]):
        assert expected in line
    assert result.request_line == 'invoice "INV-100003"'


def test_an_invoice_id_wins_over_a_query_and_a_limit(
    search: Tool, embedder: AxisEmbedder
) -> None:
    result = search.function(
        {"invoice_id": "INV-100003", "query": "q", "limit": 5, "account_name": "Acme"}
    )

    assert result.invoice_ids == ("INV-100003",)
    assert embedder.queries == []


def test_an_invoice_id_nobody_has_is_a_normal_result_that_says_so(
    search: Tool,
) -> None:
    result = search.function({"invoice_id": "INV-999999"})

    assert result.invoice_ids == ()
    assert not result.is_error
    assert "INV-999999" in result.text
    assert "no invoice" in result.text.lower()


INVALID_INPUTS: list[tuple[Mapping[str, JsonValue], Sequence[str]]] = [
    ({}, ["query", "invoice_id"]),
    ({"query": "refunds"}, ["limit"]),
    ({"limit": 5}, ["query"]),
    ({"query": "refunds", "limit": 0}, ["limit"]),
    ({"query": "refunds", "limit": -3}, ["limit"]),
    ({"query": "refunds", "limit": "5"}, ["limit"]),
    ({"query": "refunds", "limit": 2.5}, ["limit"]),
    ({"query": "refunds", "limit": True}, ["limit"]),
    ({"query": 5, "limit": 5}, ["query"]),
    ({"query": "refunds", "limit": 5, "account_name": 7}, ["account_name"]),
    ({"query": "refunds", "limit": 5, "bogus": 1}, ["bogus", "account_name"]),
    ({"invoice_id": 5}, ["invoice_id"]),
]


@pytest.mark.parametrize(("arguments", "named"), INVALID_INPUTS)
def test_invalid_input_comes_back_as_an_error_result_naming_the_valid_choices(
    search: Tool,
    embedder: AxisEmbedder,
    arguments: Mapping[str, JsonValue],
    named: Sequence[str],
) -> None:
    result = search.function(arguments)

    assert result.is_error
    assert result.invoice_ids == ()
    for name in named:
        assert name in result.text
    assert embedder.queries == []
