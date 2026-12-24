import asyncio
import json
import logging
import re
from datetime import datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from google import genai
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.alert import LoadAlert
from app.models.consent_event import ConsentEvent
from app.models.sms import SmsLog
from app.models.sms_opt_out import SmsOptOut
from app.schemas.session import SessionState
from app.services.call_log_service import update_call
from app.services.matching_service import PLACE_ALIASES, find_best_load, normalize_place
from app.services.reservation_service import ReservationSmsConsentError, reserve_load
from app.services.sms_consent_service import lock_sms_phone
from app.time_utils import as_utc

logger = logging.getLogger(__name__)
settings = get_settings()
EAT = ZoneInfo("Africa/Kampala")
_WORD_NUMBERS = {
    "one":1,"two":2,"three":3,"four":4,"five":5,"six":6,"seven":7,"eight":8,"nine":9,
    "ten":10,"eleven":11,"twelve":12,"thirteen":13,"fourteen":14,"fifteen":15,"sixteen":16,
    "seventeen":17,"eighteen":18,"nineteen":19,"twenty":20,"thirty":30,"forty":40,"fifty":50,
    "sixty":60,"seventy":70,"eighty":80,"ninety":90,
}
_PLACES = sorted(PLACE_ALIASES, key=len, reverse=True)


def _valid_e164(phone: str) -> bool:
    return bool(re.fullmatch(r"\+[1-9]\d{7,14}", phone or ""))


def _deterministic_extract(text: str) -> dict:
    raw = text.lower()
    found = {}
    origin_match = re.search(
        r"\b(?:empty\s+(?:in|at)|in|at|from)\s+([a-z ]+?)(?=,|\s+(?:and|heading|going|to|tomorrow|today|tonight|with|capacity)|$)",
        raw,
    )
    destination_match = re.search(
        r"\b(?:heading\s+to|going\s+to|bound\s+for|to)\s+([a-z ]+?)(?=,|\s+(?:tomorrow|today|tonight|on|with|and|for)|$)",
        raw,
    )
    if origin_match:
        value = origin_match.group(1).strip()
        found["origin"] = next((p for p in _PLACES if value == p or value.startswith(p + " ")), value)
    if destination_match:
        value = destination_match.group(1).strip()
        found["destination"] = next((p for p in _PLACES if value == p or value.startswith(p + " ")), value)
    mentions = []
    for place in _PLACES:
        match = re.search(r"\b" + re.escape(place) + r"\b", raw)
        if match:
            mentions.append((match.start(), place))
    mentions.sort()
    if len(mentions) >= 2:
        found.setdefault("origin", mentions[0][1])
        found.setdefault("destination", mentions[1][1])
    numeric = re.search(r"(\d+(?:\.\d+)?)\s*(?:tonnes?|tons?|t)\b", raw)
    if numeric:
        found["capacity_tonnes"] = float(numeric.group(1))
    else:
        words = re.search(
            r"\b(" + "|".join(_WORD_NUMBERS) + r")(?:[- ](" + "|".join(_WORD_NUMBERS) + r"))?\s+tonnes?\b",
            raw,
        )
        if words:
            found["capacity_tonnes"] = float(
                _WORD_NUMBERS[words.group(1)] + _WORD_NUMBERS.get(words.group(2), 0)
            )
    now = datetime.now(EAT)
    if "day after tomorrow" in raw:
        found["pickup_date"] = (now + timedelta(days=2)).date().isoformat()
    elif "tomorrow" in raw:
        found["pickup_date"] = (now + timedelta(days=1)).date().isoformat()
    elif "today" in raw or "tonight" in raw:
        found["pickup_date"] = now.date().isoformat()
    else:
        iso = re.search(r"\b(20\d{2}-\d{2}-\d{2})\b", raw)
        if iso:
            found["pickup_date"] = iso.group(1)
    return found


