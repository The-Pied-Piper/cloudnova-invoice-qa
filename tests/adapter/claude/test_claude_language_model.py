"""The Claude adapter, run against the real Anthropic SDK with its HTTP layer replaced.

No test makes a network request: the SDK's `http_client` is an `httpx2` client whose
transport is `httpx2.MockTransport`, answering from a list of canned responses.

Where the canned bodies come from. The API documentation gives these in full, and
they are used as written: the end-of-turn text response (the reference's "Response
(200)" example) and the refusal response ("What a refusal looks like"). It gives no
full example of a response with a tool request, with a thinking block, with a
`max_tokens`, `pause_turn` or `model_context_window_exceeded` stop, or of a 401, a
plain 429, a 500 or a 529 error body. Those bodies are assembled here from the
documented fragments (the content blocks, the response envelope and the error
envelope with the documented `error.type` for each status), not copied. They are
marked "assembled" where they are built. The one live run in the ticket's
acceptance is the real check of them.
"""

import json
import logging
from collections.abc import Mapping, Sequence

import httpx2
import pytest
from anthropic import DefaultHttpxClient

from cloudnova.adapter.claude import ClaudeLanguageModel
from cloudnova.application.errors import (
    ApplicationError,
    ModelRefused,
    ModelUnavailable,
)
from cloudnova.application.ports import FinalAnswer, ToolCalls
from cloudnova.application.tool import JsonValue, Tool, ToolCall, ToolResult

KEY = "sk-ant-secret-value-1234"
MODEL = "claude-other-model"
INSTRUCTIONS = "You answer questions about invoices. Use the tools."
QUESTION = "Was Initech Corp's most recent invoice paid?"

SEARCH_SCHEMA: Mapping[str, JsonValue] = {
    "type": "object",
    "properties": {
        "query": {"type": "string", "description": "What to look for."},
        "limit": {"type": "integer", "description": "How many invoices."},
    },
}
TOOLS = (
    Tool(
        name="search",
        description="Finds invoices by meaning.",
        input_schema=SEARCH_SCHEMA,
        function=lambda arguments: ToolResult(text="", request_line="", invoice_ids=()),
    ),
    Tool(
        name="count",
        description="Counts invoices.",
        input_schema={"type": "object"},
        function=lambda arguments: ToolResult(text="", request_line="", invoice_ids=()),
    ),
)

# Content blocks: the thinking and tool_use blocks are the documented fragments
# (thinking-tool-workflows "Output"); the signature is its truncated example value.
THINKING_BLOCK: dict[str, JsonValue] = {
    "type": "thinking",
    "thinking": "The user wants the latest invoice of one account, so I search.",
    "signature": "BDaL4VrbR2Oj0hO4XpJxT28J5T....",
}
EMPTY_THINKING_BLOCK: dict[str, JsonValue] = {
    "type": "thinking",
    "thinking": "",
    "signature": "BDaL4VrbR2Oj0hO4XpJxT28J5T....",
}
SEARCH_BLOCK: dict[str, JsonValue] = {
    "type": "tool_use",
    "id": "toolu_01CswdEQBMshySk6Y9DFKrfq",
    "name": "search",
    "input": {"query": "most recent invoice", "limit": 12},
}
COUNT_BLOCK: dict[str, JsonValue] = {
    "type": "tool_use",
    "id": "toolu_01A09q90qw90lq917835lq9",
    "name": "count",
    "input": {},
}
TEXT_BLOCK: dict[str, JsonValue] = {"type": "text", "text": "Yes, it was paid."}

