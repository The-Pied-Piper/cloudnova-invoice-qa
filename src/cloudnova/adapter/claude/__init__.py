"""The Claude adapter: the language model port over the Anthropic Messages API."""

from collections.abc import Sequence

import anthropic
import httpx2
from anthropic.types import (
    ContentBlock,
    Message,
    MessageParam,
    OutputConfigParam,
    TextBlock,
    ToolParam,
    ToolResultBlockParam,
    ToolUseBlock,
)

from cloudnova.application.errors import (
    ApplicationError,
    ModelRefused,
    ModelUnavailable,
)
from cloudnova.application.ports import FinalAnswer, LanguageModel, ModelStep, ToolCalls
from cloudnova.application.tool import JsonValue, Tool, ToolCall, ToolResult

MAX_OUTPUT_TOKENS = 16_000
OUTPUT_CONFIG: OutputConfigParam = {"effort": "medium"}

_NOT_A_MESSAGE = (
    "The model provider's reply was not a message; a proxy or "
    "gateway may be answering instead of the provider."
)


class ClaudeLanguageModel(LanguageModel):
    """Talks to Claude with the caller's key.

    The adapter keeps the conversation's messages, exactly as the API returned
    them, until the next `start`: the API needs the model's thinking blocks sent
    back unchanged, and the system prompt and tools must not change in between.
    """

    def __init__(
        self,
        api_key: str,
        model: str,
        http_client: httpx2.Client | None = None,
        max_retries: int = 2,
    ) -> None:
        self._client = anthropic.Anthropic(
            api_key=api_key, http_client=http_client, max_retries=max_retries
        )
        self._model = model
        self._instructions = ""
        self._tools: list[ToolParam] = []
        self._messages: list[MessageParam] = []
        self._tool_use_ids: list[str] = []

    def start(
        self, instructions: str, question: str, tools: Sequence[Tool]
    ) -> ModelStep:
        """Begin a new conversation, discarding the previous one."""
        self._instructions = instructions
        self._tools = [_tool_param(tool) for tool in tools]
        self._messages = [{"role": "user", "content": question}]
        self._tool_use_ids = []
        return self._next_step()

    def send_tool_results(self, results: Sequence[ToolResult]) -> ModelStep:
        """Answer the last step's tool requests; results pair with them by position."""
        if len(results) != len(self._tool_use_ids):
            raise ApplicationError(
                f"{len(self._tool_use_ids)} tool results were expected and "
                f"{len(results)} were given."
            )
        blocks = [
            _result_block(tool_use_id, result)
            for tool_use_id, result in zip(self._tool_use_ids, results, strict=True)
        ]
        self._messages.append({"role": "user", "content": blocks})
        self._tool_use_ids = []
        return self._next_step()

    def _next_step(self) -> ModelStep:
        response = self._create()
        try:
            return self._step_of(response)
        except ApplicationError:
            raise
        except Exception as error:
            # The SDK builds a reply from any JSON object without checking it, so
            # a part can be anything: whatever fails while the reply is read
            # means the reply was not a message.
            raise ApplicationError(_NOT_A_MESSAGE) from error

    def _step_of(self, response: Message) -> ModelStep:
        if not _is_readable(response):
            raise ApplicationError(_NOT_A_MESSAGE)
        match response.stop_reason:
            case "end_turn":
                return FinalAnswer(text=_text_of(response.content))
            case "tool_use":
                return self._tool_calls(response)
            case "refusal":
                raise ModelRefused(_refusal_message(response))
            case "max_tokens":
                raise ApplicationError(
                    "The model's answer was cut off at the output limit."
                )
            case "pause_turn" | "model_context_window_exceeded":
                raise ApplicationError(
                    "The model stopped before it finished "
                    f"({response.stop_reason}); try a shorter question."
                )
            case other:
                raise ApplicationError(f"The model stopped unexpectedly ({other}).")

    def _create(self) -> Message:
        try:
            reply: object = self._client.messages.create(
                model=self._model,
                max_tokens=MAX_OUTPUT_TOKENS,
                system=self._instructions,
                messages=self._messages,
                tools=self._tools,
                output_config=OUTPUT_CONFIG,
            )
        except anthropic.AuthenticationError as error:
            raise ModelUnavailable(
                "The model provider rejected the API key; check ANTHROPIC_API_KEY."
            ) from error
        except anthropic.PermissionDeniedError as error:
            raise ModelUnavailable(
                "The model provider denied access for this key and model."
            ) from error
        except anthropic.NotFoundError as error:
            raise ModelUnavailable(
                "The model provider does not know this model; check CLAUDE_MODEL."
            ) from error
        except anthropic.RateLimitError as error:
            raise ModelUnavailable(
                "The model provider's rate limit was reached. Try again later."
            ) from error
        except anthropic.InternalServerError as error:
            raise ModelUnavailable(
                f"The model provider had an error (HTTP {error.status_code}). "
                "Try again later."
            ) from error
        except anthropic.APITimeoutError as error:
            raise ModelUnavailable(
                "The model provider did not answer in time. Try again later."
            ) from error
        except anthropic.APIConnectionError as error:
            raise ModelUnavailable(
                "The model provider could not be reached. Check the network connection."
            ) from error
        except anthropic.APIStatusError as error:
            raise ModelUnavailable(
                f"The model provider refused the request (HTTP {error.status_code})."
            ) from error
        except (ValueError, RecursionError) as error:
            # A reply labelled JSON whose body cannot be decoded.
            raise ApplicationError(_NOT_A_MESSAGE) from error
        if not isinstance(reply, Message):
            raise ApplicationError(_NOT_A_MESSAGE)
        return reply

    def _tool_calls(self, response: Message) -> ToolCalls:
        requests = [
            block for block in response.content if isinstance(block, ToolUseBlock)
        ]
        if not requests:
            raise ApplicationError("The model asked for tools but named none.")
        calls = tuple(
            ToolCall(name=block.name, arguments=_arguments(block.input))
            for block in requests
        )
        self._messages.append({"role": "assistant", "content": response.content})
        self._tool_use_ids = [block.id for block in requests]
        return ToolCalls(calls=calls)