async def extract_slots(text: str) -> dict:
    extracted = _deterministic_extract(text)
    if not settings.gemini_api_key:
        return extracted
    prompt = (
        "Extract only explicit truck-load search fields from this caller transcript. "
        "Return JSON with origin, destination, capacity_tonnes, pickup_date (YYYY-MM-DD). "
        "Use null for unknown values. Never infer missing values. Transcript: " + text[:800]
    )
    client = None
    try:
        client = genai.Client(api_key=settings.gemini_api_key)
        response = await asyncio.wait_for(
            client.aio.models.generate_content(
                model=settings.gemini_model,
                contents=prompt,
                config={"response_mime_type": "application/json"},
            ),
            timeout=settings.gemini_extraction_timeout_seconds,
        )
        candidate = json.loads(response.text or "{}")
        if isinstance(candidate, dict):
            for key in ("origin", "destination"):
                value = candidate.get(key)
                if key not in extracted and isinstance(value, str) and normalize_place(value) in PLACE_ALIASES.values():
                    extracted[key] = normalize_place(value)
            capacity = candidate.get("capacity_tonnes")
            if "capacity_tonnes" not in extracted and isinstance(capacity, (int, float)) and 0 < float(capacity) <= 100:
                extracted["capacity_tonnes"] = float(capacity)
            date_value = candidate.get("pickup_date")
            if "pickup_date" not in extracted and isinstance(date_value, str) and re.fullmatch(r"20\d{2}-\d{2}-\d{2}", date_value):
                extracted["pickup_date"] = date_value
    except Exception:
        logger.info("Gemini extraction unavailable or timed out; deterministic extraction used")
    finally:
        if client is not None:
            try:
                await client.aio.aclose()
            except Exception:
                logger.debug("Gemini async client cleanup failed", exc_info=True)
            try:
                client.close()
            except Exception:
                logger.debug("Gemini sync client cleanup failed", exc_info=True)
    return extracted


def _affirmative(text: str) -> bool:
    if re.search(r"\b(no|not|don't|dont|do not|never|can't|cannot)\b", text.lower()):
        return False
    return bool(re.search(r"\b(yes|yeah|correct|book it|book|confirm|take it|reserve it)\b", text.lower()))


def _negative(text: str) -> bool:
    return bool(re.search(r"\b(no|no thanks|decline|not this|don't|dont|do not|another|next one)\b", text.lower()))


def _parse_standalone_capacity(text: str) -> float | None:
    raw = re.sub(r"[.!?,]", "", text.casefold()).strip()
    raw = re.sub(
        r"^(?:my truck can carry|i can carry|capacity is|it carries|about|around)\s+",
        "",
        raw,
    )
    raw = re.sub(r"\s*(?:tonnes?|tons?|t)$", "", raw).strip()
    if re.fullmatch(r"\d{1,3}(?:\.\d{1,2})?", raw):
        value = float(raw)
        return value if 0 < value <= 100 else None
    words = re.fullmatch(
        r"(" + "|".join(_WORD_NUMBERS) + r")(?:[- ](" + "|".join(_WORD_NUMBERS) + r"))?",
        raw,
    )
    if words:
        value = _WORD_NUMBERS[words.group(1)] + _WORD_NUMBERS.get(words.group(2), 0)
        return float(value) if 0 < value <= 100 else None
    return None


def _contextualize_slots(state: SessionState, text: str, extracted: dict) -> dict:
    """Use the active prompt context to interpret short one-field driver replies."""
    slots = dict(extracted)
    raw = text.casefold()
    mentioned = []
    for place in _PLACES:
        match = re.search(r"\b" + re.escape(place) + r"\b", raw)
        if match:
            mentioned.append((match.start(), place))
    unique_places = list(dict.fromkeys(place for _, place in sorted(mentioned)))

    if len(unique_places) == 1:
        place = unique_places[0]
        parsed_origin = slots.get("origin")
        parsed_destination = slots.get("destination")
        if not state.origin and not state.destination:
            if not (
                isinstance(parsed_origin, str) and normalize_place(parsed_origin) in PLACE_ALIASES.values()
            ) and not (
                isinstance(parsed_destination, str) and normalize_place(parsed_destination) in PLACE_ALIASES.values()
            ):
                slots["origin"] = place
        elif state.origin and not state.destination:
            if not (
                isinstance(parsed_destination, str)
                and normalize_place(parsed_destination) in PLACE_ALIASES.values()
            ):
                if not isinstance(parsed_origin, str) or normalize_place(parsed_origin) == place:
                    slots.pop("origin", None)
                    slots["destination"] = place
        elif state.destination and not state.origin:
            if not (
                isinstance(parsed_origin, str)
                and normalize_place(parsed_origin) in PLACE_ALIASES.values()
            ):
                if not isinstance(parsed_destination, str) or normalize_place(parsed_destination) == place:
                    slots.pop("destination", None)
                    slots["origin"] = place

    if not state.capacity_tonnes:
        direct_capacity = _parse_standalone_capacity(text)
        if direct_capacity is not None:
            slots["capacity_tonnes"] = direct_capacity
    return slots


async def _safe_update_call(db: AsyncSession, call_sid: str, **values) -> None:
    """Call telemetry must not turn a committed booking or valid offer into an error."""
    try:
        await update_call(db, call_sid, **values)
    except Exception:
        await db.rollback()
        logger.exception("Call telemetry update failed for call %s", call_sid)


