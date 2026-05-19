"""travel-menu-bot 核心逻辑验证。

运行方式：
    .venv/bin/pytest verify_bot.py -v
    或 .venv/bin/python verify_bot.py
"""
import datetime
import html
import os
import time
from unittest.mock import AsyncMock, MagicMock

from fastapi import HTTPException

# 测试前置：写入占位环境变量并关闭签名校验
os.environ.setdefault("GEMINI_API_KEY", "test_key")
os.environ.setdefault("TWILIO_ACCOUNT_SID", "AC" + "0" * 32)
os.environ.setdefault("TWILIO_AUTH_TOKEN", "test_token")
os.environ.setdefault("TWILIO_NUMBER", "whatsapp:+14155238886")
os.environ["VALIDATE_TWILIO_SIGNATURE"] = "False"

import pytest
from fastapi.testclient import TestClient
from twilio.request_validator import RequestValidator

from config import settings
from database import check_and_reserve_usage, get_user_profile, init_db, update_user_profile
import main as main_mod
import menu_service as menu_svc_mod
from main import app


@pytest.fixture
def client(tmp_path, monkeypatch):
    """每个测试：独立 SQLite + mock 掉 BackgroundTask 实际跑的核心函数。"""
    db_file = tmp_path / "test.db"
    monkeypatch.setattr(settings, "db_path", str(db_file))
    monkeypatch.setattr(settings, "validate_twilio_signature", False)
    init_db()

    # BackgroundTask 实际会调到 menu_service 的两个函数。mock 掉它们，
    # 既避免触网，也方便测试断言调用参数。
    fake_analyze = AsyncMock(return_value="mock report")
    fake_phrase = AsyncMock(return_value=None)
    monkeypatch.setattr(menu_svc_mod, "analyze_and_reply", fake_analyze)
    monkeypatch.setattr(menu_svc_mod, "generate_phrase_and_reply", fake_phrase)

    # 启动时的汇率拉取也 mock 掉避免网络调用
    monkeypatch.setattr(main_mod, "fetch_rates_from_api", AsyncMock(return_value={}))

    with TestClient(app) as c:
        yield c, (fake_analyze, fake_phrase)


@pytest.fixture
def signed_client(tmp_path, monkeypatch):
    """同 client，但开启签名校验且固定 public_base_url=http://testserver。"""
    db_file = tmp_path / "test.db"
    monkeypatch.setattr(settings, "db_path", str(db_file))
    monkeypatch.setattr(settings, "validate_twilio_signature", True)
    monkeypatch.setattr(settings, "public_base_url", "http://testserver")
    init_db()

    monkeypatch.setattr(menu_svc_mod, "analyze_and_reply", AsyncMock())
    monkeypatch.setattr(menu_svc_mod, "generate_phrase_and_reply", AsyncMock())
    monkeypatch.setattr(main_mod, "fetch_rates_from_api", AsyncMock(return_value={}))

    with TestClient(app) as c:
        yield c


def _decoded(resp) -> str:
    return html.unescape(resp.text)


# ========== 文本路径 ==========

def test_onboarding_allergy_setup(client):
    c, _ = client
    user = "whatsapp:+8613800000000"
    r = c.post("/webhook", data={"From": user, "Body": "allergy: peanuts, milk", "NumMedia": "0"})
    text = _decoded(r)
    assert r.status_code == 200
    assert "peanuts, milk" in text
    assert get_user_profile(user)["allergen_list"] == "peanuts, milk"


def test_allergy_input_too_long(client):
    c, _ = client
    r = c.post("/webhook", data={
        "From": "whatsapp:+8613800000001",
        "Body": "allergy: " + "x" * 500,
        "NumMedia": "0",
    })
    assert r.status_code == 200
    text = _decoded(r)
    assert "200" in text  # max_len reference


def test_allergy_empty_payload(client):
    c, _ = client
    r = c.post("/webhook", data={
        "From": "whatsapp:+8613800000002",
        "Body": "allergy:   ",
        "NumMedia": "0",
    })
    text = _decoded(r)
    assert "allergy:" in text.lower() or "allergen" in text.lower()


def test_onboarding_new_user(client):
    c, _ = client
    r = c.post("/webhook", data={
        "From": "whatsapp:+8613800000003",
        "Body": "hi",
        "NumMedia": "0",
    })
    text = _decoded(r)
    assert "Welcome" in text or "欢迎" in text


def test_empty_body_returns_204(client):
    c, _ = client
    r = c.post("/webhook", data={"From": "whatsapp:+8613800000004", "NumMedia": "0"})
    assert r.status_code == 204


# ========== 命令标点容错（全角冒号 / 等号 / 多余空格）==========

def test_allergy_command_fullwidth_colon(client):
    """中文 IME 默认是全角冒号 `：`，必须能识别。"""
    c, _ = client
    user = "whatsapp:+8613811111111"
    r = c.post("/webhook", data={"From": user, "Body": "allergy：花生", "NumMedia": "0"})
    assert r.status_code == 200
    assert get_user_profile(user)["allergen_list"] == "花生"


def test_allergy_command_equals_sign(client):
    """等号 `=` 也作为分隔符的别名。"""
    c, _ = client
    user = "whatsapp:+8613811111112"
    r = c.post("/webhook", data={"From": user, "Body": "allergy = peanut", "NumMedia": "0"})
    assert r.status_code == 200
    assert get_user_profile(user)["allergen_list"] == "peanut"


def test_allergy_command_space_around_colon(client):
    """冒号前后有多余空格也应识别（用户常见手抖）。"""
    c, _ = client
    user = "whatsapp:+8613811111113"
    r = c.post("/webhook", data={"From": user, "Body": "Allergy : Peanut", "NumMedia": "0"})
    assert r.status_code == 200
    assert get_user_profile(user)["allergen_list"] == "peanut"


def test_location_command_fullwidth_colon(client):
    c, _ = client
    user = "whatsapp:+8613811111114"
    r = c.post("/webhook", data={"From": user, "Body": "location：东京", "NumMedia": "0"})
    assert r.status_code == 200
    assert get_user_profile(user)["destination_country"] == "东京"


def test_where_command_fullwidth_colon(client):
    c, _ = client
    user = "whatsapp:+8613811111115"
    r = c.post("/webhook", data={"From": user, "Body": "where：巴厘岛", "NumMedia": "0"})
    assert r.status_code == 200
    assert get_user_profile(user)["destination_country"] == "巴厘岛"


def test_currency_command_fullwidth_colon(client):
    c, _ = client
    user = "whatsapp:+8613811111116"
    r = c.post("/webhook", data={"From": user, "Body": "currency：CNY", "NumMedia": "0"})
    assert r.status_code == 200
    assert get_user_profile(user)["home_currency"] == "CNY"


def test_lang_command_fullwidth_colon(client):
    c, _ = client
    user = "whatsapp:+8613811111117"
    r = c.post("/webhook", data={"From": user, "Body": "lang：zh", "NumMedia": "0"})
    assert r.status_code == 200
    assert get_user_profile(user)["ui_language"] == "zh"


def test_delete_command_fullwidth_colon(client):
    """delete：all 中文冒号清除数据也应识别。"""
    c, _ = client
    user = "whatsapp:+8613811111118"
    update_user_profile(user, allergen_list="peanut")
    r = c.post("/webhook", data={"From": user, "Body": "delete：all", "NumMedia": "0"})
    assert r.status_code == 200
    assert get_user_profile(user) is None


def test_punctuation_normalize_only_first_occurrence(client):
    """count=1：仅归一化第一个分隔符，payload 内的冒号字符必须保留。"""
    c, _ = client
    user = "whatsapp:+8613811111119"
    r = c.post("/webhook", data={"From": user, "Body": "where: Tokyo:Shinjuku", "NumMedia": "0"})
    assert r.status_code == 200
    val = get_user_profile(user)["destination_country"]
    assert "Tokyo" in val and "Shinjuku" in val


def test_strict_commands_unchanged_by_normalize(client):
    """不带冒号的命令（tips / order / tell）不应被归一化影响。"""
    c, _ = client
    user = "whatsapp:+8613811111120"
    update_user_profile(user, ui_language="zh")
    r = c.post("/webhook", data={"From": user, "Body": "tips", "NumMedia": "0"})
    text = _decoded(r)
    assert "整页" in text  # photo_tips_full 关键词


def test_order_command_fullwidth_comma(client):
    """`order 1，3` 中文全角逗号也应识别（中文 IME 默认）。"""
    c, (_, fake_phrase) = client
    user = "whatsapp:+8613811111121"
    update_user_profile(user, ui_language="zh", allergen_list="peanut")

    from main import _save_menu_context, app as fastapi_app
    _save_menu_context(fastapi_app, user, [
        {"seq": i, "original_number": str(i), "original_name": f"D{i}",
         "translated_name": f"菜{i}", "safety": "safe"} for i in (1, 2, 3, 4, 5)
    ])

    r = c.post("/webhook", data={"From": user, "Body": "order 1，3", "NumMedia": "0"})
    assert r.status_code == 200
    fake_phrase.assert_awaited_once()
    dish_names = fake_phrase.await_args.kwargs["dish_names"]
    assert dish_names == ["D1", "D3"]


def test_order_command_chinese_enum_comma(client):
    """`order 1、3` Chinese enum 逗号也应识别。"""
    c, (_, fake_phrase) = client
    user = "whatsapp:+8613811111122"
    update_user_profile(user, ui_language="zh", allergen_list="peanut")

    from main import _save_menu_context, app as fastapi_app
    _save_menu_context(fastapi_app, user, [
        {"seq": i, "original_number": str(i), "original_name": f"D{i}",
         "translated_name": f"菜{i}", "safety": "safe"} for i in (1, 2, 3, 4, 5)
    ])

    r = c.post("/webhook", data={"From": user, "Body": "order 2、4", "NumMedia": "0"})
    assert r.status_code == 200
    fake_phrase.assert_awaited_once()
    dish_names = fake_phrase.await_args.kwargs["dish_names"]
    assert dish_names == ["D2", "D4"]


def test_order_command_mixed_commas(client):
    """ASCII + 全角逗号混合也应识别（用户复制粘贴常见）。"""
    c, (_, fake_phrase) = client
    user = "whatsapp:+8613811111123"
    update_user_profile(user, ui_language="zh", allergen_list="peanut")

    from main import _save_menu_context, app as fastapi_app
    _save_menu_context(fastapi_app, user, [
        {"seq": i, "original_number": str(i), "original_name": f"D{i}",
         "translated_name": f"菜{i}", "safety": "safe"} for i in (1, 2, 3, 4, 5)
    ])

    r = c.post("/webhook", data={"From": user, "Body": "order 1,2，3", "NumMedia": "0"})
    assert r.status_code == 200
    fake_phrase.assert_awaited_once()
    dish_names = fake_phrase.await_args.kwargs["dish_names"]
    assert dish_names == ["D1", "D2", "D3"]


def test_allergy_command_fullwidth_comma_in_payload(client):
    """allergy: 花生，虾 全角逗号在 payload 内也应被切分。"""
    c, _ = client
    user = "whatsapp:+8613811111124"
    r = c.post("/webhook", data={"From": user, "Body": "allergy: 花生，虾", "NumMedia": "0"})
    assert r.status_code == 200
    al = get_user_profile(user)["allergen_list"]
    assert "花生" in al and "虾" in al


# ========== 图片路径 ==========

def test_image_webhook_enqueues_job(client):
    c, (fake_analyze, _) = client
    user = "whatsapp:+8613800000010"
    update_user_profile(user, allergen_list="peanuts")

    r = c.post("/webhook", data={
        "From": user,
        "NumMedia": "1",
        "MediaUrl0": "https://api.twilio.com/media/xyz.jpg",
    })
    text = _decoded(r)
    assert r.status_code == 200
    fake_analyze.assert_awaited_once()
    kwargs = fake_analyze.await_args.kwargs
    assert kwargs["whatsapp_id"] == user
    assert kwargs["media_url"] == "https://api.twilio.com/media/xyz.jpg"
    assert kwargs["allergens"] == "peanuts"
    # profile 已存在（test 提前 update 过），不触发自动检测 → 用默认 ui_language='en'
    assert kwargs["target_lang"] == "en"
    assert kwargs["home_currency"] == "USD"


def test_daily_limit_enforced(client):
    c, (fake_analyze, _) = client
    user = "whatsapp:+8613800000011"
    for _ in range(settings.daily_limit):
        ok, _ = check_and_reserve_usage(user, settings.daily_limit)
        assert ok

    r = c.post("/webhook", data={
        "From": user,
        "NumMedia": "1",
        "MediaUrl0": "https://api.twilio.com/media/xyz.jpg",
    })
    text = _decoded(r)
    assert r.status_code == 200
    assert "quota" in text.lower() or "额度" in text.lower() or str(settings.daily_limit) in text
    fake_analyze.assert_not_awaited()


# ========== 签名校验 ==========

def test_webhook_signature_rejected(signed_client):
    r = signed_client.post(
        "/webhook",
        data={"From": "whatsapp:+8613800000020", "Body": "hi", "NumMedia": "0"},
        headers={"X-Twilio-Signature": "garbage"},
    )
    assert r.status_code == 403


def test_webhook_signature_missing(signed_client):
    r = signed_client.post(
        "/webhook",
        data={"From": "whatsapp:+8613800000022", "Body": "hi", "NumMedia": "0"},
    )
    assert r.status_code == 403


def test_webhook_signature_accepted(signed_client):
    validator = RequestValidator(settings.twilio_auth_token)
    url = "http://testserver/webhook"
    params = {"From": "whatsapp:+8613800000021", "Body": "hi", "NumMedia": "0"}
    sig = validator.compute_signature(url, params)
    r = signed_client.post("/webhook", data=params, headers={"X-Twilio-Signature": sig})
    assert r.status_code == 200


# ========== 数据库 ==========

def test_daily_limit_atomic(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "db_path", str(tmp_path / "atom.db"))
    init_db()
    user = "whatsapp:+8613800000030"
    allowed = 0
    denied = 0
    for _ in range(settings.daily_limit + 5):
        ok, _ = check_and_reserve_usage(user, settings.daily_limit)
        if ok: allowed += 1
        else: denied += 1
    assert allowed == settings.daily_limit
    assert denied == 5


def test_cross_day_reset(tmp_path, monkeypatch):
    import datetime
    import database as db_mod

    monkeypatch.setattr(settings, "db_path", str(tmp_path / "xday.db"))
    init_db()
    user = "whatsapp:+8613800000031"
    for _ in range(settings.daily_limit):
        check_and_reserve_usage(user, settings.daily_limit)
    ok, _ = check_and_reserve_usage(user, settings.daily_limit)
    assert ok is False

    real_date = datetime.date

    class FakeDate(real_date):
        @classmethod
        def today(cls):
            return real_date.today() + datetime.timedelta(days=1)

    monkeypatch.setattr(db_mod.datetime, "date", FakeDate)

    ok, remaining = check_and_reserve_usage(user, settings.daily_limit)
    assert ok is True
    assert remaining == settings.daily_limit - 1


# ========== 多语言 ==========

def test_set_language_zh(client):
    c, _ = client
    user = "whatsapp:+8613800000040"
    r = c.post("/webhook", data={"From": user, "Body": "lang: zh", "NumMedia": "0"})
    text = _decoded(r)
    assert r.status_code == 200
    assert "中文" in text
    assert get_user_profile(user)["ui_language"] == "zh"


def test_set_language_invalid(client):
    c, _ = client
    user = "whatsapp:+8613800000041"
    r = c.post("/webhook", data={"From": user, "Body": "lang: xx", "NumMedia": "0"})
    text = _decoded(r)
    assert r.status_code == 200
    assert "xx" in text  # echoes back the invalid code


def test_set_language_affects_subsequent_responses(client):
    c, _ = client
    user = "whatsapp:+8613800000042"
    c.post("/webhook", data={"From": user, "Body": "lang: ja", "NumMedia": "0"})
    r = c.post("/webhook", data={"From": user, "Body": "hello", "NumMedia": "0"})
    text = _decoded(r)
    assert "ようこそ" in text or "こんにちは" in text


# ========== 帮助命令 ==========

def test_help_command_english(client):
    c, _ = client
    user = "whatsapp:+15550000050"  # 美国号 + 英文 → 默认英文
    r = c.post("/webhook", data={"From": user, "Body": "help", "NumMedia": "0"})
    text = _decoded(r)
    assert r.status_code == 200
    assert "Help" in text
    assert "allergy:" in text
    assert "lang:" in text
    assert "currency:" in text
    # 包含全部支持语言代码
    assert "en, zh, zh-tw" in text


def test_help_command_chinese_alias(client):
    c, _ = client
    user = "whatsapp:+8613800000051"
    c.post("/webhook", data={"From": user, "Body": "lang: zh", "NumMedia": "0"})
    r = c.post("/webhook", data={"From": user, "Body": "帮助", "NumMedia": "0"})
    text = _decoded(r)
    assert r.status_code == 200
    assert "帮助菜单" in text
    assert "今日剩余" in text


def test_help_command_question_mark(client):
    c, _ = client
    user = "whatsapp:+15550000052"  # 美国号 → 默认英文
    r = c.post("/webhook", data={"From": user, "Body": "?", "NumMedia": "0"})
    text = _decoded(r)
    assert r.status_code == 200
    assert "Help" in text  # default English


def test_help_hint_in_onboarding(client):
    c, _ = client
    user = "whatsapp:+8613800000053"
    r = c.post("/webhook", data={"From": user, "Body": "hi", "NumMedia": "0"})
    text = _decoded(r)
    assert "`help`" in text  # hint mentions the command


# ========== 首次交互语言自动判定 ==========

def test_lang_detect_from_text_cjk():
    from language_detection import lang_from_text
    assert lang_from_text("你好") == "zh"
    assert lang_from_text("こんにちは") == "ja"
    assert lang_from_text("안녕하세요") == "ko"
    assert lang_from_text("สวัสดี") == "th"
    assert lang_from_text("مرحبا") == "ar"
    assert lang_from_text("नमस्ते") == "hi"
    assert lang_from_text("γειά") == "el"
    assert lang_from_text("привет") == "ru"
    # 越南语：拉丁 + 变音符
    assert lang_from_text("Xin chào, đây là") == "vi"
    # 纯拉丁/空 → None（交由国家码）
    assert lang_from_text("hello") is None
    assert lang_from_text("") is None
    assert lang_from_text(None) is None


def test_lang_detect_from_phone():
    from language_detection import lang_from_phone
    assert lang_from_phone("whatsapp:+8613812345678") == "zh"
    assert lang_from_phone("whatsapp:+886912345678") == "zh-tw"  # 3 位前缀优先
    assert lang_from_phone("whatsapp:+819012345678") == "ja"
    assert lang_from_phone("whatsapp:+6281234567890") == "id"
    assert lang_from_phone("whatsapp:+15551234567") is None  # +1 美国未映射
    assert lang_from_phone("") is None


def test_lang_detect_combiner_text_wins_over_phone():
    from language_detection import detect_initial_language
    supported = {"en", "zh", "zh-tw", "ja", "id", "es"}
    # 中国号 + 日文文字 → ja（文字优先）
    assert detect_initial_language("whatsapp:+8613...", "おはよう", supported) == "ja"


def test_lang_detect_zh_tw_refinement():
    from language_detection import detect_initial_language
    supported = {"en", "zh", "zh-tw"}
    # 台湾号 + 简体中文文字 → zh-tw（细粒度规则）
    assert detect_initial_language("whatsapp:+886912345678", "你好", supported) == "zh-tw"
    # 大陆号 + 中文文字 → zh
    assert detect_initial_language("whatsapp:+8613...", "你好", supported) == "zh"


def test_lang_detect_falls_back_to_phone_for_latin():
    from language_detection import detect_initial_language
    supported = {"en", "es", "de"}
    # 西班牙号 + 拉丁短文 → es（脚本检测落空，用国家码）
    assert detect_initial_language("whatsapp:+34612345678", "hola", supported) == "es"


def test_lang_detect_final_fallback_en():
    from language_detection import detect_initial_language
    supported = {"en", "zh"}
    # 美国号 + 英文 → en（脚本和国家码都落空）
    assert detect_initial_language("whatsapp:+15551234567", "hi", supported) == "en"


def test_webhook_first_visit_detects_lang_from_text(client):
    c, _ = client
    user = "whatsapp:+15551234599"  # 美国号
    r = c.post("/webhook", data={"From": user, "Body": "你好", "NumMedia": "0"})
    text = _decoded(r)
    assert r.status_code == 200
    # 应该是中文响应（脚本嗅探到 zh）
    assert "欢迎" in text or "您好" in text
    # 持久化到 profile
    assert get_user_profile(user)["ui_language"] == "zh"


