#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Собрать reply_playbook + manager_live_pairs из живых переписок менеджеров.

Источники:
  - data/exported_tg_dialogs.raw.jsonl (если есть) или /tmp/... после scp
  - ../guest-dialogs/messages.json
  - data/style_*.md, ideal_dialog_1.md
  - текущий curated reply_playbook.jsonl (факты)

Запуск из code/:
  python scripts/build_manager_playbook.py
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[0]
OUT = ROOT / "data" / "reply_playbook.jsonl"
LIVE = ROOT / "data" / "manager_live_pairs.jsonl"

BAD = re.compile(
    r"(?i)("
    r"залог\s+не\s+везде|"
    r"по\s+вашей\s+(квартире\s+)?скажет\s+менеджер|"
    r"бесплатн\w*\s+парков|"
    r"залог\s+(?!2\s*000|2000)\d|"
    r"точно\s+свободн|всегда\s+свободн|"
    r"я\s+(ии|нейросет|языковая)|как\s+языковая\s+модель|"
    r"записала:|если что пишите|чем могу вам помочь|"
    r"сначала\s+район"
    r")"
)


def intent_of(g: str) -> str:
    gl = g.lower().replace("ё", "е")
    rules = [
        ("deposit", r"залог"),
        ("pets", r"собак|кот|кошк|питом|животн"),
        ("parking", r"парков|машин"),
        ("checkin", r"заезд|во сколько|заселен"),
        ("checkout", r"выезд"),
        ("tech", r"телевиз|бойлер|техник|стираль"),
        ("docs", r"документ|отчет|счёт|счет|чек"),
        ("human", r"менеджер|оператор|позовите"),
        ("thanks", r"спасибо|благодар|спс"),
        ("think", r"подума|пока дума|позже|напишу позже"),
        ("already_said", r"уже писал|выше писал|я же сказал"),
        ("correction", r"не двое|не трое|ошиб|неверно"),
        ("pick", r"берут|выбира|номер \d|давайте \d"),
        ("hello", r"привет|здравств|добр(ый|ое)"),
        ("dates", r"дат|заезж|с\s+\d|ноябр|декабр|январ"),
        ("guests", r"человек|гост|нас\s+\d|двоем|трое"),
        ("district", r"район|центр|метро|спальный|подмосков"),
    ]
    for intent, rx in rules:
        if re.search(rx, gl):
            return intent
    return "mgr"


def ok_pair(g: str, b: str) -> bool:
    g = (g or "").strip()
    b = (b or "").strip()
    if not (3 <= len(g) <= 220 and 4 <= len(b) <= 280):
        return False
    if BAD.search(b):
        return False
    if "http" in b or "[КАРТОЧКИ" in b:
        return False
    if b.startswith("1)") or "Свободны по календарю" in b:
        return False
    if re.search(r"(?i)^трое\.?$|^двое\.?$", b):
        return False
    return True


