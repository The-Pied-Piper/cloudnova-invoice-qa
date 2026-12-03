"""The `sum`, `count` and `average` tools over a small ledger, through the store."""

import re

import pytest
from conftest import RowFactory
from fakes import InMemoryInvoiceStore
from invoice_builders import build_invoice

from cloudnova.application.calculation_tools import build_calculation_tools
from cloudnova.application.tool import JsonValue, Tool, ToolResult
from cloudnova.domain.invoice import Invoice

# The ledger. Accounts derived from it (latest invoice in brackets):
#   Acme Ltd   pro         NA    not churned  MRR 990.00   no CSAT  (INV-100003)
#   Globex     starter     EMEA  churned      MRR 0        CSAT 2   (INV-100005)
#   Initech    enterprise  APAC  not churned  MRR 1495.00  CSAT 5   (INV-100006)
# Invoice 7 is Initech's oldest although it has the highest number.


@pytest.fixture
def invoices(raw_row: RowFactory) -> list[Invoice]:
    def make(number: int, account: str, **overrides: str) -> Invoice:
        return build_invoice(raw_row, number, account, **overrides)

    return [
        make(1, "Acme Ltd", invoice_date="03/10/2025", amount="$1,000.00"),
        make(
            2,
            "Acme Ltd",
            invoice_date="01/15/2026",
            status="refunded",
            amount="$-200.00",
            csat_score="4",
        ),
        make(
            3,
            "Acme Ltd",
            invoice_date="06/01/2026",
            status="pending",
            amount="$300.00",
            payment_method="",
            csat_score="",
        ),
        make(
            4,
            "Globex",
            invoice_date="02/01/2025",
            currency="EUR",
            amount="2160.00",
            plan="Starter",
            seats="20",
            region="EMEA",
            billing_cycle="annual",
            payment_method="ACH",
            csat_score="1",
        ),
        make(
            5,
            "Globex",
            invoice_date="02/01/2026",
            amount="$500.00",
            plan="Starter",
            seats="20",
            region="EMEA",
            payment_method="credit_card",
            churned="Y",
            csat_score="2",
        ),
        make(
            6,
            "Initech",
            invoice_date="05/05/2026",
            status="failed",
            currency="GBP",
            amount="889.00",
            plan="Enterprise",
            seats="5",
            region="APAC",
            billing_cycle="annual",
            csat_score="5",
        ),
        make(
            7,
            "Initech",
            invoice_date="04/04/2025",
            amount="$100.00",
            plan="Enterprise",
            seats="5",
            region="APAC",
            csat_score="5",
        ),
    ]


@pytest.fixture
def store(invoices: list[Invoice]) -> InMemoryInvoiceStore:
    store = InMemoryInvoiceStore()
    store.replace_all(invoices, [[0.0] * 8 for _ in invoices], [])
    return store


@pytest.fixture
def tools(store: InMemoryInvoiceStore) -> list[Tool]:
    return build_calculation_tools(store)


def run(tools: list[Tool], name: str, **arguments: JsonValue) -> ToolResult:
    (tool,) = [t for t in tools if t.name == name]
    return tool.function(arguments)


def plain(result: ToolResult) -> str:
    """The text with thousands separators removed, so figures compare as digits."""
    return result.text.replace(",", "")


def has_number(result: ToolResult, number: str) -> bool:
    pattern = rf"(?<![\d.]){re.escape(number)}(?:\.00)?(?!\d)"
    return re.search(pattern, plain(result)) is not None


def position(result: ToolResult, word: str) -> int:
    found = re.search(rf"\b{re.escape(word)}\b", result.text)
    assert found, f"{word!r} is not in {result.text!r}"
    return found.start()


# The list of tools


def test_the_tools_are_sum_count_and_average_in_that_order(tools: list[Tool]) -> None:
    assert [t.name for t in tools] == ["sum", "count", "average"]