# The reference's "Response (200)" example, verbatim.
DOCUMENTED_END_TURN: dict[str, JsonValue] = {
    "id": "msg_013Zva2CMHLNnXjNJJKqJ2EF",
    "container": {
        "id": "container_011CpZohnwH4vuy7gazohgSP",
        "expires_at": "2019-12-27T18:11:19.117Z",
        "skills": [{"skill_id": "pdf", "type": "anthropic", "version": "latest"}],
    },
    "content": [{"citations": None, "text": "Hi! My name is Claude.", "type": "text"}],
    "diagnostics": None,
    "model": "claude-opus-5-5",
    "role": "assistant",
    "stop_details": None,
    "stop_reason": "end_turn",
    "stop_sequence": None,
    "type": "message",
    "usage": {
        "cache_creation": {
            "ephemeral_1h_input_tokens": 0,
            "ephemeral_5m_input_tokens": 0,
        },
        "cache_creation_input_tokens": 2051,
        "cache_read_input_tokens": 2051,
        "inference_geo": "global",
        "input_tokens": 2095,
        "output_tokens": 503,
        "output_tokens_details": {"thinking_tokens": 0},
        "server_tool_use": {"web_fetch_requests": 2, "web_search_requests": 0},
        "service_tier": "standard",
        "speed": "standard",
    },
}

REFUSAL_EXPLANATION = "This request was declined because it could enable cyber harm."

# The refusal example of "What a refusal looks like", verbatim.
DOCUMENTED_REFUSAL: dict[str, JsonValue] = {
    "id": "msg_01XFUDYJgAACzvnptvVoYEL",
    "type": "message",
    "role": "assistant",
    "model": "claude-fable-5",
    "content": [],
    "stop_reason": "refusal",
    "stop_details": {
        "type": "refusal",
        "category": "cyber",
        "explanation": REFUSAL_EXPLANATION,
    },
    "usage": {"input_tokens": 412, "output_tokens": 0},
}


def message_body(
    content: Sequence[JsonValue], stop_reason: str
) -> dict[str, JsonValue]:
    """Assembled: the envelope fields of the reference's response example, with the
    given content blocks and stop reason."""
    return {
        "id": "msg_01Aq9w938a90dw8q",
        "type": "message",
        "role": "assistant",
        "model": "claude-other-model",
        "content": list(content),
        "stop_reason": stop_reason,
        "stop_sequence": None,
        "stop_details": None,
        "usage": {"input_tokens": 100, "output_tokens": 50},
    }


def error_body(error_type: str, message: str) -> dict[str, JsonValue]:
    """Assembled: the documented error envelope with the documented `error.type`
    for the status (400 table in the error reference)."""
    return {
        "type": "error",
        "error": {"type": error_type, "message": message},
        "request_id": "req_011CSHoEeqs5C35K2UUqR7Fy",
    }


def ok(body: dict[str, JsonValue]) -> httpx2.Response:
    return httpx2.Response(200, json=body)


class StubbedApi:
    """The mock transport's handler: records each request, replays canned responses."""

    def __init__(self, *responses: httpx2.Response | Exception) -> None:
        self._responses = list(responses)
        self.requests: list[httpx2.Request] = []

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request)
        assert self._responses, "the adapter sent more requests than were canned"
        next_response = self._responses.pop(0)
        if isinstance(next_response, Exception):
            raise next_response
        return next_response

    def body(self, index: int) -> dict[str, JsonValue]:
        return as_object(json.loads(self.requests[index].content))


def as_object(value: JsonValue) -> dict[str, JsonValue]:
    assert isinstance(value, dict)
    return value


def as_list(value: JsonValue) -> list[JsonValue]:
    assert isinstance(value, list)
    return value


def contains(actual: JsonValue, expected: JsonValue) -> bool:
    """True when `actual` holds everything in `expected`; it may hold more fields
    (the SDK adds the fields it knows, such as `caller: null`)."""
    if isinstance(expected, dict):
        return isinstance(actual, dict) and all(
            key in actual and contains(actual[key], value)
            for key, value in expected.items()
        )
    if isinstance(expected, list):
        return (
            isinstance(actual, list)
            and len(actual) == len(expected)
            and all(contains(a, e) for a, e in zip(actual, expected, strict=True))
        )
    return actual == expected