def test_webhook_first_visit_detects_lang_from_phone(client):
    c, _ = client
    user = "whatsapp:+819012349999"  # 日本号 + 英文 body
    r = c.post("/webhook", data={"From": user, "Body": "hi", "NumMedia": "0"})
    text = _decoded(r)
    assert r.status_code == 200
    # 应该是日文响应（脚本落空，国家码 +81 → ja）
    assert "ようこそ" in text or "こんにちは" in text
    assert get_user_profile(user)["ui_language"] == "ja"


# ========== Location-aware：手机号国家映射 + location 命令 ==========

def test_country_from_phone_known():
    from language_detection import country_from_phone
    assert country_from_phone("whatsapp:+8613812345678") == "China"
    assert country_from_phone("whatsapp:+6281234567890") == "Indonesia"
    assert country_from_phone("whatsapp:+819012345678") == "Japan"


def test_country_from_phone_3digit_priority():
    """3 位前缀（如 971/886）必须优先于 2 位前缀匹配。"""
    from language_detection import country_from_phone
    assert country_from_phone("whatsapp:+971501234567") == "United Arab Emirates"
    assert country_from_phone("whatsapp:+966512345678") == "Saudi Arabia"
    assert country_from_phone("whatsapp:+886912345678") == "Taiwan"


def test_country_from_phone_nanp_north_america():
    """+1 是 NANP，包括 US/Canada/Caribbean —— 用'North America'兜底。"""
    from language_detection import country_from_phone
    res = country_from_phone("whatsapp:+15551234567")
    assert res in {"United States", "North America"}


def test_country_from_phone_unknown():
    from language_detection import country_from_phone
    assert country_from_phone("whatsapp:+99912345") is None
    assert country_from_phone("") is None
    assert country_from_phone("invalid") is None


def test_location_command_sets_destination(client):
    c, _ = client
    user = "whatsapp:+8613800000300"
    r = c.post("/webhook", data={"From": user, "Body": "location: Indonesia", "NumMedia": "0"})
    assert r.status_code == 200
    text = _decoded(r)
    assert "Indonesia" in text
    profile = get_user_profile(user)
    assert profile["destination_country"] == "Indonesia"


def test_location_command_alias_where(client):
    """where: 巴厘岛 是 location: 的同义词。"""
    c, _ = client
    user = "whatsapp:+8613800000301"
    r = c.post("/webhook", data={"From": user, "Body": "where: 巴厘岛", "NumMedia": "0"})
    assert r.status_code == 200
    profile = get_user_profile(user)
    assert profile["destination_country"] == "巴厘岛"


def test_location_command_clear(client):
    c, _ = client
    user = "whatsapp:+8613800000302"
    update_user_profile(user, destination_country="Japan")
    r = c.post("/webhook", data={"From": user, "Body": "location: clear", "NumMedia": "0"})
    assert r.status_code == 200
    profile = get_user_profile(user)
    assert not profile.get("destination_country")


def test_location_command_too_long(client):
    """destination_country 限长 64 字符，超过给提示。"""
    c, _ = client
    r = c.post("/webhook", data={
        "From": "whatsapp:+8613800000303",
        "Body": "location: " + "x" * 100,
        "NumMedia": "0",
    })
    assert r.status_code == 200
    text = _decoded(r)
    assert "64" in text


def test_location_passed_to_analyze(client):
    """用户设置了 destination_country 时，analyze_and_reply 接收该值。"""
    c, (fake_analyze, _) = client
    user = "whatsapp:+6281234567890"
    update_user_profile(user, allergen_list="peanut", destination_country="Bali")
    r = c.post("/webhook", data={
        "From": user, "NumMedia": "1",
        "MediaUrl0": "https://api.twilio.com/media/x.jpg",
    })
    assert r.status_code == 200
    fake_analyze.assert_awaited_once()
    kwargs = fake_analyze.await_args.kwargs
    assert kwargs.get("destination_country") == "Bali"
    assert kwargs.get("phone_country_hint") == "Indonesia"


def test_phone_country_hint_passed_without_destination(client):
    """没设置 destination 时也透传 phone_country_hint 作为兜底信号。"""
    c, (fake_analyze, _) = client
    user = "whatsapp:+8613812345670"
    update_user_profile(user, allergen_list="peanut")
    r = c.post("/webhook", data={
        "From": user, "NumMedia": "1",
        "MediaUrl0": "https://api.twilio.com/media/x.jpg",
    })
    assert r.status_code == 200
    kwargs = fake_analyze.await_args.kwargs
    assert not kwargs.get("destination_country")
    assert kwargs.get("phone_country_hint") == "China"


def test_visual_prompt_includes_location_hints():
    from ai_engine import _build_visual_prompt
    prompt = _build_visual_prompt(
        allergens="peanut", target_lang="zh",
        destination_country="Bali", phone_country_hint="Indonesia",
    )
    assert "Bali" in prompt
    assert "Indonesia" in prompt
    # precedence 注释必须出现（让模型知道优先用 bill 上的信号）
    pl = prompt.lower()
    assert ("trust the bill" in pl) or ("precedence" in pl) or ("priority" in pl)


def test_visual_prompt_omits_location_section_when_no_hints():
    """没有任何 location 信号时，提示词不应包含 location 区块标识。"""
    from ai_engine import _build_visual_prompt
    prompt = _build_visual_prompt(allergens="peanut", target_lang="zh")
    assert "Location hints" not in prompt


def test_visual_prompt_only_phone_hint_no_destination():
    """只有 phone_country_hint 时（用户没显式设置），prompt 仍包含该提示。"""
    from ai_engine import _build_visual_prompt
    prompt = _build_visual_prompt(
        allergens="peanut", target_lang="zh",
        phone_country_hint="China",
    )
    assert "China" in prompt


# ========== 口味偏好（dislike / like 软约束）==========

def test_dislike_command_sets(client):
    c, _ = client
    user = "whatsapp:+8613899900001"
    r = c.post("/webhook", data={"From": user, "Body": "dislike: 香菜, 内脏", "NumMedia": "0"})
    assert r.status_code == 200
    profile = get_user_profile(user)
    assert "香菜" in profile["disliked_ingredients"]
    assert "内脏" in profile["disliked_ingredients"]


def test_dislike_command_clear(client):
    c, _ = client
    user = "whatsapp:+8613899900002"
    update_user_profile(user, disliked_ingredients="香菜")
    r = c.post("/webhook", data={"From": user, "Body": "dislike: clear", "NumMedia": "0"})
    assert r.status_code == 200
    assert not get_user_profile(user).get("disliked_ingredients")


def test_dislike_command_fullwidth_colon(client):
    """复用 _PUNCT_NORMALIZE：中文全角冒号也能识别。"""
    c, _ = client
    user = "whatsapp:+8613899900003"
    r = c.post("/webhook", data={"From": user, "Body": "dislike：香菜", "NumMedia": "0"})
    assert r.status_code == 200
    assert "香菜" in get_user_profile(user)["disliked_ingredients"]


def test_like_command_sets(client):
    c, _ = client
    user = "whatsapp:+8613899900004"
    r = c.post("/webhook", data={"From": user, "Body": "like: 辣, 海鲜, 烤的", "NumMedia": "0"})
    assert r.status_code == 200
    profile = get_user_profile(user)
    assert "辣" in profile["liked_flavors"]
    assert "海鲜" in profile["liked_flavors"]


def test_like_command_clear(client):
    c, _ = client
    user = "whatsapp:+8613899900005"
    update_user_profile(user, liked_flavors="辣")
    r = c.post("/webhook", data={"From": user, "Body": "like: clear", "NumMedia": "0"})
    assert r.status_code == 200
    assert not get_user_profile(user).get("liked_flavors")


def test_preferences_too_long(client):
    """偏好长度上限：与 allergy 一致 200 字符。"""
    c, _ = client
    r = c.post("/webhook", data={
        "From": "whatsapp:+8613899900006",
        "Body": "dislike: " + "x" * 500,
        "NumMedia": "0",
    })
    assert r.status_code == 200
    text = _decoded(r)
    assert "200" in text


def test_preferences_passed_to_analyze(client):
    """像 allergens 一样，likes/dislikes 透传给 menu_service.analyze_and_reply。"""
    c, (fake_analyze, _) = client
    user = "whatsapp:+8613899900007"
    update_user_profile(
        user,
        allergen_list="peanut",
        disliked_ingredients="香菜, 内脏",
        liked_flavors="辣, 海鲜",
    )
    r = c.post("/webhook", data={
        "From": user, "NumMedia": "1",
        "MediaUrl0": "https://api.twilio.com/media/x.jpg",
    })
    assert r.status_code == 200
    kwargs = fake_analyze.await_args.kwargs
    assert "香菜" in kwargs.get("disliked_ingredients", "")
    assert "辣" in kwargs.get("liked_flavors", "")


def test_visual_prompt_includes_preferences():
    """_build_visual_prompt 收到 likes/dislikes 后在 prompt 里明确标注（软约束）。"""
    from ai_engine import _build_visual_prompt
    prompt = _build_visual_prompt(
        allergens="peanut", target_lang="zh",
        disliked_ingredients="香菜, 内脏",
        liked_flavors="辣, 海鲜",
    )
    assert "香菜" in prompt
    assert "海鲜" in prompt
    # 明确说明软约束（不剔除，仅排序）
    pl = prompt.lower()
    assert "soft" in pl or "preference" in pl or "deprioritize" in pl or "bias" in pl


def test_visual_prompt_omits_preference_section_when_none():
    """没有偏好时 prompt 不应有 preferences 区块标识。"""
    from ai_engine import _build_visual_prompt
    prompt = _build_visual_prompt(allergens="peanut", target_lang="zh")
    assert "User preferences" not in prompt


# ========== 多轮对话（menu_context 内自由问答）==========

def test_menu_qa_triggers_when_context_present(client, monkeypatch):
    """有 menu_context + 非命令文本 → 调度 menu_qa BackgroundTask。"""
    c, _ = client
    user = "whatsapp:+8613899900100"
    update_user_profile(user, ui_language="zh")

    # 先模拟一份 menu_context
    from main import _save_menu_context, app as fastapi_app
    _save_menu_context(fastapi_app, user, [
        {"seq": 1, "original_number": "1", "original_name": "Nasi Goreng",
         "translated_name": "印尼炒饭", "safety": "safe"},
        {"seq": 2, "original_number": "2", "original_name": "Sate",
         "translated_name": "沙嗲", "safety": "caution"},
    ])

    qa_calls: list[dict] = []

    async def fake_qa(*_args, **kwargs):
        qa_calls.append(kwargs)

    monkeypatch.setattr(menu_svc_mod, "generate_menu_qa_and_reply", fake_qa)

    r = c.post("/webhook", data={
        "From": user,
        "Body": "哪道最便宜?",
        "NumMedia": "0",
    })
    assert r.status_code == 200
    assert len(qa_calls) == 1
    assert qa_calls[0]["question"] == "哪道最便宜?"
    assert qa_calls[0]["user_lang"] == "zh"
    assert len(qa_calls[0]["dishes"]) == 2


def test_menu_qa_skipped_when_no_context(client, monkeypatch):
    """没有 menu_context 时，普通文本走 onboarding fallback，不调 qa。"""
    c, _ = client
    user = "whatsapp:+8613899900101"
    update_user_profile(user, ui_language="zh")

    qa_calls: list[dict] = []

    async def fake_qa(*_args, **kwargs):
        qa_calls.append(kwargs)

    monkeypatch.setattr(menu_svc_mod, "generate_menu_qa_and_reply", fake_qa)

    r = c.post("/webhook", data={
        "From": user,
        "Body": "随便问问",
        "NumMedia": "0",
    })
    assert r.status_code == 200
    assert qa_calls == []
    # 应走 fallback：含 welcome_back 关键字
    text = _decoded(r)
    assert "您好" in text or "Hello" in text


def test_menu_qa_skipped_for_greetings(client, monkeypatch):
    """问候词（hi/hello/你好/嗨）即使有 menu_context 也不进入 QA，避免误伤。"""
    c, _ = client
    user = "whatsapp:+8613899900102"
    update_user_profile(user, ui_language="zh")

    from main import _save_menu_context, app as fastapi_app
    _save_menu_context(fastapi_app, user, [
        {"seq": 1, "original_number": "1", "original_name": "X",
         "translated_name": "X", "safety": "safe"},
    ])

    qa_calls: list = []

    async def fake_qa(*_args, **_kwargs):
        qa_calls.append(1)

    monkeypatch.setattr(menu_svc_mod, "generate_menu_qa_and_reply", fake_qa)

    for greeting in ("hi", "Hello", "你好", "嗨"):
        c.post("/webhook", data={
            "From": user, "Body": greeting, "NumMedia": "0",
        })
    assert qa_calls == [], "greetings must not route to QA"


def test_menu_qa_does_not_consume_quota(client, monkeypatch):
    """多轮对话不计入每日图片配额（与 tell N 一致）。"""
    c, _ = client
    user = "whatsapp:+8613899900103"
    update_user_profile(user, ui_language="zh")

    from main import _save_menu_context, app as fastapi_app
    _save_menu_context(fastapi_app, user, [
        {"seq": 1, "original_number": "1", "original_name": "X",
         "translated_name": "X", "safety": "safe"},
    ])

    async def fake_qa(*_args, **_kwargs):
        pass
    monkeypatch.setattr(menu_svc_mod, "generate_menu_qa_and_reply", fake_qa)

    profile_before = get_user_profile(user)
    count_before = (profile_before or {}).get("daily_usage_count") or 0

    c.post("/webhook", data={
        "From": user, "Body": "哪道更便宜?", "NumMedia": "0",
    })

    profile_after = get_user_profile(user)
    count_after = (profile_after or {}).get("daily_usage_count") or 0
    assert count_after == count_before, "menu_qa must not increment daily quota"


def test_menu_qa_too_long_question_rejected(client, monkeypatch):
    """超长问题（>200 字符）不应调度 QA，给提示。"""
    c, _ = client
    user = "whatsapp:+8613899900104"
    update_user_profile(user, ui_language="zh")

    from main import _save_menu_context, app as fastapi_app
    _save_menu_context(fastapi_app, user, [
        {"seq": 1, "original_number": "1", "original_name": "X",
         "translated_name": "X", "safety": "safe"},
    ])

    qa_calls: list = []

    async def fake_qa(*_args, **_kwargs):
        qa_calls.append(1)
    monkeypatch.setattr(menu_svc_mod, "generate_menu_qa_and_reply", fake_qa)

    r = c.post("/webhook", data={
        "From": user, "Body": "x" * 300, "NumMedia": "0",
    })
    assert r.status_code == 200
    assert qa_calls == [], "long question should not trigger QA"


@pytest.mark.asyncio
async def test_answer_menu_question_calls_gemini(monkeypatch):
    """menu_qa.answer_menu_question 调 Gemini text 返回 str（成功路径）。"""
    import menu_qa

    fake_response = MagicMock()
    fake_response.text = "Sate 沙嗲 看起来最辣，符合你的口味。"

    async def fake_generate(*_args, **_kwargs):
        return fake_response

    monkeypatch.setattr(menu_qa._client.aio.models, "generate_content", fake_generate)

    result = await menu_qa.answer_menu_question(
        question="哪道最辣?",
        dishes=[
            {"seq": 1, "original_name": "Nasi Goreng", "translated_name": "印尼炒饭", "safety": "safe"},
            {"seq": 2, "original_name": "Sate", "translated_name": "沙嗲", "safety": "caution"},
        ],
        user_lang="zh",
        allergens="peanut",
        likes="辣",
        dislikes="香菜",
        destination_country=None,
    )
    assert "沙嗲" in result or "Sate" in result


@pytest.mark.asyncio
async def test_answer_menu_question_friendly_fallback_on_error(monkeypatch):
    """Gemini 出错时，menu_qa 返回友好的 str（不抛）。"""
    import menu_qa
    from google.genai import errors as genai_errors

    async def fake_generate(*_args, **_kwargs):
        raise genai_errors.APIError(429, {"error": {"message": "rate limit"}})

    monkeypatch.setattr(menu_qa._client.aio.models, "generate_content", fake_generate)

    result = await menu_qa.answer_menu_question(
        question="哪道辣?", dishes=[{"seq": 1, "original_name": "X",
        "translated_name": "X", "safety": "safe"}],
        user_lang="zh", allergens="", likes=None, dislikes=None,
        destination_country=None,
    )
    assert isinstance(result, str)
    assert "⚠️" in result


# ========== 货币设置 ==========

def test_set_currency(client):
    c, _ = client
    user = "whatsapp:+8613800000050"
    r = c.post("/webhook", data={"From": user, "Body": "currency: JPY", "NumMedia": "0"})
    text = _decoded(r)
    assert r.status_code == 200
    assert "JPY" in text
    assert get_user_profile(user)["home_currency"] == "JPY"


def test_set_currency_invalid(client):
    c, _ = client
    user = "whatsapp:+8613800000051"
    r = c.post("/webhook", data={"From": user, "Body": "currency: XXXX", "NumMedia": "0"})
    text = _decoded(r)
    assert r.status_code == 200
    assert "XXXX" in text


def test_image_enqueue_with_custom_lang_currency(client):
    c, (fake_analyze, _) = client
    user = "whatsapp:+8613800000060"
    update_user_profile(user, allergen_list="shrimp", ui_language="ja", home_currency="JPY")

    r = c.post("/webhook", data={
        "From": user,
        "NumMedia": "1",
        "MediaUrl0": "https://api.twilio.com/media/abc.jpg",
    })
    assert r.status_code == 200
    fake_analyze.assert_awaited_once()
    kwargs = fake_analyze.await_args.kwargs
    assert kwargs["target_lang"] == "ja"
    assert kwargs["home_currency"] == "JPY"


# ========== i18n ==========

def test_i18n_template_fallback():
    from i18n import t
    # 不支持的语言 fallback 到英文
    result = t("welcome_new", "xx")
    assert "Welcome" in result


def test_i18n_format_vars():
    from i18n import t
    result = t("allergy_too_long", "en", max_len=200)
    assert "200" in result


# ========== 知识库（Phase 2） ==========

def test_kb_load(tmp_path, monkeypatch):
    """菜谱 JSON 可以导入 SQLite。"""
    from knowledge_base import load_all_dishes, load_knowledge_base
    monkeypatch.setattr(settings, "db_path", str(tmp_path / "kb.db"))
    init_db()
    count = load_knowledge_base()
    assert count >= 20
    all_dishes = load_all_dishes()
    assert len(all_dishes) == count


def test_kb_match_nasi_goreng(tmp_path, monkeypatch):
    """Nasi Goreng 查询应命中对应菜条目。"""
    from knowledge_base import find_matching_dishes, load_knowledge_base
    monkeypatch.setattr(settings, "db_path", str(tmp_path / "kb.db"))
    init_db()
    load_knowledge_base()
    matches = find_matching_dishes(["Nasi Goreng Ayam"])
    assert len(matches) > 0
    assert any("nasi goreng" in m.name_local.lower() for m in matches)


def test_kb_rendang_peanut_warning(tmp_path, monkeypatch):
    """Rendang 的 conditional allergens 应含 peanut，供 Gemini 做判断。"""
    from knowledge_base import find_matching_dishes, load_knowledge_base
    monkeypatch.setattr(settings, "db_path", str(tmp_path / "kb.db"))
    init_db()
    load_knowledge_base()
    matches = find_matching_dishes(["Rendang"])
    assert any(m.id == "rendang" for m in matches)
    rendang = next(m for m in matches if m.id == "rendang")
    joined = " ".join(rendang.allergens_conditional).lower()
    assert "peanut" in joined


def test_kb_grounding_context(tmp_path, monkeypatch):
    """build_grounding_context 产出的文本可作为 prompt 注入。"""
    from knowledge_base import build_grounding_context, load_all_dishes, load_knowledge_base
    monkeypatch.setattr(settings, "db_path", str(tmp_path / "kb.db"))
    init_db()
    load_knowledge_base()
    ctx_text = build_grounding_context(load_all_dishes())
    assert "VERIFIED" in ctx_text
    assert "Nasi Goreng" in ctx_text
    assert "halal" in ctx_text.lower()


def test_kb_pad_thai_not_halal(tmp_path, monkeypatch):
    """Pad Thai 应标记为非 halal。"""
    from knowledge_base import find_matching_dishes, load_knowledge_base
    monkeypatch.setattr(settings, "db_path", str(tmp_path / "kb.db"))
    init_db()
    load_knowledge_base()
    matches = find_matching_dishes(["Pad Thai"])
    pad_thai = next((m for m in matches if m.id == "pad-thai"), None)
    assert pad_thai is not None
    assert pad_thai.is_halal is False


