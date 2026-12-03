"""The ask use case: the tool loop, its round limit, tool failures and model errors."""

from collections.abc import Mapping, Sequence
from types import MappingProxyType

import pytest
from fakes import ScriptedLanguageModel

from cloudnova.application.ask import (
    Answer,
    AskUseCase,
    ConsultedTool,
    RoundLimitReached,
)
from cloudnova.application.errors import (
    ApplicationError,
    ModelRefused,
    ModelUnavailable,
)
from cloudnova.application.ports import (
    FinalAnswer,
    LanguageModel,
    ModelStep,
    ToolCalls,
)
from cloudnova.application.tool import JsonValue, Tool, ToolCall, ToolResult

INSTRUCTIONS = "You answer questions about invoices."
QUESTION = "How many invoices are void?"


def make_tool(
    name: str, invoice_ids: tuple[str, ...] = ()
) -> tuple[Tool, list[Mapping[str, JsonValue]]]:
    """A tool that records the arguments it is given and returns a fixed result."""
    received: list[Mapping[str, JsonValue]] = []

    def function(arguments: Mapping[str, JsonValue]) -> ToolResult:
        received.append(arguments)
        return ToolResult(
            text=f"{name} found {len(invoice_ids)} invoices",
            request_line=f"{name} request",
            invoice_ids=invoice_ids,
        )

    tool = Tool(
        name=name,
        description=f"The {name} tool.",
        input_schema={"type": "object"},
        function=function,
    )
    return tool, received


def make_raising_tool(name: str, error: Exception) -> Tool:
    def function(arguments: Mapping[str, JsonValue]) -> ToolResult:
        raise error

    return Tool(
        name=name,
        description=f"The {name} tool, which fails.",
        input_schema={"type": "object"},
        function=function,
    )


def use_case(
    model: LanguageModel, tools: Sequence[Tool], max_rounds: int = 8
) -> AskUseCase:
    return AskUseCase(
        model=model, tools=tools, instructions=INSTRUCTIONS, max_rounds=max_rounds
    )


def calls(*names: str) -> ToolCalls:
    return ToolCalls(calls=tuple(ToolCall(name=name, arguments={}) for name in names))


class RaisingModel(LanguageModel):
    """A model whose every step raises the given error."""

    def __init__(self, error: ApplicationError) -> None:
        self._error = error

    def start(
        self, instructions: str, question: str, tools: Sequence[Tool]
    ) -> ModelStep:
        raise self._error

    def send_tool_results(self, results: Sequence[ToolResult]) -> ModelStep:
        raise self._error


def test_the_instructions_the_question_and_the_tools_reach_the_model_unchanged() -> (
    None
):
    alpha, _ = make_tool("alpha")
    beta, _ = make_tool("beta")
    model = ScriptedLanguageModel([FinalAnswer(text="Three.")])

    use_case(model, [alpha, beta]).ask(QUESTION)

    assert model.instructions == INSTRUCTIONS
    assert model.question == QUESTION
    assert model.tools == (alpha, beta)


def test_an_answer_without_a_tool_call_has_no_sources() -> None:
    model = ScriptedLanguageModel([FinalAnswer(text="Three.")])

    answer = use_case(model, []).ask(QUESTION)

    assert answer == Answer(text="Three.", sources=())
    assert model.tool_results == []


def test_two_tool_calls_in_one_step_both_run_and_come_back_together() -> None:
    alpha, alpha_received = make_tool("alpha", ("INV-100001", "INV-100002"))
    beta, beta_received = make_tool("beta", ("INV-100003",))
    model = ScriptedLanguageModel(
        [calls("alpha", "beta"), FinalAnswer(text="Done.")],
    )

    answer = use_case(model, [alpha, beta]).ask(QUESTION)

    assert len(alpha_received) == 1
    assert len(beta_received) == 1
    assert len(model.tool_results) == 1
    batch = model.tool_results[0]
    assert [result.request_line for result in batch] == [
        "alpha request",
        "beta request",
    ]
    assert answer.text == "Done."
    assert answer.sources == (
        ConsultedTool(tool_name="alpha", result=batch[0]),
        ConsultedTool(tool_name="beta", result=batch[1]),
    )
    assert batch[0].invoice_ids == ("INV-100001", "INV-100002")


