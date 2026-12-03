"""Calculations: sum, count and average over records, with filters and groups.

One implementation serves every kind of record. A `Dataset` says which columns of
a record can be filtered and grouped by, and which fields can be added up; the
functions here know nothing about invoices or accounts.
"""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum

CENT = Decimal("0.01")
MAX_NAMES_LISTED = 20

type Scalar = str | int | bool


class Operation(StrEnum):
    """What is calculated."""

    SUM = "sum"
    COUNT = "count"
    AVERAGE = "average"


class InvalidRequestError(ValueError):
    """The request names something that does not exist; the text names the choices."""


def label(value: Scalar | None) -> str:
    """The text a column value is printed and grouped under."""
    if value is None:
        return "none"
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


@dataclass(frozen=True, slots=True)
class Column[R]:
    """A column of a record that can be filtered and grouped by.

    `value_type` and `many` say what a filter on it takes: one value of that type,
    or a list of them. `choices` lists the allowed values; None allows any value of
    the type. With `case_insensitive`, a filter matches ignoring case and each
    value must be one that occurs in the records.
    """

    name: str
    value: Callable[[R], Scalar | None]
    value_type: type[str] | type[int] | type[bool]
    many: bool = False
    choices: tuple[Scalar, ...] | None = None
    case_insensitive: bool = False


@dataclass(frozen=True, slots=True)
class Dataset[R]:
    """A kind of record: its filterable columns, its numeric fields, its citation."""

    name: str
    columns: Mapping[str, Column[R]]
    fields: Mapping[str, Callable[[R], Decimal]]
    invoice_id: Callable[[R], str]

    def column(self, name: str, role: str) -> Column[R]:
        """Return the named column; `role` says what it was asked for, in the
        error naming the valid columns."""
        found = self.columns.get(name)
        if found is None:
            raise InvalidRequestError(
                f"Unknown {role} {name!r} for {self.name}. "
                f"Valid columns: {_names(list(self.columns))}."
            )
        return found


@dataclass(frozen=True, slots=True)
class Request:
    """A calculation to run: an operation, a field for sum and average, exact
    filters (a column and the values it may have), a column to group by and a
    number of groups to keep."""

    operation: Operation
    field: str | None = None
    filters: Mapping[str, Sequence[Scalar]] | None = None
    group_by: str | None = None
    top_n: int | None = None


@dataclass(frozen=True, slots=True)
class Group:
    """The result for one value of the group-by column."""

    label: str
    value: Decimal
    records_used: int
    invoice_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Calculation:
    """The result of a request.

    `value` is the single result of an ungrouped request; it is None for an
    average over no records. `groups` and `group_count` are set only for a grouped
    request: `groups` holds the groups kept, largest value first, and `group_count`
    counts every group before the cut to the top N. `total_records` and
    `matched_records` give the share of records that matched the filters.
    `records_used` and `invoice_ids` cover the records behind the value, or behind
    the groups kept.
    """

    value: Decimal | None
    groups: tuple[Group, ...] | None
    group_count: int | None
    total_records: int
    matched_records: int
    records_used: int
    invoice_ids: tuple[str, ...]


def calculate[R](
    dataset: Dataset[R], records: Sequence[R], request: Request
) -> Calculation:
    """Run the request over the records.

    Groups are ordered by value, largest first, ties by ascending label. Invoice
    IDs are in ascending order. An average over no records has no value; a sum
    over none is 0 and a count is 0. An average is the total divided by the number
    of records, rounded to the cent, halves up. Raises InvalidRequestError when the
    request names a field, column or value that does not exist, or a top N that is
    below 1 or has no group-by.
    """
    filters = _checked_filters(dataset, records, request)
    _check_field(dataset, request)
    group_column = _checked_group_column(dataset, request)
    matched = [r for r in records if all(_matches(r, f) for f in filters)]

    if group_column is None:
        return Calculation(
            value=_aggregate(dataset, request, matched),
            groups=None,
            group_count=None,
            total_records=len(records),
            matched_records=len(matched),
            records_used=len(matched),
            invoice_ids=_ids(dataset, matched),
        )

    buckets: dict[str, list[R]] = {}
    for record in matched:
        buckets.setdefault(label(group_column.value(record)), []).append(record)
    groups = sorted(
        (
            Group(
                label=name,
                value=_value(dataset, request, bucket),
                records_used=len(bucket),
                invoice_ids=_ids(dataset, bucket),
            )
            for name, bucket in buckets.items()
        ),
        key=lambda g: (-g.value, g.label),
    )
    kept = groups if request.top_n is None else groups[: request.top_n]
    return Calculation(
        value=None,
        groups=tuple(kept),
        group_count=len(groups),
        total_records=len(records),
        matched_records=len(matched),
        records_used=sum(g.records_used for g in kept),
        invoice_ids=tuple(sorted(i for g in kept for i in g.invoice_ids)),
    )


