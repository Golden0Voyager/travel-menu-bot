"""travel-menu-bot 核心逻辑验证。

运行方式：
    .venv/bin/pytest verify_bot.py -v
    或 .venv/bin/python verify_bot.py
"""
import html
import os
from unittest.mock import AsyncMock, MagicMock, patch

# 测试前置：写入占位环境变量并关闭签名校验（我们用独立测试覆盖签名）
os.environ.setdefault("GEMINI_API_KEY", "test_key")
os.environ.setdefault("TWILIO_ACCOUNT_SID", "AC" + "0" * 32)
os.environ.setdefault("TWILIO_AUTH_TOKEN", "test_token")
os.environ.setdefault("TWILIO_NUMBER", "whatsapp:+14155238886")
os.environ["VALIDATE_TWILIO_SIGNATURE"] = "False"
os.environ["DB_PATH"] = ":memory:"  # 每次测试独立的内存库

import pytest
from fastapi.testclient import TestClient
from twilio.request_validator import RequestValidator

# 延迟导入，确保上面环境变量生效
from config import settings  # noqa: E402
from database import check_and_reserve_usage, get_user_profile, init_db, update_user_profile  # noqa: E402
from main import app  # noqa: E402


@pytest.fixture(autouse=True)
def _fresh_db(tmp_path, monkeypatch):
    """每个测试一个独立 SQLite 文件。"""
    db_file = tmp_path / "test.db"
    monkeypatch.setattr(settings, "db_path", str(db_file))
    init_db()
    yield


@pytest.fixture
def client():
    fake_redis = MagicMock()
    fake_redis.enqueue_job = AsyncMock(return_value=MagicMock(job_id="job-fake"))
    app.state.redis = fake_redis
    with TestClient(app) as c:
        yield c, fake_redis


def _decoded(resp) -> str:
    return html.unescape(resp.text)


# ========== 文本路径 ==========

def test_onboarding_allergy_setup(client):
    c, _ = client
    user = "whatsapp:+8613800000000"
    r = c.post("/webhook", data={"From": user, "Body": "allergy: peanuts, milk", "NumMedia": "0"})
    text = _decoded(r)
    assert r.status_code == 200
    assert "设置成功" in text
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
    assert "过长" in _decoded(r)


def test_allergy_empty_payload(client):
    c, _ = client
    r = c.post("/webhook", data={
        "From": "whatsapp:+8613800000002",
        "Body": "allergy:   ",
        "NumMedia": "0",
    })
    assert "未识别" in _decoded(r)


def test_onboarding_new_user(client):
    c, _ = client
    r = c.post("/webhook", data={
        "From": "whatsapp:+8613800000003",
        "Body": "hi",
        "NumMedia": "0",
    })
    assert "欢迎" in _decoded(r)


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
    assert "AI 营养师" in text
    fake_redis.enqueue_job.assert_awaited_once()
    args = fake_redis.enqueue_job.await_args.args
    assert args[0] == "analyze_menu"
    assert args[1] == user
    assert args[2] == "https://api.twilio.com/media/xyz.jpg"
    assert args[3] == "peanuts"


def test_daily_limit_enforced(client):
    c, fake_redis = client
    user = "whatsapp:+8613800000011"
    # 把额度一次性用完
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
    assert "今日额度已用完" in text
    fake_redis.enqueue_job.assert_not_awaited()


# ========== 签名校验 ==========

def test_webhook_signature_rejected(monkeypatch):
    """开启签名校验后，错误签名应返回 403。"""
    monkeypatch.setattr(settings, "validate_twilio_signature", True)
    fake_redis = MagicMock()
    fake_redis.enqueue_job = AsyncMock()
    app.state.redis = fake_redis
    with TestClient(app) as c:
        r = c.post(
            "/webhook",
            data={"From": "whatsapp:+8613800000020", "Body": "hi", "NumMedia": "0"},
            headers={"X-Twilio-Signature": "garbage"},
        )
    assert r.status_code == 403


def test_webhook_signature_accepted(monkeypatch):
    """正确签名应放行。"""
    monkeypatch.setattr(settings, "validate_twilio_signature", True)
    monkeypatch.setattr(settings, "public_base_url", "http://testserver")

    validator = RequestValidator(settings.twilio_auth_token)
    url = "http://testserver/webhook"
    params = {"From": "whatsapp:+8613800000021", "Body": "hi", "NumMedia": "0"}
    sig = validator.compute_signature(url, params)

    fake_redis = MagicMock()
    fake_redis.enqueue_job = AsyncMock()
    app.state.redis = fake_redis
    with TestClient(app) as c:
        r = c.post("/webhook", data=params, headers={"X-Twilio-Signature": sig})
    assert r.status_code == 200


# ========== 数据库 ==========

def test_daily_limit_atomic():
    user = "whatsapp:+8613800000030"
    allowed = 0
    denied = 0
    for _ in range(settings.daily_limit + 5):
        ok, _ = check_and_reserve_usage(user, settings.daily_limit)
        if ok: allowed += 1
        else: denied += 1
    assert allowed == settings.daily_limit
    assert denied == 5


def test_cross_day_reset(monkeypatch):
    import datetime
    import database as db_mod

    user = "whatsapp:+8613800000031"
    for _ in range(settings.daily_limit):
        check_and_reserve_usage(user, settings.daily_limit)
    ok, _ = check_and_reserve_usage(user, settings.daily_limit)
    assert ok is False

    # 伪造第二天
    real_date = datetime.date
    class FakeDate(real_date):
        @classmethod
        def today(cls):
            return real_date.today() + datetime.timedelta(days=1)
    monkeypatch.setattr(db_mod.datetime, "date", FakeDate)

    ok, remaining = check_and_reserve_usage(user, settings.daily_limit)
    assert ok is True
    assert remaining == settings.daily_limit - 1


if __name__ == "__main__":
    import subprocess
    result = subprocess.run(
        [".venv/bin/pytest", __file__, "-v", "--tb=short"],
        cwd=os.path.dirname(os.path.abspath(__file__)) or ".",
    )
    exit(result.returncode)
