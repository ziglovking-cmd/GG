"""Аудит теневого бана / ограничений аккаунтов и каналов.

Только диагностика: @SpamBot, флаги User/Channel, ResolveUsername и поиск.
Никаких обходов ограничений Telegram.
"""
from __future__ import annotations

import asyncio
import json
import time
from typing import Any, Dict, List, Optional, Tuple

from telethon.errors import (
    ChannelPrivateError,
    FloodWaitError,
    UsernameInvalidError,
    UsernameNotOccupiedError,
    UserDeactivatedBanError,
)
from telethon.tl.functions.channels import GetFullChannelRequest
from telethon.tl.functions.contacts import ResolveUsernameRequest, SearchRequest
from telethon.tl.functions.users import GetFullUserRequest
from telethon.tl.types import Channel, ChatForbidden, User

from app import accounts, db


SHADOWBAN_ACCOUNT_STATUSES = (
    "clean",
    "limited",
    "restricted",
    "shadowban",
    "banned",
    "unknown",
    "error",
)

SHADOWBAN_CHAT_STATUSES = (
    "clean",
    "restricted",
    "shadowban",
    "private",
    "unknown",
    "error",
    "no_username",
)


def _severity(status: str) -> int:
    order = {
        "clean": 0,
        "no_username": 1,
        "unknown": 2,
        "limited": 3,
        "restricted": 4,
        "private": 4,
        "shadowban": 5,
        "banned": 6,
        "error": 2,
    }
    return order.get(status, 2)


def _worst(statuses: List[Tuple[str, str]]) -> Tuple[str, str]:
    if not statuses:
        return "unknown", "Нет сигналов"
    best = max(statuses, key=lambda item: _severity(item[0]))
    return best


def _signals_json(signals: Any) -> str:
    try:
        return json.dumps(signals or [], ensure_ascii=False)[:4000]
    except Exception:
        return "[]"


def _store_account(account_id: int, payload: Dict[str, Any]) -> None:
    db.ex(
        """
        UPDATE accounts
        SET shadowban_status=?, shadowban_detail=?, shadowban_checked_at=?,
            shadowban_signals=?
        WHERE id=?
        """,
        (
            str(payload.get("status") or "unknown"),
            str(payload.get("detail") or "")[:400],
            int(time.time()),
            _signals_json(payload.get("signals")),
            int(account_id),
        ),
    )


def _store_chat(chat_id: int, payload: Dict[str, Any]) -> None:
    db.ex(
        """
        UPDATE chats
        SET shadowban_status=?, shadowban_detail=?, shadowban_checked_at=?,
            shadowban_signals=?
        WHERE id=?
        """,
        (
            str(payload.get("status") or "unknown"),
            str(payload.get("detail") or "")[:400],
            int(time.time()),
            _signals_json(payload.get("signals")),
            int(chat_id),
        ),
    )

def _pick_checker_account(exclude_id: Optional[int] = None) -> Optional[Dict[str, Any]]:
    rows = db.rows_to_dicts(
        db.q(
            """
            SELECT * FROM accounts
            WHERE status='authorized'
            ORDER BY can_invite DESC, id ASC
            """
        )
    )
    for row in rows:
        if exclude_id is not None and int(row["id"]) == int(exclude_id):
            continue
        return row
    return None


async def _user_flags(client, account: Dict[str, Any]) -> Tuple[str, str, Dict[str, Any]]:
    me = await client.get_me()
    signal: Dict[str, Any] = {
        "check": "user_flags",
        "user_id": int(me.id),
        "username": me.username,
        "restricted": bool(getattr(me, "restricted", False)),
        "scam": bool(getattr(me, "scam", False)),
        "fake": bool(getattr(me, "fake", False)),
        "deleted": bool(getattr(me, "deleted", False)),
    }
    try:
        full = await client(GetFullUserRequest(me))
        reason = getattr(getattr(full, "full_user", None), "restriction_reason", None) or []
        texts = []
        for item in reason:
            text = getattr(item, "text", None) or str(item)
            if text:
                texts.append(str(text)[:120])
        signal["restriction_reason"] = texts
        if texts:
            return "restricted", "Ограничение аккаунта: " + "; ".join(texts[:2]), signal
    except Exception as exc:
        signal["full_user_error"] = str(exc)[:160]

    if signal["deleted"]:
        return "banned", "Аккаунт удалён / деактивирован", signal
    if signal["restricted"]:
        return "restricted", "Флаг restricted у пользователя", signal
    if signal["scam"] or signal["fake"]:
        return "restricted", "Флаг scam/fake у аккаунта", signal
    return "clean", "Флаги пользователя чистые", signal


