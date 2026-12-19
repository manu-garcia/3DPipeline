"""Exception hierarchy. Core code reports errors via exceptions, never dialogs."""


class LoomeitError(Exception):
    """Base class for all loomeit errors."""


class InvalidInputError(LoomeitError):
    """An explicit argument was of the wrong type or kind."""


class NodeNotFoundError(LoomeitError):
    """A node passed explicitly to a function does not exist in the scene."""


class DCCNotAvailableError(LoomeitError):
    """The requested DCC (or its Python API) is not available in this process."""


class SceneOperationError(LoomeitError):
    """Opening, saving or processing a scene failed."""