def test_each_tool_has_a_description(tools: list[Tool]) -> None:
    assert all(t.description.strip() for t in tools)


def test_the_inputs_of_sum_and_average_are_records_field_filters_group_by_top_n(
    tools: list[Tool],
) -> None:
    for tool in tools:
        if tool.name == "count":
            continue
        assert tool.input_schema["type"] == "object"
        properties = tool.input_schema["properties"]
        assert isinstance(properties, dict)
        assert set(properties) == {"records", "field", "filters", "group_by", "top_n"}
        assert tool.input_schema["required"] == ["records", "field"]


def test_the_inputs_of_count_are_the_same_without_field(tools: list[Tool]) -> None:
    (count,) = [t for t in tools if t.name == "count"]

    properties = count.input_schema["properties"]

    assert count.input_schema["type"] == "object"
    assert isinstance(properties, dict)
    assert set(properties) == {"records", "filters", "group_by", "top_n"}
    assert count.input_schema["required"] == ["records"]


def test_every_input_has_a_description(tools: list[Tool]) -> None:
    for tool in tools:
        properties = tool.input_schema["properties"]
        assert isinstance(properties, dict)
        for name, schema in properties.items():
            assert isinstance(schema, dict), name
            description = schema["description"]
            assert isinstance(description, str)
            assert description.strip(), name


def test_a_tool_reads_the_store_when_it_is_called_not_when_it_is_built(
    store: InMemoryInvoiceStore, tools: list[Tool], raw_row: RowFactory
) -> None:
    store.replace_all([build_invoice(raw_row, 50, "Other Co")], [[0.0] * 8], [])

    result = run(tools, "count", records="invoices")

    assert has_number(result, "1")
    assert result.invoice_ids == ("INV-100050",)


# sum


def test_sum_recognised_usd_is_the_paid_and_refunded_amounts(
    tools: list[Tool],
) -> None:
    result = run(tools, "sum", records="invoices", field="recognised_usd")

    assert not result.is_error
    assert "3400.00" in plain(result)


def test_sum_amount_usd_is_over_every_status(tools: list[Tool]) -> None:
    result = run(tools, "sum", records="invoices", field="amount_usd")

    assert "4400.00" in plain(result)


def test_recognised_usd_equals_amount_usd_over_paid_and_refunded(
    tools: list[Tool],
) -> None:
    recognised = run(tools, "sum", records="invoices", field="recognised_usd")
    amounts = run(
        tools,
        "sum",
        records="invoices",
        field="amount_usd",
        filters={"status": ["paid", "refunded"]},
    )

    assert "3400.00" in plain(recognised)
    assert "3400.00" in plain(amounts)


def test_sum_mrr_usd_and_seats_over_invoices(tools: list[Tool]) -> None:
    mrr = run(tools, "sum", records="invoices", field="mrr_usd")
    seats = run(tools, "sum", records="invoices", field="seats")

    assert "7920.00" in plain(mrr)
    assert has_number(seats, "80")


def test_sum_mrr_usd_over_accounts_counts_a_churned_account_as_0(
    tools: list[Tool],
) -> None:
    result = run(tools, "sum", records="accounts", field="mrr_usd")

    assert "2485.00" in plain(result)


def test_the_sum_and_its_records_are_reported_with_the_invoice_ids_in_order(
    tools: list[Tool],
) -> None:
    result = run(
        tools,
        "sum",
        records="invoices",
        field="amount_usd",
        filters={"region": "EMEA"},
    )

    assert "2500.00" in plain(result)
    assert has_number(result, "2")
    assert result.invoice_ids == ("INV-100004", "INV-100005")
    assert not result.is_error


def test_the_request_is_in_the_request_line_and_the_text(tools: list[Tool]) -> None:
    result = run(
        tools,
        "sum",
        records="invoices",
        field="amount_usd",
        filters={"region": "EMEA"},
    )

    for part in ("amount_usd", "EMEA"):
        assert part in result.request_line
        assert part in result.text
    assert "sum" in result.text
    assert "\n" not in result.request_line


