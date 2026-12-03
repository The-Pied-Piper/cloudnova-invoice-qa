"""The `sum`, `count` and `average` tools: one implementation, three tools."""

import json
from collections.abc import Mapping
from decimal import ROUND_HALF_UP, Decimal

from cloudnova.application.ports import InvoiceStore
from cloudnova.application.tool import JsonValue, Tool, ToolResult
from cloudnova.domain.accounts import derive_accounts
from cloudnova.domain.calculation import (
    Calculation,
    Dataset,
    InvalidRequestError,
    Operation,
    Request,
    Scalar,
    calculate,
)
from cloudnova.domain.datasets import ACCOUNTS, INVOICES

TENTH = Decimal("0.1")

_DESCRIPTIONS = {
    Operation.SUM: (
        "Adds up one field over every record that matches, in code. Use it for "
        "totals, such as recognised revenue for a year or the amount refunded. "
        "It covers the whole ledger, not a sample."
    ),
    Operation.COUNT: (
        "Counts the records that match, in code. With a filter it also gives the "
        "share of all records of that kind, as both numbers and a percentage. "
        "Grouped by account name over invoices, its number of groups is the "
        "number of accounts that have a matching invoice."
    ),
    Operation.AVERAGE: (
        "Averages one field over every record that matches, in code: the total "
        "divided by the number of records. Over accounts with the field mrr_usd "
        "it gives average MRR per account, with churned accounts counted at 0."
    ),
}

_RECORDS_DESCRIPTION = (
    "Which records to use: `invoices` (one per invoice) or `accounts` (one per "
    "customer, taken from that customer's most recent invoice)."
)
_FIELD_DESCRIPTION = (
    "The number to add up or average. For invoices: `amount_usd` (the invoice "
    "amount in US dollars, whatever its status; refunds are negative), "
    "`recognised_usd` (the same amount for paid and refunded invoices and 0 for "
    "the rest, so its total is recognised revenue), `mrr_usd` (monthly recurring "
    "revenue implied by the invoice's plan, seats and discount) or `seats`. For "
    "accounts: `mrr_usd` only."
)
_FILTERS_DESCRIPTION = (
    "Optional. Keep only records with these exact values. For invoices: `status` "
    "(one or more of paid, pending, failed, refunded, void), `invoice_year`, "
    "`region` (NA, EMEA, APAC, LATAM), `plan` (starter, pro, enterprise), "
    "`billing_cycle` (monthly, annual), `currency` (USD, EUR, GBP), "
    "`payment_method` (credit_card, ach, wire, invoice), `account_name` (one or "
    "more). For accounts: `account_name` (one or more), `region`, `plan`, "
    "`churned` (true or false), `low_csat` (true when the account's CSAT is 2 or "
    "less; an account with no score is not low)."
)
_GROUP_BY_DESCRIPTION = (
    "Optional. Give one result per value of this column. Any column that can be "
    "filtered can be grouped."
)
_TOP_N_DESCRIPTION = (
    "Optional, only with `group_by`. Keep the N groups with the largest result. "
    "The result still says how many groups there were."
)

_DATASET_NAMES = (INVOICES.name, ACCOUNTS.name)


def build_calculation_tools(store: InvoiceStore) -> list[Tool]:
    """Build the `sum`, `count` and `average` tools, in that order.

    Each tool reads the invoices from the store when it is called.
    """
    return [_tool(store, operation) for operation in Operation]


def _tool(store: InvoiceStore, operation: Operation) -> Tool:
    def function(arguments: Mapping[str, JsonValue]) -> ToolResult:
        return _run(store, operation, arguments)

    return Tool(
        name=operation.value,
        description=_DESCRIPTIONS[operation],
        input_schema=_schema(operation),
        function=function,
    )


def _schema(operation: Operation) -> dict[str, JsonValue]:
    properties: dict[str, JsonValue] = {
        "records": {
            "type": "string",
            "enum": list(_DATASET_NAMES),
            "description": _RECORDS_DESCRIPTION,
        },
    }
    required: list[JsonValue] = ["records"]
    if operation is not Operation.COUNT:
        properties["field"] = {
            "type": "string",
            "enum": list(INVOICES.fields),
            "description": _FIELD_DESCRIPTION,
        }
        required.append("field")
    properties["filters"] = {"type": "object", "description": _FILTERS_DESCRIPTION}
    properties["group_by"] = {"type": "string", "description": _GROUP_BY_DESCRIPTION}
    properties["top_n"] = {
        "type": "integer",
        "minimum": 1,
        "description": _TOP_N_DESCRIPTION,
    }
    return {"type": "object", "properties": properties, "required": required}


def _run(
    store: InvoiceStore, operation: Operation, arguments: Mapping[str, JsonValue]
) -> ToolResult:
    request_line = _request_line(arguments)
    if request_line is None:
        return ToolResult(
            text="The arguments could not be read.",
            request_line="(the arguments could not be printed)",
            invoice_ids=(),
            is_error=True,
        )
    try:
        records = arguments.get("records")
        if records == INVOICES.name:
            calculation, request = _execute(
                INVOICES, store.all_invoices(), operation, arguments
            )
        elif records == ACCOUNTS.name:
            accounts = derive_accounts(store.all_invoices())
            calculation, request = _execute(ACCOUNTS, accounts, operation, arguments)
        else:
            raise InvalidRequestError(
                f"records must be one of: {', '.join(_DATASET_NAMES)}."
            )
    except InvalidRequestError as error:
        return ToolResult(
            text=str(error), request_line=request_line, invoice_ids=(), is_error=True
        )
    return ToolResult(
        text=_text(operation, request_line, str(records), request, calculation),
        request_line=request_line,
        invoice_ids=calculation.invoice_ids,
    )


