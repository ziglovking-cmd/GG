"""amoCRM: когда создавать и обновлять сделку из воронки бота.

Сеть на запись не вызывается, пока AMOCRM_SYNC не включён (по умолчанию выкл).
Ключи могут лежать в .env для просмотра/отладки — без AMOCRM_SYNC=1 сделок не будет.
Ключи сюда не вшиваются. Поле «Telegram уведомление» не используется:
гость ищется по телефону или Telegram id контакта.
"""

from __future__ import annotations

import json
import logging
import os
import re
import urllib.error
import urllib.request
from typing import Any, Callable

logger = logging.getLogger("home24.amocrm")

# dates_guests — даты и гости уже есть: создать сделку или обновить поля.
# option_pick — гость выбрал вариант: дописать квартиру.
# handoff — менеджер забирает чат: примечание, сделку не плодим заново если она есть.
EVENTS = ("dates_guests", "option_pick", "handoff")


def base_url() -> str:
    return (os.getenv("AMOCRM_BASE_URL") or "").strip().rstrip("/")


def token() -> str:
    return (os.getenv("AMOCRM_TOKEN") or "").strip()


def sync_enabled() -> bool:
    """Запись в воронку только при явном AMOCRM_SYNC=1."""
    return (os.getenv("AMOCRM_SYNC") or "").strip().lower() in ("1", "true", "yes", "on")


def configured() -> bool:
    """Есть ключи (можно читать API). Для записи ещё нужен sync_enabled()."""
    return bool(base_url() and token())


def writes_enabled() -> bool:
    return configured() and sync_enabled()


def plan_action(event: str, *, has_lead: bool) -> str:
    """create | update | note | skip."""
    if event not in EVENTS:
        return "skip"
    if event == "handoff":
        return "note" if has_lead else "create"
    return "update" if has_lead else "create"


def _field_id(env_name: str) -> int | None:
    raw = (os.getenv(env_name) or "").strip()
    if not raw.isdigit():
        return None
    return int(raw)


def _guests_value(raw: str) -> str:
    """Для numeric-поля: «3» / «1-2» → первая цифра."""
    t = (raw or "").strip()
    m = re.search(r"(\d+)", t)
    return m.group(1) if m else t[:32]


def lead_custom_fields(guest: dict[str, Any]) -> list[dict[str, Any]]:
    """Только поля, для которых задан id в окружении. Пустые значения не шлём."""
    mapping = (
        ("AMOCRM_FIELD_DATES", "dates"),
        ("AMOCRM_FIELD_GUESTS", "guests"),
        ("AMOCRM_FIELD_DISTRICT", "district"),
        ("AMOCRM_FIELD_OPTION", "option"),
    )
    fields: list[dict[str, Any]] = []
    for env_name, key in mapping:
        fid = _field_id(env_name)
        value = str(guest.get(key) or "").strip()
        if fid is None or not value:
            continue
        if key == "guests":
            value = _guests_value(value)
        fields.append({"field_id": fid, "values": [{"value": value[:500]}]})
    # свободный текст (даты фразой + район), если date_time-поля не подходят
    comment_id = _field_id("AMOCRM_FIELD_COMMENT")
    if comment_id is not None:
        bits: list[str] = []
        for key, label in (
            ("dates", "даты"),
            ("district", "район"),
            ("option", "вариант"),
            ("pets", "питомцы"),
        ):
            value = str(guest.get(key) or "").strip()
            if value:
                bits.append(f"{label}: {value}")
        extra = str(guest.get("comment") or "").strip()
        if extra:
            bits.append(extra)
        if bits:
            fields.append(
                {"field_id": comment_id, "values": [{"value": "; ".join(bits)[:500]}]}
            )
    return fields


def contact_payload(guest: dict[str, Any]) -> dict[str, Any]:
    name = str(guest.get("name") or "").strip() or "Гость Telegram"
    payload: dict[str, Any] = {"name": name[:255]}
    phone = str(guest.get("phone") or "").strip()
    if phone:
        payload["custom_fields_values"] = [
            {"field_code": "PHONE", "values": [{"value": phone, "enum_code": "WORK"}]}
        ]
    tg = str(guest.get("telegram_id") or "").strip()
    fid = _field_id("AMOCRM_FIELD_TELEGRAM")
    if tg and fid is not None:
        payload.setdefault("custom_fields_values", []).append(
            {"field_id": fid, "values": [{"value": tg}]}
        )
    return payload


def lead_payload(guest: dict[str, Any], *, lead_id: int | None = None) -> dict[str, Any]:
    name = str(guest.get("name") or "").strip() or "Гость Home24"
    body: dict[str, Any] = {"name": f"Home24 · {name}"[:255]}
    if lead_id:
        body["id"] = int(lead_id)
    pipeline = (os.getenv("AMOCRM_PIPELINE_ID") or "").strip()
    if pipeline.isdigit() and not lead_id:
        body["pipeline_id"] = int(pipeline)
    fields = lead_custom_fields(guest)
    if fields:
        body["custom_fields_values"] = fields
    return body


def note_text(guest: dict[str, Any]) -> str:
    bits = ["Бот передал диалог менеджеру."]
    for key, label in (
        ("dates", "Даты"),
        ("guests", "Гости"),
        ("district", "Район"),
        ("option", "Вариант"),
        ("pets", "Питомцы"),
    ):
        value = str(guest.get(key) or "").strip()
        if value:
            bits.append(f"{label}: {value}")
    return "\n".join(bits)