def test_the_arguments_reach_the_tool_unchanged() -> None:
    alpha, received = make_tool("alpha")
    arguments: Mapping[str, JsonValue] = {"query": "void", "limit": 3, "tags": ["a"]}
    model = ScriptedLanguageModel(
        [
            ToolCalls(calls=(ToolCall(name="alpha", arguments=arguments),)),
            FinalAnswer(text="Done."),
        ]
    )

    use_case(model, [alpha]).ask(QUESTION)

    assert received == [arguments]


def test_the_same_tool_asked_for_twice_in_a_step_runs_twice() -> None:
    alpha, received = make_tool("alpha")
    model = ScriptedLanguageModel([calls("alpha", "alpha"), FinalAnswer(text="Done.")])

    answer = use_case(model, [alpha]).ask(QUESTION)

    assert len(received) == 2
    assert len(model.tool_results[0]) == 2
    assert [source.tool_name for source in answer.sources] == ["alpha", "alpha"]


def test_the_sources_follow_the_order_of_the_calls_over_several_rounds() -> None:
    alpha, _ = make_tool("alpha", ("INV-100001",))
    beta, _ = make_tool("beta", ("INV-100002",))
    model = ScriptedLanguageModel(
        [calls("beta"), calls("alpha", "beta"), FinalAnswer(text="Done.")]
    )

    answer = use_case(model, [alpha, beta]).ask(QUESTION)

    assert [len(batch) for batch in model.tool_results] == [1, 2]
    assert [source.tool_name for source in answer.sources] == ["beta", "alpha", "beta"]


def test_the_model_may_ask_for_tools_in_as_many_steps_as_the_limit_allows() -> None:
    alpha, received = make_tool("alpha")
    model = ScriptedLanguageModel(
        [calls("alpha"), calls("alpha"), FinalAnswer(text="Done.")]
    )

    answer = use_case(model, [alpha], max_rounds=2).ask(QUESTION)

    assert answer.text == "Done."
    assert len(received) == 2


def test_at_the_limit_the_next_request_for_tools_stops_the_loop_unrun() -> None:
    alpha, received = make_tool("alpha", ("INV-100001",))
    model = ScriptedLanguageModel([calls("alpha")] * 3)

    with pytest.raises(RoundLimitReached) as raised:
        use_case(model, [alpha], max_rounds=2).ask(QUESTION)

    assert len(received) == 2
    assert len(model.tool_results) == 2
    assert raised.value.rounds == 2
    assert [source.tool_name for source in raised.value.sources] == ["alpha", "alpha"]
    assert str(raised.value) == (
        "Could not finish: the model was still calling tools after 2 rounds "
        "(MAX_TOOL_ROUNDS)."
    )
    assert isinstance(raised.value, ApplicationError)


def test_a_tool_that_does_not_exist_comes_back_as_an_error_result() -> None:
    alpha, _ = make_tool("alpha")
    model = ScriptedLanguageModel([calls("nosuch"), FinalAnswer(text="Recovered.")])

    answer = use_case(model, [alpha]).ask(QUESTION)

    (result,) = model.tool_results[0]
    assert result.is_error
    assert result.invoice_ids == ()
    assert "nosuch" in result.text
    assert "alpha" in result.text
    assert answer.text == "Recovered."
    assert answer.sources == (ConsultedTool(tool_name="nosuch", result=result),)


def test_a_tool_that_raises_comes_back_as_an_error_result_and_the_others_run() -> None:
    broken = make_raising_tool("broken", RuntimeError("the disk caught fire"))
    alpha, received = make_tool("alpha", ("INV-100001",))
    model = ScriptedLanguageModel(
        [calls("broken", "alpha"), FinalAnswer(text="Recovered.")]
    )

    answer = use_case(model, [broken, alpha]).ask(QUESTION)

    failed, fine = model.tool_results[0]
    assert failed.is_error
    assert failed.invoice_ids == ()
    assert "the disk caught fire" in failed.text
    assert not fine.is_error
    assert len(received) == 1
    assert answer.text == "Recovered."
    assert [source.tool_name for source in answer.sources] == ["broken", "alpha"]