# ========== Phase 3: 点餐话术 + 数据管理 ==========

def test_delete_all_clears_profile(client):
    c, _ = client
    user = "whatsapp:+8613800000070"
    update_user_profile(user, allergen_list="peanut", ui_language="zh")
    assert get_user_profile(user) is not None

    r = c.post("/webhook", data={"From": user, "Body": "delete: all", "NumMedia": "0"})
    text = _decoded(r)
    assert r.status_code == 200
    assert "删除" in text or "deleted" in text.lower()
    assert get_user_profile(user) is None


def test_delete_invalid_arg(client):
    c, _ = client
    r = c.post("/webhook", data={
        "From": "whatsapp:+8613800000071",
        "Body": "delete: something",
        "NumMedia": "0",
    })
    text = _decoded(r)
    assert r.status_code == 200
    assert "delete: all" in text


def test_delete_all_cascades(client):
    """delete: all 应级联删除菜单历史、收藏和消费记录。"""
    c, _ = client
    import database as db
    user = "whatsapp:+8613800000072"
    db.update_user_profile(user, allergen_list="peanut", target_language="zh")
    profile = db.get_user_profile(user)
    uid = profile["id"]

    # 创建菜单历史
    sid = db.create_menu_session(user_id=uid, image_type="menu", status="completed", result_text="r", report_json=None)
    db.create_menu_dish(sid, 1, "1", "Nasi", "炒饭", "safe", None, None)
    dish = db.get_menu_dish_by_session_and_seq(sid, 1)
    # 创建收藏和消费记录
    db.create_favorite(uid, dish["id"])
    db.create_order(uid, dish_name="Nasi")

    r = c.post("/webhook", data={"From": user, "Body": "delete: all", "NumMedia": "0"})
    text = _decoded(r)
    assert r.status_code == 200
    assert db.get_user_profile(user) is None
    assert db.get_menu_session_by_id(sid) is None
    assert len(db.get_favorites_by_user(uid)) == 0
    assert len(db.get_orders_by_user(uid)) == 0


def test_whatsapp_save_favorite(client):
    c, _ = client
    import database as db
    user = "whatsapp:+8613800000073"
    db.update_user_profile(user, target_language="zh")
    uid = db.get_user_profile(user)["id"]
    sid = db.create_menu_session(user_id=uid, image_type="menu", status="completed", result_text="r", report_json=None)
    db.create_menu_dish(sid, 1, "1", "Nasi Goreng", "印尼炒饭", "safe", None, None)

    r = c.post("/webhook", data={"From": user, "Body": "save 1", "NumMedia": "0"})
    text = _decoded(r)
    assert r.status_code == 200
    assert "收藏" in text or "Saved" in text
    favs = db.get_favorites_by_user(uid)
    assert len(favs) == 1
    assert favs[0]["original_name"] == "Nasi Goreng"


def test_whatsapp_save_invalid(client):
    c, _ = client
    import database as db
    user = "whatsapp:+8613800000074"
    db.update_user_profile(user, target_language="zh")
    uid = db.get_user_profile(user)["id"]
    sid = db.create_menu_session(user_id=uid, image_type="menu", status="completed", result_text="r", report_json=None)
    db.create_menu_dish(sid, 1, "1", "Nasi", "炒饭", "safe", None, None)

    r = c.post("/webhook", data={"From": user, "Body": "save 99", "NumMedia": "0"})
    text = _decoded(r)
    assert r.status_code == 200
    assert "无效" in text or "Invalid" in text


def test_whatsapp_favorites_list(client):
    c, _ = client
    import database as db
    user = "whatsapp:+8613800000075"
    db.update_user_profile(user, target_language="zh")
    uid = db.get_user_profile(user)["id"]
    sid = db.create_menu_session(user_id=uid, image_type="menu", status="completed", result_text="r", report_json=None)
    db.create_menu_dish(sid, 1, "1", "Sate", "沙嗲", "safe", None, None)
    dish = db.get_menu_dish_by_session_and_seq(sid, 1)
    db.create_favorite(uid, dish["id"])

    r = c.post("/webhook", data={"From": user, "Body": "favorites", "NumMedia": "0"})
    text = _decoded(r)
    assert r.status_code == 200
    assert "Sate" in text or "沙嗲" in text


def test_whatsapp_favorites_empty(client):
    c, _ = client
    user = "whatsapp:+8613800000076"
    r = c.post("/webhook", data={"From": user, "Body": "favorites", "NumMedia": "0"})
    text = _decoded(r)
    assert r.status_code == 200
    assert "暂无" in text or "No favorites" in text


def test_whatsapp_record_order(client):
    c, _ = client
    import database as db
    user = "whatsapp:+8613800000077"
    db.update_user_profile(user, target_language="zh")
    uid = db.get_user_profile(user)["id"]

    r = c.post("/webhook", data={"From": user, "Body": "ate Pad Thai at Mamak 15 MYR", "NumMedia": "0"})
    text = _decoded(r)
    assert r.status_code == 200
    assert "Pad Thai" in text
    orders = db.get_orders_by_user(uid)
    assert len(orders) == 1
    assert orders[0]["dish_name"] == "Pad Thai at Mamak 15 MYR"


def test_whatsapp_records_list(client):
    c, _ = client
    import database as db
    user = "whatsapp:+8613800000078"
    db.update_user_profile(user, target_language="zh")
    uid = db.get_user_profile(user)["id"]
    db.create_order(uid, dish_name="Roti Canai", restaurant_name="Mamak", price_original="5 MYR")

    r = c.post("/webhook", data={"From": user, "Body": "records", "NumMedia": "0"})
    text = _decoded(r)
    assert r.status_code == 200
    assert "Roti Canai" in text


def test_whatsapp_records_empty(client):
    c, _ = client
    user = "whatsapp:+8613800000079"
    r = c.post("/webhook", data={"From": user, "Body": "records", "NumMedia": "0"})
    text = _decoded(r)
    assert r.status_code == 200
    assert "暂无" in text or "No consumption" in text


def test_order_without_recent_menu(client):
    c, _ = client
    r = c.post("/webhook", data={
        "From": "whatsapp:+8613800000072",
        "Body": "order 1",
        "NumMedia": "0",
    })
    text = _decoded(r)
    assert r.status_code == 200
    assert "30" in text or "min" in text.lower() or "分钟" in text


def test_order_with_menu_context_enqueues_phrase(client):
    """保存菜单上下文后，回复 'order 1,2' 应触发 generate_phrase BackgroundTask。"""
    c, (_, fake_phrase) = client
    user = "whatsapp:+8613800000073"
    update_user_profile(user, allergen_list="peanut", ui_language="en")

    # menu_context 升级为 list[dict]，order N 引用列表序号，后端从 dict 拿 original_name
    c.app.state.menu_context[user] = (time.time(), [
        {"seq": 1, "original_number": "5", "original_name": "Nasi Goreng",
         "translated_name": "Fried Rice", "safety": "safe"},
        {"seq": 2, "original_number": None, "original_name": "Rendang",
         "translated_name": "Beef Rendang", "safety": "caution"},
        {"seq": 3, "original_number": "7", "original_name": "Sate Ayam",
         "translated_name": "Chicken Satay", "safety": "safe"},
    ])

    r = c.post("/webhook", data={"From": user, "Body": "order 1,3", "NumMedia": "0"})
    text = _decoded(r)
    assert r.status_code == 200
    fake_phrase.assert_awaited_once()
    kwargs = fake_phrase.await_args.kwargs
    assert kwargs["whatsapp_id"] == user
    assert kwargs["dish_names"] == ["Nasi Goreng", "Sate Ayam"]
    assert kwargs["allergens"] == "peanut"


def test_order_invalid_index(client):
    c, _ = client
    user = "whatsapp:+8613800000074"
    c.app.state.menu_context[user] = (time.time(), [
        {"seq": 1, "original_number": None, "original_name": "Dish A",
         "translated_name": "甲", "safety": "safe"},
        {"seq": 2, "original_number": None, "original_name": "Dish B",
         "translated_name": "乙", "safety": "safe"},
    ])

    r = c.post("/webhook", data={"From": user, "Body": "order 99", "NumMedia": "0"})
    text = _decoded(r)
    assert "2" in text


def test_order_single_digit(client):
    """'1' 单个数字应等价于 'order 1'。"""
    c, (_, fake_phrase) = client
    user = "whatsapp:+8613800000075"
    c.app.state.menu_context[user] = (time.time(), [
        {"seq": 1, "original_number": None, "original_name": "Dish X",
         "translated_name": "X", "safety": "safe"},
        {"seq": 2, "original_number": None, "original_name": "Dish Y",
         "translated_name": "Y", "safety": "safe"},
    ])

    r = c.post("/webhook", data={"From": user, "Body": "2", "NumMedia": "0"})
    assert r.status_code == 200
    fake_phrase.assert_awaited_once()
    kwargs = fake_phrase.await_args.kwargs
    assert kwargs["dish_names"] == ["Dish Y"]


def test_disclaimer_template():
    from i18n import t
    en_disc = t("disclaimer", "en")
    zh_disc = t("disclaimer", "zh")
    assert "reference" in en_disc.lower()
    assert "参考" in zh_disc


# ========== i18n 新增 key 完整性 ==========

_NEW_I18N_KEYS = [
    "photo_tips_full",
    "photo_tips_short",
    "generating_lore",
    "tell_invalid",
    "tell_no_menu_or_invalid",
    "dish_list_legend",
    "risk_summary_label",
    "top3_label",
    "dish_report_label",
    "bill_report_label",
    "unknown_image_hint",
    "location_set_ok",
    "location_cleared",
    "location_too_long",
    "dislike_set_ok",
    "dislike_cleared",
    "like_set_ok",
    "like_cleared",
    "answering_question",
]

_SUPPORTED_LANGS = [
    "en", "zh", "zh-tw", "ja", "ko",
    "es", "de", "fr", "ru", "it", "pt", "nl", "pl", "sv", "da", "no", "fi", "cs", "hu",
    "el", "tr", "uk", "ar", "he",
    "hi", "vi", "th", "id", "ms", "tl",
]


@pytest.mark.parametrize("key", _NEW_I18N_KEYS)
@pytest.mark.parametrize("lang", _SUPPORTED_LANGS)
def test_new_i18n_key_resolves_per_lang(key, lang):
    """每个新增 key 在每种支持语言下都必须返回非空字符串，
    且不能 fallback 到 'missing template' 标记。"""
    from i18n import t
    text = t(key, lang, dish="TEST_DISH", max_index=5, country="TEST_COUNTRY",
            max_len=64, ingredients="TEST_INGREDIENTS", flavors="TEST_FLAVORS")
    assert text, f"empty text for key={key} lang={lang}"
    assert "missing template" not in text, f"missing key={key} lang={lang}"


def test_dish_list_legend_contains_command_hints():
    """报告末尾说明必须提及 order 和 tell 两种命令，便于用户发现功能。"""
    from i18n import t
    en = t("dish_list_legend", "en")
    zh = t("dish_list_legend", "zh")
    assert "order" in en and "tell" in en
    assert "order" in zh and "tell" in zh


def test_photo_tips_full_mentions_key_concepts():
    """详细 tips 至少包含 4 个核心关键词（整页 / 多页 / 光线 / 反光）的一种翻译变体。"""
    from i18n import t
    zh = t("photo_tips_full", "zh")
    assert "整页" in zh
    assert "多页" in zh or "多张" in zh
    assert "光" in zh
    assert "反光" in zh


# ========== Pydantic schema 单元测试 ==========

def test_dish_schema_minimum_fields():
    """Dish 模型最小字段集：seq + original_name + translated_name + safety 必填，
    其余字段都有合理默认值。"""
    from ai_engine import Dish, DishSafety
    d = Dish(
        seq=1,
        original_name="Nasi Goreng",
        translated_name="印尼炒饭",
        safety=DishSafety.SAFE,
    )
    assert d.original_number is None
    assert d.safety_reason is None
    assert d.attributes == []
    assert d.allergens == []
    assert d.spice_level == 0
    assert d.price_original is None
    assert d.price_converted is None
    assert d.is_top_pick is False


def test_dish_schema_spice_level_bounds():
    """spice_level 必须在 0-3 之间。"""
    from ai_engine import Dish, DishSafety
    from pydantic import ValidationError

    Dish(seq=1, original_name="A", translated_name="A", safety=DishSafety.SAFE, spice_level=0)
    Dish(seq=1, original_name="A", translated_name="A", safety=DishSafety.SAFE, spice_level=3)
    with pytest.raises(ValidationError):
        Dish(seq=1, original_name="A", translated_name="A", safety=DishSafety.SAFE, spice_level=4)
    with pytest.raises(ValidationError):
        Dish(seq=1, original_name="A", translated_name="A", safety=DishSafety.SAFE, spice_level=-1)


def test_menu_report_with_top3_reasons():
    """MenuReport 的 top3_reasons 是 list[TopPickReason]，每项有 seq + reason。"""
    from ai_engine import Dish, DishSafety, MenuReport, TopPickReason
    r = MenuReport(
        risk_summary="一切安全",
        dishes=[
            Dish(seq=1, original_name="A", translated_name="甲", safety=DishSafety.SAFE),
        ],
        top3_reasons=[TopPickReason(seq=1, reason="经典首选")],
    )
    assert r.dishes[0].seq == 1
    assert r.top3_reasons[0].reason == "经典首选"
    assert r.cultural_note is None


def test_dish_attribute_enum_values():
    """DishAttribute 枚举字符串值必须与 spec 一致。"""
    from ai_engine import DishAttribute
    assert DishAttribute.VEGAN.value == "Vegan"
    assert DishAttribute.HALAL.value == "Halal"
    assert DishAttribute.GLUTEN_FREE.value == "GF"
    assert DishAttribute.DAIRY_FREE.value == "DF"
    assert DishAttribute.NUT_FREE.value == "NF"
    assert DishAttribute.KOSHER.value == "Kosher"
    assert DishAttribute.VEGETARIAN.value == "Vegetarian"


def test_allergen_enum_values():
    """Allergen 枚举的字符串值采用国际通用名（EU FIC Annex II / FDA Top 9 命名）。"""
    from ai_engine import Allergen
    assert Allergen.PEANUT.value == "Peanut"
    assert Allergen.TREE_NUT.value == "Tree Nut"
    assert Allergen.MILK.value == "Milk"
    assert Allergen.EGG.value == "Egg"
    assert Allergen.SOY.value == "Soy"
    assert Allergen.WHEAT.value == "Wheat"
    assert Allergen.FISH.value == "Fish"
    assert Allergen.SHELLFISH.value == "Shellfish"
    assert Allergen.MOLLUSK.value == "Mollusk"
    assert Allergen.SESAME.value == "Sesame"


# ========== 全程陪餐：DishReport / BillReport / VisualReport schema ==========

def test_image_type_enum_values():
    """ImageType 枚举字符串值是判别 union 的 discriminator key。"""
    from ai_engine import ImageType
    assert ImageType.MENU.value == "menu"
    assert ImageType.DISH.value == "dish"
    assert ImageType.BILL.value == "bill"
    assert ImageType.UNKNOWN.value == "unknown"


def test_dish_report_minimum_fields():
    """DishReport 最小字段：overall_assessment 必填，其余有默认值。"""
    from ai_engine import DishReport
    d = DishReport(overall_assessment="Looks like a classic Nasi Goreng.")
    assert d.original_name is None
    assert d.translated_name is None
    assert d.looks_authentic is True  # 默认乐观判断
    assert d.visible_ingredients == []
    assert d.allergen_risks == []
    assert d.portion_note is None
    assert d.hygiene_caution is None


def test_dish_report_with_allergen_risks():
    """DishReport 的 allergen_risks 是 list[Allergen]，复用国际通用枚举。"""
    from ai_engine import Allergen, DishReport
    d = DishReport(
        original_name="Sate",
        translated_name="沙嗲",
        looks_authentic=True,
        visible_ingredients=["chicken skewer", "peanut sauce"],
        allergen_risks=[Allergen.PEANUT],
        overall_assessment="经典印尼沙嗲，含明显花生酱。",
    )
    assert d.allergen_risks == [Allergen.PEANUT]
    assert "peanut sauce" in d.visible_ingredients


def test_bill_item_schema():
    """BillItem 是账单明细：名称可选（账单字迹模糊时），价格必填。"""
    from ai_engine import BillItem
    item = BillItem(name="Nasi Goreng", price="50K IDR")
    assert item.name == "Nasi Goreng"
    assert item.price == "50K IDR"
    # 名称模糊时允许 None
    blank = BillItem(price="30K IDR")
    assert blank.name is None


def test_bill_report_minimum_fields():
    """BillReport 最小字段：total + tipping_advice 必填。"""
    from ai_engine import BillReport
    b = BillReport(total="150K IDR", tipping_advice="印尼无强制小费习俗。")
    assert b.items == []
    assert b.subtotal is None
    assert b.service_charge is None
    assert b.tax is None
    assert b.total_converted is None
    assert b.anomaly_warnings == []


def test_bill_report_with_full_fields():
    from ai_engine import BillItem, BillReport
    b = BillReport(
        items=[
            BillItem(name="Nasi Goreng", price="50K IDR"),
            BillItem(name="Es Teh", price="15K IDR"),
        ],
        subtotal="65K IDR",
        service_charge="6.5K IDR (10%)",
        tax="7.15K IDR (11%)",
        total="78.65K IDR",
        total_converted="38 CNY",
        tipping_advice="账单已含 10% 服务费，无需另付小费。",
        anomaly_warnings=["Es Teh 比菜单贵 5K"],
    )
    assert b.total == "78.65K IDR"
    assert len(b.items) == 2
    assert b.anomaly_warnings == ["Es Teh 比菜单贵 5K"]


def test_visual_report_routes_menu():
    """image_type=menu 时，menu_report 必填，其余子报告为 None。"""
    from ai_engine import Dish, DishSafety, ImageType, MenuReport, VisualReport
    v = VisualReport(
        image_type=ImageType.MENU,
        menu_report=MenuReport(
            risk_summary="ok",
            dishes=[Dish(seq=1, original_name="A", translated_name="甲",
                         safety=DishSafety.SAFE)],
        ),
    )
    assert v.image_type == ImageType.MENU
    assert v.menu_report is not None
    assert v.dish_report is None
    assert v.bill_report is None


def test_visual_report_routes_dish():
    from ai_engine import DishReport, ImageType, VisualReport
    v = VisualReport(
        image_type=ImageType.DISH,
        dish_report=DishReport(overall_assessment="经典印尼炒饭。"),
    )
    assert v.image_type == ImageType.DISH
    assert v.dish_report is not None
    assert v.menu_report is None
    assert v.bill_report is None


def test_visual_report_routes_bill():
    from ai_engine import BillReport, ImageType, VisualReport
    v = VisualReport(
        image_type=ImageType.BILL,
        bill_report=BillReport(total="100K IDR", tipping_advice="N/A"),
    )
    assert v.image_type == ImageType.BILL
    assert v.bill_report is not None
    assert v.menu_report is None
    assert v.dish_report is None


def test_visual_report_unknown_with_hint():
    """image_type=unknown 时，routing_note 给用户一个友好提示。"""
    from ai_engine import ImageType, VisualReport
    v = VisualReport(
        image_type=ImageType.UNKNOWN,
        routing_note="看起来这张图不是菜单/菜品/账单，能换一张清晰一点的吗？",
    )
    assert v.image_type == ImageType.UNKNOWN
    assert v.routing_note is not None
    assert v.menu_report is None
    assert v.dish_report is None
    assert v.bill_report is None


# ========== renderer.py 单元测试 ==========

def _sample_menu_report():
    """构造覆盖 safe/caution/unsafe + 编号/无编号 + 辣度/top_pick + 价格的样本。"""
    from ai_engine import Allergen, Dish, DishSafety, DishAttribute, MenuReport, TopPickReason
    return MenuReport(
        risk_summary="2 dishes contain peanuts.",
        dishes=[
            Dish(
                seq=1,
                original_number="5",
                original_name="Gado-Gado",
                translated_name="印尼蔬菜沙拉",
                safety=DishSafety.SAFE,
                attributes=[DishAttribute.VEGAN, DishAttribute.GLUTEN_FREE],
                allergens=[Allergen.PEANUT],
                price_original="50K IDR",
                price_converted="23 CNY",
                is_top_pick=True,
            ),
            Dish(
                seq=2,
                original_number="7",
                original_name="Sate Babi",
                translated_name="猪肉沙嗲",
                safety=DishSafety.UNSAFE,
                safety_reason="含花生酱",
                attributes=[DishAttribute.DAIRY_FREE],
                allergens=[Allergen.PEANUT],
                price_original="45K IDR",
                price_converted="21 CNY",
            ),
            Dish(
                seq=3,
                original_name="Ikan Bakar",
                translated_name="烤鱼",
                safety=DishSafety.CAUTION,
                safety_reason="可能含虾酱",
                attributes=[DishAttribute.HALAL, DishAttribute.GLUTEN_FREE],
                allergens=[Allergen.SHELLFISH, Allergen.FISH],
                spice_level=2,
                price_original="80K IDR",
            ),
        ],
        top3_reasons=[
            TopPickReason(seq=1, reason="唯一对花生过敏者也安全的素食选项"),
        ],
        cultural_note="椰风海韵的标准印尼套餐组合",
    )


