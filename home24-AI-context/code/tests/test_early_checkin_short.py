# -*- coding: utf-8 -*-
"""Ранний заезд без выбранной квартиры — коротко, без «напишите время»."""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.pop("HOME24_FORCE_SCRIPT", None)
os.environ["SMART_AI_ONLY"] = "1"

from bot.faq import match_faq
from bot.smart import (
    _EARLY_CHECKIN_PICKED,
    _EARLY_CHECKIN_SHORT,
    _craft_early_raw,
)


def test_faq_early_checkin_short() -> None:
    faq = match_faq("можно ранний заезд?")
    assert faq is not None
    blob = " ".join(faq[0])
    assert blob == _EARLY_CHECKIN_SHORT
    assert "желаемое время" not in blob.lower()


def test_smart_early_without_apartment_short() -> None:
    sess = {"step": "await_dates", "context": {"greeted": True}}
    got = _craft_early_raw(sess, "возможен ранний заезд?", [])
    assert got is not None
    blob = "\n".join(got[0])
    assert _EARLY_CHECKIN_SHORT in blob
    assert "желаемое время" not in blob.lower()
    assert "напишите" not in blob.lower()


def test_smart_early_with_apartment_asks_time() -> None:
    sess = {
        "step": "await_comfort",
        "favorite": "Шаляпин",
        "context": {"greeted": True, "comfort_asked": True},
    }
    got = _craft_early_raw(sess, "можно заехать пораньше?", [])
    assert got is not None
    blob = "\n".join(got[0])
    assert "ранний заезд иногда можно" in blob.lower()
    assert "желаемое время" in blob.lower() or blob.startswith(_EARLY_CHECKIN_PICKED[:20])


def test_early_and_late_short_without_pick() -> None:
    faq = match_faq("возможен ли ранний заезд и поздний выезд?")
    assert faq is not None
    blob = " ".join(faq[0]).lower()
    assert "ранний заезд и поздний выезд" in blob
    assert "желаемое время" not in blob
    assert blob.count("иногда можно") == 1


if __name__ == "__main__":
    test_faq_early_checkin_short()
    test_smart_early_without_apartment_short()
    test_smart_early_with_apartment_asks_time()
    test_early_and_late_short_without_pick()
    print("ok early_checkin_short")
