"""Custom exception classes for the pipeline."""


class PipelineError(Exception):
    """Base class for every pipeline problem."""


class AcquireError(PipelineError):
    """Input file is missing or unreadable."""


class MissingFieldError(PipelineError):
    """A required field is empty."""


class InvalidGWAError(PipelineError):
    """GWA is not a number or is outside 1.00 to 5.00."""


class InvalidIncomeError(PipelineError):
    """Income is not a number or is negative."""


class InvalidScoreError(PipelineError):
    """Essay score is not a number from 0 to 100."""


class DuplicateApplicationError(PipelineError):
    """The same student number appears more than once."""


class ServiceError(Exception):
    """Base class for external-service failures (not a bad-data problem)."""


class PSGCServiceError(ServiceError):
    """The PSGC province API is slow, down or returned something unexpected."""


class EmailServiceError(ServiceError):
    """The email API is slow, down or rejected the request."""