async def _username_cross_check(
    target_username: str,
    checker_account_id: int,
    target_user_id: Optional[int],
) -> Tuple[str, str, Dict[str, Any]]:
    signal: Dict[str, Any] = {
        "check": "username_resolve",
        "username": target_username,
        "checker_account_id": checker_account_id,
    }
    client = await accounts.get_client(checker_account_id)
    try:
        resolved = await client(ResolveUsernameRequest(target_username))
        peer = getattr(resolved, "peer", None)
        users = list(getattr(resolved, "users", []) or [])
        matched = None
        for user in users:
            if isinstance(user, User) and (
                (target_user_id and int(user.id) == int(target_user_id))
                or (user.username or "").lower() == target_username.lower()
            ):
                matched = user
                break
        signal["resolved"] = bool(matched or peer)
        signal["resolved_user_id"] = int(matched.id) if matched else None
        if not matched and not peer:
            return (
                "shadowban",
                "ResolveUsername не вернул пользователя — вероятный теневой бан @username",
                signal,
            )
        return "clean", "username резолвится с другого аккаунта", signal
    except UsernameNotOccupiedError:
        signal["error"] = "UsernameNotOccupiedError"
        return (
            "shadowban",
            "Telegram: username не занят при резолве с другого аккаунта — теневой бан/сброс",
            signal,
        )
    except UsernameInvalidError:
        signal["error"] = "UsernameInvalidError"
        return "unknown", "Некорректный username для проверки", signal
    except FloodWaitError as exc:
        signal["error"] = "FloodWait %s" % getattr(exc, "seconds", "?")
        return "unknown", "FloodWait на ResolveUsername", signal
    except Exception as exc:
        signal["error"] = str(exc)[:160]
        return "unknown", "Ошибка ResolveUsername: %s" % str(exc)[:120], signal


async def check_account_shadowban(
    account_id: int,
    *,
    include_spambot: bool = True,
) -> Dict[str, Any]:
    account = db.row_to_dict(db.q1("SELECT * FROM accounts WHERE id=?", (account_id,)))
    if not account:
        raise accounts.AuthError("Аккаунт не найден")

    signals: List[Dict[str, Any]] = []
    statuses: List[Tuple[str, str]] = []

    try:
        client = await accounts.get_client(account_id)
        if not await client.is_user_authorized():
            payload = {
                "status": "error",
                "detail": "Сессия не авторизована",
                "signals": [{"check": "auth", "ok": False}],
                "account_id": account_id,
            }
            _store_account(account_id, payload)
            return payload

        status, detail, signal = await _user_flags(client, account)
        signals.append(signal)
        statuses.append((status, detail))

        username = (signal.get("username") or account.get("tg_username") or "").strip().lstrip("@")
        checker = _pick_checker_account(exclude_id=account_id)
        if username and checker:
            st, det, sig = await _username_cross_check(
                username,
                int(checker["id"]),
                signal.get("user_id") or account.get("tg_user_id"),
            )
            signals.append(sig)
            statuses.append((st, det))
        elif username:
            signals.append({"check": "username_resolve", "skipped": "no_second_account"})
            statuses.append(
                ("unknown", "Нет второго авторизованного аккаунта для проверки username")
            )
        else:
            signals.append({"check": "username_resolve", "skipped": "no_username"})
            statuses.append(
                ("unknown", "Нет @username — полный cross-check теневого бана недоступен")
            )
    except UserDeactivatedBanError as exc:
        payload = {
            "status": "banned",
            "detail": "Аккаунт забанен Telegram: %s" % str(exc)[:120],
            "signals": [{"check": "auth", "banned": True}],
            "account_id": account_id,
        }
        accounts.set_status(account_id, "banned", str(exc)[:200])
        _store_account(account_id, payload)
        return payload
    except Exception as exc:
        payload = {
            "status": "error",
            "detail": str(exc)[:200],
            "signals": signals + [{"check": "exception", "error": str(exc)[:160]}],
            "account_id": account_id,
        }
        _store_account(account_id, payload)
        return payload

    if include_spambot:
        try:
            spam = await accounts.check_spambot(account_id)
            signals.append({"check": "spambot", **spam})
            spam_status = str(spam.get("status") or "unknown")
            if spam_status == "clean":
                statuses.append(("clean", "SpamBot: ограничений нет"))
            elif spam_status == "limited":
                statuses.append(("limited", "SpamBot: спамблок / лимит"))
            else:
                statuses.append(
                    ("unknown", "SpamBot: %s" % (spam.get("detail") or spam_status))
                )
        except Exception as exc:
            signals.append({"check": "spambot", "error": str(exc)[:160]})
            statuses.append(("unknown", "SpamBot недоступен: %s" % str(exc)[:100]))

    status, detail = _worst(statuses)
    payload = {
        "status": status,
        "detail": detail,
        "signals": signals,
        "account_id": account_id,
    }
    _store_account(account_id, payload)
    db.log(
        "Проверка теневого бана аккаунта: %s — %s" % (status, detail),
        level="warn" if _severity(status) >= 3 else "info",
        scope="accounts",
        account_id=account_id,
    )
    return payload