def text_of(content: JsonValue) -> str:
    """The text of a message or system value given as a string or as text blocks."""
    if isinstance(content, str):
        return content
    blocks = as_list(content)
    assert all(as_object(block)["type"] == "text" for block in blocks)
    return "".join(str(as_object(block)["text"]) for block in blocks)


def claude(api: StubbedApi) -> ClaudeLanguageModel:
    return ClaudeLanguageModel(
        api_key=KEY,
        model=MODEL,
        http_client=DefaultHttpxClient(transport=httpx2.MockTransport(api)),
        max_retries=0,
    )


def tool_request(*blocks: JsonValue) -> httpx2.Response:
    return ok(message_body(blocks, "tool_use"))


def answer(text: str) -> httpx2.Response:
    return ok(message_body([{"type": "text", "text": text}], "end_turn"))


def result(text: str, is_error: bool = False) -> ToolResult:
    return ToolResult(
        text=text,
        request_line="request",
        invoice_ids=("INV-100001",),
        is_error=is_error,
    )


def test_the_first_request_is_a_post_to_the_messages_endpoint_with_a_bearer_key() -> (
    None
):
    api = StubbedApi(answer("Yes."))

    claude(api).start(INSTRUCTIONS, QUESTION, TOOLS)

    (request,) = api.requests
    assert request.method == "POST"
    assert request.url.path == "/v1/messages"
    assert request.headers["authorization"] == f"Bearer {KEY}"


def test_the_request_names_the_configured_model_and_sets_effort_and_output_limit() -> (
    None
):
    api = StubbedApi(answer("Yes."))

    claude(api).start(INSTRUCTIONS, QUESTION, TOOLS)

    body = api.body(0)
    assert body["model"] == MODEL
    assert body["max_tokens"] == 16000
    assert body["output_config"] == {"effort": "medium"}


def test_the_instructions_the_question_and_the_tools_go_into_the_request() -> None:
    api = StubbedApi(answer("Yes."))

    claude(api).start(INSTRUCTIONS, QUESTION, TOOLS)

    body = api.body(0)
    assert text_of(body["system"]) == INSTRUCTIONS
    (first,) = as_list(body["messages"])
    assert as_object(first)["role"] == "user"
    assert text_of(as_object(first)["content"]) == QUESTION
    sent = [as_object(tool) for tool in as_list(body["tools"])]
    assert [(t["name"], t["description"], t["input_schema"]) for t in sent] == [
        ("search", "Finds invoices by meaning.", SEARCH_SCHEMA),
        ("count", "Counts invoices.", {"type": "object"}),
    ]


def test_the_request_leaves_out_what_the_models_reject_or_do_not_need() -> None:
    api = StubbedApi(answer("Yes."))

    claude(api).start(INSTRUCTIONS, QUESTION, TOOLS)

    body = api.body(0)
    for left_out in ("temperature", "top_p", "top_k", "thinking", "tool_choice"):
        assert left_out not in body
    assert body.get("stream", False) is False
    for tool in as_list(body["tools"]):
        assert "strict" not in as_object(tool)


def test_a_text_response_that_ended_the_turn_is_a_final_answer() -> None:
    api = StubbedApi(ok(DOCUMENTED_END_TURN))

    step = claude(api).start(INSTRUCTIONS, QUESTION, TOOLS)

    assert step == FinalAnswer(text="Hi! My name is Claude.")


def test_thinking_beside_the_text_is_not_part_of_the_answer() -> None:
    api = StubbedApi(ok(message_body([THINKING_BLOCK, TEXT_BLOCK], "end_turn")))

    step = claude(api).start(INSTRUCTIONS, QUESTION, TOOLS)

    assert step == FinalAnswer(text="Yes, it was paid.")


def test_a_tool_use_response_is_a_tool_call() -> None:
    api = StubbedApi(tool_request(THINKING_BLOCK, SEARCH_BLOCK))

    step = claude(api).start(INSTRUCTIONS, QUESTION, TOOLS)

    assert step == ToolCalls(
        calls=(
            ToolCall(
                name="search",
                arguments={"query": "most recent invoice", "limit": 12},
            ),
        )
    )


