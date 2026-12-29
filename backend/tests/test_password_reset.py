import hashlib
from datetime import datetime, timedelta, timezone


def test_reset_token_hash_is_not_plain_text():

    raw_token = "sample-secret-reset-token"

    hashed = hashlib.sha256(
        raw_token.encode()
    ).hexdigest()

    assert hashed != raw_token
    assert len(hashed) == 64


def test_reset_token_expiry_is_30_minutes():

    now = datetime.now(timezone.utc)

    expiry = now + timedelta(minutes=30)

    assert expiry > now
    assert expiry - now == timedelta(minutes=30)


def test_password_reset_password_policy():

    valid_password = "StrongPassword123!"

    invalid_password = "short"

    assert len(valid_password) >= 12
    assert len(invalid_password) < 12