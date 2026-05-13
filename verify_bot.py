"""travel-menu-bot 核心逻辑验证。

运行方式：
    .venv/bin/pytest verify_bot.py -v
    或 .venv/bin/python verify_bot.py
"""
import html
import os
from unittest.mock import AsyncMock, MagicMock, patch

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
from main import app


def _make_fake_redis() -> MagicMock:
    fake = MagicMock()
    fake.enqueue_job = AsyncMock(return_value=MagicMock(job_id="job-fake"))
    fake.close = AsyncMock()
    return fake


def _make_fake_rate_redis() -> MagicMock:
    """内存字典模拟 redis.asyncio，支持 get/set/delete 语义。"""
    store: dict[str, str] = {}

    async def _get(key):
        return store.get(key)

    async def _set(key, value, ex=None, **kwargs):
        store[key] = value

    async def _delete(*keys):
        for k in keys:
            store.pop(k, None)

    fake = MagicMock()
    fake.get = AsyncMock(side_effect=_get)
    fake.set = AsyncMock(side_effect=_set)
    fake.delete = AsyncMock(side_effect=_delete)
    fake.close = AsyncMock()
    return fake


@pytest.fixture
def client(tmp_path, monkeypatch):
    """每个测试：独立 SQLite + mocked Redis。"""
    db_file = tmp_path / "test.db"
    monkeypatch.setattr(settings, "db_path", str(db_file))
    monkeypatch.setattr(settings, "validate_twilio_signature", False)
    init_db()

    fake_redis = _make_fake_redis()
    fake_rate_redis = _make_fake_rate_redis()

    async def fake_create_pool(*args, **kwargs):
        return fake_redis

    monkeypatch.setattr(main_mod, "create_pool", fake_create_pool)
    monkeypatch.setattr(main_mod, "refresh_exchange_rates", AsyncMock())

    # mock aioredis.from_url to return our fake rate redis
    with patch("main.aioredis.from_url", return_value=fake_rate_redis):
        with TestClient(app) as c:
            yield c, fake_redis


@pytest.fixture
def signed_client(tmp_path, monkeypatch):
    """同 client，但开启签名校验且固定 public_base_url=http://testserver。"""
    db_file = tmp_path / "test.db"
    monkeypatch.setattr(settings, "db_path", str(db_file))
    monkeypatch.setattr(settings, "validate_twilio_signature", True)
    monkeypatch.setattr(settings, "public_base_url", "http://testserver")
    init_db()

    fake_redis = _make_fake_redis()
    fake_rate_redis = _make_fake_rate_redis()

    async def fake_create_pool(*args, **kwargs):
        return fake_redis

    monkeypatch.setattr(main_mod, "create_pool", fake_create_pool)
    monkeypatch.setattr(main_mod, "refresh_exchange_rates", AsyncMock())

    with patch("main.aioredis.from_url", return_value=fake_rate_redis):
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
    c, fake_redis = client
    user = "whatsapp:+8613800000010"
    update_user_profile(user, allergen_list="peanuts")

    r = c.post("/webhook", data={
        "From": user,
        "NumMedia": "1",
        "MediaUrl0": "https://api.twilio.com/media/xyz.jpg",
    })
    text = _decoded(r)
    assert r.status_code == 200
    fake_redis.enqueue_job.assert_awaited_once()
    args = fake_redis.enqueue_job.await_args.args
    assert args[0] == "analyze_menu"
    assert args[1] == user
    assert args[2] == "https://api.twilio.com/media/xyz.jpg"
    assert args[3] == "peanuts"
    # args[4] = lang ("en"), args[5] = currency ("USD")
    assert args[4] == "en"
    assert args[5] == "USD"


def test_daily_limit_enforced(client):
    c, fake_redis = client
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
    fake_redis.enqueue_job.assert_not_awaited()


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
    c, fake_redis = client
    user = "whatsapp:+8613800000060"
    update_user_profile(user, allergen_list="shrimp", ui_language="ja", home_currency="JPY")

    r = c.post("/webhook", data={
        "From": user,
        "NumMedia": "1",
        "MediaUrl0": "https://api.twilio.com/media/abc.jpg",
    })
    assert r.status_code == 200
    fake_redis.enqueue_job.assert_awaited_once()
    args = fake_redis.enqueue_job.await_args.args
    assert args[4] == "ja"
    assert args[5] == "JPY"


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


def test_order_with_menu_context_enqueues_phrase(client, monkeypatch):
    """保存菜单上下文后，回复 'order 1,2' 应入 generate_phrase 队列。"""
    import asyncio
    from session_state import save_menu_context

    c, fake_redis = client
    user = "whatsapp:+8613800000073"
    update_user_profile(user, allergen_list="peanut", ui_language="en")

    rate_redis = c.app.state.rate_redis
    asyncio.run(save_menu_context(rate_redis, user, ["Nasi Goreng", "Rendang", "Sate Ayam"]))

    r = c.post("/webhook", data={"From": user, "Body": "order 1,3", "NumMedia": "0"})
    text = _decoded(r)
    assert r.status_code == 200
    fake_redis.enqueue_job.assert_awaited_once()
    args = fake_redis.enqueue_job.await_args.args
    assert args[0] == "generate_phrase"
    assert args[1] == user
    assert args[2] == ["Nasi Goreng", "Sate Ayam"]
    assert args[3] == "peanut"


def test_order_invalid_index(client, monkeypatch):
    import asyncio
    from session_state import save_menu_context

    c, _ = client
    user = "whatsapp:+8613800000074"
    rate_redis = c.app.state.rate_redis
    asyncio.run(save_menu_context(rate_redis, user, ["Dish A", "Dish B"]))

    r = c.post("/webhook", data={"From": user, "Body": "order 99", "NumMedia": "0"})
    text = _decoded(r)
    assert "2" in text


def test_order_single_digit(client):
    """'1' 单个数字应等价于 'order 1'。"""
    import asyncio
    from session_state import save_menu_context

    c, fake_redis = client
    user = "whatsapp:+8613800000075"
    rate_redis = c.app.state.rate_redis
    asyncio.run(save_menu_context(rate_redis, user, ["Dish X", "Dish Y"]))

    r = c.post("/webhook", data={"From": user, "Body": "2", "NumMedia": "0"})
    assert r.status_code == 200
    fake_redis.enqueue_job.assert_awaited_once()
    args = fake_redis.enqueue_job.await_args.args
    assert args[0] == "generate_phrase"
    assert args[2] == ["Dish Y"]


def test_worker_dish_extraction():
    """_extract_dish_names 能从分析报告里抽出菜名。"""
    from worker import _extract_dish_names
    report = """*风险总结*: ⚠️ 1 道菜含花生

1. *Nasi Goreng* ✅ 安全 · 国菜
2. *Rendang* ⚠️ 可能含花生
3. *Sate Ayam* · ⚠️ 含花生酱

🏆 TOP 3 推荐
"""
    names = _extract_dish_names(report)
    assert "Nasi Goreng" in names
    assert "Rendang" in names
    assert "Sate Ayam" in names


def test_disclaimer_template():
    from i18n import t
    en_disc = t("disclaimer", "en")
    zh_disc = t("disclaimer", "zh")
    assert "reference" in en_disc.lower()
    assert "参考" in zh_disc


if __name__ == "__main__":
    import subprocess
    import sys
    result = subprocess.run(
        [".venv/bin/pytest", __file__, "-v", "--tb=short"],
        cwd=os.path.dirname(os.path.abspath(__file__)) or ".",
    )
    sys.exit(result.returncode)