def test_an_error_result_a_tool_returns_is_passed_on_as_it_is() -> None:
    returned = ToolResult(
        text="limit must be a whole number of 1 or more",
        request_line="search: bad request",
        invoice_ids=(),
        is_error=True,
    )
    tool = Tool(
        name="search",
        description="Searches.",
        input_schema={"type": "object"},
        function=lambda arguments: returned,
    )
    model = ScriptedLanguageModel([calls("search"), FinalAnswer(text="Sorry.")])

    use_case(model, [tool]).ask(QUESTION)

    assert model.tool_results == [(returned,)]


def test_the_tool_loop_works_after_a_failure_with_the_models_next_step() -> None:
    alpha, received = make_tool("alpha")
    model = ScriptedLanguageModel(
        [calls("nosuch"), calls("alpha"), FinalAnswer(text="Recovered.")]
    )

    answer = use_case(model, [alpha]).ask(QUESTION)

    assert len(received) == 1
    assert answer.text == "Recovered."
    assert len(model.tool_results) == 2


def test_each_question_gets_its_own_round_count() -> None:
    alpha, _ = make_tool("alpha")
    model = ScriptedLanguageModel(
        [
            calls("alpha"),
            FinalAnswer(text="One."),
            calls("alpha"),
            FinalAnswer(text="Two."),
        ]
    )
    ask = use_case(model, [alpha], max_rounds=1)

    assert ask.ask(QUESTION).text == "One."
    assert ask.ask("And the second?").text == "Two."


@pytest.mark.parametrize(
    "error", [ModelUnavailable("no connection"), ModelRefused("declined")]
)
def test_an_error_from_the_model_is_not_caught_by_the_use_case(
    error: ApplicationError,
) -> None:
    alpha, _ = make_tool("alpha")

    with pytest.raises(type(error)) as raised:
        use_case(RaisingModel(error), [alpha]).ask(QUESTION)

    assert raised.value is error


def test_a_tool_that_raises_with_no_message_still_tells_the_model_what_went_wrong() -> (
    None
):
    broken = make_raising_tool("broken", RuntimeError())
    model = ScriptedLanguageModel([calls("broken"), FinalAnswer(text="Recovered.")])

    use_case(model, [broken]).ask(QUESTION)

    (failed,) = model.tool_results[0]
    assert failed.is_error
    assert "broken" in failed.text
    assert not failed.text.rstrip().endswith(":")
    assert failed.text.strip() != "The broken tool failed:"


@pytest.mark.parametrize("known", [False, True])
def test_arguments_that_are_not_a_plain_dictionary_do_not_break_a_failed_call(
    known: bool,
) -> None:
    name = "broken" if known else "nosuch"
    broken = make_raising_tool("broken", RuntimeError("boom"))
    arguments: Mapping[str, JsonValue] = MappingProxyType({"query": "void"})
    model = ScriptedLanguageModel(
        [
            ToolCalls(calls=(ToolCall(name=name, arguments=arguments),)),
            FinalAnswer(text="Recovered."),
        ]
    )

    answer = use_case(model, [broken]).ask(QUESTION)

    (failed,) = model.tool_results[0]
    assert failed.is_error
    assert isinstance(failed.request_line, str)
    assert answer.text == "Recovered."
    assert len(answer.sources) == 1


def test_a_step_that_asks_for_tools_but_names_none_is_an_application_error() -> None:
    alpha, received = make_tool("alpha")
    model = ScriptedLanguageModel([ToolCalls(calls=()), FinalAnswer(text="Done.")])

    with pytest.raises(ApplicationError) as raised:
        use_case(model, [alpha]).ask(QUESTION)

    assert not isinstance(raised.value, RoundLimitReached)
    assert str(raised.value).strip()
    assert model.tool_results == []
    assert received == []


@pytest.mark.parametrize("text", ["", "   ", "\n\t \n"])
def test_an_empty_final_answer_is_an_application_error(text: str) -> None:
    model = ScriptedLanguageModel([FinalAnswer(text=text)])

    with pytest.raises(ApplicationError) as raised:
        use_case(model, []).ask(QUESTION)

    assert str(raised.value).strip()


def test_an_empty_final_answer_after_a_tool_round_is_an_application_error() -> None:
    alpha, _ = make_tool("alpha")
    model = ScriptedLanguageModel([calls("alpha"), FinalAnswer(text=" ")])

    with pytest.raises(ApplicationError) as raised:
        use_case(model, [alpha]).ask(QUESTION)

    assert not isinstance(raised.value, RoundLimitReached)
    assert str(raised.value).strip()
