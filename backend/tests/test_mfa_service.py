import base64

from cryptography.fernet import Fernet
import pytest

from app.services import mfa_service


def test_totp_matches_rfc6238_sha1_six_digit_vector():
    secret = base64.b32encode(b"12345678901234567890").decode("ascii").rstrip("=")

    # RFC 6238's 59-second test vector (six-digit truncation).
    assert mfa_service.totp_step_code(secret, 1) == "287082"


def test_totp_verification_accepts_current_window_and_rejects_replay():
    secret = mfa_service.generate_totp_secret()
    code = mfa_service.totp_step_code(secret, 10)

    assert mfa_service.verify_totp(secret, code, at_time=300) == 10
    assert mfa_service.verify_totp(secret, code, last_used_step=10, at_time=300) is None


def test_totp_verification_rejects_non_numeric_or_wrong_length_codes():
    secret = mfa_service.generate_totp_secret()

    assert mfa_service.verify_totp(secret, "ABC123", at_time=300) is None
    assert mfa_service.verify_totp(secret, "12345", at_time=300) is None


def test_totp_secret_is_encrypted_and_round_trips(monkeypatch):
    key = Fernet.generate_key().decode("ascii")
    settings = mfa_service.get_settings()
    monkeypatch.setattr(settings, "mfa_encryption_key", key)

    secret = mfa_service.generate_totp_secret()
    encrypted = mfa_service.encrypt_totp_secret(secret)

    assert secret not in encrypted
    assert mfa_service.decrypt_totp_secret(encrypted) == secret


def test_recovery_codes_are_one_time_and_hashed():
    codes, hashes = mfa_service.generate_recovery_codes()

    assert len(codes) == mfa_service.RECOVERY_CODE_COUNT
    assert len(hashes) == len(codes)
    assert all(code not in stored_hash for code, stored_hash in zip(codes, hashes))

    remaining = mfa_service.consume_recovery_code(codes[0], hashes)
    assert remaining is not None
    assert len(remaining) == len(hashes) - 1
    assert mfa_service.consume_recovery_code(codes[0], remaining) is None