def test_two_tool_use_blocks_are_two_calls_in_order_whatever_text_comes_with_them() -> (
    None
):
    api = StubbedApi(tool_request(TEXT_BLOCK, SEARCH_BLOCK, COUNT_BLOCK))

    step = claude(api).start(INSTRUCTIONS, QUESTION, TOOLS)

    assert step == ToolCalls(
        calls=(
            ToolCall(
                name="search",
                arguments={"query": "most recent invoice", "limit": 12},
            ),
            ToolCall(name="count", arguments={}),
        )
    )


def test_the_next_request_replays_the_assistant_turn_with_its_thinking_unchanged() -> (
    None
):
    api = StubbedApi(tool_request(THINKING_BLOCK, SEARCH_BLOCK), answer("Yes."))
    model = claude(api)
    model.start(INSTRUCTIONS, QUESTION, TOOLS)

    model.send_tool_results([result("12 invoices")])

    messages = as_list(api.body(1)["messages"])
    assert len(messages) == 3
    replayed = as_object(messages[1])
    assert replayed["role"] == "assistant"
    assert contains(replayed["content"], [THINKING_BLOCK, SEARCH_BLOCK])


def test_a_thinking_block_with_empty_text_is_kept_when_replayed() -> None:
    api = StubbedApi(tool_request(EMPTY_THINKING_BLOCK, SEARCH_BLOCK), answer("Yes."))
    model = claude(api)
    model.start(INSTRUCTIONS, QUESTION, TOOLS)

    model.send_tool_results([result("12 invoices")])

    replayed = as_object(as_list(api.body(1)["messages"])[1])
    assert contains(replayed["content"], [EMPTY_THINKING_BLOCK, SEARCH_BLOCK])


def test_all_the_results_of_a_step_go_back_in_one_user_message_in_request_order() -> (
    None
):
    api = StubbedApi(tool_request(SEARCH_BLOCK, COUNT_BLOCK), answer("Yes."))
    model = claude(api)
    model.start(INSTRUCTIONS, QUESTION, TOOLS)

    model.send_tool_results([result("12 invoices"), result("3 counted")])

    messages = as_list(api.body(1)["messages"])
    assert len(messages) == 3
    sent = as_object(messages[2])
    assert sent["role"] == "user"
    blocks = [as_object(block) for block in as_list(sent["content"])]
    assert [block["type"] for block in blocks] == ["tool_result", "tool_result"]
    assert [block["tool_use_id"] for block in blocks] == [
        "toolu_01CswdEQBMshySk6Y9DFKrfq",
        "toolu_01A09q90qw90lq917835lq9",
    ]
    assert [text_of(block["content"]) for block in blocks] == [
        "12 invoices",
        "3 counted",
    ]
    assert [block.get("is_error", False) for block in blocks] == [False, False]


def test_an_error_result_is_marked_as_an_error() -> None:
    api = StubbedApi(tool_request(SEARCH_BLOCK, COUNT_BLOCK), answer("Sorry."))
    model = claude(api)
    model.start(INSTRUCTIONS, QUESTION, TOOLS)

    model.send_tool_results(
        [result("limit must be 1 or more", is_error=True), result("3")]
    )

    sent = as_object(as_list(api.body(1)["messages"])[2])
    blocks = [as_object(block) for block in as_list(sent["content"])]
    assert [block.get("is_error", False) for block in blocks] == [True, False]
    assert text_of(blocks[0]["content"]) == "limit must be 1 or more"


def test_the_second_step_after_the_results_can_be_a_final_answer() -> None:
    api = StubbedApi(tool_request(SEARCH_BLOCK), answer("Yes, INV-000012 is paid."))
    model = claude(api)
    model.start(INSTRUCTIONS, QUESTION, TOOLS)

    step = model.send_tool_results([result("12 invoices")])

    assert step == FinalAnswer(text="Yes, INV-000012 is paid.")


