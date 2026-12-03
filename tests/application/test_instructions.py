"""The instructions text exists in the application layer; its wording is not pinned."""

from cloudnova.application.instructions import INSTRUCTIONS


def test_the_instructions_are_a_non_blank_text() -> None:
    assert isinstance(INSTRUCTIONS, str)
    assert INSTRUCTIONS.strip()
