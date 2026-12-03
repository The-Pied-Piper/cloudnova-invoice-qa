"""The ask use case: runs the tool loop between the model and the tools."""

import json
from collections.abc import Sequence
from dataclasses import dataclass

from cloudnova.application.errors import ApplicationError
from cloudnova.application.ports import LanguageModel, ToolCalls
from cloudnova.application.tool import Tool, ToolCall, ToolResult


@dataclass(frozen=True, slots=True)
class ConsultedTool:
    """One tool call that was run, with the result it gave."""

    tool_name: str
    result: ToolResult


@dataclass(frozen=True, slots=True)
class Answer:
    """The model's answer and the tool calls it was based on, in call order."""

    text: str
    sources: tuple[ConsultedTool, ...]


class RoundLimitReached(ApplicationError):  # noqa: N818 (named by the ask contract)
    """The model was still asking for tools after the allowed number of rounds."""

    def __init__(self, rounds: int, sources: tuple[ConsultedTool, ...]) -> None:
        super().__init__(
            "Could not finish: the model was still calling tools after "
            f"{rounds} rounds (MAX_TOOL_ROUNDS)."
        )
        self.rounds = rounds
        self.sources = sources


class AskUseCase:
    """Puts a question to the model and runs the tools it asks for until it answers."""

    def __init__(
        self,
        model: LanguageModel,
        tools: Sequence[Tool],
        instructions: str,
        max_rounds: int,
    ) -> None:
        self._model = model
        self._tools = tuple(tools)
        self._instructions = instructions
        self._max_rounds = max_rounds

    def ask(self, question: str) -> Answer:
        """Return the model's answer to `question`.

        A round is one model step that asks for tools, plus running them. If the
        step after the last allowed round asks for tools again, they are not run
        and RoundLimitReached is raised.
        """
        step = self._model.start(self._instructions, question, self._tools)
        sources: list[ConsultedTool] = []
        rounds = 0
        while isinstance(step, ToolCalls):
            if not step.calls:
                raise ApplicationError("The model asked for tools but named none.")
            if rounds >= self._max_rounds:
                raise RoundLimitReached(rounds, tuple(sources))
            results = [self._run(call) for call in step.calls]
            sources.extend(
                ConsultedTool(tool_name=call.name, result=result)
                for call, result in zip(step.calls, results, strict=True)
            )
            rounds += 1
            step = self._model.send_tool_results(results)
        if not step.text.strip():
            raise ApplicationError("The model gave an empty answer.")
        return Answer(text=step.text, sources=tuple(sources))

    def _run(self, call: ToolCall) -> ToolResult:
        tool = next((tool for tool in self._tools if tool.name == call.name), None)
        if tool is None:
            known = ", ".join(tool.name for tool in self._tools)
            return self._failed(
                call, f"There is no tool named {call.name!r}. Available tools: {known}."
            )
        try:
            return tool.function(call.arguments)
        except Exception as error:  # any tool failure goes back to the model
            reason = str(error) or type(error).__name__
            return self._failed(call, f"The {call.name} tool failed: {reason}")

    def _failed(self, call: ToolCall, text: str) -> ToolResult:
        return ToolResult(
            text=text,
            request_line=_request_line(call),
            invoice_ids=(),
            is_error=True,
        )


def _request_line(call: ToolCall) -> str:
    try:
        return json.dumps(dict(call.arguments))
    except TypeError, ValueError:
        return repr(call.arguments)
