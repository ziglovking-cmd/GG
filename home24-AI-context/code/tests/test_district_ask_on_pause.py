# -*- coding: utf-8 -*-
"""Вопрос про районы на паузе — список, не «надумаете пишите»."""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.pop("HOME24_FORCE_SCRIPT", None)

from bot.engine import is_deferral, is_refusal, guest_wants_pause


def test_poka_ne_nuzhno_podumaem_is_deferral() -> None:
    for t in (
        "Пока не нужно,подумаем",
        "Пока не нужно, подумаем",
        "пока не нужно подумаем",
        "Квартиру пока не надо,подумаем если что напишем",
    ):
        assert is_deferral(t), t
        assert guest_wants_pause(t), t
    # жёсткий отказ без «подумаем» — не пауза-deferral
    assert not is_deferral("квартира не нужна")
    assert is_refusal("квартира не нужна")


def test_funnel_after_pause_accepts_guests() -> None:
    """После soft-close: даты+район → гости; «2» не «надумаете пишите»."""
    os.environ["SMART_AI_ONLY"] = "1"
    try:
        from bot.smart import _craft_early_raw

        paused = {
            "step": "done",
            "name": "Ия",
            "dates": "",
            "guests": "",
            "district": "",
            "context": {
                "funnel_paused": True,
                "outreach": True,
                "offer": "bonus",
                "greeted": True,
                "offer_open": False,
            },
        }
        got = _craft_early_raw(
            paused,
            "Пришлите квартиру с 23 по 25 декабря в коммунарке",
            [],
        )
        assert got is not None
        msgs, _b, state, _e = got
        assert "сколько вас" in "\n".join(msgs).lower()
        assert (state.get("context") or {}).get("funnel_paused") is False
        assert state.get("step") == "await_guests"
        assert state.get("dates")
        assert state.get("district")

        got2 = _craft_early_raw(state, "2", [{"role": "bot", "text": msgs[0]}])
        assert got2 is not None
        msgs2, _b2, state2, _e2 = got2
        blob = "\n".join(msgs2).lower()
        assert "надумаете" not in blob
        assert (state2.get("context") or {}).get("funnel_paused") is False
        assert str(state2.get("guests") or "") in ("2", "2 взрослых")
        # дальше район уже есть — ждём календарь / returning, не soft-close
        assert "pause-hold" not in ((state2.get("context") or {}).get("reply_path") or "")
    finally:
        os.environ.pop("SMART_AI_ONLY", None)


def test_deferral_not_chased_with_dates_followup() -> None:
    from bot.reply_guard import collapse_repeat_asks, is_closing

    wait = "Хорошо, ждём вашего ответа."
    assert is_closing(wait)
    prev = (
        "Если бронировать напрямую, начисляем баллы: 500 за регистрацию. "
        "Подскажите удобные даты, подберу квартиру?"
    )
    # как после finalize, если ошибочно дописали даты:
    got = collapse_repeat_asks([wait, "Подскажите удобные даты, подберу квартиру?"], prev)
    blob = "\n".join(got).lower().replace("ё", "е")
    assert "ждем вашего ответа" in blob
    assert "заезд" not in blob
    assert "?" not in blob


def test_empty_safe_fallback_prefers_deferral_over_guests() -> None:
    """Слово «квартир» в отказе не должно давать fallback «сколько вас будет»."""
    import re

    from bot.engine import deferral_line, guest_wants_pause, is_deferral
    from bot.phrases import LATER_LINE, district_choice_message

    guest_ask = "Квартиру пока не надо,подумаем если что напишем"
    safe: list[str] = []
    if is_deferral(guest_ask) or re.search(
        r"(?i)подум|посовет|обсуд|позже\s*напиш|напишу\s*позже|"
        r"если\s+что\s+напиш|сами\s+напиш",
        guest_ask,
    ):
        safe = [deferral_line(guest_ask)]
    elif guest_wants_pause(guest_ask):
        safe = [LATER_LINE]
    elif re.search(r"(?i)каких\s+район", guest_ask):
        safe = [district_choice_message()]
    elif re.search(r"(?i)свободн|квартир|вариант", guest_ask):
        safe = ["Напишите, сколько вас будет — сверю свободные под вас."]
    blob = "\n".join(safe).lower().replace("ё", "е")
    assert "ждем вашего ответа" in blob
    assert "сколько вас" not in blob


