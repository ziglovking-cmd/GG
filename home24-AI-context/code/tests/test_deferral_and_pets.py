# -*- coding: utf-8 -*-
"""«Пока думаем» ≠ район; «центр + животные» сохраняет слоты."""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.pop("HOME24_FORCE_SCRIPT", None)

from bot.engine import deferral_line, is_deferral, is_refusal, parse_district
from bot.phrases import is_later_think
from bot.smart import _craft_early, _pet_bits


def test_deferral_patterns() -> None:
    yes = [
        "Подумаем",
        "подумаю",
        "Надо подумать",
        "посоветуюсь с мужем",
        "пока думаем",
        "Пока думаем",
        "позже напишу",
        "Спасибо, подумаем",
        "я подумаю и напишу",
        "обсудим с женой",
        "дам знать",
        "напишу потом",
        "как решим — напишем",
        "думаем",
        "Хорошо, подумаю)",
    ]
    no = [
        "2",
        "центр",
        "давайте 2",
        "подумаю, а с парковкой есть?",
        "с 1 по 7 ноября",
        "думаю, в центре",
        "спасибо",
        "Супер! Спасибо",
        "не пишите мне",
    ]
    for t in yes:
        assert is_deferral(t), t
        assert is_later_think(t), t
    for t in no:
        assert not is_deferral(t), t
    for t in ("пока не актуально", "спасибо, не надо", "уже не актуально"):
        assert is_refusal(t) and not is_deferral(t), t
    for t in (
        "не нужна",
        "не нужны",
        "квартира не нужна",
        "Пока квартира не нужна если нужна будет напишем",
    ):
        assert is_refusal(t), t
        assert not is_deferral(t), t


def test_soft_close_not_district_on_apartment_not_needed() -> None:
    from bot.config import get_settings
    from bot.engine import Engine

    eng = Engine(get_settings())
    sess = {
        "step": "await_intent",
        "name": "Ия",
        "returning_guest": "да",
        "context": {
            "outreach": True,
            "offer": "bonus",
            "offer_open": False,
            "offer_told": "bonus",
            "greeted": True,
        },
    }
    msgs, _btns, upd, esc = eng.handle(
        sess, "Пока квартира не нужна если нужна будет напишем"
    )
    assert esc is False
    blob = "\n".join(msgs).lower()
    assert "•" not in blob and "район" not in blob
    assert "свободн" not in blob
    assert upd.get("step") == "done"


def test_super_thanks_after_close_no_district() -> None:
    os.environ["SMART_AI_ONLY"] = "1"
    try:
        from bot.phrases import is_thanks
        from bot.smart import _craft_early_raw

        assert is_thanks("Супер спасибо")
        assert is_thanks("Супер! Спасибо")
        assert is_thanks("Спасибо!")
        sess = {
            "step": "done",
            "name": "Ия",
            "context": {"funnel_paused": True, "greeted": True},
        }
        got = _craft_early_raw(sess, "Супер спасибо", [])
        assert got is not None
        msgs, _b, state, _e = got
        blob = "\n".join(msgs).lower()
        assert "пожалуйста" in blob
        assert "район" not in blob and "•" not in blob
        assert (state.get("context") or {}).get("reply_path") == "smart:rule/thanks"
        assert state.get("step") == "done"
    finally:
        os.environ.pop("SMART_AI_ONLY", None)


def test_пока_думаем_not_calendar_place() -> None:
    sess = {
        "step": "await_returning",
        "dates": "с 6 по 9 января",
        "guests": "3",
        "district": "центр",
        "name": "Ия",
        "context": {
            "offers": ["Дягилев"],
            "tl_offers": ["Дягилев"],
            "pets": "животные",
            "smart": True,
        },
    }
    hist = [
        {
            "role": "bot",
            "text": "Залог 2 000 ₽, во всех квартирах. Что-то из вариантов приглянулось?",
        }
    ]
    out = _craft_early(sess, "Пока думаем", hist)
    assert out is not None
    msgs, _b, state, _e = out
    blob = " ".join(msgs).lower().replace("ё", "е")
    assert "календар" not in blob
    assert "дягилев" not in blob  # не переотправлять карточки
    assert state.get("district") == "центр"
    assert "ждем вашего ответа" in blob
    assert "•" not in blob and "район" not in blob
    assert (state.get("context") or {}).get("funnel_paused") is True
    assert (state.get("context") or {}).get("reply_path") == "smart:rule/deferral"


def test_center_animals_keeps_dates() -> None:
    assert _pet_bits("Центр,может с животными")
    assert parse_district("Центр,может с животными") == "центр"
    sess = {
        "step": "await_guests",
        "dates": "с 6 по 9 января",
        "guests": "",
        "district": "",
        "context": {"outreach": True, "greeted": True},
    }
    hist = [
        {
            "role": "bot",
            "text": "На каких условиях планируете остановиться? Например, сколько человек и что важно: район, парковка?",
        }
    ]
    out = _craft_early(sess, "Центр,может с животными", hist)
    assert out is not None
    msgs, _b, state, _e = out
    blob = " ".join(msgs).lower()
    assert state.get("district") == "центр"
    assert (state.get("context") or {}).get("pets")
    assert state.get("dates") == "с 6 по 9 января" or "январ" in str(state.get("dates") or "")
    assert "сколько" in blob
    assert "центр" in blob
    assert "животн" in blob or "питом" in blob
    assert "когда будут даты" not in blob


def test_deferral_line_offers() -> None:
    for text in ("Подумаем", "пока думаем", "посоветуюсь с мужем"):
        blob = deferral_line(text, has_offers=True).lower().replace("ё", "е")
        assert "ждем вашего ответа" in blob, text
        assert "•" not in blob and "район" not in blob, text


if __name__ == "__main__":
    test_deferral_patterns()
    test_soft_close_not_district_on_apartment_not_needed()
    test_super_thanks_after_close_no_district()
    test_пока_думаем_not_calendar_place()
    test_center_animals_keeps_dates()
    test_deferral_line_offers()
    print("ok deferral+pets")
