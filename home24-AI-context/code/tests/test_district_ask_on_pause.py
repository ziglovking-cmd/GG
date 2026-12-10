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
    ):
        assert is_deferral(t), t
        assert guest_wants_pause(t), t
    # жёсткий отказ без «подумаем» — не пауза-deferral
    assert not is_deferral("квартира не нужна")
    assert is_refusal("квартира не нужна")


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
        got = _craft_early_raw(sess, "Пока не нужно,подумаем", [])
        assert got is not None
        msgs, _b, state, _e = got
        blob = "\n".join(msgs).lower().replace("ё", "е")
        assert "ждем вашего ответа" in blob
        assert "•" not in blob
        assert "сайт:" not in blob
        assert "deferral" in ((state.get("context") or {}).get("reply_path") or "")
        assert (state.get("context") or {}).get("funnel_paused") is True
    finally:
        os.environ.pop("SMART_AI_ONLY", None)
