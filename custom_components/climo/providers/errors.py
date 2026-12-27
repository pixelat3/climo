"""Provider error types for Climo."""

from __future__ import annotations


class ProviderError(Exception):
    """Base error raised by a weather provider adapter."""


class ProviderAuthError(ProviderError):
    """Raised when a provider rejects the configured credentials."""


class ProviderRateLimitError(ProviderError):
    """Raised when a provider reports that the request quota is exhausted."""

    def __init__(self, message: str, retry_after: float | None = None) -> None:
        """Initialize the rate-limit error."""
        super().__init__(message)
        self.retry_after = retry_after


class ProviderOutOfCoverageError(ProviderError):
    """Raised when the requested location is outside provider coverage."""


class ProviderConnectionError(ProviderError):
    """Raised when Climo cannot reach the provider."""


class ProviderInvalidResponseError(ProviderError):
    """Raised when a provider returns an unusable payload."""
