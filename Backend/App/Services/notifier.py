"""Out-of-band delivery for password-reset / invite / MFA messages.

A pluggable seam: no email/SMS provider is wired yet, so M2 ships
``LoggingNotifier`` (logs the delivery intent, never the raw secret at INFO). A
real provider implements the same ``Notifier`` interface and is swapped in via
composition, without touching the auth service.
"""
import logging
from typing import Optional

logger = logging.getLogger("velora.notifier")


class Notifier:
    """Interface for delivering an auth-related message to a user."""

    def send_password_reset(self, email: str, token: str) -> None:  # pragma: no cover
        raise NotImplementedError

    def send_invite(self, email: str, token: str) -> None:  # pragma: no cover
        raise NotImplementedError


class LoggingNotifier(Notifier):
    """Dev/test notifier. Records that a message *would* be sent.

    The raw token is emitted only at DEBUG so local developers can complete the
    flow; production log levels (INFO+) never expose it.
    """

    def send_password_reset(self, email: str, token: str) -> None:
        logger.info("password reset requested for %s (delivery: logging notifier)", email)
        logger.debug("password reset token for %s: %s", email, token)

    def send_invite(self, email: str, token: str) -> None:
        logger.info("invite issued for %s (delivery: logging notifier)", email)
        logger.debug("invite token for %s: %s", email, token)


_default: Optional[Notifier] = None


def get_notifier() -> Notifier:
    """Return the process-wide notifier (LoggingNotifier by default)."""
    global _default
    if _default is None:
        _default = LoggingNotifier()
    return _default


def set_notifier(notifier: Notifier) -> None:
    """Override the notifier (composition root / tests)."""
    global _default
    _default = notifier
