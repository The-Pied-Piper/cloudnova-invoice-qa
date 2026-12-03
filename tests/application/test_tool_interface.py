"""The tool interface, the tool-call request and the tool result."""

from collections.abc import Mapping

from cloudnova.application.tool import JsonValue, Tool, ToolCall, ToolResult


def echo(arguments: Mapping[str, JsonValue]) -> ToolResult:
    return ToolResult(
        text=f"you said {arguments['word']}",
        request_line=f"echo {arguments['word']}",
        invoice_ids=("INV-100001", "INV-100002"),
    )


ECHO_SCHEMA: Mapping[str, JsonValue] = {
    "type": "object",
    "properties": {"word": {"type": "string"}},
    "required": ["word"],
}


def test_a_tool_is_a_name_a_description_a_schema_and_a_function() -> None:
    tool = Tool(
        name="echo",
        description="Says the word back.",
        input_schema=ECHO_SCHEMA,
        function=echo,
    )

    assert tool.name == "echo"
    assert tool.description == "Says the word back."
    assert tool.input_schema == ECHO_SCHEMA
    assert tool.function({"word": "hi"}).text == "you said hi"


def test_a_tool_result_carries_four_parts() -> None:
    result = ToolResult(
        text="3 invoices",
        request_line="count invoices where status is void",
        invoice_ids=("INV-100001", "INV-100002", "INV-100003"),
        is_error=False,
    )

    assert result.text == "3 invoices"
    assert result.request_line == "count invoices where status is void"
    assert result.invoice_ids == ("INV-100001", "INV-100002", "INV-100003")
    assert result.is_error is False


def test_a_tool_result_is_not_an_error_unless_flagged() -> None:
    result = ToolResult(text="ok", request_line="r", invoice_ids=())

    assert result.is_error is False


def test_an_error_result_has_the_flag_set() -> None:
    result = ToolResult(
        text="unknown tool: nope", request_line="nope", invoice_ids=(), is_error=True
    )

    assert result.is_error is True


def test_a_tool_call_is_a_tool_name_and_its_arguments() -> None:
    call = ToolCall(name="echo", arguments={"word": "hi", "times": 2})

    assert call.name == "echo"
    assert call.arguments == {"word": "hi", "times": 2}
