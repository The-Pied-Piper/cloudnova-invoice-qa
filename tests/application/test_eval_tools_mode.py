"""Tools mode: each case's fixed requests are run directly against the tools."""

from collections.abc import Callable, Mapping

from conftest import RowFactory
from eval_builders import count, make_case, money, request, text
from fakes import InMemoryInvoiceStore
from store_contract import make_invoice

from cloudnova.application.evaluation import Mode, Outcome, run_tools_mode
from cloudnova.application.tool import JsonValue, Tool, ToolResult
from cloudnova.domain.invoice import Invoice


def make_tool(
    name: str, function: Callable[[Mapping[str, JsonValue]], ToolResult]
) -> Tool:
    return Tool(name=name, description="", input_schema={}, function=function)


def replies(reply: str, is_error: bool = False) -> Tool:
    return make_tool(
        "sum",
        lambda _arguments: ToolResult(
            text=reply, request_line="sum", invoice_ids=(), is_error=is_error
        ),
    )


def ticking(step: float = 1.0) -> Callable[[], float]:
    """A clock that moves on by `step` each time it is read."""
    now = [0.0]

    def clock() -> float:
        now[0] += step
        return now[0]

    return clock


def test_a_case_passes_when_every_request_returns_its_expected_value() -> None:
    case = make_case(
        requests=[
            request("sum", {"records": "invoices"}, [money("10.50")]),
            request("sum", {"records": "accounts"}, [text("10.50 in total")]),
        ]
    )

    results = run_tools_mode([case], [replies("10.50 in total")], clock=ticking())

    assert [result.outcome for result in results] == [Outcome.PASS]


def test_a_case_fails_when_one_request_returns_another_value() -> None:
    replied = iter(["10.50", "11.00"])
    tool = make_tool(
        "sum",
        lambda _arguments: ToolResult(
            text=next(replied), request_line="sum", invoice_ids=()
        ),
    )
    case = make_case(
        requests=[
            request("sum", {"records": "invoices"}, [money("10.50")]),
            request("sum", {"records": "accounts"}, [money("10.50")]),
        ]
    )

    results = run_tools_mode([case], [tool], clock=ticking())

    assert [result.outcome for result in results] == [Outcome.FAIL]


def test_a_tool_error_fails_the_case_even_if_its_text_holds_the_value() -> None:
    case = make_case(requests=[request("sum", {}, [money("10.50")])])

    results = run_tools_mode([case], [replies("10.50", is_error=True)], clock=ticking())

    assert [result.outcome for result in results] == [Outcome.FAIL]


def test_a_request_for_a_tool_that_does_not_exist_fails_the_case() -> None:
    case = make_case(requests=[request("median", {}, [money("10.50")])])

    results = run_tools_mode([case], [replies("10.50")], clock=ticking())

    assert [result.outcome for result in results] == [Outcome.FAIL]


def test_each_request_is_run_once_with_exactly_its_arguments_in_order() -> None:
    seen: list[Mapping[str, JsonValue]] = []

    def record(arguments: Mapping[str, JsonValue]) -> ToolResult:
        seen.append(arguments)
        return ToolResult(text="1", request_line="count", invoice_ids=())

    case = make_case(
        requests=[
            request("count", {"records": "accounts", "filters": {"churned": True}}, []),
            request("count", {"records": "invoices"}, []),
        ]
    )

    run_tools_mode([case], [make_tool("count", record)], clock=ticking())

    assert seen == [
        {"records": "accounts", "filters": {"churned": True}},
        {"records": "invoices"},
    ]


def test_an_ordered_request_needs_its_values_in_the_order_given() -> None:
    case = make_case(
        requests=[
            request(
                "sum",
                {},
                [text("Acme Ltd"), money("5.00"), text("Globex"), money("4.00")],
                ordered=True,
            )
        ]
    )

    in_order = run_tools_mode(
        [case], [replies("Acme Ltd 5.00\nGlobex 4.00")], clock=ticking()
    )
    swapped = run_tools_mode(
        [case], [replies("Globex 4.00\nAcme Ltd 5.00")], clock=ticking()
    )

    assert in_order[0].outcome is Outcome.PASS
    assert swapped[0].outcome is Outcome.FAIL


def test_an_unordered_request_accepts_its_values_in_any_order() -> None:
    case = make_case(
        requests=[request("sum", {}, [text("Acme Ltd"), money("5.00"), count("7")])]
    )

    results = run_tools_mode(
        [case], [replies("7 rows, 5.00, Acme Ltd")], clock=ticking()
    )

    assert results[0].outcome is Outcome.PASS


def test_each_result_carries_its_case_number_title_and_seconds() -> None:
    cases = [
        make_case(number=1, title="first", requests=[request("sum", {}, [])]),
        make_case(number=2, title="second", requests=[request("sum", {}, [])]),
    ]

    results = run_tools_mode(cases, [replies("x")], clock=ticking(2.5))

    assert [(r.number, r.title, r.seconds) for r in results] == [
        (1, "first", 2.5),
        (2, "second", 2.5),
    ]


def test_a_case_expected_to_fail_in_tools_mode_that_fails_is_expected_fail() -> None:
    case = make_case(
        requests=[request("sum", {}, [money("10.50")])],
        expected_failures={Mode.TOOLS: "the tool rounds differently"},
    )

    results = run_tools_mode([case], [replies("11.00")], clock=ticking())

    assert results[0].outcome is Outcome.EXPECTED_FAIL
    assert "the tool rounds differently" in " ".join(results[0].notes)


def test_a_case_expected_to_fail_in_tools_mode_that_passes_is_an_unexpected_pass() -> (
    None
):
    case = make_case(
        requests=[request("sum", {}, [money("10.50")])],
        expected_failures={Mode.TOOLS: "the tool rounds differently"},
    )

    results = run_tools_mode([case], [replies("10.50")], clock=ticking())

    assert results[0].outcome is Outcome.UNEXPECTED_PASS
    assert "the tool rounds differently" in " ".join(results[0].notes)


def test_an_expectation_for_full_mode_does_not_change_a_tools_mode_result() -> None:
    case = make_case(
        requests=[request("sum", {}, [money("10.50")])],
        expected_failures={Mode.FULL: "the model adds up by hand"},
    )

    results = run_tools_mode([case], [replies("10.50")], clock=ticking())

    assert results[0].outcome is Outcome.PASS
    assert results[0].notes == ()


def test_tools_mode_runs_over_a_small_store_through_the_tools_it_is_given(
    raw_row: RowFactory,
) -> None:
    store = InMemoryInvoiceStore()
    invoices: list[Invoice] = [
        make_invoice(raw_row, n, name)
        for n, name in enumerate(["Acme Ltd", "Globex", "Acme Ltd"], 1)
    ]
    store.replace_all(invoices, [[0.0] * 8 for _ in invoices], ())

    def count_invoices(arguments: Mapping[str, JsonValue]) -> ToolResult:
        rows = store.all_invoices()
        return ToolResult(
            text=f"{len(rows)} invoices",
            request_line="count invoices",
            invoice_ids=tuple(row.invoice_id for row in rows),
        )

    cases = [
        make_case(
            number=1, requests=[request("count", {}, [count("3")])], title="right"
        ),
        make_case(
            number=2, requests=[request("count", {}, [count("4")])], title="wrong"
        ),
    ]

    results = run_tools_mode(
        cases, [make_tool("count", count_invoices)], clock=ticking()
    )

    assert [(r.number, r.outcome) for r in results] == [
        (1, Outcome.PASS),
        (2, Outcome.FAIL),
    ]
