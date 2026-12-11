"""Custom exception classes for the pipeline and the services."""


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


class InvalidScholarshipError(PipelineError):
    """scholarship_id is not a positive whole number."""


class DuplicateApplicationError(PipelineError):
    """The same student number appears more than once for one scholarship."""


class ScholarshipError(Exception):
    """A scholarship program sent by the coordinator has invalid values."""


class DocumentError(Exception):
    """An uploaded document is missing, too large, or not a supported image."""


class ServiceError(Exception):
    """Base class for external-service failures (not a bad-data problem)."""


class PSGCServiceError(ServiceError):
    """The PSGC province API is slow, down or returned something unexpected."""


class EmailServiceError(ServiceError):
    """The email API is slow, down or rejected the request."""