def test_district_ask_while_paused_sends_list() -> None:
    os.environ["SMART_AI_ONLY"] = "1"
    try:
        from bot.smart import _craft_early_raw

        sess = {
            "step": "done",
            "name": "Ия",
            "context": {"funnel_paused": True, "greeted": True, "thinking": True},
        }
        for text in (
            "В каких районах у вас есть квартиры?",
            "Какие районы есть?",
            "Где у вас есть квартиры?",
        ):
            got = _craft_early_raw(sess, text, [])
            assert got is not None, text
            msgs, _b, state, _e = got
            blob = "\n".join(msgs).lower()
            assert "в таких районах" in blob or "•" in "\n".join(msgs), (text, blob)
            assert "надумаете" not in blob, (text, blob)
            assert (state.get("context") or {}).get("funnel_paused") is False
            assert state.get("step") == "await_district"
            assert "districts-ask" in ((state.get("context") or {}).get("reply_path") or "")
    finally:
        os.environ.pop("SMART_AI_ONLY", None)


def test_poka_ne_nuzhno_podumaem_wait_not_soft_close() -> None:
    os.environ["SMART_AI_ONLY"] = "1"
    try:
        from bot.smart import _craft_early_raw

        sess = {
            "step": "await_dates",
            "name": "Ия",
            "context": {
                "outreach": True,
                "offer_told": "direct",
                "greeted": True,
                "offer_open": False,
            },
        }
        for text in (
            "Пока не нужно,подумаем",
            "Пока не надо,подумаем \n\nНапишем",
            "Пока не надо, подумаем\n\nНапишем",
        ):
            got = _craft_early_raw(sess, text, [])
            assert got is not None, text
            msgs, _b, state, _e = got
            blob = "\n".join(msgs).lower().replace("ё", "е")
            assert "ждем вашего ответа" in blob, (text, blob)
            assert "•" not in blob
            assert "сайт:" not in blob
            assert "deferral" in ((state.get("context") or {}).get("reply_path") or ""), text
            assert (state.get("context") or {}).get("funnel_paused") is True
    finally:
        os.environ.pop("SMART_AI_ONLY", None)


def test_thanks_i_vam_not_pause_hold() -> None:
    os.environ["SMART_AI_ONLY"] = "1"
    try:
        from bot.phrases import is_thanks
        from bot.smart import _craft_early_raw

        assert is_thanks("Спасибо и вам!")
        got = _craft_early_raw(
            {
                "step": "done",
                "name": "Ия",
                "context": {"funnel_paused": True, "greeted": True},
            },
            "Спасибо и вам!",
            [],
        )
        assert got is not None
        assert "не за что" in "\n".join(got[0]).lower()
        assert "thanks" in ((got[2].get("context") or {}).get("reply_path") or "")
    finally:
        os.environ.pop("SMART_AI_ONLY", None)


def test_ai_reply_deferral_bypasses_engine_soft_close() -> None:
    """is_refusal+подумаем не должно уходить в soft_close с сайтом/VK."""
    import asyncio

    os.environ["SMART_AI_ONLY"] = "1"
    os.environ["USE_AI"] = "1"
    try:
        from bot.ai import reply
        from bot.config import get_settings
        from bot.engine import Engine

        async def _run() -> None:
            eng = Engine(get_settings())
            sess = {
                "step": "await_dates",
                "name": "Ия",
                "context": {
                    "outreach": True,
                    "offer_told": "events",
                    "greeted": True,
                    "offer_open": False,
                },
            }
            msgs, _b, upd, _e = await reply(
                get_settings(),
                eng,
                sess,
                "Пока не надо,подумаем \n\nНапишем",
                [],
            )
            blob = "\n".join(msgs).lower().replace("ё", "е")
            assert "ждем вашего ответа" in blob, blob
            assert "сайт:" not in blob
            assert "home24.msk.ru" not in blob
            assert "deferral" in ((upd.get("context") or {}).get("reply_path") or "")

        asyncio.run(_run())
    finally:
        os.environ.pop("SMART_AI_ONLY", None)
