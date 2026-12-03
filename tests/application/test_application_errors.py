"""The application errors the adapters raise, as types only."""

import pytest

from cloudnova.application.errors import (
    ApplicationError,
    DatabaseUnreachable,
    ModelRefused,
    ModelUnavailable,
)


@pytest.mark.parametrize("error", [DatabaseUnreachable, ModelUnavailable, ModelRefused])
def test_each_error_is_an_application_error_that_carries_its_message(
    error: type[ApplicationError],
) -> None:
    raised = error("the reason")

    assert isinstance(raised, ApplicationError)
    assert isinstance(raised, Exception)
    assert str(raised) == "the reason"


def test_the_three_errors_are_different_types() -> None:
    errors = {DatabaseUnreachable, ModelUnavailable, ModelRefused}

    assert len(errors) == 3
    assert not issubclass(ModelRefused, ModelUnavailable)
    assert not issubclass(ModelUnavailable, ModelRefused)