async def check_working_accounts_shadowban(
    *,
    include_spambot: bool = True,
) -> Dict[str, Any]:
    rows = db.rows_to_dicts(
        db.q(
            """
            SELECT id FROM accounts
            WHERE status='authorized' AND can_invite=1
            ORDER BY id
            """
        )
    )
    results = []
    for row in rows:
        item = await check_account_shadowban(
            int(row["id"]), include_spambot=include_spambot
        )
        results.append(item)
        await asyncio.sleep(1.5)
    summary = {
        "total": len(results),
        "clean": sum(1 for r in results if r.get("status") == "clean"),
        "limited": sum(1 for r in results if r.get("status") == "limited"),
        "restricted": sum(1 for r in results if r.get("status") == "restricted"),
        "shadowban": sum(1 for r in results if r.get("status") == "shadowban"),
        "other": sum(
            1
            for r in results
            if r.get("status") not in {"clean", "limited", "restricted", "shadowban"}
        ),
        "items": results,
    }
    return summary


async def _channel_flags(client, entity) -> Tuple[str, str, Dict[str, Any]]:
    signal: Dict[str, Any] = {
        "check": "channel_flags",
        "id": int(getattr(entity, "id", 0) or 0),
        "username": getattr(entity, "username", None),
        "title": getattr(entity, "title", None),
        "restricted": bool(getattr(entity, "restricted", False)),
        "scam": bool(getattr(entity, "scam", False)),
        "fake": bool(getattr(entity, "fake", False)),
        "megagroup": bool(getattr(entity, "megagroup", False)),
        "broadcast": bool(getattr(entity, "broadcast", False)),
    }
    if isinstance(entity, ChatForbidden):
        return "private", "Чат недоступен (ChatForbidden)", signal
    try:
        full = await client(GetFullChannelRequest(entity))
        full_chat = getattr(full, "full_chat", None)
        reasons = getattr(full_chat, "restriction_reason", None) or []
        texts = []
        for item in reasons:
            text = getattr(item, "text", None) or str(item)
            if text:
                texts.append(str(text)[:120])
        signal["restriction_reason"] = texts
        signal["participants_count"] = getattr(full_chat, "participants_count", None)
        if texts:
            return "restricted", "Ограничение канала: " + "; ".join(texts[:2]), signal
    except ChannelPrivateError:
        return "private", "Канал приватный / нет доступа", signal
    except Exception as exc:
        signal["full_channel_error"] = str(exc)[:160]

    if signal["restricted"]:
        return "restricted", "Флаг restricted у канала", signal
    if signal["scam"] or signal["fake"]:
        return "restricted", "Флаг scam/fake у канала", signal
    return "clean", "Флаги канала чистые", signal


