import pytest
from pydantic import ValidationError

from app.schemas.privacy import PrivacyIdentityVerificationRequest


def test_privacy_identity_verification_requires_method_and_evidence():
    request = PrivacyIdentityVerificationRequest(
        verification_method="verified_callback",
        evidence_reference="callback-ticket-125",
    )
    assert request.verification_method == "verified_callback"
    assert request.evidence_reference == "callback-ticket-125"


@pytest.mark.parametrize(
    "payload",
    [
        {"verification_method": "unverified", "evidence_reference": "ticket-1"},
        {"verification_method": "government_id", "evidence_reference": "  "},
        {"verification_method": "government_id", "evidence_reference": "x"},
        {"evidence_reference": "ticket-1"},
    ],
)
def test_invalid_privacy_identity_verification_is_rejected(payload):
    with pytest.raises(ValidationError):
        PrivacyIdentityVerificationRequest(**payload)