def test_the_invoice_ids_are_in_ascending_order_whatever_the_ledger_order(
    tools: list[Tool],
) -> None:
    result = run(tools, "sum", records="invoices", field="seats")

    assert result.invoice_ids == tuple(f"INV-10000{n}" for n in range(1, 8))


@pytest.mark.parametrize(
    ("filters", "expected"),
    [
        ({"status": ["paid"]}, "3600.00"),
        ({"status": ["pending", "failed"]}, "1000.00"),
        ({"invoice_year": 2026}, "1300.00"),
        ({"invoice_year": 2025}, "3100.00"),
        ({"region": "EMEA"}, "2500.00"),
        ({"plan": "pro"}, "1100.00"),
        ({"billing_cycle": "annual"}, "2700.00"),
        ({"currency": "EUR"}, "2000.00"),
        ({"payment_method": "wire"}, "1600.00"),
        ({"account_name": ["Acme Ltd", "Globex"]}, "3600.00"),
        ({"account_name": ["acme ltd"]}, "1100.00"),
        ({"region": "NA", "status": ["paid"]}, "1000.00"),
        ({"plan": "enterprise", "invoice_year": 2026}, "700.00"),
    ],
)
def test_each_invoice_filter_selects_exactly_the_matching_invoices(
    tools: list[Tool], filters: dict[str, JsonValue], expected: str
) -> None:
    result = run(tools, "sum", records="invoices", field="amount_usd", filters=filters)

    assert not result.is_error, result.text
    assert expected in plain(result)


def test_sum_of_nothing_is_0_00_and_not_an_error(tools: list[Tool]) -> None:
    result = run(
        tools,
        "sum",
        records="invoices",
        field="amount_usd",
        filters={"status": ["void"]},
    )

    assert not result.is_error
    assert "0.00" in plain(result)
    assert result.invoice_ids == ()


# count


def test_count_without_a_filter_counts_every_record(tools: list[Tool]) -> None:
    invoices = run(tools, "count", records="invoices")
    accounts = run(tools, "count", records="accounts")

    assert has_number(invoices, "7")
    assert has_number(accounts, "3")
    assert accounts.invoice_ids == ("INV-100003", "INV-100005", "INV-100006")


def test_count_with_a_filter_gives_the_share_of_all_records(
    tools: list[Tool],
) -> None:
    result = run(tools, "count", records="invoices", filters={"status": ["paid"]})

    assert "4 of 7 (57.1%) of all invoices matched the filters" in result.text
    assert "Share of all records that matched" not in result.text
    assert result.invoice_ids == (
        "INV-100001",
        "INV-100004",
        "INV-100005",
        "INV-100007",
    )


def test_count_of_nothing_is_0_and_not_an_error(tools: list[Tool]) -> None:
    result = run(tools, "count", records="invoices", filters={"status": ["void"]})

    assert not result.is_error
    assert "0 of 7 (0.0%)" in result.text
    assert result.invoice_ids == ()


@pytest.mark.parametrize(
    ("filters", "expected"),
    [
        ({"churned": True}, "1 of 3 (33.3%)"),
        ({"churned": False}, "2 of 3 (66.7%)"),
        ({"plan": "starter"}, "1 of 3 (33.3%)"),
        ({"plan": "enterprise", "churned": True}, "0 of 3 (0.0%)"),
        ({"region": "NA"}, "1 of 3 (33.3%)"),
        ({"low_csat": True}, "1 of 3 (33.3%)"),
        ({"low_csat": False}, "2 of 3 (66.7%)"),
        ({"account_name": ["ACME LTD", "initech"]}, "2 of 3 (66.7%)"),
    ],
)
def test_each_account_filter_selects_exactly_the_matching_accounts(
    tools: list[Tool], filters: dict[str, JsonValue], expected: str
) -> None:
    result = run(tools, "count", records="accounts", filters=filters)

    assert not result.is_error, result.text
    assert expected in result.text


