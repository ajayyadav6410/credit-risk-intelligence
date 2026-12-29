from pathlib import Path
from time import time
from dotenv import load_dotenv


load_dotenv(Path(__file__).resolve().parent.parent / ".env")


import hashlib
import os
import secrets
import string
import time

import pyotp
from cryptography.fernet import Fernet, InvalidToken


def get_fernet():
    key = os.getenv("MFA_ENCRYPTION_KEY")

    if not key:
        raise RuntimeError("MFA_ENCRYPTION_KEY is not configured.")

    try:
        return Fernet(key.encode("utf-8"))
    except (ValueError, TypeError) as exc:
        raise RuntimeError("MFA_ENCRYPTION_KEY is invalid.") from exc


def encrypt_mfa_secret(secret: str) -> str:
    if not isinstance(secret, str) or not secret:
        raise ValueError("A valid MFA secret is required.")

    return get_fernet().encrypt(
        secret.encode("utf-8")
    ).decode("utf-8")


def decrypt_mfa_secret(encrypted_secret: str) -> str:
    if not isinstance(encrypted_secret, str) or not encrypted_secret:
        raise ValueError("An encrypted MFA secret is required.")

    try:
        return get_fernet().decrypt(
            encrypted_secret.encode("utf-8")
        ).decode("utf-8")
    except InvalidToken as exc:
        raise ValueError("Unable to decrypt MFA secret.") from exc


def generate_totp_secret() -> str:
    return pyotp.random_base32()


def verify_totp(secret: str, token: str) -> bool:
    if not isinstance(token, str):
        return False

    token = token.strip()

    if len(token) != 6 or not token.isdigit():
        return False

    return pyotp.TOTP(secret).verify(token, valid_window=1)


def get_totp_counter(secret: str, token: str) -> int | None:
    """
    Return the matching TOTP time-step counter.
    Return None if the token is invalid.
    """
    if not isinstance(token, str):
        return None

    token = token.strip()

    if len(token) != 6 or not token.isdigit():
        return None

    totp = pyotp.TOTP(secret)
    current_counter = int(time.time() // totp.interval)

    for counter in range(
        max(0, current_counter - 1),
        current_counter + 2
    ):
        expected_token = totp.at(counter * totp.interval)

        if secrets.compare_digest(token, expected_token):
            return counter

    return None


def generate_recovery_codes(count: int = 10) -> list[str]:
    alphabet = string.ascii_uppercase + string.digits

    return [
        "".join(secrets.choice(alphabet) for _ in range(12))
        for _ in range(count)
    ]


def hash_recovery_code(code: str) -> str:
    normalized = code.strip().upper()

    return hashlib.sha256(
        normalized.encode("utf-8")
    ).hexdigest()


def hash_recovery_codes(codes: list[str]) -> list[str]:
    return [hash_recovery_code(code) for code in codes]


def consume_recovery_code(code: str, stored_hashes: list[str]) -> list[str] | None:
    if not isinstance(code, str) or not isinstance(stored_hashes, list):
        return None

    candidate = hash_recovery_code(code)

    for index, stored_hash in enumerate(stored_hashes):
        if secrets.compare_digest(candidate, stored_hash):
            return stored_hashes[:index] + stored_hashes[index + 1:]

    return None