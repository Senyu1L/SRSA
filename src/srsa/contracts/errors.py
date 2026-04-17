class SRSAError(Exception):
    """Base exception for SRSA interfaces."""


class ClarificationRequiredError(SRSAError):
    """Raised when the workflow cannot continue without user clarification."""


class ValidationFailedError(SRSAError):
    """Raised when SQL validation or repair reaches a terminal failure."""


class SQLGenerationError(SRSAError):
    """Raised when online SQL generation is expected but fails."""
