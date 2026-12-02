# -*- coding: utf-8 -*-
"""Кому по умолчанию не слать outreach из очереди/панели.

Админ @BDOXA в массовую очередь не попадает — разовый тест владельцу
шлётся отдельно (явная команда), не через /send go по всему списку.
Ию из запрета не держим: её можно назначать на админа и слать по запросу.
"""
from __future__ import annotations

import os
import re

# юзернеймы без @, lower — массовая очередь
NEVER_USERNAMES = frozenset({"bdoxa"})
NEVER_CHAT_IDS = frozenset({"2032620613"})


def normalize_phone_or_user(raw: str) -> str:
    return (raw or "").strip().lower()


def is_outreach_forbidden(
    *,
    phone: str = "",
    chat_id: str = "",
    telegram_user_id: str = "",
    username: str = "",
) -> str:
    """Пустая строка — можно; иначе причина пропуска.

    OUTREACH_ALLOW_ADMIN=1 — разрешить @BDOXA в очереди (тест «как робит»).
    """
    allow_admin = os.getenv("OUTREACH_ALLOW_ADMIN", "").strip().lower() in (
        "1",
        "true",
        "yes",
        "on",
    )
    phone_l = normalize_phone_or_user(phone)
    uname = normalize_phone_or_user(username).lstrip("@")
    if phone_l.startswith("@"):
        uname = uname or phone_l[1:]
    elif phone_l in NEVER_USERNAMES:
        uname = phone_l
    hits_admin = False
    for cid in (str(chat_id or "").strip(), str(telegram_user_id or "").strip()):
        if cid and cid in NEVER_CHAT_IDS:
            hits_admin = True
    if uname and uname in NEVER_USERNAMES:
        hits_admin = True
    if phone_l in {f"@{u}" for u in NEVER_USERNAMES}:
        hits_admin = True
    digits = re.sub(r"\D", "", phone_l)
    if digits and digits in NEVER_CHAT_IDS:
        hits_admin = True
    if hits_admin and not allow_admin:
        return "админ — не в массовой рассылке (тест: OUTREACH_ALLOW_ADMIN=1)"
    return ""
