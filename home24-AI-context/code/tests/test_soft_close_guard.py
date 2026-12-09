# -*- coding: utf-8 -*-
"""Отказ/пауза никогда не открывают список районов; «мне нужна» ≠ отказ."""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.pop("HOME24_FORCE_SCRIPT", None)

from bot.config import get_settings
from bot.engine import Engine, guest_wants_pause, is_deferral, is_refusal
from bot.phrases import is_later_think, is_thanks
from bot.smart import _next_question


def test_poka_podumaem_defers_not_silent() -> None:
    os.environ["SMART_AI_ONLY"] = "1"
    try:
        from bot.smart import _craft_early_raw

        assert is_deferral("Пока подумаем")
        assert is_later_think("Пока подумаем")
        assert not is_deferral("Мы подумали")
        assert not is_later_think("Мы подумали")

        sess = {
            "step": "await_dates",
            "name": "Ия",
            "context": {"outreach": True, "offer_told": "events", "greeted": True},
        }
        got = _craft_early_raw(sess, "Пока подумаем", [])
        assert got is not None
        msgs, _b, state, _e = got
        blob = "\n".join(msgs).lower()
        assert msgs and ("подума" in blob or "надумаете" in blob or "напишите" in blob)
        assert "•" not in blob
        assert (state.get("context") or {}).get("funnel_paused") is True
        assert "deferral" in ((state.get("context") or {}).get("reply_path") or "")

        paused = {
            **sess,
            "context": {**(sess["context"]), "funnel_paused": True},
        }
        got2 = _craft_early_raw(paused, "Мы подумали", [])
        assert got2 is not None
        msgs2, _b2, state2, _e2 = got2
        assert "дат" in "\n".join(msgs2).lower()
        assert (state2.get("context") or {}).get("funnel_paused") is False
        assert "pause-resume" in ((state2.get("context") or {}).get("reply_path") or "")

        got3 = _craft_early_raw(paused, "Давайте забронируем", [])
        assert got3 is not None
        assert "дат" in "\n".join(got3[0]).lower()
        assert (got3[2].get("context") or {}).get("funnel_paused") is False
    finally:
        os.environ.pop("SMART_AI_ONLY", None)


def test_ne_nuzhna_not_false_positive_mne_nuzhna() -> None:
    assert not is_refusal("мне нужна на выходные")
    assert not is_refusal("нужна квартира")
    assert not guest_wants_pause("мне нужна квартира в Коммунарке")
    assert is_refusal("не нужна")
    assert is_refusal("квартира не нужна")
    assert is_refusal("Пока квартира не нужна если нужна будет напишем")
    assert guest_wants_pause("Пока квартира не нужна если нужна будет напишем")
    assert guest_wants_pause("если нужна будет напишем")
    assert guest_wants_pause("сами напишем если что")
    assert guest_wants_pause("пока без квартиры")
    assert guest_wants_pause("пока отложим")


def test_ask_next_none_does_not_auto_funnel() -> None:
    q = _next_question("none", {"dates": "", "guests": "", "district": ""})
    assert q is None
    q2 = _next_question("null", {})
    assert q2 is None
    # пустой ask по-прежнему может продолжить воронку
    q3 = _next_question("", {"dates": "", "guests": "", "district": ""})
    assert q3 and ("дат" in q3.lower() or "район" in q3.lower() or "сколько" in q3.lower())


def test_engine_soft_close_matrix_no_district_bullets() -> None:
    eng = Engine(get_settings())
    sess = {
        "step": "await_intent",
        "name": "Ия",
        "returning_guest": "да",
        "context": {
            "outreach": True,
            "offer_told": "bonus",
            "offer_open": False,
            "greeted": True,
        },
    }
    phrases = [
        "Пока квартира не нужна если нужна будет напишем",
        "Квартира пока не нужна",
        "пока не надо",
        "пока без квартиры",
        "спасибо, не надо",
    ]
    for text in phrases:
        msgs, _b, upd, esc = eng.handle(dict(sess), text)
        blob = "\n".join(msgs).lower()
        assert esc is False, text
        assert "•" not in blob, (text, blob)
        assert "в таких районах" not in blob, (text, blob)
        assert "выберите район" not in blob, (text, blob)
        assert upd.get("step") == "done", (text, upd.get("step"))