def test_an_account_with_no_csat_is_not_low(tools: list[Tool]) -> None:
    result = run(
        tools,
        "count",
        records="accounts",
        filters={"low_csat": True, "account_name": ["Acme Ltd"]},
    )

    assert "0 of 3" in result.text


def test_a_grouped_count_gives_one_count_per_group_and_the_number_of_groups(
    tools: list[Tool],
) -> None:
    result = run(tools, "count", records="invoices", group_by="status")

    assert "4 groups" in result.text
    for word, number in [("paid", "4"), ("failed", "1")]:
        line = next(
            ln for ln in result.text.splitlines() if re.search(rf"\b{word}\b", ln)
        )
        assert re.search(rf"\b{number}\b", line), line


def test_groups_with_equal_values_are_in_ascending_order_of_name(
    tools: list[Tool],
) -> None:
    result = run(tools, "count", records="invoices", group_by="status")

    names = ["paid", "failed", "pending", "refunded"]
    assert [position(result, n) for n in names] == sorted(
        position(result, n) for n in names
    )


def test_a_grouped_count_with_a_filter_gives_only_the_overall_share(
    tools: list[Tool],
) -> None:
    result = run(
        tools,
        "count",
        records="invoices",
        filters={"status": ["paid"]},
        group_by="region",
    )

    assert "4 of 7 (57.1%)" in result.text
    assert result.text.count("%") == 1
    assert "3 groups" in result.text


def test_invoices_without_a_payment_method_form_a_group_called_none(
    tools: list[Tool],
) -> None:
    result = run(tools, "count", records="invoices", group_by="payment_method")

    line = next(ln for ln in result.text.splitlines() if re.search(r"\bnone\b", ln))
    assert re.search(r"\b1\b", line)
    assert "4 groups" in result.text


def test_accounts_can_be_grouped_by_churned_and_by_low_csat(
    tools: list[Tool],
) -> None:
    churned = run(tools, "count", records="accounts", group_by="churned")
    low = run(tools, "count", records="accounts", group_by="low_csat")

    assert "2 groups" in churned.text
    assert position(churned, "false") < position(churned, "true")
    assert "2 groups" in low.text
    assert position(low, "false") < position(low, "true")


# average


def test_average_is_the_total_over_the_number_of_matching_records(
    tools: list[Tool],
) -> None:
    result = run(tools, "average", records="invoices", field="recognised_usd")

    # 3400.00 / 7 invoices, the unrecognised ones counted as 0.
    assert "485.71" in plain(result)


def test_average_mrr_over_accounts_counts_a_churned_account_as_0(
    tools: list[Tool],
) -> None:
    result = run(tools, "average", records="accounts", field="mrr_usd")

    # (990.00 + 0 + 1495.00) / 3 = 828.333...
    assert "828.33" in plain(result)
    assert result.invoice_ids == ("INV-100003", "INV-100005", "INV-100006")


def test_an_average_is_rounded_to_two_places_half_up(
    raw_row: RowFactory,
) -> None:
    store = InMemoryInvoiceStore()
    pair = [
        build_invoice(raw_row, 1, "Acme Ltd", amount="$0.02"),
        build_invoice(raw_row, 2, "Acme Ltd", amount="$0.03"),
    ]
    store.replace_all(pair, [[0.0] * 8, [0.0] * 8], [])

    result = run(
        build_calculation_tools(store),
        "average",
        records="invoices",
        field="amount_usd",
    )

    # 0.05 / 2 = 0.025 rounds up to 0.03 (half-even would give 0.02).
    assert "0.03" in plain(result)
    assert not re.search(r"(?<![\d.])0\.02(?!\d)", plain(result))


def test_an_average_of_nothing_is_a_normal_result_saying_no_records_matched(
    tools: list[Tool],
) -> None:
    result = run(
        tools,
        "average",
        records="invoices",
        field="amount_usd",
        filters={"status": ["void"]},
    )

    assert not result.is_error
    assert "no records matched" in result.text.lower()
    assert result.invoice_ids == ()