def _tool_param(tool: Tool) -> ToolParam:
    schema: dict[str, object] = dict(tool.input_schema)
    return {
        "name": tool.name,
        "description": tool.description,
        "input_schema": schema,
    }


def _result_block(tool_use_id: str, result: ToolResult) -> ToolResultBlockParam:
    return {
        "type": "tool_result",
        "tool_use_id": tool_use_id,
        "content": result.text,
        "is_error": result.is_error,
    }


def _is_readable(reply: Message) -> bool:
    """Whether the reply's content can be read, kept and sent back.

    The SDK builds a message from any JSON object without checking it, so the
    declared types say nothing about a reply that did not come from the provider.
    """
    content: object = reply.content
    if not isinstance(content, list):
        return False
    return all(_is_readable_block(block) for block in content)


def _is_readable_block(block: object) -> bool:
    if not isinstance(block, anthropic.BaseModel):
        return False
    if isinstance(block, TextBlock):
        text: object = block.text
        return isinstance(text, str)
    if isinstance(block, ToolUseBlock):
        tool_use_id: object = block.id
        name: object = block.name
        return isinstance(tool_use_id, str) and isinstance(name, str)
    return True


def _text_of(content: Sequence[ContentBlock]) -> str:
    return "".join(block.text for block in content if isinstance(block, TextBlock))


def _refusal_message(response: Message) -> str:
    details = response.stop_details
    if details is not None and details.explanation:
        return f"The model declined to answer: {details.explanation}"
    return "The model declined to answer this question."


def _arguments(value: object) -> dict[str, JsonValue]:
    if not isinstance(value, dict):
        raise ApplicationError("The model sent a tool input that is not an object.")
    return {str(key): _json(item) for key, item in value.items()}


def _json(value: object) -> JsonValue:
    if value is None or isinstance(value, str | int | float | bool):
        return value
    if isinstance(value, list):
        return [_json(item) for item in value]
    if isinstance(value, dict):
        return {str(key): _json(item) for key, item in value.items()}
    raise ApplicationError("The model sent a tool input that is not JSON.")
