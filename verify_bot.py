"""travel-menu-bot 核心逻辑验证。

运行方式：
    .venv/bin/pytest verify_bot.py -v
    或 .venv/bin/python verify_bot.py
"""
import html
import os
import time
from unittest.mock import AsyncMock, MagicMock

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
    text = t(key, lang, dish="TEST_DISH", max_index=5)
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


# ========== Task 5: menu_service schema + dict 升级 ==========

@pytest.mark.asyncio
async def test_analyze_and_reply_uses_renderer_and_stores_dict_context(monkeypatch):
    """analyze_and_reply 收到 MenuReport 后：调 renderer 渲染，on_dishes_extracted 收 list[dict]。"""
    import menu_service
    from ai_engine import Dish, DishSafety, MenuReport

    fake_report = MenuReport(
        risk_summary="all good",
        dishes=[
            Dish(seq=1, original_number="5", original_name="Nasi Goreng",
                 translated_name="印尼炒饭", safety=DishSafety.SAFE),
            Dish(seq=2, original_name="Rendang", translated_name="仁当牛肉",
                 safety=DishSafety.CAUTION, safety_reason="可能含椰浆"),
        ],
    )

    async def fake_analyze(*_args, **_kwargs):
        return fake_report

    async def fake_download(*_args, **_kwargs):
        return b"img"

    sent_messages: list[str] = []

    async def fake_send(twilio, to, body):
        sent_messages.append(body)

    monkeypatch.setattr(menu_service, "analyze_menu_with_allergens", fake_analyze)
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
    """ai_engine 返回 str（错误路径）时，menu_service 直接发给用户，不调 renderer。"""
    import menu_service

    async def fake_analyze(*_args, **_kwargs):
        return "⚠️ AI 服务繁忙"

    async def fake_download(*_args, **_kwargs):
        return b"img"

    sent: list[str] = []

    async def fake_send(twilio, to, body):
        sent.append(body)

    monkeypatch.setattr(menu_service, "analyze_menu_with_allergens", fake_analyze)
    monkeypatch.setattr(menu_service, "download_twilio_media", fake_download)
    monkeypatch.setattr(menu_service, "send_whatsapp", fake_send)

    await menu_service.analyze_and_reply(
        http=MagicMock(), twilio=MagicMock(), whatsapp_id="whatsapp:+x",
        media_url="http://x", allergens="", target_lang="zh",
        home_currency="USD", exchange_rate=None, grounding=None,
    )
    assert sent == ["⚠️ AI 服务繁忙"]


def test_extract_dish_names_removed():
    """extract_dish_names 函数已被移除（schema 后不再需要正则）。"""
    import menu_service
    assert not hasattr(menu_service, "extract_dish_names")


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


def test_returning_user_text_includes_photo_tips_short(client):
    """老用户文本 onboarding 应含简短 tips，不含详细 6 条。"""
    c, _ = client
    user = "whatsapp:+8613800000201"
    update_user_profile(user, ui_language="zh")
    r = c.post("/webhook", data={"From": user, "Body": "hi", "NumMedia": "0"})
    text = _decoded(r)
    assert "拍照小贴士" in text or "Photo tip" in text
    assert "覆膜" not in text  # photo_tips_full 中"覆膜菜单"的关键词


def test_new_user_first_image_schedules_onboarding_before_analysis(client, monkeypatch):
    """新用户首次发图：BackgroundTasks 中先发 welcome+tips，再调 analyze_and_reply。"""
    c, (fake_analyze, _) = client

    call_order: list[str] = []

    async def fake_send_whatsapp(twilio, to, body):
        if "整页" in body or "full page" in body.lower():
            call_order.append("onboarding")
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
        "MediaUrl0": "http://twilio/img.jpg",
    })
    assert r.status_code == 200

    assert "onboarding" in call_order, call_order
    assert "analyze" in call_order, call_order
    assert call_order.index("onboarding") < call_order.index("analyze")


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


if __name__ == "__main__":
    import subprocess
    import sys
    result = subprocess.run(
        [".venv/bin/pytest", __file__, "-v", "--tb=short"],
        cwd=os.path.dirname(os.path.abspath(__file__)) or ".",
    )
    sys.exit(result.returncode)
