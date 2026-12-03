"""The errors an adapter raises for the cases the application must handle."""


class ApplicationError(Exception):
    """Base of every error the application layer names."""


class DatabaseUnreachable(ApplicationError):
    """The invoice store could not be reached."""


class InvalidConnectionString(ApplicationError):
    """The database connection string cannot be used."""


class StoreFailure(ApplicationError):
    """A store operation failed for a reason other than the connection."""


class ModelUnavailable(ApplicationError):
    """The language model could not be reached or did not answer."""


class ModelRefused(ApplicationError):
    """The language model declined to answer."""


class MissingSetting(ApplicationError):
    """A setting the command needs is not set."""


class StoreEmpty(ApplicationError):
    """The invoice store holds no invoices."""
