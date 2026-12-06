"""Pure notification retry policy shared by the immediate and scheduled senders."""


def retry_delay_seconds(attempts: int) -> int:
    """Bound exponential retry delays to one hour."""
    return min(3600, 30 * (2 ** max(0, attempts - 1)))
