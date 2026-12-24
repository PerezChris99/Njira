from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from fastapi import HTTPException
from sqlalchemy import select

from app.auth import OperatorPrincipal
from app.models.alert import LoadAlert
from app.models.audit_event import AuditEvent
from app.models.call import Call
from app.models.consent_event import ConsentEvent
from app.models.load import Load
from app.models.operator import Operator
from app.models.privacy_request import PrivacyRequest
from app.models.reservation import Reservation
from app.models.sms import SmsLog
from app.models.sms_opt_out import SmsOptOut
from app.services.privacy_service import REDACTED_CONSENT_PHONE, REDACTED_PHONE
from app.services.privacy_service import anonymize_subject, build_subject_export

SUBJECT = "+256700000010"
OTHER_PARTY = "+256700000020"


async def setup_operator(db_session):
    row = Operator(
        email="privacy-owner@example.org",
        full_name="Privacy Owner",
        password_hash="$2b$12$" + ("a" * 53),
        role="owner",
        is_active=True,
    )
    db_session.add(row)
    await db_session.commit()
    return OperatorPrincipal(row.id, row.email, row.full_name, row.role)


@pytest.mark.asyncio
async def test_access_export_redacts_other_parties_contact_data(db_session):
    load = Load(
        origin="Gulu", origin_key="gulu", destination="Kampala", destination_key="kampala",
        cargo="maize", weight_tonnes=Decimal("12"),
        pickup_date=datetime.now(timezone.utc) + timedelta(days=1),
        price=Decimal("45000"), currency="UGX", shipper_phone=OTHER_PARTY,
        shipper_name="Shipper", shipper_sms_consent=True, status="completed",
    )
    call = Call(
        call_sid="CA-privacy-export",
        caller_phone=SUBJECT,
        origin="gulu", destination="kampala", capacity_tonnes=12,
        outcome="completed",
        transcript_summary=f"Asked to call {OTHER_PARTY} or 0700 000 020 about the delivery.",
    )
    sms = SmsLog(
        to_phone=SUBJECT,
        body=f"Your load is ready. Contact {OTHER_PARTY}.",
        idempotency_key="privacy-export-sms",
        status="delivered",
    )
    subject_load = Load(
        origin="Gulu", origin_key="gulu", destination="Kampala", destination_key="kampala",
        cargo="coffee", weight_tonnes=Decimal("8"),
        pickup_date=datetime.now(timezone.utc) - timedelta(days=1),
        price=Decimal("30000"), currency="UGX", shipper_phone=SUBJECT,
        shipper_name="Subject", shipper_sms_consent=True, status="completed",
    )
    db_session.add_all([load, call, sms, subject_load])
    await db_session.flush()
    shipper_reservation = Reservation(
        load_id=subject_load.id,
        call_sid="CA-privacy-export-shipper",
        driver_phone=OTHER_PARTY,
        status="completed",
        completed_at=datetime.now(timezone.utc),
    )
    db_session.add(shipper_reservation)
    await db_session.commit()

    export = await build_subject_export(db_session, SUBJECT)

    assert export["subject_phone"] == "•••• 0010"
    assert len(export["load_listings"]) == 1
    assert len(export["driver_reservations"]) == 1
    assert export["driver_reservations"][0]["id"] == shipper_reservation.id
    assert len(export["calls"]) == 1
    assert OTHER_PARTY not in export["calls"][0]["transcript_summary"]
    assert "0700 000 020" not in export["calls"][0]["transcript_summary"]
    assert OTHER_PARTY not in export["sms_messages"][0]["body"]
    assert "shipper_phone" not in export["load_listings"][0]