def _request_line(arguments: Mapping[str, JsonValue]) -> str | None:
    """The arguments as one line of JSON, or None when they cannot be printed."""
    try:
        return json.dumps(dict(arguments))
    except ValueError, RecursionError:
        return None


def _execute[R](
    dataset: Dataset[R],
    records: list[R],
    operation: Operation,
    arguments: Mapping[str, JsonValue],
) -> tuple[Calculation, Request]:
    allowed = {"records", "filters", "group_by", "top_n"}
    if operation is not Operation.COUNT:
        allowed.add("field")
    unknown = sorted(set(arguments) - allowed)
    if unknown:
        raise InvalidRequestError(
            f"Unknown input {', '.join(unknown)}. Valid inputs: "
            f"{', '.join(sorted(allowed))}."
        )
    request = Request(
        operation=operation,
        field=_text_input(arguments, "field"),
        filters=_filters(dataset, arguments.get("filters")),
        group_by=_text_input(arguments, "group_by"),
        top_n=_whole_number_input(arguments, "top_n"),
    )
    return calculate(dataset, records, request), request


def _text_input(arguments: Mapping[str, JsonValue], name: str) -> str | None:
    value = arguments.get(name)
    if value is None or isinstance(value, str):
        return value
    raise InvalidRequestError(f"{name} must be text.")


def _whole_number_input(arguments: Mapping[str, JsonValue], name: str) -> int | None:
    value = arguments.get(name)
    if value is None:
        return None
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    raise InvalidRequestError(f"{name} must be a whole number.")


def _filters[R](dataset: Dataset[R], raw: JsonValue) -> dict[str, list[Scalar]] | None:
    if raw is None:
        return None
    if not isinstance(raw, dict):
        raise InvalidRequestError("filters must be an object of column and value.")
    filters: dict[str, list[Scalar]] = {}
    for name, value in raw.items():
        column = dataset.column(name, "filter")
        if column.many and not isinstance(value, list):
            raise InvalidRequestError(f"The filter {name!r} takes a list of values.")
        items = value if isinstance(value, list) else [value]
        scalars = [_scalar(item, column.value_type) for item in items]
        if None in scalars:
            raise InvalidRequestError(
                f"The filter {name!r} takes {_type_name(column.value_type)}."
            )
        filters[name] = [s for s in scalars if s is not None]
    return filters


def _scalar(
    value: JsonValue, expected: type[str] | type[int] | type[bool]
) -> Scalar | None:
    if isinstance(value, bool):
        return value if expected is bool else None
    if isinstance(value, str):
        return value if expected is str else None
    if isinstance(value, int):
        return value if expected is int else None
    return None


def _type_name(expected: type[str] | type[int] | type[bool]) -> str:
    if expected is bool:
        return "true or false"
    if expected is int:
        return "a whole number"
    return "text"


def _text(
    operation: Operation,
    request_line: str,
    records: str,
    request: Request,
    calculation: Calculation,
) -> str:
    lines = [f"Request: {operation} {request_line}"]
    what = (
        "count"
        if request.operation is Operation.COUNT
        else f"{request.operation} of {request.field}"
    )
    subject = f"{what} over {records}"
    if calculation.groups is None:
        if calculation.value is None:
            lines.append(f"{subject}: no records matched.")
        else:
            lines.append(f"{subject}: {_number(request, calculation.value)}")
    else:
        count = calculation.group_count
        noun = "group" if count == 1 else "groups"
        header = f"{subject}, by {request.group_by}: {count} {noun}"
        if len(calculation.groups) < (count or 0):
            header += f", the top {len(calculation.groups)} shown"
        lines.append(header)
        for group in calculation.groups:
            line = f"{group.label}: {_number(request, group.value)}"
            if request.operation is not Operation.COUNT:
                noun = "record" if group.records_used == 1 else "records"
                line += f" ({group.records_used:,} {noun})"
            lines.append(line)
        if request.operation is Operation.AVERAGE and calculation.matched_records == 0:
            lines.append("No records matched.")
    if request.operation is Operation.COUNT and request.filters:
        lines.append(
            f"{_share(calculation.matched_records, calculation.total_records)} "
            f"of all {records} matched the filters"
        )
    lines.append(f"Records used: {calculation.records_used:,}")
    return "\n".join(lines)


def _number(request: Request, value: Decimal) -> str:
    if request.operation is Operation.COUNT:
        return f"{int(value):,}"
    return f"{value.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP):,.2f}"


def _share(matched: int, total: int) -> str:
    percent = Decimal(0).quantize(TENTH)
    if total:
        percent = (Decimal(matched) * 100 / total).quantize(
            TENTH, rounding=ROUND_HALF_UP
        )
    return f"{matched:,} of {total:,} ({percent}%)"