def guest_from_session(sess: dict[str, Any], *, chat_id: str = "") -> dict[str, Any]:
    ctx = sess.get("context") if isinstance(sess.get("context"), dict) else {}
    offers = ctx.get("offers") or []
    option = str(sess.get("favorite") or "").strip()
    if not option and offers:
        option = str(offers[0] or "").strip()
    return {
        "name": str(sess.get("name") or "").strip(),
        "phone": str(sess.get("phone") or "").strip(),
        "telegram_id": str(chat_id or sess.get("chat_id") or "").strip(),
        "dates": str(sess.get("dates") or "").strip(),
        "guests": str(sess.get("guests") or "").strip(),
        "district": str(sess.get("district") or "").strip(),
        "option": option,
        "pets": str(ctx.get("pets") or "").strip(),
    }


def detect_event(
    sess: dict[str, Any],
    *,
    prev: dict[str, Any] | None = None,
    escalate: bool = False,
) -> str | None:
    """Какое событие amo сейчас уместно (или None)."""
    if escalate or sess.get("handed_off") or str(sess.get("step") or "") == "handed_off":
        return "handoff"
    dates = str(sess.get("dates") or "").strip()
    guests = str(sess.get("guests") or "").strip()
    favorite = str(sess.get("favorite") or "").strip()
    prev = prev or {}
    if favorite and favorite != str(prev.get("favorite") or "").strip():
        return "option_pick"
    if dates and guests and dates != "ещё не определились":
        if (
            not prev
            or str(prev.get("dates") or "") != dates
            or str(prev.get("guests") or "") != guests
            or str(prev.get("district") or "") != str(sess.get("district") or "")
        ):
            return "dates_guests"
        if not (isinstance(sess.get("context"), dict) and sess["context"].get("amo_lead_id")):
            return "dates_guests"
    return None


Transport = Callable[[str, str, Any | None], dict[str, Any]]


def _http_transport(method: str, path: str, body: Any | None) -> dict[str, Any]:
    url = base_url() + path
    data = None if body is None else json.dumps(body).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        method=method,
        headers={
            "Authorization": f"Bearer {token()}",
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:300]
        return {"ok": False, "status": exc.code, "detail": detail}


def _first_lead_id(result: dict[str, Any]) -> int | None:
    leads = ((result or {}).get("_embedded") or {}).get("leads") or []
    if leads and isinstance(leads[0], dict) and leads[0].get("id"):
        try:
            return int(leads[0]["id"])
        except Exception:
            return None
    if isinstance(result, dict) and result.get("id"):
        try:
            return int(result["id"])
        except Exception:
            return None
    return None


def sync_event(
    event: str,
    guest: dict[str, Any],
    *,
    has_lead: bool = False,
    lead_id: int | None = None,
    transport: Transport | None = None,
) -> dict[str, Any]:
    """Собрать действие. Без токена / без AMOCRM_SYNC сеть на запись не трогаем."""
    if not configured():
        return {"ok": False, "skipped": True, "reason": "not_configured", "event": event}
    if not sync_enabled():
        return {"ok": False, "skipped": True, "reason": "sync_disabled", "event": event}
    action = plan_action(event, has_lead=has_lead or bool(lead_id))
    if action == "skip":
        return {"ok": False, "skipped": True, "reason": "unknown_event", "event": event}
    call = transport or _http_transport
    if action == "note":
        note = {"note_type": "common", "params": {"text": note_text(guest)}}
        if lead_id:
            result = call("POST", f"/api/v4/leads/{int(lead_id)}/notes", [note])
        else:
            result = call("POST", "/api/v4/leads/notes", [note])
        return {
            "ok": not (isinstance(result, dict) and result.get("ok") is False),
            "action": action,
            "event": event,
            "lead_id": lead_id,
            "result": result,
        }
    payload = lead_payload(guest, lead_id=lead_id if action == "update" else None)
    if action == "create":
        result = call("POST", "/api/v4/leads", [payload])
    else:
        result = call("PATCH", "/api/v4/leads", [payload])
    new_id = _first_lead_id(result) or lead_id
    ok = not (isinstance(result, dict) and result.get("ok") is False)
    return {
        "ok": ok,
        "action": action,
        "event": event,
        "lead_id": new_id,
        "result": result,
    }


def maybe_sync(event: str, guest: dict[str, Any], **kwargs: Any) -> dict[str, Any]:
    """Безопасная обёртка: ошибка amo не должна ронять ответ гостю."""
    try:
        return sync_event(event, guest, **kwargs)
    except Exception:
        logger.exception("amo sync failed event=%s", event)
        return {"ok": False, "skipped": True, "reason": "error", "event": event}


def sync_session(
    sess: dict[str, Any],
    *,
    chat_id: str,
    prev: dict[str, Any] | None = None,
    escalate: bool = False,
) -> dict[str, Any]:
    """Определить событие и синкнуть; вернуть ctx-patch с amo_lead_id при успехе."""
    if not writes_enabled():
        return {}
    event = detect_event(sess, prev=prev, escalate=escalate)
    if not event:
        return {}
    ctx = dict(sess.get("context") or {}) if isinstance(sess.get("context"), dict) else {}
    lead_id_raw = ctx.get("amo_lead_id")
    lead_id = int(lead_id_raw) if str(lead_id_raw or "").isdigit() else None
    guest = guest_from_session(sess, chat_id=chat_id)
    out = maybe_sync(event, guest, has_lead=bool(lead_id), lead_id=lead_id)
    patch: dict[str, Any] = {}
    new_id = out.get("lead_id")
    if out.get("ok") and new_id:
        ctx["amo_lead_id"] = int(new_id)
        ctx["amo_last_event"] = event
        patch["context"] = ctx
        logger.info("amo %s lead=%s chat=%s", event, new_id, chat_id)
    elif out.get("skipped"):
        logger.debug("amo skip %s reason=%s", event, out.get("reason"))
    else:
        logger.warning("amo fail %s chat=%s detail=%s", event, chat_id, str(out.get("result"))[:160])
    return patch
