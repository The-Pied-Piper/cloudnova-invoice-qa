"""The tool interface: what the model asks for, what a tool returns, and a tool."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass

type JsonValue = (
    str | int | float | bool | list[JsonValue] | dict[str, JsonValue] | None
)


@dataclass(frozen=True, slots=True)
class ToolResult:
    """What a tool returns: the text the model reads, the printed request line,
    every invoice ID used, and whether the call failed."""

    text: str
    request_line: str
    invoice_ids: tuple[str, ...]
    is_error: bool = False


@dataclass(frozen=True, slots=True)
class ToolCall:
    """A request from the model to run the named tool with these arguments."""

    name: str
    arguments: Mapping[str, JsonValue]


@dataclass(frozen=True, slots=True)
class Tool:
    """A tool: a name, a description, an input schema and the function to run."""

    name: str
    description: str
    input_schema: Mapping[str, JsonValue]
    function: Callable[[Mapping[str, JsonValue]], ToolResult]