def test_the_history_only_grows_and_system_and_tools_never_change() -> None:
    second_search = {**SEARCH_BLOCK, "id": "toolu_02second"}
    api = StubbedApi(
        tool_request(THINKING_BLOCK, SEARCH_BLOCK),
        tool_request(EMPTY_THINKING_BLOCK, second_search),
        answer("Done."),
    )
    model = claude(api)
    model.start(INSTRUCTIONS, QUESTION, TOOLS)
    model.send_tool_results([result("first")])
    model.send_tool_results([result("second")])

    first, second, third = api.body(0), api.body(1), api.body(2)
    assert len(as_list(first["messages"])) == 1
    assert len(as_list(second["messages"])) == 3
    assert len(as_list(third["messages"])) == 5
    assert as_list(third["messages"])[:3] == as_list(second["messages"])
    assert as_list(second["messages"])[:1] == as_list(first["messages"])
    for later in (second, third):
        assert later["system"] == first["system"]
        assert later["tools"] == first["tools"]
        assert later["model"] == first["model"]


def test_start_begins_a_new_conversation_with_no_history() -> None:
    api = StubbedApi(tool_request(SEARCH_BLOCK), answer("One."), answer("Two."))
    model = claude(api)
    model.start(INSTRUCTIONS, QUESTION, TOOLS)
    model.send_tool_results([result("12 invoices")])

    model.start(INSTRUCTIONS, "A second question?", TOOLS)

    messages = as_list(api.body(2)["messages"])
    assert len(messages) == 1
    assert text_of(as_object(messages[0])["content"]) == "A second question?"


@pytest.mark.parametrize(
    ("status", "error_type"),
    [
        (401, "authentication_error"),
        (403, "permission_error"),
        (404, "not_found_error"),
        (429, "rate_limit_error"),
        (500, "api_error"),
        (529, "overloaded_error"),
    ],
)
def test_a_provider_error_status_is_model_unavailable_with_a_plain_message(
    status: int, error_type: str
) -> None:
    api = StubbedApi(
        httpx2.Response(status, json=error_body(error_type, "The provider said no."))
    )

    with pytest.raises(ModelUnavailable) as raised:
        claude(api).start(INSTRUCTIONS, QUESTION, TOOLS)

    assert str(raised.value).strip()
    assert KEY not in str(raised.value)


@pytest.mark.parametrize(
    "failure",
    [
        httpx2.ConnectError("connection refused"),
        httpx2.ReadTimeout("timed out"),
    ],
)
def test_no_connection_and_a_timeout_are_model_unavailable(failure: Exception) -> None:
    api = StubbedApi(failure)

    with pytest.raises(ModelUnavailable) as raised:
        claude(api).start(INSTRUCTIONS, QUESTION, TOOLS)

    assert str(raised.value).strip()
    assert KEY not in str(raised.value)


def test_a_provider_error_after_the_first_step_is_model_unavailable_too() -> None:
    api = StubbedApi(
        tool_request(SEARCH_BLOCK),
        httpx2.Response(429, json=error_body("rate_limit_error", "Slow down.")),
    )
    model = claude(api)
    model.start(INSTRUCTIONS, QUESTION, TOOLS)

    with pytest.raises(ModelUnavailable):
        model.send_tool_results([result("12 invoices")])


def test_a_refusal_is_model_refused_and_the_message_carries_the_explanation() -> None:
    api = StubbedApi(ok(DOCUMENTED_REFUSAL))

    with pytest.raises(ModelRefused) as raised:
        claude(api).start(INSTRUCTIONS, QUESTION, TOOLS)

    assert REFUSAL_EXPLANATION in str(raised.value)


def test_a_refusal_with_no_category_or_explanation_is_still_model_refused() -> None:
    body = message_body([], "refusal")
    body["stop_details"] = {"type": "refusal", "category": None, "explanation": None}
    api = StubbedApi(ok(body))

    with pytest.raises(ModelRefused) as raised:
        claude(api).start(INSTRUCTIONS, QUESTION, TOOLS)

    assert str(raised.value).strip()


