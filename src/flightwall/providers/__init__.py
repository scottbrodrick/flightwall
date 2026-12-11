"""Data providers. Positions (fast-changing) and metadata (static, cached) are separate."""


class ProviderError(Exception):
    """A provider could not deliver data (timeout, HTTP error, bad response)."""


class RateLimited(ProviderError):
    def __init__(self, retry_after: float | None = None):
        super().__init__(f"rate limited (retry after {retry_after}s)")
        self.retry_after = retry_after


class AccessDenied(ProviderError):
    """HTTP 401/403: the service refuses us (e.g. feeder-only). Retrying soon will not help."""
