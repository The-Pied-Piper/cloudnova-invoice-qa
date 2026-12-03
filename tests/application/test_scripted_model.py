"""The scripted language model returns its steps in order and records what it got."""

from collections.abc import Mapping

import pytest
from fakes import ScriptedLanguageModel, ScriptExhausted

from cloudnova.application.ports import FinalAnswer, LanguageModel, ToolCalls
from cloudnova.application.tool import JsonValue, Tool, ToolCall, ToolResult


def noop(arguments: Mapping[str, JsonValue]) -> ToolResult:
    return ToolResult(text="", request_line="", invoice_ids=())


TOOL = Tool(name="noop", description="Does nothing.", input_schema={}, function=noop)
CALL = ToolCall(name="noop", arguments={})
RESULT = ToolResult(text="done", request_line="noop", invoice_ids=("INV-100001",))


def test_the_steps_come_back_in_order() -> None:
    calls = ToolCalls(calls=(CALL,))
    answer = FinalAnswer(text="It is 3.")
    model: LanguageModel = ScriptedLanguageModel([calls, answer])

    assert model.start("be brief", "how many?", [TOOL]) == calls
    assert model.send_tool_results([RESULT]) == answer


def test_a_final_answer_is_text_and_tool_calls_are_a_tuple_of_calls() -> None:
    assert FinalAnswer(text="x").text == "x"
    assert ToolCalls(calls=(CALL, CALL)).calls == (CALL, CALL)


def test_it_records_the_instructions_the_question_and_the_tools() -> None:
    model = ScriptedLanguageModel([FinalAnswer(text="hi")])

    model.start("be brief", "how many?", [TOOL])

    assert model.instructions == "be brief"
    assert model.question == "how many?"
    assert model.tools == (TOOL,)


def test_it_records_each_batch_of_tool_results() -> None:
    other = ToolResult(text="other", request_line="o", invoice_ids=(), is_error=True)
    model = ScriptedLanguageModel(
        [ToolCalls(calls=(CALL,)), ToolCalls(calls=(CALL, CALL)), FinalAnswer(text="")]
    )
    model.start("i", "q", [TOOL])

    model.send_tool_results([RESULT])
    model.send_tool_results([RESULT, other])

    assert model.tool_results == [(RESULT,), (RESULT, other)]


def test_nothing_is_recorded_before_it_is_started() -> None:
    model = ScriptedLanguageModel([])

    assert model.instructions is None
    assert model.question is None
    assert model.tools == ()
    assert model.tool_results == []


def test_asking_for_more_steps_than_the_script_holds_fails_clearly() -> None:
    model = ScriptedLanguageModel([ToolCalls(calls=(CALL,))])
    model.start("i", "q", [TOOL])

    with pytest.raises(ScriptExhausted, match="holds 1 steps"):
        model.send_tool_results([RESULT])


def test_an_empty_script_fails_at_the_start() -> None:
    model = ScriptedLanguageModel([])

    with pytest.raises(ScriptExhausted):
        model.start("i", "q", [])