def test_renderer_safety_icons():
    from renderer import render_menu_report
    text = render_menu_report(_sample_menu_report(), "zh")
    assert "✅" in text
    assert "❌" in text
    assert "⚠️" in text


def test_renderer_preserves_original_dish_name():
    from renderer import render_menu_report
    text = render_menu_report(_sample_menu_report(), "zh")
    assert "*Gado-Gado*" in text
    assert "*Sate Babi*" in text
    assert "*Ikan Bakar*" in text


def test_renderer_emits_hash_number_for_numbered_dishes():
    from renderer import render_menu_report
    text = render_menu_report(_sample_menu_report(), "zh")
    assert "#5" in text
    assert "#7" in text
    assert "#None" not in text


def test_renderer_emits_attribute_labels():
    from renderer import render_menu_report
    text = render_menu_report(_sample_menu_report(), "zh")
    assert "[Vegan]" in text
    assert "[GF]" in text
    assert "[Halal]" in text
    assert "[DF]" in text


def test_renderer_emits_allergen_text_label():
    """过敏原用 'Contains: Peanut, Shellfish' 文字标签，不再用 emoji。"""
    from renderer import render_menu_report
    text = render_menu_report(_sample_menu_report(), "zh")
    # dish 1 含 Peanut
    line1 = [ln for ln in text.split("\n") if ln.startswith("1.")][0]
    assert "Contains:" in line1
    assert "Peanut" in line1
    # dish 3 含 Shellfish + Fish
    line3 = [ln for ln in text.split("\n") if ln.startswith("3.")][0]
    assert "Shellfish" in line3
    assert "Fish" in line3
    # 不再使用过敏原 emoji
    assert "🥜" not in text
    assert "🦐" not in text


def test_renderer_emits_spice_emojis():
    from renderer import render_menu_report
    text = render_menu_report(_sample_menu_report(), "zh")
    assert "🌶️🌶️" in text
    line1 = [ln for ln in text.split("\n") if ln.startswith("1.")][0]
    assert "🌶️" not in line1


def test_renderer_emits_top_pick_star():
    from renderer import render_menu_report
    text = render_menu_report(_sample_menu_report(), "zh")
    line1 = [ln for ln in text.split("\n") if ln.startswith("1.")][0]
    assert "🌟" in line1


def test_renderer_emits_price_with_conversion():
    from renderer import render_menu_report
    text = render_menu_report(_sample_menu_report(), "zh")
    assert "50K IDR" in text
    assert "23 CNY" in text


def test_renderer_emits_top3_block_with_reason():
    from renderer import render_menu_report
    text = render_menu_report(_sample_menu_report(), "zh")
    assert "TOP 3" in text
    assert "Gado-Gado" in text
    assert "唯一对花生过敏者也安全的素食选项" in text


def test_renderer_emits_legend_and_disclaimer():
    from renderer import render_menu_report
    text = render_menu_report(_sample_menu_report(), "zh")
    assert "#N" in text
    assert "order" in text and "tell" in text


def test_renderer_no_triple_consecutive_newlines():
    """渲染输出中不应出现三个连续换行（即两个连续空行），保证 WhatsApp 视觉无断裂。"""
    from renderer import render_menu_report
    text = render_menu_report(_sample_menu_report(), "zh")
    assert "\n\n\n" not in text, f"found triple newline:\n{text!r}"


def test_renderer_skips_top3_block_for_single_dish_menu():
    """单道菜的菜单不应展示 TOP 3 推荐区块（推荐唯一选项无意义）。"""
    from ai_engine import Dish, DishSafety, MenuReport, TopPickReason
    from renderer import render_menu_report

    # 即使 LLM 不听话仍返回了 top3_reasons，renderer 也必须挡住
    report = MenuReport(
        risk_summary="仅一道菜",
        dishes=[
            Dish(seq=1, original_name="Solo Dish", translated_name="独菜",
                 safety=DishSafety.SAFE, is_top_pick=True),
        ],
        top3_reasons=[TopPickReason(seq=1, reason="唯一选择")],
    )
    text = render_menu_report(report, "zh")
    assert "TOP 3" not in text, f"single-dish menu should not show TOP 3 block:\n{text}"
    assert "🏆" not in text
    assert "唯一选择" not in text


def test_renderer_shows_top3_block_for_multi_dish_menu():
    """≥2 道菜且有推荐时，TOP 3 区块正常展示（既有 3 道菜样本走这条）。"""
    from renderer import render_menu_report
    text = render_menu_report(_sample_menu_report(), "zh")
    assert "TOP 3" in text
    assert "🏆" in text


def test_renderer_warns_on_unknown_top3_seq(caplog):
    """top3_reasons 引用不存在的 seq 时，应产生 warning 日志而非静默丢弃。"""
    import logging
    from ai_engine import Dish, DishSafety, MenuReport, TopPickReason
    from renderer import render_menu_report

    report = MenuReport(
        risk_summary="test",
        dishes=[
            Dish(seq=1, original_name="A", translated_name="甲", safety=DishSafety.SAFE),
            Dish(seq=2, original_name="B", translated_name="乙", safety=DishSafety.SAFE),
        ],
        top3_reasons=[
            TopPickReason(seq=99, reason="不存在的菜"),  # hallucinated seq
        ],
    )
    with caplog.at_level(logging.WARNING, logger="renderer"):
        text = render_menu_report(report, "zh")
    # 渲染本身不抛异常，且 seq=99 的不出现在输出
    assert "不存在的菜" not in text
    # 日志中应有 warning 提到 seq=99
    assert any("99" in rec.message and "seq" in rec.message.lower() for rec in caplog.records), \
        f"no warning logged, records={[r.message for r in caplog.records]}"


# ========== 全程陪餐：renderer 渲染 ==========

def _sample_dish_report():
    """覆盖：原文/译文 + 可见食材 + 过敏原 + 分量/卫生备注 + 总评。"""
    from ai_engine import Allergen, DishReport
    return DishReport(
        original_name="Sate Ayam",
        translated_name="鸡肉沙嗲",
        looks_authentic=True,
        visible_ingredients=["鸡肉串", "花生酱", "黄瓜"],
        allergen_risks=[Allergen.PEANUT],
        portion_note="分量适中。",
        hygiene_caution="建议趁热食用。",
        overall_assessment="经典印尼鸡肉沙嗲，含明显花生酱。",
    )


def test_render_dish_report_includes_section_header():
    from renderer import render_dish_report
    text = render_dish_report(_sample_dish_report(), "zh")
    assert "🍽️" in text  # 菜品识别 emoji


def test_render_dish_report_preserves_original_name():
    """原文菜名以 *bold* 渲染，方便用户对照服务员菜单。"""
    from renderer import render_dish_report
    text = render_dish_report(_sample_dish_report(), "zh")
    assert "*Sate Ayam*" in text
    assert "鸡肉沙嗲" in text


def test_render_dish_report_lists_visible_ingredients():
    from renderer import render_dish_report
    text = render_dish_report(_sample_dish_report(), "zh")
    assert "鸡肉串" in text
    assert "花生酱" in text
    assert "黄瓜" in text


def test_render_dish_report_emits_allergen_text_label():
    """allergen_risks 用 'Contains: Peanut' 文字标签，与菜单一致。"""
    from renderer import render_dish_report
    text = render_dish_report(_sample_dish_report(), "zh")
    assert "Contains:" in text
    assert "Peanut" in text
    assert "🥜" not in text  # 不用过敏原 emoji


def test_render_dish_report_includes_portion_and_hygiene():
    from renderer import render_dish_report
    text = render_dish_report(_sample_dish_report(), "zh")
    assert "分量适中" in text
    assert "建议趁热食用" in text


def test_render_dish_report_includes_overall_assessment():
    from renderer import render_dish_report
    text = render_dish_report(_sample_dish_report(), "zh")
    assert "经典印尼鸡肉沙嗲" in text


def test_render_dish_report_minimal_no_allergen_no_caution():
    """字段稀疏（仅 overall_assessment）时也能渲染，无 None / empty list 异常。"""
    from ai_engine import DishReport
    from renderer import render_dish_report
    minimal = DishReport(overall_assessment="看起来是一份不错的菜。")
    text = render_dish_report(minimal, "zh")
    assert "看起来是一份不错的菜" in text
    assert "Contains:" not in text  # 无过敏原不输出该行


def _sample_bill_report():
    from ai_engine import BillItem, BillReport
    return BillReport(
        items=[
            BillItem(name="Nasi Goreng", price="50K IDR"),
            BillItem(name="Es Teh", price="15K IDR"),
        ],
        subtotal="65K IDR",
        service_charge="6.5K IDR (10%)",
        tax="7.15K IDR (11%)",
        total="78.65K IDR",
        total_converted="38 CNY",
        tipping_advice="账单已含 10% 服务费，无需另付小费。",
        anomaly_warnings=["Es Teh 比菜单贵 5K"],
    )


def test_render_bill_report_includes_section_header():
    from renderer import render_bill_report
    text = render_bill_report(_sample_bill_report(), "zh")
    assert "💰" in text


def test_render_bill_report_lists_items():
    from renderer import render_bill_report
    text = render_bill_report(_sample_bill_report(), "zh")
    assert "Nasi Goreng" in text
    assert "50K IDR" in text
    assert "Es Teh" in text


def test_render_bill_report_emphasizes_total():
    """Total 用 *bold* 显著突出，因为这是用户最关心的数字。"""
    from renderer import render_bill_report
    text = render_bill_report(_sample_bill_report(), "zh")
    assert "*78.65K IDR*" in text or "*Total: 78.65K IDR*" in text
    assert "38 CNY" in text  # 折算价


def test_render_bill_report_includes_tipping_advice():
    from renderer import render_bill_report
    text = render_bill_report(_sample_bill_report(), "zh")
    assert "账单已含" in text or "服务费" in text


def test_render_bill_report_lists_anomaly_warnings():
    from renderer import render_bill_report
    text = render_bill_report(_sample_bill_report(), "zh")
    assert "Es Teh 比菜单贵" in text
    assert "⚠️" in text  # 异常 emoji 突显


def test_render_bill_report_minimal_no_anomalies():
    """无明细/无折算/无异常时也能渲染。"""
    from ai_engine import BillReport
    from renderer import render_bill_report
    minimal = BillReport(total="100K IDR", tipping_advice="N/A")
    text = render_bill_report(minimal, "zh")
    assert "100K IDR" in text
    assert "N/A" in text


def test_render_visual_report_dispatches_to_menu():
    """visual_report.image_type=menu 时走 render_menu_report。"""
    from ai_engine import ImageType, VisualReport
    from renderer import render_visual_report

    sample = _sample_menu_report()
    v = VisualReport(image_type=ImageType.MENU, menu_report=sample)
    text = render_visual_report(v, "zh")
    # 应包含菜单特有的 *⚠️ 风险总览* / Gado-Gado 等
    assert "*Gado-Gado*" in text
    assert "*Sate Babi*" in text


def test_render_visual_report_dispatches_to_dish():
    from ai_engine import ImageType, VisualReport
    from renderer import render_visual_report

    v = VisualReport(image_type=ImageType.DISH, dish_report=_sample_dish_report())
    text = render_visual_report(v, "zh")
    assert "🍽️" in text
    assert "*Sate Ayam*" in text


def test_render_visual_report_dispatches_to_bill():
    from ai_engine import ImageType, VisualReport
    from renderer import render_visual_report

    v = VisualReport(image_type=ImageType.BILL, bill_report=_sample_bill_report())
    text = render_visual_report(v, "zh")
    assert "💰" in text
    assert "78.65K IDR" in text


def test_render_visual_report_unknown_uses_routing_note():
    """image_type=unknown 时，渲染输出包含 routing_note，否则 fallback 到 i18n hint。"""
    from ai_engine import ImageType, VisualReport
    from renderer import render_visual_report

    v = VisualReport(
        image_type=ImageType.UNKNOWN,
        routing_note="看起来这张图不是菜单/菜品/账单，能换一张吗？",
    )
    text = render_visual_report(v, "zh")
    assert "看起来这张图不是" in text


def test_render_visual_report_unknown_without_note_falls_back_to_i18n():
    """unknown + 无 routing_note 时使用 i18n unknown_image_hint。"""
    from ai_engine import ImageType, VisualReport
    from renderer import render_visual_report

    v = VisualReport(image_type=ImageType.UNKNOWN)
    text = render_visual_report(v, "zh")
    assert text  # 非空
    assert "[missing template" not in text


# ========== ai_engine response_schema 集成 ==========

@pytest.mark.asyncio
async def test_analyze_menu_returns_menu_report_on_valid_json(monkeypatch):
    """Gemini 返回符合 schema 的 JSON 时，函数返回 MenuReport 对象（不是 str）。"""
    import ai_engine
    valid_json = """
    {
      "risk_summary": "2 dishes contain peanuts.",
      "dishes": [
        {
          "seq": 1,
          "original_number": "5",
          "original_name": "Gado-Gado",
          "translated_name": "印尼蔬菜沙拉",
          "safety": "safe",
          "attributes": ["Vegan", "GF"],
          "allergens": ["Peanut"],
          "is_top_pick": true
        }
      ],
      "top3_reasons": [{"seq": 1, "reason": "经典素食"}]
    }
    """

    fake_response = MagicMock()
    fake_response.text = valid_json
    fake_response.candidates = []

    async def fake_generate(*_args, **_kwargs):
        return fake_response

    monkeypatch.setattr(ai_engine._client.aio.models, "generate_content", fake_generate)
    monkeypatch.setattr(ai_engine, "_compress_image", lambda b: b)

    result = await ai_engine.analyze_menu_with_allergens(
        image_bytes=b"fakeimg",
        allergens="peanut",
        target_lang="zh",
    )
    assert isinstance(result, ai_engine.MenuReport)
    assert result.dishes[0].original_name == "Gado-Gado"
    assert result.dishes[0].safety == ai_engine.DishSafety.SAFE


@pytest.mark.asyncio
async def test_analyze_menu_returns_friendly_string_on_api_error(monkeypatch):
    """Gemini 抛 APIError (429) 时，返回面向用户的 str 提示而非异常。"""
    import ai_engine
    from google.genai import errors as genai_errors

    async def fake_generate(*_args, **_kwargs):
        raise genai_errors.APIError(429, {"error": {"message": "rate limit"}})

    monkeypatch.setattr(ai_engine._client.aio.models, "generate_content", fake_generate)
    monkeypatch.setattr(ai_engine, "_compress_image", lambda b: b)

    result = await ai_engine.analyze_menu_with_allergens(
        image_bytes=b"x", allergens="", target_lang="en",
    )
    assert isinstance(result, str)
    assert "繁忙" in result or "busy" in result.lower() or "1 分钟" in result


@pytest.mark.asyncio
async def test_analyze_menu_returns_friendly_string_on_malformed_json(monkeypatch):
    """Gemini 返回的 JSON 不符合 schema 时，返回 friendly str（不抛异常）。"""
    import ai_engine

    fake_response = MagicMock()
    fake_response.text = "{not valid json at all}"
    fake_response.candidates = []

    async def fake_generate(*_args, **_kwargs):
        return fake_response

    monkeypatch.setattr(ai_engine._client.aio.models, "generate_content", fake_generate)
    monkeypatch.setattr(ai_engine, "_compress_image", lambda b: b)

    result = await ai_engine.analyze_menu_with_allergens(
        image_bytes=b"x", allergens="", target_lang="zh",
    )
    assert isinstance(result, str)
    assert "⚠️" in result


# ========== 全程陪餐：analyze_visual ==========

@pytest.mark.asyncio
async def test_analyze_visual_menu_returns_menu_report(monkeypatch):
    """analyze_visual 收到 image_type=menu 的 JSON 时，返回 VisualReport 且 menu_report 已填。"""
    import ai_engine

    valid_json = """
    {
      "image_type": "menu",
      "menu_report": {
        "risk_summary": "ok",
        "dishes": [
          {"seq": 1, "original_name": "Nasi Goreng",
           "translated_name": "印尼炒饭", "safety": "safe"}
        ],
        "top3_reasons": []
      }
    }
    """
    fake_response = MagicMock()
    fake_response.text = valid_json
    fake_response.candidates = []

    async def fake_generate(*_args, **_kwargs):
        return fake_response

    monkeypatch.setattr(ai_engine._client.aio.models, "generate_content", fake_generate)
    monkeypatch.setattr(ai_engine, "_compress_image", lambda b: b)

    result = await ai_engine.analyze_visual(
        image_bytes=b"img", allergens="peanut", target_lang="zh",
    )
    assert isinstance(result, ai_engine.VisualReport)
    assert result.image_type == ai_engine.ImageType.MENU
    assert result.menu_report is not None
    assert result.menu_report.dishes[0].original_name == "Nasi Goreng"
    assert result.dish_report is None
    assert result.bill_report is None


@pytest.mark.asyncio
async def test_analyze_visual_dish_returns_dish_report(monkeypatch):
    """analyze_visual 收到 image_type=dish 的 JSON 时，返回 dish_report。"""
    import ai_engine

    valid_json = """
    {
      "image_type": "dish",
      "dish_report": {
        "original_name": "Sate Ayam",
        "translated_name": "鸡肉沙嗲",
        "looks_authentic": true,
        "visible_ingredients": ["鸡肉串", "花生酱", "黄瓜"],
        "allergen_risks": ["Peanut"],
        "overall_assessment": "经典印尼鸡肉沙嗲，含明显花生酱。"
      }
    }
    """
    fake_response = MagicMock()
    fake_response.text = valid_json
    fake_response.candidates = []

    async def fake_generate(*_args, **_kwargs):
        return fake_response

    monkeypatch.setattr(ai_engine._client.aio.models, "generate_content", fake_generate)
    monkeypatch.setattr(ai_engine, "_compress_image", lambda b: b)

    result = await ai_engine.analyze_visual(
        image_bytes=b"img", allergens="peanut", target_lang="zh",
    )
    assert isinstance(result, ai_engine.VisualReport)
    assert result.image_type == ai_engine.ImageType.DISH
    assert result.dish_report is not None
    assert result.dish_report.original_name == "Sate Ayam"
    assert ai_engine.Allergen.PEANUT in result.dish_report.allergen_risks
    assert result.menu_report is None
    assert result.bill_report is None


@pytest.mark.asyncio
async def test_analyze_visual_bill_returns_bill_report(monkeypatch):
    """analyze_visual 收到 image_type=bill 的 JSON 时，返回 bill_report。"""
    import ai_engine

    valid_json = """
    {
      "image_type": "bill",
      "bill_report": {
        "items": [{"name": "Nasi Goreng", "price": "50K IDR"}],
        "total": "65K IDR",
        "tipping_advice": "印尼无强制小费习俗。",
        "anomaly_warnings": []
      }
    }
    """
    fake_response = MagicMock()
    fake_response.text = valid_json
    fake_response.candidates = []

    async def fake_generate(*_args, **_kwargs):
        return fake_response

    monkeypatch.setattr(ai_engine._client.aio.models, "generate_content", fake_generate)
    monkeypatch.setattr(ai_engine, "_compress_image", lambda b: b)

    result = await ai_engine.analyze_visual(
        image_bytes=b"img", allergens="", target_lang="zh",
    )
    assert isinstance(result, ai_engine.VisualReport)
    assert result.image_type == ai_engine.ImageType.BILL
    assert result.bill_report is not None
    assert result.bill_report.total == "65K IDR"
    assert result.menu_report is None
    assert result.dish_report is None