async def _channel_username_visibility(
    client,
    username: str,
    expected_id: Optional[int],
) -> Tuple[str, str, Dict[str, Any]]:
    signal: Dict[str, Any] = {"check": "channel_resolve", "username": username}
    try:
        resolved = await client(ResolveUsernameRequest(username))
        chats = list(getattr(resolved, "chats", []) or [])
        matched = None
        for chat in chats:
            if isinstance(chat, Channel) and (
                (expected_id and int(chat.id) == int(expected_id))
                or (chat.username or "").lower() == username.lower()
            ):
                matched = chat
                break
        signal["resolved"] = bool(matched)
        signal["resolved_id"] = int(matched.id) if matched else None
        if not matched:
            return (
                "shadowban",
                "Публичный @username канала не резолвится — вероятный теневой бан",
                signal,
            )
    except UsernameNotOccupiedError:
        signal["error"] = "UsernameNotOccupiedError"
        return (
            "shadowban",
            "Telegram считает @username канала незанятым — теневой бан/снятие username",
            signal,
        )
    except ChannelPrivateError:
        signal["error"] = "ChannelPrivateError"
        return "private", "ResolveUsername: канал приватный", signal
    except FloodWaitError as exc:
        signal["error"] = "FloodWait %s" % getattr(exc, "seconds", "?")
        return "unknown", "FloodWait на проверке канала", signal
    except Exception as exc:
        signal["error"] = str(exc)[:160]
        return "unknown", "Ошибка ResolveUsername канала: %s" % str(exc)[:120], signal

    # Доп. сигнал: глобальный поиск по username.
    try:
        found = await client(SearchRequest(q=username, limit=10))
        hit = False
        for chat in list(getattr(found, "chats", []) or []):
            if isinstance(chat, Channel) and (
                (expected_id and int(chat.id) == int(expected_id))
                or (chat.username or "").lower() == username.lower()
            ):
                hit = True
                break
        signal["search_hit"] = hit
        if not hit:
            return (
                "shadowban",
                "Канал не находится в глобальном поиске по @username — теневой бан",
                signal,
            )
    except Exception as exc:
        signal["search_error"] = str(exc)[:160]

    return "clean", "Канал виден по username и в поиске", signal


async def check_chat_shadowban(
    chat_id: int,
    *,
    account_id: Optional[int] = None,
) -> Dict[str, Any]:
    chat = db.row_to_dict(db.q1("SELECT * FROM chats WHERE id=?", (chat_id,)))
    if not chat:
        raise accounts.AuthError("Чат не найден в базе")

    checker = None
    if account_id:
        checker = db.row_to_dict(
            db.q1("SELECT * FROM accounts WHERE id=?", (account_id,))
        )
    if not checker:
        checker = _pick_checker_account()
    if not checker:
        raise accounts.AuthError("Нет авторизованного аккаунта для проверки канала")

    signals: List[Dict[str, Any]] = []
    statuses: List[Tuple[str, str]] = []
    client = await accounts.get_client(int(checker["id"]))

    username = (chat.get("username") or "").strip().lstrip("@")
    ref = ("@" + username) if username else chat_id
    try:
        entity = await client.get_entity(ref)
        st, det, sig = await _channel_flags(client, entity)
        signals.append(sig)
        statuses.append((st, det))
        entity_id = int(getattr(entity, "id", chat_id) or chat_id)
    except ChannelPrivateError:
        payload = {
            "status": "private",
            "detail": "Нет доступа к каналу с проверочного аккаунта",
            "signals": [{"check": "get_entity", "error": "ChannelPrivateError"}],
            "chat_id": chat_id,
            "checker_account_id": int(checker["id"]),
        }
        _store_chat(chat_id, payload)
        return payload
    except Exception as exc:
        payload = {
            "status": "error",
            "detail": str(exc)[:200],
            "signals": [{"check": "get_entity", "error": str(exc)[:160]}],
            "chat_id": chat_id,
            "checker_account_id": int(checker["id"]),
        }
        _store_chat(chat_id, payload)
        return payload

    if username:
        st, det, sig = await _channel_username_visibility(client, username, entity_id)
        signals.append(sig)
        statuses.append((st, det))
    else:
        signals.append({"check": "channel_resolve", "skipped": "no_username"})
        statuses.append(
            (
                "no_username",
                "У чата нет @username — проверка теневого бана по поиску недоступна",
            )
        )

    status, detail = _worst(statuses)
    payload = {
        "status": status,
        "detail": detail,
        "signals": signals,
        "chat_id": chat_id,
        "checker_account_id": int(checker["id"]),
    }
    _store_chat(chat_id, payload)
    db.log(
        "Проверка теневого бана чата %s: %s — %s" % (chat_id, status, detail),
        level="warn" if _severity(status) >= 3 else "info",
        scope="parse",
    )
    return payload


async def check_all_chats_shadowban(
    *,
    account_id: Optional[int] = None,
) -> Dict[str, Any]:
    rows = db.rows_to_dicts(db.q("SELECT id FROM chats ORDER BY id"))
    results = []
    for row in rows:
        item = await check_chat_shadowban(int(row["id"]), account_id=account_id)
        results.append(item)
        await asyncio.sleep(1.5)
    return {
        "total": len(results),
        "clean": sum(1 for r in results if r.get("status") == "clean"),
        "shadowban": sum(1 for r in results if r.get("status") == "shadowban"),
        "restricted": sum(1 for r in results if r.get("status") == "restricted"),
        "other": sum(
            1
            for r in results
            if r.get("status") not in {"clean", "shadowban", "restricted"}
        ),
        "items": results,
    }