@pytest.mark.asyncio
async def test_erasure_redacts_closed_records_and_preserves_stop_suppression(db_session):
    actor = await setup_operator(db_session)
    load = Load(
        origin="Gulu", origin_key="gulu", destination="Kampala", destination_key="kampala",
        cargo="maize", weight_tonnes=Decimal("12"),
        pickup_date=datetime.now(timezone.utc) - timedelta(days=2),
        price=Decimal("45000"), currency="UGX", shipper_phone=SUBJECT,
        shipper_name="Subject Shipper", shipper_sms_consent=True,
        notes=f"Please call {SUBJECT}", status="completed",
    )
    db_session.add(load)
    await db_session.flush()
    reservation = Reservation(
        load_id=load.id,
        call_sid="CA-privacy-erasure",
        driver_phone=SUBJECT,
        status="completed",
        completed_at=datetime.now(timezone.utc),
    )
    shipper_linked_load = Load(
        origin="Gulu", origin_key="gulu", destination="Kampala", destination_key="kampala",
        cargo="coffee", weight_tonnes=Decimal("6"),
        pickup_date=datetime.now(timezone.utc) - timedelta(days=3),
        price=Decimal("20000"), currency="UGX", shipper_phone=SUBJECT,
        shipper_sms_consent=True, status="completed",
    )
    db_session.add(shipper_linked_load)
    await db_session.flush()
    shipper_linked_reservation = Reservation(
        load_id=shipper_linked_load.id,
        call_sid="CA-privacy-shipper-linked",
        driver_phone=OTHER_PARTY,
        status="completed",
        dispute_reason=f"Contact the shipper at {SUBJECT}",
    )
    call = Call(
        call_sid="CA-privacy-erasure",
        caller_phone=SUBJECT,
        outcome="completed",
        transcript_summary=f"Caller number {SUBJECT}",
    )
    sms = SmsLog(
        to_phone=SUBJECT,
        body=f"Your driver is {OTHER_PARTY}",
        idempotency_key="privacy-erasure-sms",
        status="pending",
    )
    alert = LoadAlert(
        phone=SUBJECT,
        origin_key="gulu",
        destination_key="kampala",
        max_weight_tonnes=12,
        active=True,
    )
    consent = ConsentEvent(
        phone=SUBJECT,
        purpose="load_alerts",
        action="granted",
        channel="voice",
        wording_version="v1",
        wording="Would you like load alerts?",
        source_ref="CA-privacy-erasure",
        metadata_json={},
    )
    opt_out = SmsOptOut(phone=SUBJECT)
    privacy_request = PrivacyRequest(
        subject_phone=SUBJECT,
        request_type="erasure",
        status="in_review",
        channel="operator",
        identity_verified_at=datetime.now(timezone.utc),
        identity_verification_method="verified_callback",
        identity_verification_reference="callback-case-1042",
        identity_verified_by_operator_id=actor.id,
        received_by_operator_id=actor.id,
    )
    db_session.add_all([
        load, reservation, shipper_linked_reservation, call, sms,
        alert, consent, opt_out, privacy_request,
    ])
    await db_session.commit()

    result = await anonymize_subject(db_session, privacy_request, actor, None)

    await db_session.refresh(load)
    await db_session.refresh(reservation)
    await db_session.refresh(shipper_linked_reservation)
    await db_session.refresh(sms)
    await db_session.refresh(consent)
    await db_session.refresh(privacy_request)

    assert result["status"] == "fulfilled"
    assert result["suppression_record_retained"] is True
    assert load.shipper_phone == REDACTED_PHONE
    assert load.shipper_name is None and load.notes is None
    assert reservation.driver_phone == REDACTED_PHONE
    assert shipper_linked_reservation.driver_phone == OTHER_PARTY
    assert shipper_linked_reservation.dispute_reason is None
    assert await db_session.get(Call, call.id) is None
    assert sms.to_phone == REDACTED_PHONE
    assert sms.body.startswith("[REDACTED")
    assert sms.status == "cancelled"
    assert await db_session.get(LoadAlert, alert.id) is None
    assert consent.phone == REDACTED_CONSENT_PHONE
    assert privacy_request.subject_phone is None
    assert privacy_request.suppression_record_retained is True
    assert await db_session.get(SmsOptOut, SUBJECT) is not None

    audit = (await db_session.execute(
        select(AuditEvent).where(
            AuditEvent.action == "privacy.erasure.completed",
            AuditEvent.entity_id == privacy_request.id,
        )
    )).scalar_one()
    assert audit.actor_operator_id == actor.id
    assert SUBJECT not in str(audit.details)


@pytest.mark.asyncio
async def test_erasure_is_blocked_for_active_shipper_load(db_session):
    actor = await setup_operator(db_session)
    load = Load(
        origin="Gulu", origin_key="gulu", destination="Kampala", destination_key="kampala",
        cargo="maize", weight_tonnes=Decimal("12"),
        pickup_date=datetime.now(timezone.utc) + timedelta(days=1),
        price=Decimal("45000"), currency="UGX", shipper_phone=SUBJECT,
        shipper_sms_consent=True, status="open",
    )
    request = PrivacyRequest(
        subject_phone=SUBJECT,
        request_type="erasure",
        status="in_review",
        channel="operator",
        identity_verified_at=datetime.now(timezone.utc),
        identity_verification_method="verified_callback",
        identity_verification_reference="callback-case-1042",
        identity_verified_by_operator_id=actor.id,
        received_by_operator_id=actor.id,
    )
    db_session.add_all([load, request])
    await db_session.commit()

    with pytest.raises(HTTPException) as error:
        await anonymize_subject(db_session, request, actor, None)

    assert error.value.status_code == 409
    await db_session.refresh(load)
    assert load.shipper_phone == SUBJECT



@pytest.mark.asyncio
async def test_erasure_is_blocked_while_subject_has_an_active_voice_call(db_session):
    actor = await setup_operator(db_session)
    call = Call(
        call_sid="CA-privacy-active-call",
        caller_phone=SUBJECT,
        outcome="in_progress",
    )
    request = PrivacyRequest(
        subject_phone=SUBJECT,
        request_type="erasure",
        status="in_review",
        channel="operator",
        identity_verified_at=datetime.now(timezone.utc),
        identity_verification_method="verified_callback",
        identity_verification_reference="callback-case-1042",
        identity_verified_by_operator_id=actor.id,
        received_by_operator_id=actor.id,
    )
    db_session.add_all([call, request])
    await db_session.commit()

    with pytest.raises(HTTPException) as error:
        await anonymize_subject(db_session, request, actor, None)

    assert error.value.status_code == 409
    await db_session.refresh(call)
    assert call.caller_phone == SUBJECT
    assert call.outcome == "in_progress"