@pytest.mark.asyncio
async def test_analyze_visual_unknown_returns_routing_note(monkeypatch):
    """图片无法识别为三类之一时，image_type=unknown 且 routing_note 有提示。"""
    import ai_engine

    valid_json = """
    {
      "image_type": "unknown",
      "routing_note": "看起来这张图不是菜单/菜品/账单，能换一张吗？"
    }
    """
    fake_response = MagicMock()
    fake_response.text = valid_json
    fake_response.candidates = []

    async def fake_generate(*_args, **_kwargs):
        return fake_response

    monkeypatch.setattr(ai_engine._client.aio.models, "generate_content", fake_generate)
    monkeypatch.setattr(ai_engine, "_compress_image", lambda b: b)

    result = await ai_engine.analyze_visual(
        image_bytes=b"img", allergens="", target_lang="zh",
    )
    assert isinstance(result, ai_engine.VisualReport)
    assert result.image_type == ai_engine.ImageType.UNKNOWN
    assert result.routing_note is not None


@pytest.mark.asyncio
async def test_analyze_visual_returns_friendly_string_on_api_error(monkeypatch):
    """API 错误时返回 str friendly 提示，不抛异常。"""
    import ai_engine
    from google.genai import errors as genai_errors

    async def fake_generate(*_args, **_kwargs):
        raise genai_errors.APIError(429, {"error": {"message": "rate limit"}})

    monkeypatch.setattr(ai_engine._client.aio.models, "generate_content", fake_generate)
    monkeypatch.setattr(ai_engine, "_compress_image", lambda b: b)

    result = await ai_engine.analyze_visual(
        image_bytes=b"x", allergens="", target_lang="en",
    )
    assert isinstance(result, str)
    assert "⚠️" in result or "busy" in result.lower()


@pytest.mark.asyncio
async def test_analyze_visual_returns_friendly_string_on_malformed_json(monkeypatch):
    """malformed JSON 时返回 str friendly 提示。"""
    import ai_engine

    fake_response = MagicMock()
    fake_response.text = "{not valid json}"
    fake_response.candidates = []

    async def fake_generate(*_args, **_kwargs):
        return fake_response

    monkeypatch.setattr(ai_engine._client.aio.models, "generate_content", fake_generate)
    monkeypatch.setattr(ai_engine, "_compress_image", lambda b: b)

    result = await ai_engine.analyze_visual(
        image_bytes=b"x", allergens="", target_lang="zh",
    )
    assert isinstance(result, str)
    assert "⚠️" in result


# ========== Task 5: menu_service schema + dict 升级 ==========

@pytest.mark.asyncio
async def test_analyze_and_reply_uses_renderer_and_stores_dict_context(monkeypatch):
    """analyze_and_reply 收到 image_type=MENU 的 VisualReport 后：调 renderer 渲染，on_dishes_extracted 收 list[dict]。"""
    import menu_service
    from ai_engine import Dish, DishSafety, ImageType, MenuReport, VisualReport

    fake_visual = VisualReport(
        image_type=ImageType.MENU,
        menu_report=MenuReport(
            risk_summary="all good",
            dishes=[
                Dish(seq=1, original_number="5", original_name="Nasi Goreng",
                     translated_name="印尼炒饭", safety=DishSafety.SAFE),
                Dish(seq=2, original_name="Rendang", translated_name="仁当牛肉",
                     safety=DishSafety.CAUTION, safety_reason="可能含椰浆"),
            ],
        ),
    )

    async def fake_analyze(*_args, **_kwargs):
        return fake_visual

    async def fake_download(*_args, **_kwargs):
        return b"img"

    sent_messages: list[str] = []

    async def fake_send(twilio, to, body):
        sent_messages.append(body)

    monkeypatch.setattr(menu_service, "analyze_visual", fake_analyze)
    monkeypatch.setattr(menu_service, "download_twilio_media", fake_download)
    monkeypatch.setattr(menu_service, "send_whatsapp", fake_send)

    captured_dishes: list[dict] = []

    async def capture_dishes(wid, dishes):
        captured_dishes.extend(dishes)

    await menu_service.analyze_and_reply(
        http=MagicMock(),
        twilio=MagicMock(),
        whatsapp_id="whatsapp:+123",
        media_url="http://example/img.jpg",
        allergens="peanut",
        target_lang="zh",
        home_currency="CNY",
        exchange_rate=0.0005,
        grounding=None,
        on_dishes_extracted=capture_dishes,
    )

    assert len(sent_messages) == 1
    assert "*Nasi Goreng*" in sent_messages[0]
    assert "#5" in sent_messages[0]

    assert len(captured_dishes) == 2
    assert captured_dishes[0]["original_name"] == "Nasi Goreng"
    assert captured_dishes[0]["original_number"] == "5"
    assert captured_dishes[0]["translated_name"] == "印尼炒饭"
    assert captured_dishes[0]["safety"] == "safe"
    assert captured_dishes[1]["original_number"] is None
    assert captured_dishes[1]["safety"] == "caution"


@pytest.mark.asyncio
async def test_analyze_and_reply_forwards_friendly_string_on_engine_error(monkeypatch):
    """ai_engine 返回 str（错误路径）时，menu_service 直接发给用户，不调 renderer。
    错误消息体会附加精简版拍照 tips（photo_tips_short），帮用户下次拍得更好。"""
    import menu_service

    async def fake_analyze(*_args, **_kwargs):
        return "⚠️ AI 服务繁忙"

    async def fake_download(*_args, **_kwargs):
        return b"img"

    sent: list[str] = []

    async def fake_send(twilio, to, body):
        sent.append(body)

    monkeypatch.setattr(menu_service, "analyze_visual", fake_analyze)
    monkeypatch.setattr(menu_service, "download_twilio_media", fake_download)
    monkeypatch.setattr(menu_service, "send_whatsapp", fake_send)

    await menu_service.analyze_and_reply(
        http=MagicMock(), twilio=MagicMock(), whatsapp_id="whatsapp:+x",
        media_url="http://x", allergens="", target_lang="zh",
        home_currency="USD", exchange_rate=None, grounding=None,
    )
    assert len(sent) == 1
    assert "AI 服务繁忙" in sent[0]
    # 错误时附 photo_tips_short 关键标记
    assert "拍照小贴士" in sent[0] or "Photo tip" in sent[0]


def test_extract_dish_names_removed():
    """extract_dish_names 函数已被移除（schema 后不再需要正则）。"""
    import menu_service
    assert not hasattr(menu_service, "extract_dish_names")


# ========== 全程陪餐：menu_service 路由 dish / bill / unknown ==========

@pytest.mark.asyncio
async def test_analyze_and_reply_routes_dish_photo(monkeypatch):
    """visual_report.image_type=DISH 时：走 render_dish_report，不调用 on_dishes_extracted。"""
    import menu_service
    from ai_engine import Allergen, DishReport, ImageType, VisualReport

    fake_visual = VisualReport(
        image_type=ImageType.DISH,
        dish_report=DishReport(
            original_name="Sate Ayam",
            translated_name="鸡肉沙嗲",
            visible_ingredients=["鸡肉串", "花生酱"],
            allergen_risks=[Allergen.PEANUT],
            overall_assessment="经典印尼鸡肉沙嗲。",
        ),
    )

    async def fake_analyze(*_args, **_kwargs):
        return fake_visual

    async def fake_download(*_args, **_kwargs):
        return b"img"

    sent: list[str] = []

    async def fake_send(twilio, to, body):
        sent.append(body)

    monkeypatch.setattr(menu_service, "analyze_visual", fake_analyze)
    monkeypatch.setattr(menu_service, "download_twilio_media", fake_download)
    monkeypatch.setattr(menu_service, "send_whatsapp", fake_send)

    dishes_called = False

    async def capture_dishes(wid, dishes):
        nonlocal dishes_called
        dishes_called = True

    await menu_service.analyze_and_reply(
        http=MagicMock(), twilio=MagicMock(), whatsapp_id="whatsapp:+1",
        media_url="http://x", allergens="peanut", target_lang="zh",
        home_currency="CNY", exchange_rate=None, grounding=None,
        on_dishes_extracted=capture_dishes,
    )
    assert len(sent) == 1
    assert "🍽️" in sent[0]
    assert "*Sate Ayam*" in sent[0]
    assert "Peanut" in sent[0]
    assert dishes_called is False, "dish photo must not write to menu_context"


@pytest.mark.asyncio
async def test_analyze_and_reply_routes_bill_photo(monkeypatch):
    """visual_report.image_type=BILL 时：走 render_bill_report，不调用 on_dishes_extracted。"""
    import menu_service
    from ai_engine import BillItem, BillReport, ImageType, VisualReport

    fake_visual = VisualReport(
        image_type=ImageType.BILL,
        bill_report=BillReport(
            items=[BillItem(name="Nasi Goreng", price="50K IDR")],
            total="50K IDR",
            tipping_advice="印尼无强制小费习俗。",
        ),
    )

    async def fake_analyze(*_args, **_kwargs):
        return fake_visual

    async def fake_download(*_args, **_kwargs):
        return b"img"

    sent: list[str] = []

    async def fake_send(twilio, to, body):
        sent.append(body)

    monkeypatch.setattr(menu_service, "analyze_visual", fake_analyze)
    monkeypatch.setattr(menu_service, "download_twilio_media", fake_download)
    monkeypatch.setattr(menu_service, "send_whatsapp", fake_send)

    dishes_called = False

    async def capture_dishes(wid, dishes):
        nonlocal dishes_called
        dishes_called = True

    await menu_service.analyze_and_reply(
        http=MagicMock(), twilio=MagicMock(), whatsapp_id="whatsapp:+1",
        media_url="http://x", allergens="", target_lang="zh",
        home_currency="CNY", exchange_rate=None, grounding=None,
        on_dishes_extracted=capture_dishes,
    )
    assert len(sent) == 1
    assert "💰" in sent[0]
    assert "*Total: 50K IDR*" in sent[0]
    assert "印尼无强制小费习俗" in sent[0]
    assert dishes_called is False


@pytest.mark.asyncio
async def test_analyze_and_reply_routes_unknown_photo(monkeypatch):
    """visual_report.image_type=UNKNOWN 时：发 routing_note 或 i18n 提示。"""
    import menu_service
    from ai_engine import ImageType, VisualReport

    fake_visual = VisualReport(
        image_type=ImageType.UNKNOWN,
        routing_note="看起来这张图不是菜单/菜品/账单，能换一张吗？",
    )

    async def fake_analyze(*_args, **_kwargs):
        return fake_visual

    async def fake_download(*_args, **_kwargs):
        return b"img"

    sent: list[str] = []

    async def fake_send(twilio, to, body):
        sent.append(body)

    monkeypatch.setattr(menu_service, "analyze_visual", fake_analyze)
    monkeypatch.setattr(menu_service, "download_twilio_media", fake_download)
    monkeypatch.setattr(menu_service, "send_whatsapp", fake_send)

    await menu_service.analyze_and_reply(
        http=MagicMock(), twilio=MagicMock(), whatsapp_id="whatsapp:+1",
        media_url="http://x", allergens="", target_lang="zh",
        home_currency="USD", exchange_rate=None, grounding=None,
    )
    assert len(sent) == 1
    assert "看起来这张图不是" in sent[0]


# ========== Task 7: onboarding 新老用户分支 ==========

def test_new_user_first_text_includes_photo_tips_full(client):
    """新用户首次发文本，响应应包含详细 6 条拍摄 tips 的关键标记。"""
    c, _ = client
    r = c.post("/webhook", data={
        "From": "whatsapp:+8613800000200",
        "Body": "hi",
        "NumMedia": "0",
    })
    text = _decoded(r)
    assert "整页" in text or "full page" in text.lower(), text


def test_returning_user_text_omits_photo_tips(client):
    """老用户文本交互不应包含拍照 tips：他们已经知道怎么拍，每次重复是噪音。"""
    c, _ = client
    user = "whatsapp:+8613800000201"
    update_user_profile(user, ui_language="zh")
    r = c.post("/webhook", data={"From": user, "Body": "hi", "NumMedia": "0"})
    text = _decoded(r)
    assert "拍照小贴士" not in text
    assert "Photo tip" not in text


def test_new_user_first_image_no_pre_onboarding(client, monkeypatch):
    """新用户首次发图：tips 不在分析前推送（避免抢戏，先让用户看到结果）。"""
    c, (fake_analyze, _) = client

    call_order: list[str] = []

    async def fake_send_whatsapp(twilio, to, body):
        if "整页" in body or "full page" in body.lower():
            call_order.append("tips")
        else:
            call_order.append(f"send:{body[:30]}")

    monkeypatch.setattr(menu_svc_mod, "send_whatsapp", fake_send_whatsapp)

    async def fake_analyze_tracking(*_a, **_kw):
        call_order.append("analyze")
        return None
    monkeypatch.setattr(menu_svc_mod, "analyze_and_reply", fake_analyze_tracking)

    r = c.post("/webhook", data={
        "From": "whatsapp:+8613800000202",
        "NumMedia": "1",
        "MediaUrl0": "https://api.twilio.com/2010-04-01/Accounts/ACxxx/Messages/SMxxx/Media/MExxx",
    })
    assert r.status_code == 200

    assert "analyze" in call_order, call_order
    # 任何 tips 都必须在 analyze 之后；不应有 tips 出现在 analyze 之前
    if "tips" in call_order:
        assert call_order.index("tips") > call_order.index("analyze"), call_order


def test_new_user_first_image_schedules_post_analysis_tips(client, monkeypatch):
    """新用户首次发图：分析完成后，BackgroundTask 发送 photo_tips_full 作为'下次拍更好'的指导。"""
    c, (fake_analyze, _) = client

    sent_bodies: list[str] = []

    async def fake_send_whatsapp(twilio, to, body):
        sent_bodies.append(body)

    monkeypatch.setattr(menu_svc_mod, "send_whatsapp", fake_send_whatsapp)

    r = c.post("/webhook", data={
        "From": "whatsapp:+8613800000299",
        "NumMedia": "1",
        "MediaUrl0": "https://api.twilio.com/2010-04-01/Accounts/ACxxx/Messages/SMxxx/Media/MExxx",
    })
    assert r.status_code == 200
    # 分析后会有一条带 photo_tips_full 关键词的消息
    assert any("整页" in body for body in sent_bodies), sent_bodies


def test_tips_command_returns_full_tips(client):
    """text 'tips' / 'tip' 命令 → 返回 photo_tips_full 完整指南。"""
    c, _ = client
    user = "whatsapp:+8613800000400"
    update_user_profile(user, ui_language="zh")
    r = c.post("/webhook", data={"From": user, "Body": "tips", "NumMedia": "0"})
    text = _decoded(r)
    assert "整页" in text  # photo_tips_full 关键词


def test_tips_command_singular_also_works(client):
    """'tip'（单数）也应触发。"""
    c, _ = client
    user = "whatsapp:+8613800000401"
    update_user_profile(user, ui_language="zh")
    r = c.post("/webhook", data={"From": user, "Body": "tip", "NumMedia": "0"})
    text = _decoded(r)
    assert "整页" in text


def test_returning_user_image_does_not_send_onboarding(client, monkeypatch):
    """老用户发图：BackgroundTasks 只调 analyze_and_reply，不发 onboarding。"""
    c, _ = client
    user = "whatsapp:+8613800000203"
    update_user_profile(user, ui_language="zh")

    sent_bodies: list[str] = []

    async def fake_send_whatsapp(twilio, to, body):
        sent_bodies.append(body)

    monkeypatch.setattr(menu_svc_mod, "send_whatsapp", fake_send_whatsapp)

    r = c.post("/webhook", data={
        "From": user, "NumMedia": "1", "MediaUrl0": "http://twilio/img.jpg",
    })
    assert r.status_code == 200
    assert not any("整页" in b or "full page" in b.lower() for b in sent_bodies)


# ========== Task 8: tell N 命令 ==========

def _seed_menu_context_for_tell(c, user):
    """供 tell N 测试用的最小 menu_context fixture。"""
    c.app.state.menu_context[user] = (time.time(), [
        {"seq": 1, "original_number": "5", "original_name": "Nasi Goreng",
         "translated_name": "印尼炒饭", "safety": "safe"},
        {"seq": 2, "original_number": None, "original_name": "Sate Babi",
         "translated_name": "猪肉沙嗲", "safety": "unsafe"},
    ])


def test_tell_invalid_format_returns_help(client):
    """'tell abc' 等无法解析 → tell_invalid 文案。"""
    c, _ = client
    user = "whatsapp:+8613800000300"
    update_user_profile(user, ui_language="zh")
    _seed_menu_context_for_tell(c, user)

    r = c.post("/webhook", data={"From": user, "Body": "tell abc", "NumMedia": "0"})
    text = _decoded(r)
    assert r.status_code == 200
    assert "格式错误" in text or "Invalid format" in text


def test_tell_with_no_menu_returns_no_recent(client):
    """无 menu_context 时 'tell 1' → tell_no_menu_or_invalid 文案。"""
    c, _ = client
    user = "whatsapp:+8613800000301"
    update_user_profile(user, ui_language="zh")
    r = c.post("/webhook", data={"From": user, "Body": "tell 1", "NumMedia": "0"})
    text = _decoded(r)
    assert "请先发菜单照片" in text or "menu photo first" in text.lower()


def test_tell_out_of_range_returns_no_recent(client):
    """'tell 99' 越界 → tell_no_menu_or_invalid。"""
    c, _ = client
    user = "whatsapp:+8613800000302"
    update_user_profile(user, ui_language="zh")
    _seed_menu_context_for_tell(c, user)

    r = c.post("/webhook", data={"From": user, "Body": "tell 99", "NumMedia": "0"})
    text = _decoded(r)
    assert "1-2" in text or "(1-2)" in text


def test_tell_valid_schedules_dish_lore(client, monkeypatch):
    """'tell 1' 触发 menu_service.generate_dish_lore_and_reply。"""
    c, _ = client
    user = "whatsapp:+8613800000303"
    update_user_profile(user, ui_language="zh")
    _seed_menu_context_for_tell(c, user)

    fake_lore = AsyncMock(return_value=None)
    monkeypatch.setattr(menu_svc_mod, "generate_dish_lore_and_reply", fake_lore)

    r = c.post("/webhook", data={"From": user, "Body": "tell 1", "NumMedia": "0"})
    text = _decoded(r)
    assert r.status_code == 200
    assert "印尼炒饭" in text

    fake_lore.assert_awaited_once()
    kwargs = fake_lore.await_args.kwargs
    assert kwargs["whatsapp_id"] == user
    assert kwargs["dish"]["original_name"] == "Nasi Goreng"
    assert kwargs["user_lang"] == "zh"


def test_tell_does_not_consume_daily_quota(client, monkeypatch):
    """额度为 0 时 'tell N' 仍能正常工作（不调 check_and_reserve_usage）。"""
    c, _ = client
    user = "whatsapp:+8613800000304"
    update_user_profile(user, ui_language="zh")
    _seed_menu_context_for_tell(c, user)

    for _ in range(settings.daily_limit + 5):
        check_and_reserve_usage(user, settings.daily_limit)

    fake_lore = AsyncMock(return_value=None)
    monkeypatch.setattr(menu_svc_mod, "generate_dish_lore_and_reply", fake_lore)

    r = c.post("/webhook", data={"From": user, "Body": "tell 1", "NumMedia": "0"})
    assert r.status_code == 200
    fake_lore.assert_awaited_once()


@pytest.mark.asyncio
async def test_dish_lore_returns_string_on_success(monkeypatch):
    """dish_lore.generate_dish_lore 成功时返回纯字符串。"""
    import dish_lore

    fake_response = MagicMock()
    fake_response.text = "🍳 *食材与烹饪* ... 📜 *历史起源* ... 💡 *旅客小贴士* ..."

    async def fake_generate(*_a, **_kw):
        return fake_response

    monkeypatch.setattr(dish_lore._client.aio.models, "generate_content", fake_generate)

    result = await dish_lore.generate_dish_lore(
        original_name="Nasi Goreng",
        translated_name="印尼炒饭",
        user_lang="zh",
        allergens="peanut",
    )
    assert isinstance(result, str)
    assert "食材" in result or "🍳" in result


@pytest.mark.asyncio
async def test_dish_lore_returns_friendly_on_api_error(monkeypatch):
    """Gemini API 异常时返回友好提示，不抛。"""
    import dish_lore
    from google.genai import errors as genai_errors

    async def fake_generate(*_a, **_kw):
        raise genai_errors.APIError(429, {"error": {"message": "rate"}})

    monkeypatch.setattr(dish_lore._client.aio.models, "generate_content", fake_generate)
    result = await dish_lore.generate_dish_lore("X", "X", "zh", "")
    assert "⚠️" in result


# ========== Phase 2: JWT auth ==========

@pytest.fixture
def jwt_secret(monkeypatch):
    monkeypatch.setattr(settings, "jwt_secret", "super-secret-key-for-testing-only-32")
    monkeypatch.setattr(settings, "admin_jwt_secret", "admin-secret-key-for-testing-only-32")


