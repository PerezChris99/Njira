import base64
import binascii
import hashlib
import hmac
import secrets
import struct
import time
from urllib.parse import quote

import bcrypt
from cryptography.fernet import Fernet, InvalidToken
from fastapi import HTTPException

from app.config import get_settings

ISSUER = "Njira"
TOTP_PERIOD_SECONDS = 30
TOTP_DIGITS = 6
RECOVERY_CODE_COUNT = 10


def _fernet() -> Fernet:
    key = get_settings().mfa_encryption_key
    if not key:
        raise HTTPException(
            status_code=503,
            detail=(
                "MFA secret encryption is not configured. "
                "Set MFA_ENCRYPTION_KEY before enrollment."
            ),
        )
    try:
        return Fernet(key.encode("ascii"))
    except (ValueError, UnicodeError):
        raise HTTPException(status_code=503, detail="MFA encryption key is invalid.") from None


def generate_totp_secret() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")


def encrypt_totp_secret(secret: str) -> str:
    return _fernet().encrypt(secret.encode("ascii")).decode("ascii")


def decrypt_totp_secret(encrypted_secret: str) -> str:
    try:
        return _fernet().decrypt(encrypted_secret.encode("ascii")).decode("ascii")
    except (InvalidToken, ValueError, UnicodeError):
        raise HTTPException(
            status_code=503,
            detail="The stored MFA secret cannot be decrypted.",
        ) from None


def totp_step_code(secret: str, step: int) -> str:
    padding = "=" * ((8 - len(secret) % 8) % 8)
    try:
        key = base64.b32decode(secret + padding, casefold=True)
    except (ValueError, binascii.Error):
        raise ValueError("Invalid TOTP secret.") from None

    digest = hmac.new(key, struct.pack(">Q", step), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    binary = struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF
    return str(binary % (10 ** TOTP_DIGITS)).zfill(TOTP_DIGITS)


def verify_totp(
    secret: str,
    code: str,
    *,
    last_used_step: int | None = None,
    at_time: float | None = None,
) -> int | None:
    """Return the matching TOTP time step; reject replayed steps."""
    normalized = (code or "").strip()
    if len(normalized) != TOTP_DIGITS or not normalized.isdigit():
        return None

    current_step = int((time.time() if at_time is None else at_time) // TOTP_PERIOD_SECONDS)
    for step in (current_step - 1, current_step, current_step + 1):
        if step < 0 or (last_used_step is not None and step <= last_used_step):
            continue
        if hmac.compare_digest(totp_step_code(secret, step), normalized):
            return step
    return None


def provisioning_uri(secret: str, account: str) -> str:
    label = quote(f"{ISSUER}:{account}", safe="")
    query = (
        f"secret={quote(secret)}&issuer={quote(ISSUER)}"
        f"&algorithm=SHA1&digits={TOTP_DIGITS}&period={TOTP_PERIOD_SECONDS}"
    )
    return f"otpauth://totp/{label}?{query}"


def generate_recovery_codes() -> tuple[list[str], list[str]]:
    """Return printable one-time recovery codes and their bcrypt hashes."""
    codes = [secrets.token_hex(5).upper() for _ in range(RECOVERY_CODE_COUNT)]
    hashes = [
        bcrypt.hashpw(code.encode("ascii"), bcrypt.gensalt(rounds=10)).decode("ascii")
        for code in codes
    ]
    return codes, hashes


def consume_recovery_code(code: str, stored_hashes: list[str]) -> list[str] | None:
    """Return the remaining hashes when a code matches; None means no match."""
    candidate = (code or "").strip().upper()
    if not candidate or len(candidate) > 32:
        return None

    matched_index = None
    for index, password_hash in enumerate(stored_hashes):
        try:
            matches = bcrypt.checkpw(candidate.encode("ascii"), password_hash.encode("ascii"))
        except (ValueError, TypeError, UnicodeError):
            matches = False
        if matches:
            matched_index = index

    if matched_index is None:
        return None
    return stored_hashes[:matched_index] + stored_hashes[matched_index + 1:]
