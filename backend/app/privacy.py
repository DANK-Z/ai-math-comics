"""Consent to the privacy policy (Kazakhstan law on personal data): who agreed, when, to what.

Every sign-up form carries a required "I agree" box. Accounts a teacher creates (the roster, the
class QR code) are covered by the teacher's consent on behalf of the school; a parent who links a
child confirms it as the parent.
"""

from datetime import UTC, datetime

from .db import User

CONSENT_VERSION = "2026-12"  # bump when the policy text changes


def agreed(value: bool) -> bool:
    if value is not True:
        raise ValueError("consent_required")
    return value


def give_consent(user: User, by: str) -> None:
    user.consent_at = datetime.now(UTC)
    user.consent_by = by
    user.consent_version = CONSENT_VERSION