def test_jwt_create_and_verify_access_token(jwt_secret):
    from auth.jwt_auth import create_access_token, verify_token
    token = create_access_token(user_id=42)
    payload = verify_token(token)
    assert payload["sub"] == "42"
    assert payload["type"] == "access"
    assert payload["aud"] == settings.jwt_audience
    assert payload["iss"] == settings.jwt_issuer


def test_jwt_create_and_verify_refresh_token(jwt_secret):
    from auth.jwt_auth import create_refresh_token, verify_token
    token = create_refresh_token(user_id=99)
    payload = verify_token(token, token_type="refresh")
    assert payload["sub"] == "99"
    assert payload["type"] == "refresh"


def test_jwt_verify_expired_token(jwt_secret):
    from auth.jwt_auth import verify_token
    import jwt as pyjwt_lib
    past = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=1)
    token = pyjwt_lib.encode(
        {
            "sub": "1",
            "iat": past - datetime.timedelta(days=1),
            "exp": past,
            "aud": settings.jwt_audience,
            "iss": settings.jwt_issuer,
            "type": "access",
        },
        settings.jwt_secret,
        algorithm="HS256",
    )
    with pytest.raises(HTTPException) as exc_info:
        verify_token(token)
    assert exc_info.value.status_code == 401


def test_jwt_verify_invalid_signature(jwt_secret):
    from auth.jwt_auth import verify_token
    import jwt as pyjwt_lib
    bad_token = pyjwt_lib.encode({"sub": "1"}, "wrong-secret", algorithm="HS256")
    with pytest.raises(HTTPException) as exc_info:
        verify_token(bad_token)
    assert exc_info.value.status_code == 401


def test_jwt_verify_wrong_token_type(jwt_secret):
    from auth.jwt_auth import create_refresh_token, verify_token
    refresh = create_refresh_token(user_id=1)
    with pytest.raises(HTTPException) as exc_info:
        verify_token(refresh, token_type="access")
    assert exc_info.value.status_code == 401


def test_jwt_verify_missing_required_claims(jwt_secret):
    from auth.jwt_auth import verify_token
    import jwt as pyjwt_lib
    token = pyjwt_lib.encode(
        {"sub": "1", "exp": datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=1)},
        settings.jwt_secret,
        algorithm="HS256",
    )
    with pytest.raises(HTTPException) as exc_info:
        verify_token(token)
    assert exc_info.value.status_code == 401


def test_jwt_create_without_secret_raises():
    from auth.jwt_auth import create_access_token
    old = settings.jwt_secret
    settings.jwt_secret = None
    try:
        with pytest.raises(RuntimeError):
            create_access_token(user_id=1)
    finally:
        settings.jwt_secret = old


@pytest.mark.asyncio
async def test_get_current_user_id_success(jwt_secret):
    from auth.jwt_auth import create_access_token, get_current_user_id
    token = create_access_token(user_id=77)
    user_id = await get_current_user_id(token=token)
    assert user_id == 77


@pytest.mark.asyncio
async def test_get_current_user_id_missing_token():
    from auth.jwt_auth import get_current_user_id
    with pytest.raises(HTTPException) as exc_info:
        await get_current_user_id(token=None)
    assert exc_info.value.status_code == 401


# ========== Phase 2: OAuth verification ==========

def _make_rsa_keypair():
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.hazmat.primitives import serialization
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public_pem = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    return private_key, public_pem