# group by and top N


def test_a_grouped_sum_is_largest_first_and_states_the_number_of_groups(
    tools: list[Tool],
) -> None:
    result = run(tools, "sum", records="invoices", field="amount_usd", group_by="plan")

    assert "3 groups" in result.text
    assert "2500.00" in plain(result)
    assert "1100.00" in plain(result)
    assert "800.00" in plain(result)
    assert position(result, "starter") < position(result, "pro")
    assert position(result, "pro") < position(result, "enterprise")


def test_top_n_keeps_the_n_largest_groups_and_still_states_all_the_groups(
    tools: list[Tool],
) -> None:
    result = run(
        tools,
        "sum",
        records="invoices",
        field="amount_usd",
        group_by="plan",
        top_n=2,
    )

    assert "3 groups" in result.text
    assert "starter" in result.text
    assert "pro" in result.text
    assert "enterprise" not in result.text
    assert "800.00" not in plain(result)


def test_the_invoice_ids_behind_a_top_n_are_those_of_the_kept_groups(
    tools: list[Tool],
) -> None:
    result = run(
        tools,
        "sum",
        records="invoices",
        field="amount_usd",
        group_by="plan",
        top_n=1,
    )

    assert result.invoice_ids == ("INV-100004", "INV-100005")


def test_a_grouped_average_over_accounts_is_by_the_accounts_own_columns(
    tools: list[Tool],
) -> None:
    result = run(
        tools,
        "average",
        records="accounts",
        field="mrr_usd",
        group_by="region",
        top_n=1,
    )

    assert "3 groups" in result.text
    assert "1495.00" in plain(result)
    assert "APAC" in result.text
    assert "NA" not in re.findall(r"\b[A-Z]{2,5}\b", result.text)
    assert result.invoice_ids == ("INV-100006",)


# errors


def assert_error_naming(result: ToolResult, *choices: str) -> None:
    assert result.is_error
    assert result.invoice_ids == ()
    for choice in choices:
        assert choice in result.text, f"{choice!r} not in {result.text!r}"


INVOICE_FIELDS = ("amount_usd", "recognised_usd", "mrr_usd", "seats")
INVOICE_FILTERS = (
    "status",
    "invoice_year",
    "region",
    "plan",
    "billing_cycle",
    "currency",
    "payment_method",
    "account_name",
)
ACCOUNT_FILTERS = ("account_name", "region", "plan", "churned", "low_csat")


@pytest.mark.parametrize("name", ["sum", "count", "average"])
def test_unknown_records_names_the_valid_choices(tools: list[Tool], name: str) -> None:
    assert_error_naming(
        run(tools, name, records="orders", field="seats"), "invoices", "accounts"
    )


@pytest.mark.parametrize("name", ["sum", "average"])
def test_an_unknown_field_names_the_four_fields(tools: list[Tool], name: str) -> None:
    assert_error_naming(
        run(tools, name, records="invoices", field="revenue"), *INVOICE_FIELDS
    )


@pytest.mark.parametrize("name", ["sum", "average"])
def test_a_missing_field_is_an_error_naming_the_fields(
    tools: list[Tool], name: str
) -> None:
    assert_error_naming(run(tools, name, records="invoices"), *INVOICE_FIELDS)


@pytest.mark.parametrize("field", ["amount_usd", "recognised_usd", "seats"])
def test_over_accounts_only_mrr_usd_is_a_field(tools: list[Tool], field: str) -> None:
    assert_error_naming(run(tools, "sum", records="accounts", field=field), "mrr_usd")


def test_an_unknown_invoice_filter_names_the_invoice_filters(
    tools: list[Tool],
) -> None:
    assert_error_naming(
        run(tools, "count", records="invoices", filters={"colour": "red"}),
        *INVOICE_FILTERS,
    )


