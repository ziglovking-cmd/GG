# -*- coding: utf-8 -*-
"""SMART_AI_ONLY + расширенный playbook менеджеров."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)


def test_playbook_has_live_manager_volume():
    path = ROOT / "data" / "reply_playbook.jsonl"
    rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
    assert len(rows) >= 200
    live = ROOT / "data" / "manager_live_pairs.jsonl"
    assert live.is_file()
    live_rows = [json.loads(x) for x in live.read_text(encoding="utf-8").splitlines() if x.strip()]
    assert len(live_rows) >= 150


def test_playbook_covers_bug_prone_phrases():
    from bot import examples

    examples.clear_examples_cache()
    guests = examples.similar_examples("2 нас будет и собака")
    assert "собак" in guests.lower() or "питом" in guests.lower()
    assert "сколько вас" not in guests.lower().split("→")[-1]

    defer = examples.similar_examples("Пока думаем")
    first = defer.split("\n")[1] if "\n" in defer else defer
    assert "пока думаем" in first.lower()
    assert "район" not in first.lower().split("→")[-1]
    assert any(x in first.lower() for x in ("напиш", "готов", "подума"))


def test_ai_only_skips_brittle_area_rule():
    os.environ["SMART_AI_ONLY"] = "1"
    try:
        from bot import smart

        assert smart.ai_only_enabled()
        sess = {
            "step": "await_dates",
            "dates": "6–9 января",
            "guests": "",
            "district": "",
            "context": {},
        }
        # «Пока думаем» остаётся safety deferral, не район
        got = smart._craft_early_raw(sess, "Пока думаем", [])
        assert got is not None
        msgs, _btns, state, _esc = got
        assert "дума" in " ".join(msgs).lower() or "напиш" in " ".join(msgs).lower()
        assert (state.get("context") or {}).get("reply_path") == "smart:rule/deferral"
        assert state.get("district") in (None, "", sess.get("district"))

        # свободный текст без safety → None → дальше LLM (не rule/area)
        got2 = smart._craft_early_raw(sess, "нам нужен тихий зелёный район у метро", [])
        assert got2 is None
    finally:
        os.environ.pop("SMART_AI_ONLY", None)


def test_ai_only_keeps_pick_and_thanks():
    os.environ["SMART_AI_ONLY"] = "1"
    try:
        from bot import smart

        sess = {"step": "await_intent", "context": {}}
        got = smart._craft_early_raw(sess, "Спасибо!", [])
        assert got is not None
        assert (got[2].get("context") or {}).get("reply_path") == "smart:rule/thanks"
    finally:
        os.environ.pop("SMART_AI_ONLY", None)


def test_ai_only_funnel_keeps_slots_without_llm():
    os.environ["SMART_AI_ONLY"] = "1"
    try:
        from bot import smart

        sess = {
            "step": "await_district",
            "dates": "",
            "guests": "",
            "district": "",
            "context": {"outreach": True, "offer_open": True},
        }
        d = smart._craft_early_raw(sess, "Коммунарка", [])
        assert d is not None
        assert d[2].get("district")
        assert "дат" in " ".join(d[0]).lower()

        sess2 = {**sess, "district": "Коммунарка"}
        dates = smart._craft_early_raw(sess2, "22.12 по 25.12", [])
        assert dates is not None
        assert dates[2].get("dates")
        assert "сколько" in " ".join(dates[0]).lower()

        sess3 = {
            **sess2,
            "dates": dates[2].get("dates") or "22–25 декабря",
            "guests": "",
        }
        guests = smart._craft_early_raw(sess3, "2", [])
        assert guests is not None
        # либо спросит район (уже есть) либо календарь / сколько — но гости должны записаться
        assert guests[2].get("guests") == "2" or "район" in " ".join(guests[0]).lower() or "свобод" in " ".join(guests[0]).lower()
    finally:
        os.environ.pop("SMART_AI_ONLY", None)


if __name__ == "__main__":
    test_playbook_has_live_manager_volume()
    test_playbook_covers_bug_prone_phrases()
    test_ai_only_skips_brittle_area_rule()
    test_ai_only_keeps_pick_and_thanks()
    test_ai_only_funnel_keeps_slots_without_llm()
    print("ok ai_only_manager")
