import pyotp
import pytest
import time

from security_utils import (
    encrypt_mfa_secret,
    decrypt_mfa_secret,
    generate_totp_secret,
    verify_totp,
    generate_recovery_codes,
    hash_recovery_codes,
    consume_recovery_code,
)


def test_mfa_secret_encryption_round_trip():
    secret = generate_totp_secret()

    encrypted = encrypt_mfa_secret(secret)

    assert encrypted != secret
    assert decrypt_mfa_secret(encrypted) == secret


def test_mfa_secret_encryption_uses_different_ciphertext():
    secret = generate_totp_secret()

    first = encrypt_mfa_secret(secret)
    second = encrypt_mfa_secret(secret)

    assert first != second
    assert decrypt_mfa_secret(first) == secret
    assert decrypt_mfa_secret(second) == secret


def test_totp_accepts_current_valid_code():
    secret = generate_totp_secret()
    token = pyotp.TOTP(secret).now()

    assert verify_totp(secret, token) is True


@pytest.mark.parametrize(
    "token",
    [
        "",
        "12345",
        "1234567",
        "abcdef",
        None,
        123456,
    ],
)
def test_totp_rejects_invalid_token_format(token):
    secret = generate_totp_secret()

    assert verify_totp(secret, token) is False


def test_totp_rejects_wrong_code():
    secret = generate_totp_secret()

    assert verify_totp(secret, "000000") is False or (
        pyotp.TOTP(secret).now() == "000000"
    )


def test_recovery_codes_are_generated_and_unique():
    codes = generate_recovery_codes()

    assert len(codes) == 10
    assert len(set(codes)) == 10
    assert all(len(code) == 12 for code in codes)


def test_recovery_codes_are_stored_as_hashes():
    codes = generate_recovery_codes()
    hashes = hash_recovery_codes(codes)

    assert len(hashes) == len(codes)
    assert codes[0] not in hashes
    assert all(len(value) == 64 for value in hashes)


def test_recovery_code_can_be_consumed_only_once():
    codes = generate_recovery_codes()
    hashes = hash_recovery_codes(codes)

    remaining = consume_recovery_code(codes[0], hashes)

    assert remaining is not None
    assert len(remaining) == len(hashes) - 1
    assert hashes[0] not in remaining

    second_attempt = consume_recovery_code(codes[0], remaining)

    assert second_attempt is None


def test_recovery_code_is_case_insensitive():
    codes = generate_recovery_codes()
    hashes = hash_recovery_codes(codes)

    remaining = consume_recovery_code(codes[0].lower(), hashes)

    assert remaining is not None
    assert len(remaining) == len(hashes) - 1


def test_invalid_recovery_code_is_rejected():
    codes = generate_recovery_codes()
    hashes = hash_recovery_codes(codes)

    assert consume_recovery_code("INVALIDCODE12", hashes) is None


def test_recovery_code_list_is_not_modified():
    codes = generate_recovery_codes()
    hashes = hash_recovery_codes(codes)
    original = hashes.copy()

    consume_recovery_code(codes[0], hashes)

    assert hashes == original



from security_utils import (
    generate_totp_secret,
    get_totp_counter
)


def test_get_totp_counter_returns_valid_counter():
    secret = generate_totp_secret()
    totp = pyotp.TOTP(secret)

    token = totp.now()
    counter = get_totp_counter(secret, token)

    assert counter is not None
    assert counter == int(totp.timecode(time.time()))


def test_get_totp_counter_rejects_invalid_token():
    secret = generate_totp_secret()

    assert get_totp_counter(secret, "abcdef") is None
    assert get_totp_counter(secret, "123") is None