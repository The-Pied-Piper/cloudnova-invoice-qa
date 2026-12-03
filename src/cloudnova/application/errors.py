"""The errors an adapter raises for the cases the application must handle."""


class ApplicationError(Exception):
    """Base of every error the application layer names."""


class DatabaseUnreachable(ApplicationError):
    """The invoice store could not be reached."""


class ModelUnavailable(ApplicationError):
    """The language model could not be reached or did not answer."""


class ModelRefused(ApplicationError):
    """The language model declined to answer."""