def test_a_refusal_after_a_tool_step_is_model_refused() -> None:
    api = StubbedApi(tool_request(SEARCH_BLOCK), ok(DOCUMENTED_REFUSAL))
    model = claude(api)
    model.start(INSTRUCTIONS, QUESTION, TOOLS)

    with pytest.raises(ModelRefused):
        model.send_tool_results([result("12 invoices")])


@pytest.mark.parametrize(
    "stop_reason", ["max_tokens", "pause_turn", "model_context_window_exceeded"]
)
def test_a_stop_that_is_not_an_answer_or_a_tool_request_is_an_application_error(
    stop_reason: str,
) -> None:
    # Assembled: for max_tokens the documentation says thinking counts toward the
    # limit, so a small limit can stop after a thinking block and before any text.
    api = StubbedApi(ok(message_body([THINKING_BLOCK], stop_reason)))

    with pytest.raises(ApplicationError) as raised:
        claude(api).start(INSTRUCTIONS, QUESTION, TOOLS)

    assert str(raised.value).strip()


def test_the_key_is_not_in_the_adapters_printed_form() -> None:
    model = claude(StubbedApi())

    assert KEY not in repr(model)
    assert KEY not in str(model)


def test_the_key_is_not_in_what_the_sdk_logs_during_a_conversation(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)
    api = StubbedApi(
        tool_request(SEARCH_BLOCK),
        httpx2.Response(401, json=error_body("authentication_error", "Bad key.")),
    )
    model = claude(api)
    model.start(INSTRUCTIONS, QUESTION, TOOLS)

    with pytest.raises(ModelUnavailable):
        model.send_tool_results([result("12 invoices")])

    assert KEY not in caplog.text


def test_the_adapter_is_built_with_a_key_a_model_and_an_optional_http_client() -> None:
    model = ClaudeLanguageModel(api_key=KEY, model=MODEL)

    assert isinstance(model, ClaudeLanguageModel)


# Assembled, not documented: the docs show no response that is not a message. These
# are what a proxy or a misbehaving gateway could return with a 200 status.
NOT_A_MESSAGE = [
    httpx2.Response(
        200, text="<html><body>Bad gateway</body></html>", headers={"x": "y"}
    ),
    httpx2.Response(
        200, text="<html>Login</html>", headers={"content-type": "text/html"}
    ),
    httpx2.Response(200, json=[1, 2, 3]),
    httpx2.Response(200, json="a string"),
    httpx2.Response(200, text=""),
]


@pytest.mark.parametrize("response", NOT_A_MESSAGE)
def test_a_200_reply_that_is_not_a_message_is_an_application_error(
    response: httpx2.Response,
) -> None:
    api = StubbedApi(response)

    with pytest.raises(ApplicationError) as raised:
        claude(api).start(INSTRUCTIONS, QUESTION, TOOLS)

    assert str(raised.value).strip()
    assert KEY not in str(raised.value)


def test_a_200_non_message_after_a_tool_step_is_an_application_error() -> None:
    api = StubbedApi(tool_request(SEARCH_BLOCK), NOT_A_MESSAGE[2])
    model = claude(api)
    model.start(INSTRUCTIONS, QUESTION, TOOLS)

    with pytest.raises(ApplicationError):
        model.send_tool_results([result("12 invoices")])


JSON_CONTENT_TYPE = {"content-type": "application/json"}

# Assembled: a 200 whose body is labelled JSON and is not JSON.
LABELLED_JSON_BUT_NOT_JSON = [
    httpx2.Response(200, text="", headers=JSON_CONTENT_TYPE),
    httpx2.Response(200, text='{"id":"m","ty', headers=JSON_CONTENT_TYPE),
    httpx2.Response(200, text="<html>Login</html>", headers=JSON_CONTENT_TYPE),
    httpx2.Response(
        200, text="oops", headers={"content-type": "application/json; charset=utf-8"}
    ),
]