def test_thanks_variants_after_close() -> None:
    os.environ["SMART_AI_ONLY"] = "1"
    try:
        from bot.smart import _craft_early_raw

        for text in ("Супер спасибо", "Супер! Спасибо", "Спасибо, буду ждать", "Ок спасибо"):
            assert is_thanks(text), text
            got = _craft_early_raw(
                {
                    "step": "done",
                    "name": "Ия",
                    "context": {"funnel_paused": True, "greeted": True},
                },
                text,
                [],
            )
            assert got is not None, text
            msgs, _b, state, _e = got
            blob = "\n".join(msgs).lower()
            assert "пожалуйста" in blob or "ждать" not in blob or "пожалуйста" in blob, text
            assert "•" not in blob and "район" not in blob, (text, blob)
            assert state.get("step") == "done", text
            assert (state.get("context") or {}).get("reply_path") == "smart:rule/thanks"
    finally:
        os.environ.pop("SMART_AI_ONLY", None)


def test_ai_only_pause_before_llm_no_district() -> None:
    os.environ["SMART_AI_ONLY"] = "1"
    try:
        from bot.smart import _craft_early_raw

        sess = {
            "step": "await_intent",
            "name": "Ия",
            "context": {
                "outreach": True,
                "offer_told": "bonus",
                "greeted": True,
            },
        }
        got = _craft_early_raw(
            sess, "Пока квартира не нужна если нужна будет напишем", []
        )
        assert got is not None
        msgs, _b, state, _e = got
        blob = "\n".join(msgs).lower()
        assert "•" not in blob and "в таких районах" not in blob
        assert state.get("step") == "done"
        assert (state.get("context") or {}).get("funnel_paused") is True
        path = (state.get("context") or {}).get("reply_path") or ""
        assert "soft-close" in path or "deferral" in path or "pause" in path
    finally:
        os.environ.pop("SMART_AI_ONLY", None)


def test_llm_pause_guard_strips_district_ask() -> None:
    """Если модель всё же вернула ask_next=district на отказ — guard срезает • список."""
    import asyncio
    import json

    os.environ.pop("SMART_AI_ONLY", None)
    os.environ["SMART_BOT"] = "1"
    from bot import smart
    from bot.config import get_settings
    from bot.engine import Engine

    async def hook(_system, _messages, **_kw):
        payload = {
            "intent": "chitchat",
            "slots": {},
            "messages": [
                "У нас есть квартиры в таких районах:\n• Котельники\nВыберите район."
            ],
            "ask_next": "district",
            "escalate": False,
            "attach_offers": False,
        }
        return json.dumps(payload, ensure_ascii=False), "mock"

    smart.set_understand_hook(hook)
    try:
        s = get_settings()
        sess = {
            "step": "await_intent",
            "name": "Ия",
            "dates": "",
            "guests": "",
            "district": "",
            "context": {"greeted": True, "outreach": True},
        }
        msgs, _b, upd, esc = asyncio.run(
            smart.smart_reply(
                s,
                Engine(s),
                sess,
                "Пока квартира не нужна если нужна будет напишем",
                [{"role": "bot", "text": "Подскажите удобные даты?"}],
            )
        )
        blob = "\n".join(msgs).lower()
        assert esc is False
        assert "•" not in blob
        assert "выберите район" not in blob
        assert "в таких районах" not in blob
        assert upd.get("step") == "done"
        assert (upd.get("context") or {}).get("funnel_paused") is True
    finally:
        smart.set_understand_hook(None)
        os.environ.pop("SMART_BOT", None)


if __name__ == "__main__":
    test_poka_podumaem_defers_not_silent()
    test_ne_nuzhna_not_false_positive_mne_nuzhna()
    test_ask_next_none_does_not_auto_funnel()
    test_engine_soft_close_matrix_no_district_bullets()
    test_thanks_variants_after_close()
    test_ai_only_pause_before_llm_no_district()
    test_llm_pause_guard_strips_district_ask()
    print("ok soft_close_guard")