def main() -> int:
    curated = []
    if OUT.is_file():
        curated = [
            json.loads(x)
            for x in OUT.read_text(encoding="utf-8").splitlines()
            if x.strip()
        ]

    live: list[dict] = []
    export_candidates = [
        ROOT / "data" / "exported_tg_dialogs.raw.jsonl",
        Path("/tmp/home24-dialogs/exported_tg_dialogs.raw.jsonl"),
    ]
    for exp in export_candidates:
        if not exp.is_file():
            continue
        for line in exp.read_text(encoding="utf-8").splitlines():
            o = json.loads(line)
            last = None
            for m in o.get("messages") or []:
                t = (m.get("text") or "").strip()
                if not t:
                    continue
                if m.get("role") == "guest":
                    last = t
                elif m.get("role") == "manager" and last:
                    if ok_pair(last, t):
                        live.append(
                            {
                                "intent": intent_of(last),
                                "guest": last,
                                "bot": t,
                                "source": "exported_tg",
                                "dialog": o.get("id"),
                            }
                        )
                    last = None
        break

    msgs_path = REPO / "guest-dialogs" / "messages.json"
    if msgs_path.is_file():
        from collections import defaultdict

        by: dict[str, list] = defaultdict(list)
        for m in json.loads(msgs_path.read_text(encoding="utf-8")):
            by[m["guest"]].append(m)
        for g, turns in by.items():
            last = None
            for t in turns:
                text = (t.get("text") or "").strip()
                if not text:
                    continue
                if t["role"] == "guest":
                    last = text
                elif t["role"] in ("manager", "bot") and last:
                    if ok_pair(last, text):
                        if t["role"] == "bot" and re.search(
                            r"(?i)романтическ|украсить квартиру|начисляем баллы", text
                        ) and len(text) > 120:
                            last = None
                            continue
                        live.append(
                            {
                                "intent": intent_of(last),
                                "guest": last,
                                "bot": text,
                                "source": f"guest_dialogs:{t['role']}",
                                "dialog": g,
                            }
                        )
                    last = None

    for name in ("style_external_tone.md", "ideal_dialog_1.md"):
        path = ROOT / "data" / name
        if not path.is_file():
            continue
        guest = ""
        for line in path.read_text(encoding="utf-8").splitlines():
            s = line.strip()
            mg = re.match(r"(?:\*\*)?Гость(?:\*\*)?:\s*(.+)$", s)
            mb = re.match(r"(?:\*\*)?Бот(?:\*\*)?:\s*(.+)$", s)
            if mg:
                guest = mg.group(1).strip()
                continue
            if mb and guest:
                b = mb.group(1).strip()
                if intent_of(guest) == "deposit" and "2 000" not in b and "2000" not in b:
                    b = (
                        "Залог 2 000 ₽, во всех квартирах. Возвращаем после выезда, "
                        "как только пройдёт клининг."
                    )
                if ok_pair(guest, b):
                    live.append(
                        {
                            "intent": intent_of(guest),
                            "guest": guest,
                            "bot": b,
                            "source": name,
                        }
                    )
                guest = ""

    style_dlg = ROOT / "data" / "style_dialogs.md"
    if style_dlg.is_file():
        guest = ""
        for line in style_dlg.read_text(encoding="utf-8").splitlines():
            s = line.strip()
            mg = re.match(r"^-\s*[\d.]+\s*·\s*guest:\s*(.+)$", s, re.I)
            mb = re.match(r"^-\s*[\d.]+\s*·\s*bot:\s*(.+)$", s, re.I)
            if mg:
                guest = mg.group(1).strip()
                continue
            if mb and guest:
                b = mb.group(1).strip()
                if ok_pair(guest, b):
                    live.append(
                        {
                            "intent": intent_of(guest),
                            "guest": guest,
                            "bot": b,
                            "source": "style_dialogs",
                        }
                    )
                guest = ""

    extra = [
        {
            "intent": "guests",
            "guest": "2 нас будет и собака",
            "bot": "Двое и с собакой, поняла) Какой район удобнее?",
        },
        {
            "intent": "think",
            "guest": "Пока думаем",
            "bot": "Хорошо, будете готовы — напишите.",
        },
        {
            "intent": "district",
            "guest": "центр + с животными",
            "bot": "Центр и с животными, хорошо. Сколько вас будет?",
        },
        {
            "intent": "correction",
            "guest": "Нет, не двое",
            "bot": "Поняла, поправлю) Сколько вас будет?",
        },
        {
            "intent": "deposit",
            "guest": "Какой у вас залог",
            "bot": "Залог 2 000 ₽, во всех квартирах. Возвращаем после выезда, как только пройдёт клининг.",
        },
        {
            "intent": "thanks",
            "guest": "Спасибо",
            "bot": "Пожалуйста)",
        },
    ]
    for row in extra:
        live.append({**row, "source": "hard_curated"})

    seen: set[str] = set()
    merged: list[dict] = []
    for r in curated:
        g = str(r.get("guest") or "").strip()
        b = str(r.get("bot") or "").strip()
        if not g or g.casefold() in seen:
            continue
        seen.add(g.casefold())
        merged.append({"intent": r.get("intent") or intent_of(g), "guest": g, "bot": b})

    for r in live:
        g = str(r["guest"]).strip()
        b = str(r["bot"]).strip()
        if g.casefold() in seen:
            continue
        if r.get("intent") == "deposit" and "2 000" not in b and "2000" not in b:
            b = (
                "Залог 2 000 ₽, во всех квартирах. Возвращаем после выезда, "
                "как только пройдёт клининг."
            )
        if not ok_pair(g, b) and r.get("intent") not in ("deposit", "parking"):
            continue
        seen.add(g.casefold())
        merged.append({"intent": r.get("intent") or intent_of(g), "guest": g, "bot": b})

    LIVE.write_text(
        "\n".join(json.dumps(x, ensure_ascii=False) for x in live) + "\n",
        encoding="utf-8",
    )
    OUT.write_text(
        "\n".join(
            json.dumps(
                {"intent": r["intent"], "guest": r["guest"], "bot": r["bot"]},
                ensure_ascii=False,
            )
            for r in merged
        )
        + "\n",
        encoding="utf-8",
    )
    print(
        f"playbook={len(merged)} live={len(live)} intents={Counter(r['intent'] for r in merged).most_common(12)}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
