# -*- coding: utf-8 -*-
import os

from bot.outreach_skip import is_outreach_forbidden


def test_admin_bdoxa_blocked_by_default():
    os.environ.pop("OUTREACH_ALLOW_ADMIN", None)
    assert is_outreach_forbidden(phone="@BDOXA")
    assert is_outreach_forbidden(chat_id="2032620613")


def test_admin_allowed_with_flag():
    os.environ["OUTREACH_ALLOW_ADMIN"] = "1"
    try:
        assert is_outreach_forbidden(phone="@BDOXA") == ""
    finally:
        os.environ.pop("OUTREACH_ALLOW_ADMIN", None)


def test_iya_not_blocked():
    os.environ.pop("OUTREACH_ALLOW_ADMIN", None)
    assert is_outreach_forbidden(phone="@luuuk151217") == ""
    assert is_outreach_forbidden(chat_id="481263991") == ""


def test_normal_guest_ok():
    assert is_outreach_forbidden(phone="+79991234567") == ""