def test_an_unknown_account_filter_names_the_account_filters(
    tools: list[Tool],
) -> None:
    assert_error_naming(
        run(tools, "count", records="accounts", filters={"currency": "USD"}),
        *ACCOUNT_FILTERS,
    )


@pytest.mark.parametrize(
    ("filters", "choices"),
    [
        ({"status": ["settled"]}, ("paid", "pending", "failed", "refunded", "void")),
        ({"region": "MARS"}, ("NA", "EMEA", "APAC", "LATAM")),
        ({"plan": "gold"}, ("starter", "pro", "enterprise")),
        ({"billing_cycle": "weekly"}, ("monthly", "annual")),
        ({"currency": "JPY"}, ("USD", "EUR", "GBP")),
        ({"payment_method": "cheque"}, ("credit_card", "ach", "wire", "invoice")),
    ],
)
def test_an_unknown_filter_value_names_the_valid_values(
    tools: list[Tool], filters: dict[str, JsonValue], choices: tuple[str, ...]
) -> None:
    assert_error_naming(
        run(tools, "count", records="invoices", filters=filters), *choices
    )


def test_an_unknown_group_by_column_names_the_invoice_columns(
    tools: list[Tool],
) -> None:
    assert_error_naming(
        run(tools, "count", records="invoices", group_by="industry"), *INVOICE_FILTERS
    )


def test_an_invoice_column_is_not_a_group_by_for_accounts(tools: list[Tool]) -> None:
    assert_error_naming(
        run(tools, "count", records="accounts", group_by="billing_cycle"),
        "region",
        "plan",
        "churned",
        "low_csat",
    )


@pytest.mark.parametrize("top_n", [None, 0, -1])
def test_top_n_needs_a_group_by_and_at_least_1(
    tools: list[Tool], top_n: int | None
) -> None:
    if top_n is None:
        result = run(tools, "count", records="invoices", top_n=2)
    else:
        result = run(tools, "count", records="invoices", group_by="plan", top_n=top_n)

    assert result.is_error
    assert "top_n" in result.text


def test_an_unknown_account_name_lists_the_names_that_contain_the_text(
    tools: list[Tool],
) -> None:
    result = run(tools, "count", records="accounts", filters={"account_name": ["ini"]})

    assert_error_naming(result, "Initech")
    assert "Acme Ltd" not in result.text
    assert "Globex" not in result.text


def test_an_account_name_that_nothing_contains_lists_no_names(
    tools: list[Tool],
) -> None:
    result = run(tools, "count", records="invoices", filters={"account_name": ["zzz"]})

    assert result.is_error
    assert result.invoice_ids == ()
    assert "none" in result.text.lower()
    for name in ("Acme Ltd", "Globex", "Initech"):
        assert name not in result.text


@pytest.mark.parametrize(
    "arguments",
    [
        {"records": "invoices", "filters": "paid"},
        {"records": "accounts", "filters": {"churned": "yes"}},
        {"records": "invoices", "group_by": ["plan"]},
        {"records": "invoices", "group_by": "plan", "top_n": "two"},
        {"records": 3},
        {"records": "invoices", "limit": 5},
        {},
    ],
)
def test_invalid_input_is_an_error_result_and_not_an_exception(
    tools: list[Tool], arguments: dict[str, JsonValue]
) -> None:
    (count,) = [t for t in tools if t.name == "count"]

    result = count.function(arguments)

    assert result.is_error
    assert result.invoice_ids == ()
    assert result.text.strip()
    assert result.request_line.strip()


# the wording of the result text


def lines_of(result: ToolResult) -> list[str]:
    return result.text.splitlines()


def test_the_share_line_reads_matched_over_all_for_invoices_and_accounts(
    tools: list[Tool],
) -> None:
    invoices = run(tools, "count", records="invoices", filters={"status": ["paid"]})
    accounts = run(tools, "count", records="accounts", filters={"churned": True})

    assert "4 of 7 (57.1%) of all invoices matched the filters" in lines_of(invoices)
    assert "1 of 3 (33.3%) of all accounts matched the filters" in lines_of(accounts)