@dataclass(frozen=True, slots=True)
class _Filter[R]:
    column: Column[R]
    allowed: frozenset[Scalar]


def _names(choices: Sequence[str]) -> str:
    return ", ".join(choices)


def _matches[R](record: R, flt: _Filter[R]) -> bool:
    value = flt.column.value(record)
    if flt.column.case_insensitive:
        return str(value).casefold() in flt.allowed
    return value in flt.allowed


def _checked_filters[R](
    dataset: Dataset[R], records: Sequence[R], request: Request
) -> list[_Filter[R]]:
    checked: list[_Filter[R]] = []
    for name, values in (request.filters or {}).items():
        column = dataset.column(name, "filter")
        if not values:
            raise InvalidRequestError(f"The filter {name!r} needs at least one value.")
        for value in values:
            _check_value(dataset, records, column, value)
        allowed: frozenset[Scalar]
        if column.case_insensitive:
            allowed = frozenset(str(v).casefold() for v in values)
        else:
            allowed = frozenset(values)
        checked.append(_Filter(column, allowed))
    return checked


def _check_value[R](
    dataset: Dataset[R], records: Sequence[R], column: Column[R], value: Scalar
) -> None:
    if column.case_insensitive:
        known = {str(column.value(r)) for r in records}
        if str(value).casefold() in {k.casefold() for k in known}:
            return
        containing = sorted(k for k in known if str(value).casefold() in k.casefold())
        listed = _names(containing[:MAX_NAMES_LISTED]) if containing else "none"
        if len(containing) > MAX_NAMES_LISTED:
            listed += f" and {len(containing) - MAX_NAMES_LISTED} more"
        raise InvalidRequestError(
            f"No {column.name} of {dataset.name} is {value!r}. "
            f"Names containing that text: {listed}."
        )
    if column.choices is not None and value not in column.choices:
        raise InvalidRequestError(
            f"Unknown value {label(value)!r} for the filter {column.name!r}. "
            f"Valid values: {_names([label(c) for c in column.choices])}."
        )


def _check_field[R](dataset: Dataset[R], request: Request) -> None:
    if request.operation is Operation.COUNT or request.field in dataset.fields:
        return
    valid = f"Valid fields: {_names(list(dataset.fields))}."
    if request.field is None:
        raise InvalidRequestError(
            f"{request.operation} over {dataset.name} needs a field. {valid}"
        )
    raise InvalidRequestError(
        f"{dataset.name} have no field `{request.field}`. {valid}"
    )


def _checked_group_column[R](dataset: Dataset[R], request: Request) -> Column[R] | None:
    if request.top_n is not None and request.group_by is None:
        raise InvalidRequestError("top_n needs group_by.")
    if request.top_n is not None and request.top_n < 1:
        raise InvalidRequestError("top_n must be 1 or more.")
    if request.group_by is None:
        return None
    return dataset.column(request.group_by, "group_by")


def _ids[R](dataset: Dataset[R], records: Sequence[R]) -> tuple[str, ...]:
    return tuple(sorted(dataset.invoice_id(r) for r in records))


def _value[R](dataset: Dataset[R], request: Request, records: Sequence[R]) -> Decimal:
    """The result over records known to be at least one."""
    value = _aggregate(dataset, request, records)
    assert value is not None
    return value


def _aggregate[R](
    dataset: Dataset[R], request: Request, records: Sequence[R]
) -> Decimal | None:
    if request.operation is Operation.COUNT:
        return Decimal(len(records))
    assert request.field is not None
    read = dataset.fields[request.field]
    total = sum((read(r) for r in records), Decimal(0))
    if request.operation is Operation.SUM:
        return total
    if not records:
        return None
    return (total / len(records)).quantize(CENT, rounding=ROUND_HALF_UP)
