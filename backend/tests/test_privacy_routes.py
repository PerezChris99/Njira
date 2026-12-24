from datetime import datetime, timezone

import pytest
from fastapi import HTTPException

from app.auth import OperatorPrincipal
from app.models.operator import Operator
from app.models.privacy_request import PrivacyRequest
from app.routes.privacy import export_subject_data


@pytest.mark.asyncio
async def test_access_export_is_one_shot_and_closes_privacy_case(db_session):
    operator = Operator(
        email="privacy-export-owner@example.org",
        full_name="Privacy Export Owner",
        password_hash="$2b$12$" + ("a" * 53),
        role="owner",
        is_active=True,
    )
    db_session.add(operator)
    await db_session.flush()

    privacy_request = PrivacyRequest(
        subject_phone="+256700000099",
        request_type="access",
        status="in_review",
        channel="operator",
        identity_verified_at=datetime.now(timezone.utc),
        identity_verification_method="verified_callback",
        identity_verification_reference="callback-case-privacy-001",
        identity_verified_by_operator_id=operator.id,
        received_by_operator_id=operator.id,
    )
    db_session.add(privacy_request)
    await db_session.commit()

    actor = OperatorPrincipal(
        id=operator.id,
        email=operator.email,
        full_name=operator.full_name,
        role=operator.role,
    )

    exported = await export_subject_data(
        privacy_request.id,
        None,
        actor,
        db_session,
    )

    assert exported["subject_phone"] == "•••• 0099"
    await db_session.refresh(privacy_request)
    assert privacy_request.status == "fulfilled"
    assert privacy_request.completed_at is not None

    with pytest.raises(HTTPException) as replay:
        await export_subject_data(
            privacy_request.id,
            None,
            actor,
            db_session,
        )
    assert replay.value.status_code == 409