def _missing_question(state: SessionState) -> str:
    if not state.origin:
        return "Where are you empty?"
    if not state.destination:
        return "Where are you heading?"
    if not state.capacity_tonnes:
        return "How many tonnes can your truck carry?"
    if not state.pickup_date:
        return "When can you pick up? Today, tomorrow, or another date?"
    return ""


async def _register_alert(db: AsyncSession, state: SessionState) -> bool:
    if not _valid_e164(state.caller_phone):
        return False
    if await db.get(SmsOptOut, state.caller_phone):
        return False

    identity = (
        LoadAlert.phone == state.caller_phone,
        LoadAlert.origin_key == normalize_place(state.origin or ""),
        LoadAlert.destination_key == normalize_place(state.destination or ""),
        LoadAlert.max_weight_tonnes == Decimal(str(state.capacity_tonnes)),
        LoadAlert.pickup_date == state.pickup_date.date(),
    )
    existing = (await db.execute(
        select(LoadAlert).where(*identity, LoadAlert.active.is_(True))
        .order_by(LoadAlert.created_at.asc()).limit(1)
    )).scalar_one_or_none()
    if existing is None:
        existing = (await db.execute(
            select(LoadAlert).where(*identity, LoadAlert.active.is_(False))
            .order_by(LoadAlert.created_at.asc()).limit(1)
        )).scalar_one_or_none()

    if existing is not None:
        existing.active = True
        existing.expires_at = state.pickup_date + timedelta(days=1)
    else:
        db.add(LoadAlert(
            phone=state.caller_phone,
            origin_key=normalize_place(state.origin or ""),
            destination_key=normalize_place(state.destination or ""),
            max_weight_tonnes=Decimal(str(state.capacity_tonnes)),
            pickup_date=state.pickup_date.date(),
            expires_at=state.pickup_date + timedelta(days=1),
        ))
    db.add(ConsentEvent(
        phone=state.caller_phone,
        purpose="load_alerts",
        action="granted",
        channel="voice",
        wording_version="driver-load-alert-v1",
        wording=(
            "Would you like me to text this number when a matching load is posted? "
            "You may stop SMS at any time by replying STOP."
        ),
        source_ref=state.call_sid,
        metadata_json={
            "origin": state.origin,
            "destination": state.destination,
            "capacity_tonnes": state.capacity_tonnes,
            "pickup_date": state.pickup_date.date().isoformat(),
        },
    ))
    await db.commit()
    state.alert_registered = True
    state.alert_opt_in_pending = False
    return True