@pytest.mark.parametrize("response", LABELLED_JSON_BUT_NOT_JSON)
def test_a_200_reply_labelled_json_that_is_not_json_is_an_application_error(
    response: httpx2.Response,
) -> None:
    api = StubbedApi(response)

    with pytest.raises(ApplicationError) as raised:
        claude(api).start(INSTRUCTIONS, QUESTION, TOOLS)

    assert str(raised.value).strip()
    assert KEY not in str(raised.value)


def without_content() -> dict[str, JsonValue]:
    body = message_body([], "end_turn")
    del body["content"]
    return body


# Assembled: JSON objects shaped like a message whose parts are not what the
# reference documents. The SDK builds a message from them without checking.
MESSAGES_WITH_UNUSABLE_PARTS: list[tuple[dict[str, JsonValue], str]] = [
    (without_content(), "content is missing"),
    ({**message_body([], "end_turn"), "content": None}, "content is null"),
    ({**message_body([], "end_turn"), "content": "text"}, "content is a string"),
    (message_body([{"type": "text", "text": None}], "end_turn"), "text is null"),
    (message_body([{"type": "text", "text": 5}], "end_turn"), "text is a number"),
    (message_body([{**SEARCH_BLOCK, "name": None}], "tool_use"), "name is null"),
    (message_body([{**SEARCH_BLOCK, "id": None}], "tool_use"), "ID is null"),
]


@pytest.mark.parametrize(
    "body",
    [body for body, _ in MESSAGES_WITH_UNUSABLE_PARTS],
    ids=[label for _, label in MESSAGES_WITH_UNUSABLE_PARTS],
)
def test_a_200_message_with_unusable_parts_is_an_application_error(
    body: dict[str, JsonValue],
) -> None:
    api = StubbedApi(ok(body))

    with pytest.raises(ApplicationError) as raised:
        claude(api).start(INSTRUCTIONS, QUESTION, TOOLS)

    assert str(raised.value).strip()
    assert KEY not in str(raised.value)


def test_a_200_reply_labelled_json_that_is_not_json_after_a_tool_step_is_too() -> None:
    api = StubbedApi(tool_request(SEARCH_BLOCK), LABELLED_JSON_BUT_NOT_JSON[1])
    model = claude(api)
    model.start(INSTRUCTIONS, QUESTION, TOOLS)

    with pytest.raises(ApplicationError):
        model.send_tool_results([result("12 invoices")])


@pytest.mark.parametrize("stop_details", ["x", [1], 5])
def test_a_refusal_whose_details_are_not_an_object_is_an_application_error(
    stop_details: JsonValue,
) -> None:
    # Assembled: the documented refusal with `stop_details` replaced.
    api = StubbedApi(ok({**DOCUMENTED_REFUSAL, "stop_details": stop_details}))

    with pytest.raises(ApplicationError) as raised:
        claude(api).start(INSTRUCTIONS, QUESTION, TOOLS)

    assert str(raised.value).strip()
    assert KEY not in str(raised.value)


def test_a_refusal_whose_details_are_not_an_object_after_a_tool_step_is_too() -> None:
    api = StubbedApi(
        tool_request(SEARCH_BLOCK), ok({**DOCUMENTED_REFUSAL, "stop_details": "x"})
    )
    model = claude(api)
    model.start(INSTRUCTIONS, QUESTION, TOOLS)

    with pytest.raises(ApplicationError):
        model.send_tool_results([result("12 invoices")])


def test_a_200_reply_nested_too_deeply_to_decode_is_an_application_error() -> None:
    # Assembled: a body labelled JSON that the decoder cannot descend into.
    api = StubbedApi(
        httpx2.Response(200, text="[" * 100_000, headers=JSON_CONTENT_TYPE)
    )

    with pytest.raises(ApplicationError) as raised:
        claude(api).start(INSTRUCTIONS, QUESTION, TOOLS)

    assert str(raised.value).strip()