def _make_test_jwk(public_pem: bytes):
    import base64
    import jwt as pyjwt_lib
    from cryptography.hazmat.primitives.serialization import load_pem_public_key
    pub = load_pem_public_key(public_pem)
    public_numbers = pub.public_numbers()
    n_bytes = public_numbers.n.to_bytes((public_numbers.n.bit_length() + 7) // 8, "big")
    e_bytes = public_numbers.e.to_bytes((public_numbers.e.bit_length() + 7) // 8, "big")
    jwk_dict = {
        "kty": "RSA",
        "kid": "test-key-1",
        "use": "sig",
        "n": base64.urlsafe_b64encode(n_bytes).rstrip(b"=").decode("ascii"),
        "e": base64.urlsafe_b64encode(e_bytes).rstrip(b"=").decode("ascii"),
    }
    return pyjwt_lib.PyJWK(jwk_dict, algorithm="RS256")


class _FakeJWKSet:
    def __init__(self, jwk):
        self._jwk = jwk

    def get_signing_key(self, kid):
        if kid == self._jwk.key_id:
            return self._jwk
        raise Exception("key not found")


def _make_apple_token(private_key, sub: str = "apple-user-123"):
    import jwt as pyjwt_lib
    now = datetime.datetime.now(datetime.timezone.utc)
    return pyjwt_lib.encode(
        {
            "sub": sub,
            "aud": "com.test.bundle",
            "iss": "https://appleid.apple.com",
            "iat": now,
            "exp": now + datetime.timedelta(hours=1),
        },
        private_key,
        algorithm="RS256",
        headers={"kid": "test-key-1"},
    )


def _make_google_token(private_key, sub: str = "google-user-456"):
    import jwt as pyjwt_lib
    now = datetime.datetime.now(datetime.timezone.utc)
    return pyjwt_lib.encode(
        {
            "sub": sub,
            "aud": "test-client-id.apps.googleusercontent.com",
            "iss": "https://accounts.google.com",
            "iat": now,
            "exp": now + datetime.timedelta(hours=1),
        },
        private_key,
        algorithm="RS256",
        headers={"kid": "test-key-1"},
    )


@pytest.mark.asyncio
async def test_verify_apple_id_token_success(monkeypatch):
    from services import oauth_verify
    private_key, public_pem = _make_rsa_keypair()
    jwk = _make_test_jwk(public_pem)
    fake_jwks = _FakeJWKSet(jwk)

    async def fake_fetch(url):
        assert url == oauth_verify.APPLE_JWKS_URL
        return fake_jwks

    monkeypatch.setattr(oauth_verify, "_fetch_jwks", fake_fetch)
    monkeypatch.setattr(settings, "apple_bundle_id", "com.test.bundle")

    token = _make_apple_token(private_key, sub="apple-123")
    result = await oauth_verify.verify_apple_id_token(token)
    assert result == "apple-123"


@pytest.mark.asyncio
async def test_verify_google_id_token_success(monkeypatch):
    from services import oauth_verify
    private_key, public_pem = _make_rsa_keypair()
    jwk = _make_test_jwk(public_pem)
    fake_jwks = _FakeJWKSet(jwk)

    async def fake_fetch(url):
        assert url == oauth_verify.GOOGLE_JWKS_URL
        return fake_jwks

    monkeypatch.setattr(oauth_verify, "_fetch_jwks", fake_fetch)
    monkeypatch.setattr(settings, "google_client_id", "test-client-id.apps.googleusercontent.com")

    token = _make_google_token(private_key, sub="google-456")
    result = await oauth_verify.verify_google_id_token(token)
    assert result == "google-456"


@pytest.mark.asyncio
async def test_verify_apple_id_token_missing_config(monkeypatch):
    from services import oauth_verify
    monkeypatch.setattr(settings, "apple_bundle_id", None)
    with pytest.raises(RuntimeError):
        await oauth_verify.verify_apple_id_token("dummy")


@pytest.mark.asyncio
async def test_verify_google_id_token_missing_config(monkeypatch):
    from services import oauth_verify
    monkeypatch.setattr(settings, "google_client_id", None)
    with pytest.raises(RuntimeError):
        await oauth_verify.verify_google_id_token("dummy")


@pytest.mark.asyncio
async def test_verify_apple_id_token_bad_signature(monkeypatch):
    from services import oauth_verify
    private_key, public_pem = _make_rsa_keypair()
    jwk = _make_test_jwk(public_pem)
    fake_jwks = _FakeJWKSet(jwk)

    monkeypatch.setattr(oauth_verify, "_fetch_jwks", lambda url: fake_jwks)
    monkeypatch.setattr(settings, "apple_bundle_id", "com.test.bundle")

    # 用另一个密钥签发 token，导致签名不匹配
    other_private, _ = _make_rsa_keypair()
    bad_token = _make_apple_token(other_private, sub="x")

    with pytest.raises(Exception):
        await oauth_verify.verify_apple_id_token(bad_token)


# ========== Phase 2: mobile_service ==========

@pytest.mark.asyncio
async def test_login_with_oauth_apple_new_user(monkeypatch, jwt_secret):
    import services.mobile_service as mobile_svc
    from auth import jwt_auth

    monkeypatch.setattr(mobile_svc, "verify_apple_id_token", AsyncMock(return_value="apple-uid-123"))
    monkeypatch.setattr(mobile_svc, "verify_google_id_token", AsyncMock())
    monkeypatch.setattr(mobile_svc, "get_user_profile_by_provider", lambda p, uid: None)
    monkeypatch.setattr(mobile_svc, "upsert_user_by_provider", lambda **kw: 42)

    result = await mobile_svc.login_with_oauth("apple", "fake_id_token")
    assert result.access_token
    assert result.refresh_token
    assert result.token_type == "bearer"


@pytest.mark.asyncio
async def test_login_with_oauth_google_existing_user(monkeypatch, jwt_secret):
    import services.mobile_service as mobile_svc

    monkeypatch.setattr(mobile_svc, "verify_google_id_token", AsyncMock(return_value="google-uid-456"))
    monkeypatch.setattr(mobile_svc, "verify_apple_id_token", AsyncMock())
    monkeypatch.setattr(mobile_svc, "get_user_profile_by_provider", lambda p, uid: {"id": 99})

    result = await mobile_svc.login_with_oauth("google", "fake_id_token")
    assert result.access_token
    assert result.refresh_token


@pytest.mark.asyncio
async def test_login_with_oauth_unsupported_provider(jwt_secret):
    import services.mobile_service as mobile_svc
    with pytest.raises(ValueError):
        await mobile_svc.login_with_oauth("facebook", "fake")


def test_analysis_task_lifecycle():
    import services.mobile_service as mobile_svc
    tasks = {}
    task_id = mobile_svc.create_analysis_task(tasks, user_id=42)
    assert task_id
    assert tasks[task_id]["status"] == "queued"
    assert tasks[task_id]["result"] is None
    assert tasks[task_id]["user_id"] == 42

    task = mobile_svc.get_analysis_task(tasks, task_id)
    assert task["status"] == "queued"

    mobile_svc.update_analysis_task(tasks, task_id, "completed", "report text")
    task = mobile_svc.get_analysis_task(tasks, task_id)
    assert task["status"] == "completed"
    assert task["result"] == "report text"

    assert mobile_svc.get_analysis_task(tasks, "nonexistent") is None


# ========== Phase 2: mobile router ==========

@pytest.fixture
def mobile_client(client):
    c, _ = client
    return c


def _mobile_auth_header(user_id: int = 42) -> dict[str, str]:
    from auth.jwt_auth import create_access_token
    token = create_access_token(user_id)
    return {"Authorization": f"Bearer {token}"}


def test_mobile_auth_login_success(mobile_client, monkeypatch, jwt_secret):
    import routers.mobile as mobile_router
    from models.schemas import TokenResponse
    monkeypatch.setattr(
        mobile_router, "login_with_oauth",
        AsyncMock(return_value=TokenResponse(access_token="acc", refresh_token="ref")),
    )
    resp = mobile_client.post("/api/v1/auth/login", json={"provider": "apple", "id_token": "fake"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["access_token"] == "acc"
    assert data["refresh_token"] == "ref"
    assert data["token_type"] == "bearer"


def test_mobile_auth_login_bad_provider(mobile_client):
    # Pydantic 校验不合法 provider 时直接返回 422，无需走到业务层
    resp = mobile_client.post("/api/v1/auth/login", json={"provider": "bad", "id_token": "fake"})
    assert resp.status_code == 422


def test_mobile_auth_login_wechat_success(mobile_client, monkeypatch, jwt_secret):
    import services.mobile_service as mobile_svc
    monkeypatch.setattr(
        mobile_svc, "verify_wechat_code", AsyncMock(return_value="wechat_openid_123"),
    )
    resp = mobile_client.post("/api/v1/auth/login", json={"provider": "wechat", "id_token": "fake_code"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["access_token"]
    assert data["refresh_token"]
    assert data["token_type"] == "bearer"


def test_mobile_auth_login_wechat_missing_config(mobile_client, jwt_secret):
    resp = mobile_client.post("/api/v1/auth/login", json={"provider": "wechat", "id_token": "fake_code"})
    assert resp.status_code == 401


def test_oauth_verify_wechat_code_success(monkeypatch):
    import json as _json
    from services import oauth_verify
    fake_resp = MagicMock()
    fake_resp.json.return_value = {"openid": "wx_openid_abc", "access_token": "at123", "expires_in": 7200}
    fake_resp.raise_for_status = MagicMock()
    monkeypatch.setattr(
        oauth_verify, "settings",
        MagicMock(wechat_app_id="wx_appid", wechat_app_secret="wx_secret"),
    )
    monkeypatch.setattr(oauth_verify.httpx.AsyncClient, "__aenter__", AsyncMock(return_value=MagicMock(get=AsyncMock(return_value=fake_resp))))
    monkeypatch.setattr(oauth_verify.httpx.AsyncClient, "__aexit__", AsyncMock(return_value=False))
    import asyncio
    openid = asyncio.run(oauth_verify.verify_wechat_code("test_code"))
    assert openid == "wx_openid_abc"


def test_oauth_verify_wechat_code_error(monkeypatch):
    from services import oauth_verify
    fake_resp = MagicMock()
    fake_resp.json.return_value = {"errcode": 40029, "errmsg": "invalid code"}
    fake_resp.raise_for_status = MagicMock()
    monkeypatch.setattr(
        oauth_verify, "settings",
        MagicMock(wechat_app_id="wx_appid", wechat_app_secret="wx_secret"),
    )
    monkeypatch.setattr(oauth_verify.httpx.AsyncClient, "__aenter__", AsyncMock(return_value=MagicMock(get=AsyncMock(return_value=fake_resp))))
    monkeypatch.setattr(oauth_verify.httpx.AsyncClient, "__aexit__", AsyncMock(return_value=False))
    import asyncio
    with pytest.raises(ValueError, match="微信登录失败"):
        asyncio.run(oauth_verify.verify_wechat_code("bad_code"))


def test_mobile_auth_refresh_success(mobile_client, monkeypatch, jwt_secret):
    from auth import jwt_auth
    refresh = jwt_auth.create_refresh_token(user_id=77)
    resp = mobile_client.post("/api/v1/auth/refresh", json={"refresh_token": refresh})
    assert resp.status_code == 200
    data = resp.json()
    assert data["access_token"]
    assert data["refresh_token"]
    assert data["token_type"] == "bearer"


def test_mobile_auth_refresh_invalid(mobile_client):
    resp = mobile_client.post("/api/v1/auth/refresh", json={"refresh_token": "bad.token.here"})
    assert resp.status_code == 401


def test_mobile_profile_success(mobile_client, monkeypatch, jwt_secret):
    import database as db_module
    monkeypatch.setattr(db_module, "get_user_profile_by_id", lambda uid: {
        "id": uid,
        "target_language": "zh",
        "allergen_list": "peanut",
        "ui_language": "zh",
        "home_currency": "CNY",
        "destination_country": "Indonesia",
        "daily_usage_count": 3,
        "last_reset_date": None,
    })
    resp = mobile_client.get("/api/v1/user/profile", headers=_mobile_auth_header(42))
    assert resp.status_code == 200
    data = resp.json()
    assert data["id"] == 42
    assert data["target_language"] == "zh"
    assert data["allergen_list"] == "peanut"
    assert data["home_currency"] == "CNY"


def test_mobile_profile_unauthorized(mobile_client):
    resp = mobile_client.get("/api/v1/user/profile")
    assert resp.status_code == 401


def test_mobile_profile_not_found(mobile_client, monkeypatch, jwt_secret):
    import routers.mobile as mobile_router
    monkeypatch.setattr(mobile_router, "get_user_profile_by_id", lambda uid: None)
    resp = mobile_client.get("/api/v1/user/profile", headers=_mobile_auth_header(99))
    assert resp.status_code == 404


def test_mobile_analyze_success(mobile_client, monkeypatch, jwt_secret):
    import database as db_module
    monkeypatch.setattr(db_module, "check_and_reserve_usage_by_id", lambda uid, limit: (True, 19))
    resp = mobile_client.post(
        "/api/v1/menu/analyze",
        headers=_mobile_auth_header(42),
        files={"image": ("menu.jpg", b"\xff\xd8\xff fake_image", "image/jpeg")},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["task_id"]
    assert data["status"] == "queued"


def test_mobile_analyze_quota_exceeded(mobile_client, monkeypatch, jwt_secret):
    import routers.mobile as mobile_router
    monkeypatch.setattr(mobile_router, "check_and_reserve_usage_by_id", lambda uid, limit: (False, 0))
    resp = mobile_client.post(
        "/api/v1/menu/analyze",
        headers=_mobile_auth_header(42),
        files={"image": ("menu.jpg", b"\xff\xd8\xff fake_image", "image/jpeg")},
    )
    assert resp.status_code == 429


def test_mobile_analyze_status_success(mobile_client, monkeypatch, jwt_secret):
    import services.mobile_service as mobile_svc
    task_id = mobile_svc.create_analysis_task(mobile_client.app.state.menu_tasks, user_id=42)
    mobile_svc.update_analysis_task(mobile_client.app.state.menu_tasks, task_id, "completed", "report text")
    resp = mobile_client.get(f"/api/v1/menu/analyze/{task_id}", headers=_mobile_auth_header(42))
    assert resp.status_code == 200
    data = resp.json()
    assert data["task_id"] == task_id
    assert data["status"] == "completed"
    assert data["result"] == "report text"


def test_mobile_analyze_status_not_found(mobile_client, jwt_secret):
    resp = mobile_client.get("/api/v1/menu/analyze/nonexistent", headers=_mobile_auth_header(42))
    assert resp.status_code == 404


# ========== Phase 3: menu history persistence ==========

def test_create_menu_session_and_get(client):
    c, _ = client
    from database import create_menu_session, get_menu_session_by_id, get_menu_sessions_by_user
    sid = create_menu_session(user_id=1, image_type="menu", status="completed", result_text="report", report_json=None)
    assert sid
    session = get_menu_session_by_id(sid)
    assert session["user_id"] == 1
    assert session["image_type"] == "menu"
    assert session["result_text"] == "report"
    sessions = get_menu_sessions_by_user(1)
    assert len(sessions) == 1


def test_create_menu_dish_and_get(client):
    c, _ = client
    from database import create_menu_dish, get_menu_dishes_by_session
    create_menu_dish(session_id=1, seq=1, original_number="5", original_name="Nasi", translated_name="炒饭", safety="safe", attributes="Vegan", allergens="Peanut")
    create_menu_dish(session_id=1, seq=2, original_number=None, original_name="Sate", translated_name="沙嗲", safety="caution", attributes=None, allergens=None)
    dishes = get_menu_dishes_by_session(1)
    assert len(dishes) == 2
    assert dishes[0]["original_name"] == "Nasi"
    assert dishes[1]["seq"] == 2


def test_get_menu_sessions_by_user_ordering(client):
    c, _ = client
    from database import create_menu_session, get_menu_sessions_by_user
    create_menu_session(user_id=7, image_type="menu", status="completed", result_text="r1", report_json=None)
    create_menu_session(user_id=7, image_type="dish", status="completed", result_text="r2", report_json=None)
    sessions = get_menu_sessions_by_user(7, limit=10)
    assert len(sessions) == 2
    # 默认 DESC 排序，最新的在前面
    assert sessions[0]["image_type"] == "dish"
    assert sessions[1]["image_type"] == "menu"


def test_persist_analysis_result_menu_type(client, monkeypatch):
    c, _ = client
    from services import shared_core
    from ai_engine import Dish, DishSafety, ImageType, MenuReport, VisualReport

    calls = []
    monkeypatch.setattr(shared_core, "create_menu_session", lambda **kw: calls.append(("session", kw)) or 42)
    monkeypatch.setattr(shared_core, "create_menu_dish", lambda **kw: calls.append(("dish", kw)))

    visual = VisualReport(
        image_type=ImageType.MENU,
        menu_report=MenuReport(
            risk_summary="ok",
            dishes=[
                Dish(seq=1, original_number="5", original_name="Nasi", translated_name="炒饭", safety=DishSafety.SAFE, attributes=[], allergens=[]),
                Dish(seq=2, original_name="Sate", translated_name="沙嗲", safety=DishSafety.CAUTION),
            ],
        ),
    )
    sid = shared_core.persist_analysis_result(user_id=1, visual_report=visual, result_text="report text")
    assert sid == 42
    session_calls = [c for c in calls if c[0] == "session"]
    dish_calls = [c for c in calls if c[0] == "dish"]
    assert len(session_calls) == 1
    assert session_calls[0][1]["image_type"] == "menu"
    assert len(dish_calls) == 2
    assert dish_calls[0][1]["original_name"] == "Nasi"


def test_persist_analysis_result_dish_type(client, monkeypatch):
    c, _ = client
    from services import shared_core
    from ai_engine import DishReport, ImageType, VisualReport

    calls = []
    monkeypatch.setattr(shared_core, "create_menu_session", lambda **kw: calls.append(("session", kw)) or 99)
    monkeypatch.setattr(shared_core, "create_menu_dish", lambda **kw: calls.append(("dish", kw)))

    visual = VisualReport(
        image_type=ImageType.DISH,
        dish_report=DishReport(original_name="Sate", translated_name="沙嗲", overall_assessment="ok"),
    )
    sid = shared_core.persist_analysis_result(user_id=2, visual_report=visual, result_text="dish report")
    assert sid == 99
    dish_calls = [c for c in calls if c[0] == "dish"]
    assert len(dish_calls) == 0  # dish 类型不写入 menu_dishes


def test_mobile_menu_history_empty(mobile_client, jwt_secret):
    resp = mobile_client.get("/api/v1/menu/history", headers=_mobile_auth_header(42))
    assert resp.status_code == 200
    data = resp.json()
    assert data["sessions"] == []
    assert data["total"] == 0


def test_mobile_menu_history_with_sessions(mobile_client, jwt_secret):
    import database as db
    db.create_menu_session(user_id=42, image_type="menu", status="completed", result_text="r1", report_json=None)
    db.create_menu_session(user_id=42, image_type="dish", status="completed", result_text="r2", report_json=None)
    resp = mobile_client.get("/api/v1/menu/history", headers=_mobile_auth_header(42))
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 2
    assert data["sessions"][0]["image_type"] == "dish"
    assert data["sessions"][1]["image_type"] == "menu"


def test_mobile_menu_session_detail_success(mobile_client, jwt_secret):
    import database as db
    sid = db.create_menu_session(user_id=42, image_type="menu", status="completed", result_text="report", report_json=None)
    db.create_menu_dish(sid, 1, "5", "Nasi", "炒饭", "safe", "Vegan", "Peanut")
    db.create_menu_dish(sid, 2, None, "Sate", "沙嗲", "caution", None, None)
    resp = mobile_client.get(f"/api/v1/menu/{sid}", headers=_mobile_auth_header(42))
    assert resp.status_code == 200
    data = resp.json()
    assert data["id"] == sid
    assert data["image_type"] == "menu"
    assert len(data["dishes"]) == 2
    assert data["dishes"][0]["original_name"] == "Nasi"
    assert data["dishes"][0]["attributes"] == ["Vegan"]
    assert data["dishes"][0]["allergens"] == ["Peanut"]


def test_mobile_menu_session_detail_not_found(mobile_client, jwt_secret):
    resp = mobile_client.get("/api/v1/menu/99999", headers=_mobile_auth_header(42))
    assert resp.status_code == 404


def test_mobile_menu_session_detail_forbidden(mobile_client, jwt_secret):
    import database as db
    sid = db.create_menu_session(user_id=99, image_type="menu", status="completed", result_text="report", report_json=None)
    resp = mobile_client.get(f"/api/v1/menu/{sid}", headers=_mobile_auth_header(42))
    assert resp.status_code == 403


# ========== Phase 5: phone binding ==========

def test_mobile_bind_phone_success(mobile_client, jwt_secret, monkeypatch):
    import routers.mobile as mobile_router
    monkeypatch.setattr(mobile_router, "send_phone_verification", AsyncMock(return_value="VAxxx"))
    resp = mobile_client.post(
        "/api/v1/auth/bind-phone",
        json={"phone_number": "+8613800000000"},
        headers=_mobile_auth_header(42),
    )
    assert resp.status_code == 200
    assert resp.json()["message"] == "验证码已发送"


def test_mobile_bind_phone_missing_config(mobile_client, jwt_secret):
    resp = mobile_client.post(
        "/api/v1/auth/bind-phone",
        json={"phone_number": "+8613800000000"},
        headers=_mobile_auth_header(42),
    )
    assert resp.status_code == 503


def test_mobile_bind_phone_invalid_format(mobile_client, jwt_secret):
    resp = mobile_client.post(
        "/api/v1/auth/bind-phone",
        json={"phone_number": "13800000000"},
        headers=_mobile_auth_header(42),
    )
    assert resp.status_code == 400


def test_mobile_verify_code_success(mobile_client, jwt_secret, monkeypatch):
    import routers.mobile as mobile_router
    monkeypatch.setattr(mobile_router, "verify_phone_code", AsyncMock(return_value=True))
    import database as db
    uid = db.upsert_user_by_provider("apple", "apple_sub_123", target_language="zh")
    resp = mobile_client.post(
        "/api/v1/auth/verify-code",
        json={"phone_number": "+8613800000000", "code": "123456"},
        headers=_mobile_auth_header(uid),
    )
    assert resp.status_code == 200
    assert resp.json()["message"] == "绑定成功"
    user = db.get_user_profile_by_id(uid)
    assert user["phone_number"] == "+8613800000000"


def test_mobile_verify_code_merge_user(mobile_client, jwt_secret, monkeypatch):
    import routers.mobile as mobile_router
    monkeypatch.setattr(mobile_router, "verify_phone_code", AsyncMock(return_value=True))
    import database as db
    # 创建 WhatsApp 用户（已有手机号和过敏原设置）
    db.update_user_profile(
        "whatsapp:+8611111111111",
        phone_number="+8611111111111",
        target_language="zh",
        allergen_list="peanuts",
        daily_usage_count=5,
    )
    wa = db.get_user_profile("whatsapp:+8611111111111")
    # 创建 App 用户（OAuth 登录）
    app_uid = db.upsert_user_by_provider("apple", "apple_sub_456", target_language="ja", ui_language="ja", daily_usage_count=10)
    resp = mobile_client.post(
        "/api/v1/auth/verify-code",
        json={"phone_number": "+8611111111111", "code": "123456"},
        headers=_mobile_auth_header(app_uid),
    )
    assert resp.status_code == 200
    assert "重新登录" in resp.json()["message"]
    # 验证合并结果：保留 WhatsApp 记录 id
    merged = db.get_user_profile_by_id(wa["id"])
    assert merged is not None
    assert merged["auth_provider"] == "apple"
    assert merged["provider_user_id"] == "apple_sub_456"
    assert merged["target_language"] == "zh"          # WhatsApp 优先
    assert merged["allergen_list"] == "peanuts"       # WhatsApp 优先
    assert merged["ui_language"] == "ja"              # App 补充空字段
    assert merged["daily_usage_count"] == 10          # 取较大值
    # App 记录已删除
    assert db.get_user_profile_by_id(app_uid) is None


def test_mobile_verify_code_wrong_code(mobile_client, jwt_secret, monkeypatch):
    import routers.mobile as mobile_router
    monkeypatch.setattr(mobile_router, "verify_phone_code", AsyncMock(return_value=False))
    resp = mobile_client.post(
        "/api/v1/auth/verify-code",
        json={"phone_number": "+8613800000000", "code": "000000"},
        headers=_mobile_auth_header(42),
    )
    assert resp.status_code == 400
    assert "错误" in resp.json()["detail"] or "过期" in resp.json()["detail"]


def test_db_get_user_profile_by_phone(client):
    import database as db
    db.update_user_profile("wa_test", phone_number="+8611111111111", target_language="zh")
    user = db.get_user_profile_by_phone("+8611111111111")
    assert user is not None
    assert user["phone_number"] == "+8611111111111"
    assert db.get_user_profile_by_phone("+8600000000000") is None


def test_db_merge_users(client):
    import database as db
    # WhatsApp 用户
    db.update_user_profile("wa_merge", phone_number="+8622222222222", target_language="zh", allergen_list="shellfish", daily_usage_count=3)
    wa = db.get_user_profile("wa_merge")
    # App 用户
    app_uid = db.upsert_user_by_provider("google", "google_sub", target_language="ko", ui_language="ko", daily_usage_count=8)
    merged_id = db.merge_users(wa["id"], app_uid)
    assert merged_id == wa["id"]
    merged = db.get_user_profile_by_id(wa["id"])
    assert merged["target_language"] == "zh"        # WA 优先
    assert merged["allergen_list"] == "shellfish"   # WA 优先
    assert merged["ui_language"] == "ko"            # App 补充
    assert merged["daily_usage_count"] == 8         # 取大值
    assert db.get_user_profile_by_id(app_uid) is None


def test_db_merge_users_no_conflict(client):
    import database as db
    # WhatsApp 用户有部分字段，App 用户有其他字段
    db.update_user_profile("wa_partial", phone_number="+8633333333333", target_language="zh", daily_usage_count=5)
    wa = db.get_user_profile("wa_partial")
    app_uid = db.upsert_user_by_provider("apple", "apple_partial", home_currency="EUR", destination_country="France")
    db.merge_users(wa["id"], app_uid)
    merged = db.get_user_profile_by_id(wa["id"])
    assert merged["target_language"] == "zh"
    assert merged["home_currency"] == "EUR"
    assert merged["destination_country"] == "France"
    assert merged["daily_usage_count"] == 5


# ========== P0: Infrastructure ==========

def test_cors_preflight(mobile_client):
    resp = mobile_client.options("/api/v1/user/profile", headers={
        "Origin": "http://localhost:3000",
        "Access-Control-Request-Method": "PUT",
        "Access-Control-Request-Headers": "Authorization",
    })
    assert resp.status_code == 200
    assert resp.headers.get("access-control-allow-origin") == "http://localhost:3000"
    assert "PUT" in (resp.headers.get("access-control-allow-methods") or "")


def test_swagger_ui_available(mobile_client):
    resp = mobile_client.get("/docs")
    assert resp.status_code == 200
    assert "swagger" in resp.text.lower()


def test_db_favorites_crud(client):
    import database as db
    c, _ = client
    db.init_db()
    # 先创建菜单会话和菜品
    sid = db.create_menu_session(user_id=1, image_type="menu", status="completed", result_text="r", report_json=None)
    db.create_menu_dish(sid, 1, "1", "Nasi Goreng", "炒饭", "safe", None, None)
    dish = db.get_menu_dish_by_session_and_seq(sid, 1)
    dish_id = dish["id"]

    fav_id = db.create_favorite(user_id=1, dish_id=dish_id, note="好吃")
    assert fav_id > 0

    rows = db.get_favorites_by_user(1)
    assert len(rows) == 1
    assert rows[0]["original_name"] == "Nasi Goreng"

    db.delete_favorite(1, dish_id)
    assert len(db.get_favorites_by_user(1)) == 0

    # 重复收藏应返回已有 id
    fid1 = db.create_favorite(1, dish_id)
    fid2 = db.create_favorite(1, dish_id)
    assert fid1 == fid2


def test_db_orders_crud(client):
    import database as db
    c, _ = client
    db.init_db()
    oid = db.create_order(
        user_id=1, dish_name="Pad Thai", restaurant_name="Thai Corner",
        price_original="120 THB", price_converted="24 CNY", currency="THB", note="辣",
    )
    assert oid > 0

    rows = db.get_orders_by_user(1, limit=10)
    assert len(rows) == 1
    assert rows[0]["dish_name"] == "Pad Thai"

    db.delete_order(oid)
    assert len(db.get_orders_by_user(1)) == 0


def test_db_delete_user_cascades(client):
    import database as db
    c, _ = client
    db.init_db()
    uid = db.upsert_user_by_provider("apple", "del_test", target_language="zh")
    sid = db.create_menu_session(user_id=uid, image_type="menu", status="completed", result_text="r", report_json=None)
    db.create_menu_dish(sid, 1, "1", "Tom Yum", "冬阴功", "safe", None, None)
    dish = db.get_menu_dish_by_session_and_seq(sid, 1)
    db.create_favorite(uid, dish["id"])
    db.create_order(uid, dish_name="Tom Yum")

    db.delete_user_data_cascade(uid)
    assert db.get_user_profile_by_id(uid) is None
    assert len(db.get_favorites_by_user(uid)) == 0
    assert len(db.get_orders_by_user(uid)) == 0
    assert db.get_menu_session_by_id(sid) is None


# ========== P1: User Profile CRUD ==========

def test_update_profile_partial(mobile_client, jwt_secret):
    import database as db
    uid = db.upsert_user_by_provider("apple", "upd_test", target_language="zh", ui_language="en", home_currency="USD")
    resp = mobile_client.put(
        "/api/v1/user/profile",
        json={"target_language": "ja", "destination_country": "Japan"},
        headers=_mobile_auth_header(uid),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["target_language"] == "ja"
    assert data["destination_country"] == "Japan"
    assert data["ui_language"] == "en"  # 未变更


def test_update_profile_not_found(mobile_client, jwt_secret):
    # user_id=99999 不存在
    resp = mobile_client.put(
        "/api/v1/user/profile",
        json={"target_language": "ja"},
        headers=_mobile_auth_header(99999),
    )
    assert resp.status_code == 404


def test_delete_profile_success(mobile_client, jwt_secret):
    import database as db
    uid = db.upsert_user_by_provider("apple", "del_prof_test", target_language="zh")
    resp = mobile_client.delete("/api/v1/user/profile", headers=_mobile_auth_header(uid))
    assert resp.status_code == 200
    assert "注销" in resp.json()["message"]
    assert db.get_user_profile_by_id(uid) is None


def test_delete_profile_cascades_data(mobile_client, jwt_secret):
    import database as db
    uid = db.upsert_user_by_provider("apple", "del_cascade_test", target_language="zh")
    sid = db.create_menu_session(user_id=uid, image_type="menu", status="completed", result_text="r", report_json=None)
    db.create_menu_dish(sid, 1, "1", "Ramen", "拉面", "safe", None, None)
    dish = db.get_menu_dish_by_session_and_seq(sid, 1)
    db.create_favorite(uid, dish["id"])
    db.create_order(uid, dish_name="Ramen")

    resp = mobile_client.delete("/api/v1/user/profile", headers=_mobile_auth_header(uid))
    assert resp.status_code == 200
    assert db.get_user_profile_by_id(uid) is None
    assert len(db.get_favorites_by_user(uid)) == 0
    assert len(db.get_orders_by_user(uid)) == 0


# ========== P1.5: FCM Push Token ==========

def test_fcm_token_update(mobile_client, jwt_secret):
    import database as db
    uid = db.upsert_user_by_provider("apple", "fcm_test", target_language="zh")
    resp = mobile_client.post(
        "/api/v1/user/fcm-token",
        json={"fcm_token": "fake_fcm_token_123", "platform": "ios"},
        headers=_mobile_auth_header(uid),
    )
    assert resp.status_code == 200
    assert "已更新" in resp.json()["message"]
    user = db.get_user_profile_by_id(uid)
    assert user["fcm_token"] == "fake_fcm_token_123"
    assert user["platform"] == "ios"


def test_fcm_token_clear(mobile_client, jwt_secret):
    import database as db
    uid = db.upsert_user_by_provider("apple", "fcm_clear_test", target_language="zh")
    db.update_user_fcm_token(uid, "token_to_clear", "android")

    resp = mobile_client.delete("/api/v1/user/fcm-token", headers=_mobile_auth_header(uid))
    assert resp.status_code == 200
    assert "已清除" in resp.json()["message"]
    user = db.get_user_profile_by_id(uid)
    assert user["fcm_token"] is None
    assert user["platform"] is None


def test_fcm_token_update_not_found(mobile_client, jwt_secret):
    resp = mobile_client.post(
        "/api/v1/user/fcm-token",
        json={"fcm_token": "fake", "platform": "android"},
        headers=_mobile_auth_header(99999),
    )
    assert resp.status_code == 404


# ========== P1.5: Cloudinary Upload Signature ==========

def test_upload_signature_success(mobile_client, jwt_secret, monkeypatch):
    import routers.mobile as mobile_router
    monkeypatch.setattr(
        mobile_router, "generate_upload_signature",
        lambda: {
            "signature": "abc123",
            "timestamp": 1716048000,
            "api_key": "test_key",
            "cloud_name": "test-cloud",
            "upload_preset": "test_preset",
        },
    )
    resp = mobile_client.get("/api/v1/upload/signature", headers=_mobile_auth_header(42))
    assert resp.status_code == 200
    data = resp.json()
    assert data["signature"] == "abc123"
    assert data["timestamp"] == 1716048000
    assert data["cloud_name"] == "test-cloud"


def test_upload_signature_missing_config(mobile_client, jwt_secret):
    # 测试环境中 Cloudinary 未配置，直接调用应返回 503
    resp = mobile_client.get("/api/v1/upload/signature", headers=_mobile_auth_header(42))
    assert resp.status_code == 503


# ========== P2: Dish Interactions ==========

def test_dish_order_phrase(mobile_client, jwt_secret, monkeypatch):
    import database as db
    import routers.mobile as mobile_router
    monkeypatch.setattr(
        mobile_router, "generate_ordering_phrases",
        lambda dish_names, allergens, destination_lang, user_lang: "Mock phrase: " + dish_names[0],
    )
    uid = db.upsert_user_by_provider("apple", "phrase_test", target_language="zh")
    sid = db.create_menu_session(user_id=uid, image_type="menu", status="completed", result_text="r", report_json=None)
    db.create_menu_dish(sid, 1, "1", "Sate", "沙嗲", "safe", None, None)

    resp = mobile_client.post(f"/api/v1/dishes/{sid}/1/order", headers=_mobile_auth_header(uid))
    assert resp.status_code == 200
    assert "Mock phrase: Sate" in resp.json()["phrase_text"]


def test_dish_order_phrase_not_found(mobile_client, jwt_secret):
    resp = mobile_client.post("/api/v1/dishes/99999/1/order", headers=_mobile_auth_header(42))
    assert resp.status_code == 404


def test_dish_lore(mobile_client, jwt_secret, monkeypatch):
    import database as db
    import routers.mobile as mobile_router
    monkeypatch.setattr(
        mobile_router, "generate_dish_lore",
        lambda original_name, translated_name, target_language, allergen_list: f"Lore: {original_name}",
    )
    uid = db.upsert_user_by_provider("apple", "lore_test", target_language="zh")
    sid = db.create_menu_session(user_id=uid, image_type="menu", status="completed", result_text="r", report_json=None)
    db.create_menu_dish(sid, 1, "1", "Rendang", "巴东牛肉", "safe", None, None)

    resp = mobile_client.get(f"/api/v1/dishes/{sid}/1/lore", headers=_mobile_auth_header(uid))
    assert resp.status_code == 200
    assert resp.json()["lore_text"] == "Lore: Rendang"


def test_dish_lore_not_found(mobile_client, jwt_secret):
    resp = mobile_client.get("/api/v1/dishes/99999/1/lore", headers=_mobile_auth_header(42))
    assert resp.status_code == 404


# ========== P2: Favorites ==========

def test_favorite_create(mobile_client, jwt_secret):
    import database as db
    uid = db.upsert_user_by_provider("apple", "fav_test", target_language="zh")
    sid = db.create_menu_session(user_id=uid, image_type="menu", status="completed", result_text="r", report_json=None)
    db.create_menu_dish(sid, 1, "1", "Pho", "越南粉", "safe", None, None)

    resp = mobile_client.post(f"/api/v1/dishes/{sid}/1/favorite", headers=_mobile_auth_header(uid))
    assert resp.status_code == 200
    data = resp.json()
    assert data["original_name"] == "Pho"


def test_favorite_delete(mobile_client, jwt_secret):
    import database as db
    uid = db.upsert_user_by_provider("apple", "fav_del_test", target_language="zh")
    sid = db.create_menu_session(user_id=uid, image_type="menu", status="completed", result_text="r", report_json=None)
    db.create_menu_dish(sid, 1, "1", "Laksa", "叻沙", "safe", None, None)
    dish = db.get_menu_dish_by_session_and_seq(sid, 1)
    db.create_favorite(uid, dish["id"])

    resp = mobile_client.delete(f"/api/v1/dishes/{sid}/1/favorite", headers=_mobile_auth_header(uid))
    assert resp.status_code == 200
    assert "取消收藏" in resp.json()["message"]
    assert len(db.get_favorites_by_user(uid)) == 0


def test_favorites_list(mobile_client, jwt_secret):
    import database as db
    uid = db.upsert_user_by_provider("apple", "fav_list_test", target_language="zh")
    sid = db.create_menu_session(user_id=uid, image_type="menu", status="completed", result_text="r", report_json=None)
    db.create_menu_dish(sid, 1, "1", "Mee Goreng", "炒面", "safe", None, None)
    dish = db.get_menu_dish_by_session_and_seq(sid, 1)
    db.create_favorite(uid, dish["id"], note=" spicy")

    resp = mobile_client.get("/api/v1/dishes/favorites", headers=_mobile_auth_header(uid))
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 1
    assert data["items"][0]["original_name"] == "Mee Goreng"


# ========== P2: Orders ==========

def test_order_create(mobile_client, jwt_secret):
    uid = 42  # fixture 预置用户
    resp = mobile_client.post(
        "/api/v1/orders",
        json={
            "dish_name": "Nasi Lemak",
            "restaurant_name": "Mamak",
            "price_original": "15 MYR",
            "price_converted": "23 CNY",
            "currency": "MYR",
            "note": "extra sambal",
        },
        headers=_mobile_auth_header(uid),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["dish_name"] == "Nasi Lemak"
    assert data["restaurant_name"] == "Mamak"


def test_order_list(mobile_client, jwt_secret):
    import database as db
    uid = db.upsert_user_by_provider("apple", "order_list_test", target_language="zh")
    db.create_order(uid, dish_name="Roti Canai", restaurant_name="Mamak", price_original="5 MYR")
    db.create_order(uid, dish_name="Teh Tarik", restaurant_name="Mamak", price_original="3 MYR")

    resp = mobile_client.get("/api/v1/orders?limit=10", headers=_mobile_auth_header(uid))
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 2
    names = {i["dish_name"] for i in data["items"]}
    assert names == {"Roti Canai", "Teh Tarik"}


def test_order_delete(mobile_client, jwt_secret):
    import database as db
    uid = db.upsert_user_by_provider("apple", "order_del_test", target_language="zh")
    oid = db.create_order(uid, dish_name="Char Kway Teow")

    resp = mobile_client.delete(f"/api/v1/orders/{oid}", headers=_mobile_auth_header(uid))
    assert resp.status_code == 200
    assert "已删除" in resp.json()["message"]
    assert len(db.get_orders_by_user(uid)) == 0


def test_order_delete_not_found(mobile_client, jwt_secret):
    resp = mobile_client.delete("/api/v1/orders/99999", headers=_mobile_auth_header(42))
    assert resp.status_code == 404


# ========== Admin Dashboard ==========

def _admin_auth_header(admin_id: int = 1, role: str = "superadmin", tenant_id: int | None = None) -> dict[str, str]:
    from auth.admin_auth import create_admin_token
    token = create_admin_token(admin_id, role, tenant_id=tenant_id)
    return {"Authorization": f"Bearer {token}"}


def test_admin_login_success(mobile_client, jwt_secret):
    import database as db
    from auth.admin_auth import hash_password
    db.create_admin_account("admin@test.com", hash_password("secret123"), name="Admin", role="superadmin")

    resp = mobile_client.post("/admin/api/v1/auth/login", json={"email": "admin@test.com", "password": "secret123"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["access_token"]
    assert data["token_type"] == "bearer"


def test_admin_login_wrong_password(mobile_client, jwt_secret):
    import database as db
    from auth.admin_auth import hash_password
    db.create_admin_account("admin2@test.com", hash_password("rightpass"), name="Admin2", role="superadmin")

    resp = mobile_client.post("/admin/api/v1/auth/login", json={"email": "admin2@test.com", "password": "wrongpass"})
    assert resp.status_code == 401


def test_admin_login_missing_account(mobile_client, jwt_secret):
    resp = mobile_client.post("/admin/api/v1/auth/login", json={"email": "nobody@test.com", "password": "any"})
    assert resp.status_code == 401


def test_admin_auth_me(mobile_client, jwt_secret):
    import database as db
    from auth.admin_auth import hash_password
    admin_id = db.create_admin_account("admin3@test.com", hash_password("pass"), name="Admin3", role="superadmin")

    resp = mobile_client.get("/admin/api/v1/auth/me", headers=_admin_auth_header(admin_id, "superadmin"))
    assert resp.status_code == 200
    data = resp.json()
    assert data["email"] == "admin3@test.com"
    assert data["role"] == "superadmin"


def test_admin_dashboard_stats(mobile_client, jwt_secret):
    import database as db
    from auth.admin_auth import hash_password
    admin_id = db.create_admin_account("admin4@test.com", hash_password("pass"), name="Admin4", role="superadmin")
    # 创建一些用户和会话数据
    uid = db.upsert_user_by_provider("apple", "dash_test", target_language="zh", destination_country="Indonesia")
    db.create_menu_session(user_id=uid, image_type="menu", status="completed", result_text="r", report_json=None)
    db.create_order(uid, dish_name="Nasi Goreng")

    resp = mobile_client.get("/admin/api/v1/dashboard/stats", headers=_admin_auth_header(admin_id))
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_users"] >= 1
    assert data["total_menu_sessions"] >= 1
    assert data["total_orders_recorded"] >= 1


def test_admin_user_list(mobile_client, jwt_secret):
    import database as db
    from auth.admin_auth import hash_password
    admin_id = db.create_admin_account("admin5@test.com", hash_password("pass"), name="Admin5", role="superadmin")
    db.upsert_user_by_provider("apple", "list_user1", target_language="zh")
    db.upsert_user_by_provider("apple", "list_user2", target_language="ja")

    resp = mobile_client.get("/admin/api/v1/users?limit=10", headers=_admin_auth_header(admin_id))
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] >= 2


def test_admin_user_detail(mobile_client, jwt_secret):
    import database as db
    from auth.admin_auth import hash_password
    admin_id = db.create_admin_account("admin6@test.com", hash_password("pass"), name="Admin6", role="superadmin")
    uid = db.upsert_user_by_provider("apple", "detail_user", target_language="zh")

    resp = mobile_client.get(f"/admin/api/v1/users/{uid}", headers=_admin_auth_header(admin_id))
    assert resp.status_code == 200
    data = resp.json()
    assert data["id"] == uid
    assert data["target_language"] == "zh"


def test_admin_user_delete(mobile_client, jwt_secret):
    import database as db
    from auth.admin_auth import hash_password
    admin_id = db.create_admin_account("admin7@test.com", hash_password("pass"), name="Admin7", role="superadmin")
    uid = db.upsert_user_by_provider("apple", "del_user", target_language="zh")

    resp = mobile_client.delete(f"/admin/api/v1/users/{uid}", headers=_admin_auth_header(admin_id))
    assert resp.status_code == 200
    assert db.get_user_profile_by_id(uid) is None


def test_admin_menu_session_list(mobile_client, jwt_secret):
    import database as db
    from auth.admin_auth import hash_password
    admin_id = db.create_admin_account("admin8@test.com", hash_password("pass"), name="Admin8", role="superadmin")
    uid = db.upsert_user_by_provider("apple", "ms_user", target_language="zh")
    db.create_menu_session(user_id=uid, image_type="menu", status="completed", result_text="r", report_json=None)

    resp = mobile_client.get("/admin/api/v1/menu-sessions?limit=10", headers=_admin_auth_header(admin_id))
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] >= 1


def test_admin_menu_session_detail(mobile_client, jwt_secret):
    import database as db
    from auth.admin_auth import hash_password
    admin_id = db.create_admin_account("admin9@test.com", hash_password("pass"), name="Admin9", role="superadmin")
    uid = db.upsert_user_by_provider("apple", "msd_user", target_language="zh")
    sid = db.create_menu_session(user_id=uid, image_type="menu", status="completed", result_text="r", report_json=None)
    db.create_menu_dish(sid, 1, "1", "Pho", "越南粉", "safe", None, None)

    resp = mobile_client.get(f"/admin/api/v1/menu-sessions/{sid}", headers=_admin_auth_header(admin_id))
    assert resp.status_code == 200
    data = resp.json()
    assert data["id"] == sid
    assert len(data["dishes"]) == 1
    assert data["dishes"][0]["original_name"] == "Pho"


def test_admin_orders_list(mobile_client, jwt_secret):
    import database as db
    from auth.admin_auth import hash_password
    admin_id = db.create_admin_account("admin10@test.com", hash_password("pass"), name="Admin10", role="superadmin")
    uid = db.upsert_user_by_provider("apple", "ord_user", target_language="zh")
    db.create_order(uid, dish_name="Pad Thai")

    resp = mobile_client.get("/admin/api/v1/orders?limit=10", headers=_admin_auth_header(admin_id))
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] >= 1


def test_admin_top_dishes(mobile_client, jwt_secret):
    import database as db
    from auth.admin_auth import hash_password
    admin_id = db.create_admin_account("admin11@test.com", hash_password("pass"), name="Admin11", role="superadmin")
    uid = db.upsert_user_by_provider("apple", "top_user", target_language="zh")
    sid = db.create_menu_session(user_id=uid, image_type="menu", status="completed", result_text="r", report_json=None)
    db.create_menu_dish(sid, 1, "1", "Ramen", "拉面", "safe", None, None)
    db.create_menu_dish(sid, 2, "2", "Ramen", "拉面", "safe", None, None)

    resp = mobile_client.get("/admin/api/v1/dishes/top?limit=5", headers=_admin_auth_header(admin_id))
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) >= 1
    assert data[0]["original_name"] == "Ramen"
    assert data[0]["count"] == 2


def test_admin_endpoint_requires_auth(mobile_client, jwt_secret):
    resp = mobile_client.get("/admin/api/v1/dashboard/stats")
    assert resp.status_code == 401


def test_admin_endpoint_role_check(mobile_client, jwt_secret):
    # merchant_admin 角色不应能访问 superadmin 端点
    resp = mobile_client.get("/admin/api/v1/dashboard/stats", headers=_admin_auth_header(99, "merchant_admin"))
    assert resp.status_code == 403


def test_admin_seed_default_account(client, monkeypatch):
    c, _ = client
    import database as db
    from auth.admin_auth import hash_password
    # 先清空 admin 表
    with db._connect() as conn:
        conn.execute("DELETE FROM admin_accounts")

    monkeypatch.setattr(settings, "admin_default_email", "seed@test.com")
    monkeypatch.setattr(settings, "admin_default_password", "seedpass123")

    db.seed_default_admin()
    admin = db.get_admin_by_email("seed@test.com")
    assert admin is not None
    assert admin["role"] == "superadmin"
    assert admin["name"] == "Super Admin"
    # 再次调用不应重复创建
    db.seed_default_admin()
    with db._connect() as conn:
        count = conn.execute("SELECT COUNT(*) FROM admin_accounts WHERE email = ?", ("seed@test.com",)).fetchone()[0]
    assert count == 1


# ========== Phase 2: Tenant / Merchant ==========


def test_tenant_create(mobile_client, jwt_secret):
    """superadmin 可以创建商家。"""
    import database as db
    from auth.admin_auth import hash_password

    admin_id = db.create_admin_account("sa@t.com", hash_password("pw"), role="superadmin")
    resp = mobile_client.post(
        "/admin/api/v1/tenants",
        json={"name": "Bali Cafe", "slug": "bali-cafe", "address": "Ubud"},
        headers=_admin_auth_header(admin_id),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["name"] == "Bali Cafe"
    assert data["slug"] == "bali-cafe"
    assert data["status"] == "active"


def test_tenant_list(mobile_client, jwt_secret):
    """superadmin 可以分页查看商家列表。"""
    import database as db
    from auth.admin_auth import hash_password

    admin_id = db.create_admin_account("sa2@t.com", hash_password("pw"), role="superadmin")
    db.create_tenant("T1", "t1")
    db.create_tenant("T2", "t2")
    resp = mobile_client.get("/admin/api/v1/tenants?limit=10", headers=_admin_auth_header(admin_id))
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] >= 2
    assert len(data["items"]) >= 2


def test_tenant_detail(mobile_client, jwt_secret):
    """superadmin 可以查看商家详情。"""
    import database as db
    from auth.admin_auth import hash_password

    admin_id = db.create_admin_account("sa3@t.com", hash_password("pw"), role="superadmin")
    tid = db.create_tenant("Detail Cafe", "detail-cafe")
    resp = mobile_client.get(f"/admin/api/v1/tenants/{tid}", headers=_admin_auth_header(admin_id))
    assert resp.status_code == 200
    data = resp.json()
    assert data["name"] == "Detail Cafe"


def test_tenant_update(mobile_client, jwt_secret):
    """superadmin 可以更新商家信息。"""
    import database as db
    from auth.admin_auth import hash_password

    admin_id = db.create_admin_account("sa4@t.com", hash_password("pw"), role="superadmin")
    tid = db.create_tenant("Old Name", "old-name")
    resp = mobile_client.put(
        f"/admin/api/v1/tenants/{tid}",
        json={"name": "New Name", "status": "inactive"},
        headers=_admin_auth_header(admin_id),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["name"] == "New Name"
    assert data["status"] == "inactive"


def test_tenant_admin_create(mobile_client, jwt_secret):
    """superadmin 可以为商家创建 merchant_admin 账号。"""
    import database as db
    from auth.admin_auth import hash_password

    admin_id = db.create_admin_account("sa5@t.com", hash_password("pw"), role="superadmin")
    tid = db.create_tenant("Admin Cafe", "admin-cafe")
    resp = mobile_client.post(
        f"/admin/api/v1/tenants/{tid}/admins",
        json={"email": "ma@t.com", "password": "merchant123", "name": "Merchant A"},
        headers=_admin_auth_header(admin_id),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["email"] == "ma@t.com"
    assert data["role"] == "merchant_admin"
    assert data["tenant_id"] == tid


def test_tenant_admin_list(mobile_client, jwt_secret):
    """superadmin 可以查看商家管理员列表。"""
    import database as db
    from auth.admin_auth import hash_password

    admin_id = db.create_admin_account("sa6@t.com", hash_password("pw"), role="superadmin")
    tid = db.create_tenant("List Cafe", "list-cafe")
    db.create_admin_account("m1@t.com", hash_password("pw"), role="merchant_admin", tenant_id=tid)
    db.create_admin_account("m2@t.com", hash_password("pw"), role="merchant_admin", tenant_id=tid)
    resp = mobile_client.get(f"/admin/api/v1/tenants/{tid}/admins", headers=_admin_auth_header(admin_id))
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 2


def test_tenant_admin_delete(mobile_client, jwt_secret):
    """superadmin 可以删除商家管理员。"""
    import database as db
    from auth.admin_auth import hash_password

    admin_id = db.create_admin_account("sa7@t.com", hash_password("pw"), role="superadmin")
    tid = db.create_tenant("Del Cafe", "del-cafe")
    maid = db.create_admin_account("md@t.com", hash_password("pw"), role="merchant_admin", tenant_id=tid)
    resp = mobile_client.delete(
        f"/admin/api/v1/tenants/{tid}/admins/{maid}",
        headers=_admin_auth_header(admin_id),
    )
    assert resp.status_code == 200
    assert db.get_admin_by_id(maid) is None


def test_merchant_menu_create(mobile_client, jwt_secret):
    """merchant_admin 可以为商家添加菜品。"""
    import database as db
    from auth.admin_auth import hash_password

    tid = db.create_tenant("Menu Cafe", "menu-cafe")
    maid = db.create_admin_account("mm@t.com", hash_password("pw"), role="merchant_admin", tenant_id=tid)
    resp = mobile_client.post(
        "/admin/api/v1/merchant/menu",
        json={
            "original_name": "Nasi Goreng",
            "translated_name": "印尼炒饭",
            "price": "25k",
            "allergens": ["peanut", "shrimp"],
            "attributes": ["spicy", "halal"],
        },
        headers=_admin_auth_header(maid, "merchant_admin", tenant_id=tid),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["original_name"] == "Nasi Goreng"
    assert data["price"] == "25k"
    assert data["allergens"] == ["peanut", "shrimp"]
    assert data["attributes"] == ["spicy", "halal"]


def test_merchant_menu_list(mobile_client, jwt_secret):
    """merchant_admin 可以查看商家菜单列表。"""
    import database as db
    from auth.admin_auth import hash_password

    tid = db.create_tenant("ListMenu Cafe", "listmenu-cafe")
    maid = db.create_admin_account("ml@t.com", hash_password("pw"), role="merchant_admin", tenant_id=tid)
    db.create_tenant_menu_item(tid, 0, "Ramen", "拉面", "30k")
    db.create_tenant_menu_item(tid, 1, "Sushi", "寿司", "40k")
    resp = mobile_client.get("/admin/api/v1/merchant/menu", headers=_admin_auth_header(maid, "merchant_admin", tenant_id=tid))
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 2
    assert len(data["items"]) == 2


def test_merchant_menu_update(mobile_client, jwt_secret):
    """merchant_admin 可以更新菜品。"""
    import database as db
    from auth.admin_auth import hash_password

    tid = db.create_tenant("Upd Cafe", "upd-cafe")
    maid = db.create_admin_account("mu@t.com", hash_password("pw"), role="merchant_admin", tenant_id=tid)
    item_id = db.create_tenant_menu_item(tid, 0, "Old Dish", "旧菜", "10k")
    resp = mobile_client.put(
        f"/admin/api/v1/merchant/menu/{item_id}",
        json={"original_name": "New Dish", "price": "15k", "status": "inactive"},
        headers=_admin_auth_header(maid, "merchant_admin", tenant_id=tid),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["original_name"] == "New Dish"
    assert data["price"] == "15k"
    assert data["status"] == "inactive"


def test_merchant_menu_delete(mobile_client, jwt_secret):
    """merchant_admin 可以删除菜品。"""
    import database as db
    from auth.admin_auth import hash_password

    tid = db.create_tenant("DelMenu Cafe", "delmenu-cafe")
    maid = db.create_admin_account("mdel@t.com", hash_password("pw"), role="merchant_admin", tenant_id=tid)
    item_id = db.create_tenant_menu_item(tid, 0, "ToDelete", "待删", "5k")
    resp = mobile_client.delete(
        f"/admin/api/v1/merchant/menu/{item_id}",
        headers=_admin_auth_header(maid, "merchant_admin", tenant_id=tid),
    )
    assert resp.status_code == 200
    assert db.get_tenant_menu_item(item_id) is None


def test_merchant_cannot_access_other_tenant(mobile_client, jwt_secret):
    """merchant_admin 不应能操作其他商家的数据。"""
    import database as db
    from auth.admin_auth import hash_password

    tid1 = db.create_tenant("T1 Cafe", "t1-cafe")
    tid2 = db.create_tenant("T2 Cafe", "t2-cafe")
    maid = db.create_admin_account("other@t.com", hash_password("pw"), role="merchant_admin", tenant_id=tid1)
    item_id = db.create_tenant_menu_item(tid2, 0, "Other Dish", "其他菜", "20k")
    resp = mobile_client.put(
        f"/admin/api/v1/merchant/menu/{item_id}",
        json={"price": "99k"},
        headers=_admin_auth_header(maid, "merchant_admin", tenant_id=tid1),
    )
    assert resp.status_code == 404


def test_public_tenant_detail(mobile_client):
    """公开 API 无需认证即可查看商家信息。"""
    import database as db

    tid = db.create_tenant("Public Cafe", "public-cafe", address="Street 1")
    resp = mobile_client.get("/api/v1/tenants/public-cafe")
    assert resp.status_code == 200
    data = resp.json()
    assert data["name"] == "Public Cafe"
    assert data["address"] == "Street 1"


def test_public_tenant_menu(mobile_client):
    """公开 API 只返回 active 状态的菜品。"""
    import database as db

    tid = db.create_tenant("PubMenu Cafe", "pubmenu-cafe")
    db.create_tenant_menu_item(tid, 0, "Active Dish", "在售菜", "10k")
    # 创建 inactive 菜品（直接 SQL 插入 status）
    with db._connect() as conn:
        conn.execute(
            "INSERT INTO tenant_menu_items (tenant_id, seq, original_name, status) VALUES (?, ?, ?, ?)",
            (tid, 1, "Inactive Dish", "inactive"),
        )
    resp = mobile_client.get("/api/v1/tenants/pubmenu-cafe/menu")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 1
    assert data["items"][0]["original_name"] == "Active Dish"


def test_public_api_no_auth_required(mobile_client):
    """公开 API 不需要认证头。"""
    resp = mobile_client.get("/api/v1/tenants/nonexistent")
    # 即使商家不存在，也应返回 404（而非 401）
    assert resp.status_code == 404


if __name__ == "__main__":
    import subprocess
    import sys
    result = subprocess.run(
        [".venv/bin/pytest", __file__, "-v", "--tb=short"],
        cwd=os.path.dirname(os.path.abspath(__file__)) or ".",
    )
    sys.exit(result.returncode)
