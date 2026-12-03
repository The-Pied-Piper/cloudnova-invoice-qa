"""The search tool: the nearest invoices to a text, one account's, or one by ID."""

import json
from collections.abc import Mapping

from cloudnova.application.ports import Embedder, InvoiceStore
from cloudnova.application.tool import JsonValue, Tool, ToolResult
from cloudnova.domain.invoice import Invoice

TOOL_NAME = "search"

_DESCRIPTION = (
    "Finds invoices by meaning. It compares your query with a one-sentence "
    "description of each invoice and returns the closest ones, nearest "
    "first. Use it to look up particular invoices or to read an account's "
    "invoices. It does not calculate: it returns a limited number of "
    "invoices, never the whole ledger, so do not use it to total or count.\n"
    "\n"
    "Each returned invoice shows its invoice ID, account name, invoice "
    "date, status, plan, billing cycle, seats, currency and amount, USD "
    "amount, region, payment method, discount, churn flag and CSAT. The "
    "first line of the result says how many invoices matched and how many "
    "are shown."
)

_INPUTS: dict[str, JsonValue] = {
    "query": {
        "type": "string",
        "description": (
            "What to look for, in plain words, such as 'refunded annual "
            "Enterprise invoices' or 'most recent invoice'."
        ),
    },
    "limit": {
        "type": "integer",
        "description": (
            "How many invoices to return. Ask for as many as you need to "
            "answer; a request above the maximum is cut to the maximum and "
            "the result says so."
        ),
    },
    "account_name": {
        "type": "string",
        "description": (
            "Search only this account's invoices. Give the account's name; "
            "letter case does not matter. If no account has that name, the "
            "result lists the account names that contain your text, and you "
            "can search again with the right one."
        ),
    },
    "invoice_id": {
        "type": "string",
        "description": (
            "Fetch this one invoice directly, for example INV-104380. When "
            "given, the query and limit are not used."
        ),
    },
}

_VALID_INPUTS = (
    "Valid inputs: query (text) with limit (a whole number of 1 or more) and "
    "an optional account_name (text); or invoice_id (text) alone."
)


def build_search_tool(store: InvoiceStore, embedder: Embedder, top_k: int) -> Tool:
    """Build the search tool over the store, embedding queries with the embedder.

    A request for more than `top_k` invoices is cut to `top_k`.
    """

    def run(arguments: Mapping[str, JsonValue]) -> ToolResult:
        return _Search(store, embedder, top_k).run(arguments)

    return Tool(
        name=TOOL_NAME,
        description=_DESCRIPTION,
        input_schema={"type": "object", "properties": _INPUTS},
        function=run,
    )


class _Search:
    def __init__(self, store: InvoiceStore, embedder: Embedder, top_k: int) -> None:
        self._store = store
        self._embedder = embedder
        self._top_k = top_k

    def run(self, arguments: Mapping[str, JsonValue]) -> ToolResult:
        unknown = sorted(set(arguments) - set(_INPUTS))
        if unknown:
            return self._invalid(arguments, f"unknown input {unknown[0]!r}")
        invoice_id = arguments.get("invoice_id")
        if invoice_id is not None:
            if not isinstance(invoice_id, str):
                return self._invalid(arguments, "invoice_id must be text")
            return self._one_invoice(invoice_id)
        query = arguments.get("query")
        if not isinstance(query, str):
            return self._invalid(arguments, "query is required and must be text")
        limit = arguments.get("limit")
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            return self._invalid(
                arguments, "limit is required and must be a whole number of 1 or more"
            )
        account_name = arguments.get("account_name")
        if account_name is not None and not isinstance(account_name, str):
            return self._invalid(arguments, "account_name must be text")
        return self._nearest(query, limit, account_name)

    def _invalid(self, arguments: Mapping[str, JsonValue], problem: str) -> ToolResult:
        return ToolResult(
            text=f"Invalid input: {problem}. {_VALID_INPUTS}",
            request_line=f"invalid input {json.dumps(dict(arguments))}",
            invoice_ids=(),
            is_error=True,
        )

    def _one_invoice(self, invoice_id: str) -> ToolResult:
        request_line = f'invoice "{invoice_id}"'
        invoice = self._store.get_invoice(invoice_id)
        if invoice is None:
            return ToolResult(
                text=f"There is no invoice {invoice_id}.",
                request_line=request_line,
                invoice_ids=(),
            )
        return ToolResult(
            text=_describe(invoice),
            request_line=request_line,
            invoice_ids=(invoice.invoice_id,),
        )

    def _nearest(self, query: str, limit: int, account_name: str | None) -> ToolResult:
        request_line = f'query "{query}"'
        if account_name is not None:
            request_line += f', account "{account_name}"'
        request_line += f", {limit} results"
        wanted = min(limit, self._top_k)
        found = self._store.nearest(
            self._embedder.embed_query(query), wanted, account_name
        )
        if account_name is not None and found.matched == 0:
            return ToolResult(
                text=self._no_such_account(account_name),
                request_line=request_line,
                invoice_ids=(),
            )
        shown = len(found.invoices)
        if account_name is None:
            heading = f"Showing {shown} of {_invoices(found.matched)}, nearest first"
        else:
            heading = (
                f"{found.invoices[0].account_name} has {_invoices(found.matched)}; "
                f"showing {shown}"
            )
        lines = [heading]
        if limit > self._top_k:
            lines.append(
                f"Note: {limit} results were requested; the request was cut to "
                f"the maximum of {self._top_k}."
            )
        lines.extend(_describe(invoice) for invoice in found.invoices)
        return ToolResult(
            text="\n".join(lines),
            request_line=request_line,
            invoice_ids=tuple(invoice.invoice_id for invoice in found.invoices),
        )

    def _no_such_account(self, account_name: str) -> str:
        wanted = account_name.casefold()
        names = sorted(
            {
                invoice.account_name
                for invoice in self._store.all_invoices()
                if wanted in invoice.account_name.casefold()
            },
            key=lambda name: (name.casefold(), name),
        )
        if not names:
            return f'There is no account whose name contains "{account_name}".'
        return (
            f'There is no account named "{account_name}". '
            "Account names containing that text:\n" + "\n".join(names)
        )


def _invoices(count: int) -> str:
    return f"{count:,} invoice" + ("" if count == 1 else "s")


def _describe(invoice: Invoice) -> str:
    payment_method = invoice.payment_method.value if invoice.payment_method else "none"
    csat = "none" if invoice.csat_score is None else str(invoice.csat_score)
    fields = (
        invoice.invoice_id,
        f"account {invoice.account_name}",
        f"date {invoice.invoice_date.isoformat()}",
        f"status {invoice.status.value}",
        f"plan {invoice.plan.value}",
        f"cycle {invoice.billing_cycle.value}",
        f"seats {invoice.seats}",
        f"amount {invoice.currency.value} {invoice.amount}",
        f"USD amount {invoice.amount_usd}",
        f"region {invoice.region.value}",
        f"payment method {payment_method}",
        f"discount {invoice.discount_pct}%",
        f"churned {'yes' if invoice.churned else 'no'}",
        f"CSAT {csat}",
    )
    return " | ".join(fields)