@pytest.mark.parametrize("not_a_block", [None, 5, "text"])
def test_a_tool_request_holding_an_item_that_is_not_a_block_is_an_application_error(
    not_a_block: JsonValue,
) -> None:
    # Assembled: a reply that must not be kept, because it would be sent back.
    api = StubbedApi(tool_request(not_a_block, SEARCH_BLOCK))

    with pytest.raises(ApplicationError) as raised:
        claude(api).start(INSTRUCTIONS, QUESTION, TOOLS)

    assert str(raised.value).strip()
    assert len(api.requests) == 1


def nested(levels: int) -> JsonValue:
    value: JsonValue = 1
    for _ in range(levels):
        value = [value]
    return value


def labelled_json(body: Mapping[str, JsonValue]) -> httpx2.Response:
    """A 200 whose body is written without the encoder's own depth limit."""
    text = json.dumps(body, check_circular=False)
    return httpx2.Response(200, text=text, headers=JSON_CONTENT_TYPE)


def deep_json(levels: int) -> str:
    return "[" * levels + "1" + "]" * levels


def tool_request_with_deep_input(levels: int) -> httpx2.Response:
    # Assembled: a tool request that decodes, whose input is too deep to convert.
    body = json.dumps(
        message_body([{**SEARCH_BLOCK, "input": {"q": "DEEP"}}], "tool_use")
    )
    text = body.replace('"DEEP"', deep_json(levels))
    return httpx2.Response(200, text=text, headers=JSON_CONTENT_TYPE)


@pytest.mark.parametrize("levels", [1_500, 5_000])
def test_a_tool_input_nested_too_deeply_to_read_is_an_application_error(
    levels: int,
) -> None:
    api = StubbedApi(tool_request_with_deep_input(levels))

    with pytest.raises(ApplicationError) as raised:
        claude(api).start(INSTRUCTIONS, QUESTION, TOOLS)

    assert str(raised.value).strip()
    assert len(api.requests) == 1


def test_a_tool_input_nested_too_deeply_after_a_tool_step_is_too() -> None:
    api = StubbedApi(tool_request(SEARCH_BLOCK), tool_request_with_deep_input(1_500))
    model = claude(api)
    model.start(INSTRUCTIONS, QUESTION, TOOLS)

    with pytest.raises(ApplicationError):
        model.send_tool_results([result("12 invoices")])


@pytest.mark.parametrize("field", ["stop_reason", "explanation"])
@pytest.mark.parametrize("levels", [400, 700, 900, 950, 980])
def test_a_deeply_nested_value_where_text_is_expected_is_an_application_error(
    field: str, levels: int
) -> None:
    # Assembled: values that decode and may be too deep to print into a message.
    body = json.dumps(
        {
            **DOCUMENTED_REFUSAL,
            "stop_reason": "STOP",
            "stop_details": {
                "type": "refusal",
                "category": "cyber",
                "explanation": "WHY",
            },
        }
    )
    marker = '"STOP"' if field == "stop_reason" else '"WHY"'
    text = body.replace(marker, deep_json(levels))
    if field == "explanation":
        text = text.replace('"STOP"', '"refusal"')
    api = StubbedApi(httpx2.Response(200, text=text, headers=JSON_CONTENT_TYPE))

    with pytest.raises(ApplicationError):
        claude(api).start(INSTRUCTIONS, QUESTION, TOOLS)


@pytest.mark.parametrize("bad_input", ["a string", [1, 2], 5, None])
def test_a_tool_request_whose_input_is_not_an_object_is_an_application_error(
    bad_input: JsonValue,
) -> None:
    # Assembled: a tool_use block whose `input` is not the object the docs show.
    block = {**SEARCH_BLOCK, "input": bad_input}
    api = StubbedApi(tool_request(block))

    with pytest.raises(ApplicationError) as raised:
        claude(api).start(INSTRUCTIONS, QUESTION, TOOLS)

    assert str(raised.value).strip()