async def process_utterance(db: AsyncSession, state: SessionState, text: str) -> str:
    # Do not retain raw caller utterances in Redis or database-backed call sessions.
    if state.selected_load_id:
        if _affirmative(text):
            if not _valid_e164(state.caller_phone):
                return "I cannot complete the booking because this call does not provide a mobile number for the confirmation text. Please call again with caller ID enabled."
            try:
                reservation = await reserve_load(
                    db, state.selected_load_id, state.call_sid, state.caller_phone
                )
            except ReservationSmsConsentError:
                return (
                    "I cannot reserve this load because one participant has opted out of SMS. "
                    "Please contact the dispatcher; the affected recipient must send START before another booking attempt."
                )
            if reservation:
                state.confirmed = True
                await _safe_update_call(
                    db, state.call_sid, origin=state.origin, destination=state.destination,
                    capacity_tonnes=state.capacity_tonnes, pickup_date=state.pickup_date,
                    matched_load_id=state.selected_load_id, outcome="reserved",
                )
                keys = [
                    f"reservation:{reservation.id}:driver",
                    f"reservation:{reservation.id}:shipper",
                ]
                try:
                    queued = (await db.execute(
                        select(SmsLog).where(SmsLog.idempotency_key.in_(keys))
                    )).scalars().all()
                except Exception:
                    await db.rollback()
                    logger.exception(
                        "Reservation %s committed but SMS outbox status could not be read",
                        reservation.id,
                    )
                    return (
                        "Your load is reserved. I could not verify both SMS notification records, "
                        "so please contact the dispatcher before departure."
                    )
                if len(queued) == 2:
                    if any(
                        row.status in {"cancelled", "undelivered", "uncertain", "failed"}
                        for row in queued
                    ):
                        return (
                            "Your load is reserved, but at least one SMS notification is not confirmed. "
                            "Please contact the dispatcher before departure."
                        )
                    return (
                        "Reserved. I have recorded your booking and queued a text to you and the shipper. "
                        "Keep the load details, and contact the dispatcher if the texts do not arrive shortly."
                    )
                return (
                    "Your load is reserved, but I could not verify both message records. "
                    "Please contact the dispatcher before setting off."
                )
            state.offered_load_ids.append(state.selected_load_id)
            state.selected_load_id = None
            return await _find_and_offer(
                db, state, "That load has just been taken. Let me check the next available load."
            )
        if _negative(text):
            state.offered_load_ids.append(state.selected_load_id)
            state.selected_load_id = None
            return await _find_and_offer(db, state, "No problem. Let me check another load.")
        return "Would you like me to reserve that load? Please say yes to book it or no to hear another option."

    if state.alert_opt_in_pending:
        if _affirmative(text):
            await lock_sms_phone(db, state.caller_phone)
            if await db.get(SmsOptOut, state.caller_phone):
                state.alert_opt_in_pending = False
                return (
                    "This number is opted out of SMS. Please text START to Njira first, "
                    "then call again to request matching-load alerts."
                )
            registered = await _register_alert(db, state)
            if registered:
                return (
                    "Done. I will send a text to the number ending in "
                    + state.caller_phone[-4:] + " when a matching load is posted."
                )
            state.alert_opt_in_pending = False
            return "I cannot register a text alert because caller ID is unavailable. You can call Njira again to check for a load."
        if _negative(text):
            state.alert_opt_in_pending = False
            return "No problem. I will not send you a load alert. You can call Njira again whenever you are ready."
        return (
            "Would you like me to text the number ending in " + state.caller_phone[-4:]
            + " when a matching load is posted? Please say yes or no."
        )

    slots = _contextualize_slots(state, text, await extract_slots(text))
    for key in ("origin", "destination"):
        value = slots.get(key)
        if isinstance(value, str) and normalize_place(value) in PLACE_ALIASES.values():
            setattr(state, key, normalize_place(value))
    capacity = slots.get("capacity_tonnes")
    if isinstance(capacity, (float, int)) and 0 < float(capacity) <= 100:
        state.capacity_tonnes = float(capacity)
    date_value = slots.get("pickup_date")
    if isinstance(date_value, str):
        try:
            parsed = datetime.strptime(date_value, "%Y-%m-%d").replace(tzinfo=EAT)
            if parsed.date() >= datetime.now(EAT).date():
                state.pickup_date = parsed
        except ValueError:
            pass
    question = _missing_question(state)
    if question:
        return question
    if normalize_place(state.origin or "") == normalize_place(state.destination or ""):
        state.destination = None
        return "Your starting town and destination cannot be the same. Where are you heading?"
    return await _find_and_offer(db, state)


async def _find_and_offer(db: AsyncSession, state: SessionState, preface: str = "") -> str:
    load = await find_best_load(
        db, state.origin or "", state.destination or "",
        state.capacity_tonnes or 0, state.pickup_date or datetime.now(EAT),
        state.offered_load_ids,
    )
    if not load:
        await _safe_update_call(
            db, state.call_sid, origin=state.origin, destination=state.destination,
            capacity_tonnes=state.capacity_tonnes, pickup_date=state.pickup_date,
            outcome="no_match",
        )
        prefix = (preface + " ") if preface else ""
        if state.alert_registered:
            return prefix + "There is no open load for that search yet. Your number is already registered for a matching-load text."
        if not _valid_e164(state.caller_phone):
            return prefix + "I could not find an open load for that route and date. Caller ID is unavailable, so I cannot send a text alert."
        state.alert_opt_in_pending = True
        return prefix + (
            "I could not find an open load for that route and date. Would you like me to text the number ending in "
            + state.caller_phone[-4:] + " if a matching load is posted? Please say yes or no."
        )
    state.selected_load_id = load.id
    state.offered_load_ids.append(load.id)
    await _safe_update_call(
        db, state.call_sid, origin=state.origin, destination=state.destination,
        capacity_tonnes=state.capacity_tonnes, pickup_date=state.pickup_date,
        matched_load_id=load.id, outcome="matched",
    )
    amount = f"{load.price:,.0f} {load.currency}"
    pickup = as_utc(load.pickup_date).astimezone(EAT).strftime("%d %B at %H:%M EAT")
    return (preface + " " if preface else "") + (
        f"I found one load: {load.weight_tonnes} tonnes of {load.cargo}, from {load.origin} to {load.destination}, "
        f"pickup {pickup}, for {amount}. The shipper is {load.shipper_name or 'the listed shipper'}. "
        "Would you like me to reserve it? Say book it or no for another load."
    )