def test_an_empty_store_prints_its_share_as_0_0_percent(
    tools: list[Tool],
) -> None:
    empty = InMemoryInvoiceStore()

    result = run(
        build_calculation_tools(empty),
        "count",
        records="invoices",
        filters={"status": ["paid"]},
    )

    assert not result.is_error
    assert "0 of 0 (0.0%) of all invoices matched the filters" in lines_of(result)
    assert "(0%)" not in result.text


def test_group_lines_use_thousands_separators_and_say_1_record(
    tools: list[Tool],
) -> None:
    result = run(
        tools, "sum", records="invoices", field="amount_usd", group_by="status"
    )

    assert "paid: 3,600.00 (4 records)" in lines_of(result)
    assert "failed: 700.00 (1 record)" in lines_of(result)
    assert "pending: 300.00 (1 record)" in lines_of(result)
    assert "refunded: -200.00 (1 record)" in lines_of(result)
    assert "1 records" not in result.text


def test_group_lines_of_a_sum_over_plans_have_separators(tools: list[Tool]) -> None:
    result = run(tools, "sum", records="invoices", field="amount_usd", group_by="plan")

    assert "starter: 2,500.00 (2 records)" in lines_of(result)
    assert "pro: 1,100.00 (3 records)" in lines_of(result)


@pytest.mark.parametrize("field", ["amount_usd", "recognised_usd", "seats"])
def test_a_field_accounts_do_not_have_is_named_as_such_and_not_as_missing(
    tools: list[Tool], field: str
) -> None:
    result = run(tools, "average", records="accounts", field=field)

    assert result.is_error
    assert f"accounts have no field `{field}`" in result.text
    assert "mrr_usd" in result.text
    assert "needs a field" not in result.text


def test_a_missing_field_over_accounts_still_names_mrr_usd(tools: list[Tool]) -> None:
    result = run(tools, "sum", records="accounts")

    assert result.is_error
    assert "mrr_usd" in result.text


# the request line is built whatever the arguments are


def nested(depth: int) -> JsonValue:
    value: JsonValue = []
    for _ in range(depth):
        value = [value]
    return value


@pytest.mark.parametrize("name", ["sum", "count", "average"])
@pytest.mark.parametrize(
    "arguments",
    [
        {
            "records": "invoices",
            "field": "seats",
            "group_by": "plan",
            "top_n": 10**5000,
        },
        {
            "records": "invoices",
            "field": "seats",
            "filters": {"status": nested(100_000)},
        },
        {"records": "invoices", "field": "seats", "extra": nested(100_000)},
        {"records": nested(100_000)},
    ],
    ids=["5000-digit-top_n", "deep-filter", "deep-unknown-input", "deep-records"],
)
def test_building_the_request_line_never_raises_and_the_call_is_an_error_result(
    tools: list[Tool], name: str, arguments: dict[str, JsonValue]
) -> None:
    (tool,) = [t for t in tools if t.name == name]

    result = tool.function(arguments)

    assert result.is_error
    assert result.invoice_ids == ()
    assert result.text.strip()
    assert isinstance(result.request_line, str)
    assert "\n" not in result.request_line


@pytest.mark.parametrize("name", ["sum", "count", "average"])
def test_the_request_line_does_not_repeat_the_tools_name(
    tools: list[Tool], name: str
) -> None:
    # The command prints "<n>. <tool>: <request line>", so the name comes once.
    tool = next(tool for tool in tools if tool.name == name)
    arguments: dict[str, JsonValue] = {"records": "invoices"}
    if name != "count":
        arguments["field"] = "amount_usd"

    result = tool.function(arguments)

    assert not result.request_line.startswith(name)
    assert result.request_line.startswith("{")
