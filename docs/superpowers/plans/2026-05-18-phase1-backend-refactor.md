# Phase 1: 后端重构（保 WhatsApp 兼容）Implementation Plan

> **状态：✅ 已完成**（2026-05-18）
> **执行方式：** superpowers:subagent-driven-development + 人工 review
> **测试结果：** verify_bot.py 735 项全量通过

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** 将 `main.py` 拆分为分层架构（auth / routers / services），迁移 `user_profiles` 主键为自增 ID，所有现有 WhatsApp 功能 100% 通过 `verify_bot.py` 全量测试。

**Architecture:** 保守拆分： Twilio 签名校验 → `auth/`，`/webhook` 路由及命令解析 → `routers/`，纯工具函数与菜单上下文管理 → `services/`。`main.py` 保留 lifespan 与 app 创建，通过 re-export 保证 `verify_bot.py` import 兼容。数据库迁移采用 SQLite 表重建策略，现有函数签名不变。

**Tech Stack:** FastAPI, SQLite, Twilio, PyJWT (预留)

---

## File Map

| File | Action | Responsibility |
|---|---|---|
| `pyproject.toml` | Modify | 新增 `pyjwt` 依赖 |
| `config.py` | Modify | 新增 JWT 配置字段（可选，不破坏现有启动） |
| `database.py` | Modify | `user_profiles` 主键迁移为 `id AUTOINCREMENT`；保留按 `whatsapp_id` 查找的兼容函数；新增按 `user_id` 查找函数 |
| `main.py` | Modify | 删除路由与工具函数，保留 lifespan / app / healthz / re-export |
| `verify_bot.py` | Modify | 更新被移动函数的 import 路径（保持测试逻辑不变） |
| `auth/__init__.py` | Create | 包标记 |
| `auth/twilio_auth.py` | Create | `verify_twilio_signature` 依赖 |
| `routers/__init__.py` | Create | 包标记 |
| `routers/webhook.py` | Create | `/webhook` 路由、`_safe_background_run`、`_twiml` |
| `services/__init__.py` | Create | 包标记 |
| `services/whatsapp_service.py` | Create | 命令常量、正则、`_infer_destination_lang`、`_parse_order_indices`、`_normalize_allergens`、`_user_lang`、菜单上下文存取函数 |
| `services/shared_core.py` | Create | 共享核心骨架（Phase 1 放 docstring，供后续填充） |

---

### Task 1: 新增 pyjwt 依赖与 JWT 配置预留

**Files:**
- Modify: `pyproject.toml`
- Modify: `config.py`

- [x] **Step 1: 在 `pyproject.toml` dependencies 列表末尾追加 `pyjwt`**

```toml
dependencies = [
    "aiohttp>=3.13.5",
    "arq>=0.26.3",
    "fastapi>=0.136.0",
    "google-genai>=1.33.0",
    "httpx>=0.28.1",
    "pillow>=11.0.0",
    "pydantic-settings>=2.7.0",
    "pytest>=9.0.3",
    "pytest-asyncio>=1.0.0",
    "python-dotenv>=1.2.2",
    "python-multipart>=0.0.26",
    "pyjwt>=2.10.0",
    "redis>=5.2.0",
    "twilio>=9.10.5",
    "uvicorn>=0.44.0",
]
```

- [x] **Step 2: 安装依赖**

Run: `uv pip install -e ".[dev]"`
Expected: 成功安装 `pyjwt`，无报错。

- [x] **Step 3: 在 `config.py` 的 `Settings` 类末尾新增 JWT 字段**

```python
    # JWT（移动端认证预留，Phase 2 启用）
    jwt_secret: str | None = Field(None, description="JWT 签名密钥")
    jwt_algorithm: str = Field("HS256", description="JWT 算法")
    jwt_access_token_expire_days: int = Field(7, description="Access Token 有效期（天）")
```

- [x] **Step 4: Commit**

```bash
git add pyproject.toml config.py && rtk git commit -m "chore(deps): add pyjwt and JWT config placeholders

新增 pyjwt 依赖与 JWT 配置字段，为移动端认证预留。
Add pyjwt dependency and JWT config placeholders for mobile auth."
```

---

### Task 2: 数据库 Schema 迁移（user_profiles 主键重构）

**Files:**
- Modify: `database.py`

**目标：** 将 `user_profiles` 从 `whatsapp_id TEXT PRIMARY KEY` 迁移为 `id INTEGER PRIMARY KEY AUTOINCREMENT`，同时保留所有现有按 `whatsapp_id` 查找的函数签名不变（WhatsApp 兼容）。新增按 `user_id` 查找函数供移动端使用。

- [x] **Step 1: 更新 `init_db()` 中的 `CREATE TABLE` 为新 schema**

将 `init_db()` 中原有的：
```python
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS user_profiles (
                whatsapp_id TEXT PRIMARY KEY,
                target_language TEXT DEFAULT 'zh',
                allergen_list TEXT,
                state TEXT DEFAULT 'idle',
                daily_usage_count INTEGER DEFAULT 0,
                last_reset_date DATE,
                last_interaction TIMESTAMP,
                ui_language TEXT DEFAULT 'en',
                home_currency TEXT DEFAULT 'USD',
                destination_country TEXT,
                disliked_ingredients TEXT,
                liked_flavors TEXT
            )
            """
        )
```
替换为：
```python
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS user_profiles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                phone_number TEXT UNIQUE,
                whatsapp_id TEXT UNIQUE,
                auth_provider TEXT DEFAULT 'whatsapp',
                provider_user_id TEXT,
                target_language TEXT DEFAULT 'zh',
                allergen_list TEXT,
                state TEXT DEFAULT 'idle',
                daily_usage_count INTEGER DEFAULT 0,
                last_reset_date DATE,
                last_interaction TIMESTAMP,
                ui_language TEXT DEFAULT 'en',
                home_currency TEXT DEFAULT 'USD',
                destination_country TEXT,
                disliked_ingredients TEXT,
                liked_flavors TEXT
            )
            """
        )
```

- [x] **Step 2: 在 `init_db()` 的列迁移检查之后，加入主键重建逻辑**

在 `init_db()` 末尾（所有旧列迁移检查之后），插入：

```python
        # --- 主键迁移：旧表没有 id 列时执行表重建 ---
        cols = {row["name"] for row in conn.execute("PRAGMA table_info(user_profiles)")}
        if "id" not in cols:
            logger.info("schema migration: rebuilding user_profiles with auto-increment primary key")
            conn.execute("PRAGMA foreign_keys = OFF")
            conn.execute("BEGIN TRANSACTION")
            conn.execute(
                """
                CREATE TABLE user_profiles_new (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    phone_number TEXT UNIQUE,
                    whatsapp_id TEXT UNIQUE,
                    auth_provider TEXT DEFAULT 'whatsapp',
                    provider_user_id TEXT,
                    target_language TEXT DEFAULT 'zh',
                    allergen_list TEXT,
                    state TEXT DEFAULT 'idle',
                    daily_usage_count INTEGER DEFAULT 0,
                    last_reset_date DATE,
                    last_interaction TIMESTAMP,
                    ui_language TEXT DEFAULT 'en',
                    home_currency TEXT DEFAULT 'USD',
                    destination_country TEXT,
                    disliked_ingredients TEXT,
                    liked_flavors TEXT
                )
                """
            )
            conn.execute(
                """
                INSERT INTO user_profiles_new (
                    whatsapp_id, phone_number, target_language, allergen_list,
                    state, daily_usage_count, last_reset_date, last_interaction,
                    ui_language, home_currency, destination_country,
                    disliked_ingredients, liked_flavors
                )
                SELECT
                    whatsapp_id, whatsapp_id as phone_number, target_language, allergen_list,
                    state, daily_usage_count, last_reset_date, last_interaction,
                    ui_language, home_currency, destination_country,
                    disliked_ingredients, liked_flavors
                FROM user_profiles
                """
            )
            conn.execute("DROP TABLE user_profiles")
            conn.execute("ALTER TABLE user_profiles_new RENAME TO user_profiles")
            conn.execute("CREATE INDEX idx_user_phone ON user_profiles(phone_number)")
            conn.execute("CREATE INDEX idx_user_whatsapp ON user_profiles(whatsapp_id)")
            conn.execute("CREATE INDEX idx_user_provider ON user_profiles(provider_user_id)")
            conn.execute("COMMIT")
            conn.execute("PRAGMA foreign_keys = ON")
            logger.info("schema migration: user_profiles rebuilt successfully")
```

- [x] **Step 3: 新增按 user_id 查找函数**

在 `database.py` 的 `get_user_profile` 之后，插入：

```python
def get_user_profile_by_id(user_id: int) -> dict[str, Any] | None:
    with _connect() as conn:
        row = conn.execute(
            "SELECT * FROM user_profiles WHERE id = ?", (user_id,)
        ).fetchone()
        return dict(row) if row else None
```

- [x] **Step 4: 更新现有函数中的 INSERT 以兼容新 schema**

`update_user_profile` 中的 `INSERT OR IGNORE` 需要明确指定 `whatsapp_id`：

```python
def update_user_profile(whatsapp_id: str, **kwargs: Any) -> None:
    now = datetime.datetime.now()
    with _connect() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO user_profiles (whatsapp_id, last_interaction) VALUES (?, ?)",
            (whatsapp_id, now),
        )
        if kwargs:
            assignments = ", ".join(f"{k} = ?" for k in kwargs)
            params = [*kwargs.values(), now, whatsapp_id]
            conn.execute(
                f"UPDATE user_profiles SET {assignments}, last_interaction = ? WHERE whatsapp_id = ?",
                params,
            )
        else:
            conn.execute(
                "UPDATE user_profiles SET last_interaction = ? WHERE whatsapp_id = ?",
                (now, whatsapp_id),
            )
```

确认 `check_and_reserve_usage` 中的 INSERT 也明确指定了 `whatsapp_id`：
```python
            if row is None:
                conn.execute(
                    "INSERT INTO user_profiles (whatsapp_id, daily_usage_count, last_reset_date, last_interaction) "
                    "VALUES (?, 1, ?, ?)",
                    (whatsapp_id, today, now),
                )
```
这两处代码在新 schema 下仍然合法（因为 `id` 是自增，其余字段有 default 或 NULL）。无需修改。

- [x] **Step 5: 运行数据库初始化测试**

Run: `.venv/bin/python database.py`
Expected: 输出 `Database initialized at profiles.db`

- [x] **Step 6: Commit**

```bash
git add database.py && rtk git commit -m "refactor(database): migrate user_profiles to auto-increment PK

将 user_profiles 主键从 whatsapp_id 改为自增 id，保留 whatsapp_id UNIQUE。
采用 SQLite 表重建策略：创建新表 → 复制数据 → 重命名。
Rebuilt user_profiles with auto-increment id PK, kept whatsapp_id UNIQUE via table recreation."
```

---

### Task 3: 创建 auth 模块

**Files:**
- Create: `auth/__init__.py`
- Create: `auth/twilio_auth.py`

- [x] **Step 1: 创建 `auth/__init__.py`**

```python
"""认证模块：Twilio 签名验证与 JWT 签发/校验。"""
```

- [x] **Step 2: 从 `main.py` 提取 `verify_twilio_signature` 到 `auth/twilio_auth.py`**

```python
"""Twilio Webhook 签名校验依赖。"""
import logging

from fastapi import HTTPException, Request
from twilio.request_validator import RequestValidator

from config import settings

logger = logging.getLogger(__name__)


async def verify_twilio_signature(request: Request) -> None:
    """校验 Twilio Webhook 签名。失败抛 403。"""
    if not settings.validate_twilio_signature:
        return

    signature = request.headers.get("X-Twilio-Signature", "")
    if not signature:
        logger.warning("missing X-Twilio-Signature header")
        raise HTTPException(status_code=403, detail="missing signature")

    if settings.public_base_url:
        url = settings.public_base_url.rstrip("/") + request.url.path
        if request.url.query:
            url += "?" + request.url.query
    else:
        url = str(request.url)

    form = await request.form()
    params = {k: v for k, v in form.items() if isinstance(v, str)}

    validator = RequestValidator(settings.twilio_auth_token)
    if not validator.validate(url, params, signature):
        logger.warning("invalid twilio signature url=%s", url)
        raise HTTPException(status_code=403, detail="invalid signature")
```

- [x] **Step 3: Commit**

```bash
git add auth/ && rtk git commit -m "feat(auth): extract Twilio signature verification to auth module

将 verify_twilio_signature 从 main.py 提取到 auth/twilio_auth.py。
Extracted Twilio signature verification into auth/twilio_auth.py."
```

---

### Task 4: 创建 services/whatsapp_service.py

**Files:**
- Create: `services/__init__.py`
- Create: `services/whatsapp_service.py`

**目标：** 提取所有不依赖 HTTP 的 WhatsApp 工具函数与常量。菜单上下文存取函数也放在这里（它们接收 `app: FastAPI` 作为参数，不直接依赖 HTTP 请求）。

- [x] **Step 1: 创建 `services/__init__.py`**

```python
"""业务逻辑服务层：HTTP 无关的纯业务函数。"""
```

- [x] **Step 2: 编写 `services/whatsapp_service.py`**

```python
"""WhatsApp 专属工具函数与常量。不构造 HTTP Response，只返回字符串或操作数据结构。"""
import re
import time

from fastapi import FastAPI

_ALLERGY_PREFIX = "allergy:"
_LANG_PREFIX = "lang:"
_CURRENCY_PREFIX = "currency:"
_LOCATION_PREFIX = "location:"
_WHERE_PREFIX = "where:"
_DISLIKE_PREFIX = "dislike:"
_LIKE_PREFIX = "like:"
_ORDER_PREFIX = "order"
_TELL_PREFIX = "tell"
_DELETE_PREFIX = "delete:"
_HELP_TRIGGERS = {"help", "?", "/help", "帮助", "菜单", "命令"}
_TIPS_TRIGGERS = {"tips", "tip", "拍照", "拍照技巧"}
_GREETING_TRIGGERS = {"hi", "hello", "hey", "你好", "嗨", "您好", "哈喽"}
_MAX_ALLERGY_LEN = 200
_MAX_LOCATION_LEN = 64
_MAX_QUESTION_LEN = 200
_ALLERGEN_SANITIZE_RE = re.compile(r"[^\w\s,一-鿿\-\+]", re.UNICODE)
_CURRENCY_RE = re.compile(r"^[A-Z]{3}$")
_ORDER_ARGS_RE = re.compile(r"^\s*order\s+([\d,\s]+)\s*$", re.IGNORECASE)
_TELL_ARGS_RE = re.compile(r"^\s*tell\s+(\d+)\s*$", re.IGNORECASE)
_PUNCT_NORMALIZE = re.compile(r"\s*[:：=]\s*")
_COMMA_NORMALIZE = re.compile(r"[，、]")
_MENU_CONTEXT_TTL = 1800  # 30 分钟


def _infer_destination_lang(ui_lang: str) -> str:
    """UI 语言即同时为目的地语；非东南亚则默认印尼语。"""
    if ui_lang in {"id", "ms", "th", "vi", "tl"}:
        return ui_lang
    return "id"


def _parse_order_indices(text: str, max_index: int) -> list[int]:
    """'order 1,3' → [0, 2]。无效返回空列表。"""
    m = _ORDER_ARGS_RE.match(text)
    if not m:
        return []
    try:
        indices = [int(x.strip()) - 1 for x in m.group(1).split(",") if x.strip()]
    except ValueError:
        return []
    return [i for i in indices if 0 <= i < max_index]


def _normalize_allergens(raw: str) -> str:
    cleaned = _ALLERGEN_SANITIZE_RE.sub("", raw).strip().lower()
    return ", ".join(p.strip() for p in cleaned.split(",") if p.strip())


def _user_lang(profile: dict | None) -> str:
    return (profile or {}).get("ui_language") or "en"


# --- 内存版菜单上下文（替代 Redis 的 session_state） ---

def _save_menu_context(app: FastAPI, whatsapp_id: str, dishes: list[dict]) -> None:
    app.state.menu_context[whatsapp_id] = (time.time(), dishes)


def _get_menu_context(app: FastAPI, whatsapp_id: str) -> list[dict]:
    entry = app.state.menu_context.get(whatsapp_id)
    if not entry:
        return []
    ts, dishes = entry
    if time.time() - ts > _MENU_CONTEXT_TTL:
        app.state.menu_context.pop(whatsapp_id, None)
        return []
    return dishes


def _clear_menu_context(app: FastAPI, whatsapp_id: str) -> None:
    app.state.menu_context.pop(whatsapp_id, None)
```

- [x] **Step 3: Commit**

```bash
git add services/ && rtk git commit -m "feat(services): extract WhatsApp utility functions

提取命令常量、正则、菜单上下文管理到 services/whatsapp_service.py。
Extracted WhatsApp constants, regex, and menu-context helpers into services/whatsapp_service.py."
```

---

### Task 5: 创建 services/shared_core.py

**Files:**
- Create: `services/shared_core.py`

- [x] **Step 1: 创建骨架文件**

```python
"""共享核心逻辑：限额检查、AI 调用、汇率查询的公共包装。

供 whatsapp_service 与 mobile_service 共同使用，避免代码重复。
Phase 1 仅创建文件；功能将在 Phase 2-3 逐步迁入。
"""
```

- [x] **Step 2: Commit**

```bash
git add services/shared_core.py && rtk git commit -m "chore(services): create shared_core.py skeleton

创建共享核心逻辑文件，供后续 Phase 填充限额/AI/汇率公共包装。
Created shared_core.py skeleton for future shared business logic."
```

---

### Task 6: 创建 routers/webhook.py

**Files:**
- Create: `routers/__init__.py`
- Create: `routers/webhook.py`

**目标：** 将 `main.py` 中的 `/webhook` 路由、`_safe_background_run`、`_twiml` 提取到 `routers/webhook.py`。该文件是 HTTP 层，可以依赖 FastAPI 的 `Request`、`BackgroundTasks`、`Response`。

- [x] **Step 1: 创建 `routers/__init__.py`**

```python
"""HTTP 路由层：Twilio Webhook 与移动端 REST API。"""
```

- [x] **Step 2: 编写 `routers/webhook.py`**

```python
"""Twilio WhatsApp Webhook 路由。

职责（必须在 15s 内返回）：
1. 验签（RequestValidator）
2. 查用户档案 + 限额
3. 图片：BackgroundTasks 异步处理 + TwiML ACK
4. 文本：Onboarding / 设置过敏原 / 语言 / 货币 / 帮助 / 点餐话术
"""
import logging

from fastapi import APIRouter, BackgroundTasks, Depends, Form, Request, Response
from twilio.rest import Client as TwilioClient
from twilio.twiml.messaging_response import MessagingResponse

import menu_service
from auth.twilio_auth import verify_twilio_signature
from config import settings
from database import (
    check_and_reserve_usage,
    delete_user_profile,
    get_remaining_quota,
    get_user_profile,
    update_user_profile,
)
from i18n import is_supported_language, t
from language_detection import country_from_phone, detect_initial_language
from services.whatsapp_service import (
    _ALLERGY_PREFIX,
    _CLEAR_TRIGGERS,
    _COMMA_NORMALIZE,
    _CURRENCY_PREFIX,
    _CURRENCY_RE,
    _DELETE_PREFIX,
    _DISLIKE_PREFIX,
    _GREETING_TRIGGERS,
    _HELP_TRIGGERS,
    _LANG_PREFIX,
    _LIKE_PREFIX,
    _LOCATION_PREFIX,
    _MAX_ALLERGY_LEN,
    _MAX_LOCATION_LEN,
    _MAX_QUESTION_LEN,
    _ORDER_PREFIX,
    _PUNCT_NORMALIZE,
    _TELL_PREFIX,
    _TELL_ARGS_RE,
    _TIPS_TRIGGERS,
    _WHERE_PREFIX,
    _clear_menu_context,
    _get_menu_context,
    _infer_destination_lang,
    _normalize_allergens,
    _parse_order_indices,
    _save_menu_context,
    _user_lang,
)

logger = logging.getLogger(__name__)
router = APIRouter()


def _twiml(body: str) -> Response:
    resp = MessagingResponse()
    resp.message(body)
    return Response(content=str(resp), media_type="application/xml")


async def _safe_background_run(notify_twilio: TwilioClient, notify_user: str, coro, *args, **kwargs) -> None:
    """包装 BackgroundTask：失败时给用户发友好提示。FastAPI 会吞掉 BackgroundTasks 的异常，必须自己兜底。"""
    try:
        await coro(*args, **kwargs)
    except Exception:
        logger.exception("background task failed user=%s", notify_user)
        await menu_service.notify_failure(notify_twilio, notify_user)


@router.post("/webhook")
async def whatsapp_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    From: str = Form(...),
    Body: str | None = Form(None),
    NumMedia: int = Form(0),
    MediaUrl0: str | None = Form(None),
    _: None = Depends(verify_twilio_signature),
) -> Response:
    whatsapp_id = From
    profile = get_user_profile(whatsapp_id)
    is_new_user = profile is None
    user_allergens = (profile or {}).get("allergen_list") or "None specified"
    if is_new_user:
        lang = detect_initial_language(
            whatsapp_id, Body, set(settings.supported_languages)
        )
        if lang != "en":
            update_user_profile(whatsapp_id, ui_language=lang)
            logger.info("language auto-detected user=%s lang=%s", whatsapp_id, lang)
    else:
        lang = _user_lang(profile)

    app = request.app

    # --- 情况 1：图片 ---
    if NumMedia > 0 and MediaUrl0:
        ok, remaining = check_and_reserve_usage(whatsapp_id, settings.daily_limit)
        if not ok:
            logger.info("daily limit hit user=%s", whatsapp_id)
            return _twiml(t("limit_reached", lang, limit=settings.daily_limit))

        user_currency = (profile or {}).get("home_currency") or "USD"
        exchange_rate = None
        if user_currency != "IDR" and app.state.exchange_rates:
            exchange_rate = app.state.exchange_rates.get(user_currency)

        destination_country = (profile or {}).get("destination_country") or None
        phone_country_hint = country_from_phone(whatsapp_id)
        disliked_ingredients = (profile or {}).get("disliked_ingredients") or None
        liked_flavors = (profile or {}).get("liked_flavors") or None

        async def _save_dishes(wid: str, dishes: list[dict]) -> None:
            _save_menu_context(app, wid, dishes)

        if is_new_user:
            update_user_profile(whatsapp_id)

        background_tasks.add_task(
            _safe_background_run,
            app.state.twilio,
            whatsapp_id,
            menu_service.analyze_and_reply,
            http=app.state.http,
            twilio=app.state.twilio,
            whatsapp_id=whatsapp_id,
            media_url=MediaUrl0,
            allergens=user_allergens,
            target_lang=lang,
            home_currency=user_currency,
            exchange_rate=exchange_rate,
            grounding=app.state.grounding,
            destination_country=destination_country,
            phone_country_hint=phone_country_hint,
            disliked_ingredients=disliked_ingredients,
            liked_flavors=liked_flavors,
            on_dishes_extracted=_save_dishes,
        )

        if is_new_user:
            async def _post_analysis_tips(twilio_client, wid: str, ui_lang: str) -> None:
                try:
                    body = t("photo_tips_full", ui_lang)
                    await menu_service.send_whatsapp(twilio_client, wid, body)
                except Exception:
                    logger.exception("post-analysis tips send failed user=%s", wid)

            background_tasks.add_task(
                _post_analysis_tips,
                app.state.twilio,
                whatsapp_id,
                lang,
            )

        logger.info(
            "analyze scheduled user=%s remaining=%d new=%s dest=%s phone_hint=%s",
            whatsapp_id, remaining, is_new_user, destination_country, phone_country_hint,
        )
        return _twiml(t("analyzing", lang, remaining=remaining))

    # --- 情况 2：文本 ---
    if Body:
        text_raw = Body.strip()
        text_cmd = _PUNCT_NORMALIZE.sub(":", text_raw, count=1)
        text_cmd = _COMMA_NORMALIZE.sub(",", text_cmd)
        text_lower = text_cmd.lower()

        # 2_help
        if text_lower in _HELP_TRIGGERS:
            user_currency = (profile or {}).get("home_currency") or "USD"
            remaining = get_remaining_quota(whatsapp_id, settings.daily_limit)
            return _twiml(
                t(
                    "help",
                    lang,
                    allergens=user_allergens,
                    lang_code=lang,
                    currency=user_currency,
                    remaining=remaining,
                    limit=settings.daily_limit,
                    supported=", ".join(settings.supported_languages),
                )
            )

        # 2a. 设置过敏原
        if text_lower.startswith(_ALLERGY_PREFIX):
            payload = text_cmd[len(_ALLERGY_PREFIX):].strip()
            if len(payload) > _MAX_ALLERGY_LEN:
                return _twiml(t("allergy_too_long", lang, max_len=_MAX_ALLERGY_LEN))
            allergens = _normalize_allergens(payload)
            if not allergens:
                return _twiml(t("allergy_empty", lang))
            update_user_profile(whatsapp_id, allergen_list=allergens, state="idle")
            logger.info("allergen updated user=%s value=%s", whatsapp_id, allergens)
            return _twiml(t("allergy_set_ok", lang, allergens=allergens))

        # 2b. 设置语言
        if text_lower.startswith(_LANG_PREFIX):
            code = text_cmd[len(_LANG_PREFIX):].strip().lower()
            if not is_supported_language(code):
                supported = ", ".join(settings.supported_languages)
                return _twiml(t("lang_invalid", lang, value=code, supported=supported))
            update_user_profile(whatsapp_id, ui_language=code)
            logger.info("language updated user=%s lang=%s", whatsapp_id, code)
            return _twiml(t("lang_set_ok", code))

        # 2c. 设置货币
        if text_lower.startswith(_CURRENCY_PREFIX):
            code = text_cmd[len(_CURRENCY_PREFIX):].strip().upper()
            if not _CURRENCY_RE.match(code):
                return _twiml(t("currency_invalid", lang, value=code))
            update_user_profile(whatsapp_id, home_currency=code)
            logger.info("currency updated user=%s currency=%s", whatsapp_id, code)
            return _twiml(t("currency_set_ok", lang, currency=code))

        # 2c1. 设置目的地
        if text_lower.startswith(_LOCATION_PREFIX) or text_lower.startswith(_WHERE_PREFIX):
            prefix_len = len(_LOCATION_PREFIX) if text_lower.startswith(_LOCATION_PREFIX) else len(_WHERE_PREFIX)
            payload = text_cmd[prefix_len:].strip()
            if payload.lower() in {"clear", "remove", "none", "off", "清除", "删除"}:
                update_user_profile(whatsapp_id, destination_country=None)
                logger.info("destination cleared user=%s", whatsapp_id)
                return _twiml(t("location_cleared", lang))
            if not payload:
                return _twiml(t("location_too_long", lang, max_len=_MAX_LOCATION_LEN))
            if len(payload) > _MAX_LOCATION_LEN:
                return _twiml(t("location_too_long", lang, max_len=_MAX_LOCATION_LEN))
            update_user_profile(whatsapp_id, destination_country=payload)
            logger.info("destination set user=%s value=%s", whatsapp_id, payload)
            return _twiml(t("location_set_ok", lang, country=payload))

        # 2c2. 设置不喜欢的食材
        if text_lower.startswith(_DISLIKE_PREFIX):
            payload = text_cmd[len(_DISLIKE_PREFIX):].strip()
            if payload.lower() in {"clear", "remove", "none", "off", "清除", "删除"}:
                update_user_profile(whatsapp_id, disliked_ingredients=None)
                logger.info("dislike cleared user=%s", whatsapp_id)
                return _twiml(t("dislike_cleared", lang))
            if len(payload) > _MAX_ALLERGY_LEN:
                return _twiml(t("allergy_too_long", lang, max_len=_MAX_ALLERGY_LEN))
            if not payload:
                return _twiml(t("allergy_empty", lang))
            cleaned = _normalize_allergens(payload)
            if not cleaned:
                return _twiml(t("allergy_empty", lang))
            update_user_profile(whatsapp_id, disliked_ingredients=cleaned)
            logger.info("dislike set user=%s value=%s", whatsapp_id, cleaned)
            return _twiml(t("dislike_set_ok", lang, ingredients=cleaned))

        # 2c3. 设置喜爱口味
        if text_lower.startswith(_LIKE_PREFIX):
            payload = text_cmd[len(_LIKE_PREFIX):].strip()
            if payload.lower() in {"clear", "remove", "none", "off", "清除", "删除"}:
                update_user_profile(whatsapp_id, liked_flavors=None)
                logger.info("like cleared user=%s", whatsapp_id)
                return _twiml(t("like_cleared", lang))
            if len(payload) > _MAX_ALLERGY_LEN:
                return _twiml(t("allergy_too_long", lang, max_len=_MAX_ALLERGY_LEN))
            if not payload:
                return _twiml(t("allergy_empty", lang))
            cleaned = _normalize_allergens(payload)
            if not cleaned:
                return _twiml(t("allergy_empty", lang))
            update_user_profile(whatsapp_id, liked_flavors=cleaned)
            logger.info("like set user=%s value=%s", whatsapp_id, cleaned)
            return _twiml(t("like_set_ok", lang, flavors=cleaned))

        # 2c2. 删除个人数据
        if text_lower.startswith(_DELETE_PREFIX):
            arg = text_cmd[len(_DELETE_PREFIX):].strip().lower()
            if arg == "all":
                _clear_menu_context(app, whatsapp_id)
                delete_user_profile(whatsapp_id)
                logger.info("user data deleted user=%s", whatsapp_id)
                return _twiml(t("data_deleted", lang))
            return _twiml(t("delete_invalid", lang))

        # 2c3. 点餐话术
        if text_lower.startswith(_ORDER_PREFIX) or text_lower.isdigit():
            menu_dicts = _get_menu_context(app, whatsapp_id)
            if not menu_dicts:
                return _twiml(t("no_recent_menu", lang))

            order_text = f"order {text_lower}" if text_lower.isdigit() else text_lower
            indices = _parse_order_indices(order_text, max_index=len(menu_dicts))
            if not indices:
                return _twiml(t("order_invalid", lang, max_index=len(menu_dicts)))

            selected_original_names = [menu_dicts[i]["original_name"] for i in indices]
            dest_lang = _infer_destination_lang(lang)
            background_tasks.add_task(
                _safe_background_run,
                app.state.twilio,
                whatsapp_id,
                menu_service.generate_phrase_and_reply,
                twilio=app.state.twilio,
                whatsapp_id=whatsapp_id,
                dish_names=selected_original_names,
                allergens=user_allergens,
                destination_lang=dest_lang,
                user_lang=lang,
            )
            logger.info("phrase scheduled user=%s dishes=%d", whatsapp_id, len(selected_original_names))
            return _twiml(t("generating_phrase", lang, count=len(selected_original_names)))

        # 2c4. 菜品背景介绍
        if text_lower.startswith(_TELL_PREFIX):
            m = _TELL_ARGS_RE.match(text_raw)
            if not m:
                return _twiml(t("tell_invalid", lang))
            idx = int(m.group(1)) - 1
            menu_dicts = _get_menu_context(app, whatsapp_id)
            if not menu_dicts or idx < 0 or idx >= len(menu_dicts):
                return _twiml(
                    t("tell_no_menu_or_invalid", lang, max_index=len(menu_dicts))
                )
            dish = menu_dicts[idx]
            background_tasks.add_task(
                _safe_background_run,
                app.state.twilio,
                whatsapp_id,
                menu_service.generate_dish_lore_and_reply,
                twilio=app.state.twilio,
                whatsapp_id=whatsapp_id,
                dish=dish,
                user_allergens=user_allergens,
                user_lang=lang,
            )
            logger.info(
                "tell scheduled user=%s seq=%d dish=%s",
                whatsapp_id, idx + 1, dish["original_name"],
            )
            return _twiml(t("generating_lore", lang, dish=dish["translated_name"]))

        # 2d. tips 命令
        if text_lower in _TIPS_TRIGGERS:
            return _twiml(t("photo_tips_full", lang))

        # 2e. 多轮对话
        menu_dicts = _get_menu_context(app, whatsapp_id)
        if (
            menu_dicts
            and text_lower not in _GREETING_TRIGGERS
            and text_lower not in _HELP_TRIGGERS
            and not text_raw.isdigit()
            and 0 < len(text_raw) <= _MAX_QUESTION_LEN
        ):
            user_dest = (profile or {}).get("destination_country") or None
            user_likes = (profile or {}).get("liked_flavors") or None
            user_dislikes = (profile or {}).get("disliked_ingredients") or None
            background_tasks.add_task(
                _safe_background_run,
                app.state.twilio,
                whatsapp_id,
                menu_service.generate_menu_qa_and_reply,
                twilio=app.state.twilio,
                whatsapp_id=whatsapp_id,
                question=text_raw,
                dishes=menu_dicts,
                user_lang=lang,
                allergens=user_allergens,
                likes=user_likes,
                dislikes=user_dislikes,
                destination_country=user_dest,
            )
            logger.info("menu_qa scheduled user=%s q_len=%d", whatsapp_id, len(text_raw))
            return _twiml(t("answering_question", lang))

        # 2f. Onboarding / 帮助
        update_user_profile(whatsapp_id)
        if is_new_user:
            greeting = t("welcome_new", lang)
            tips = t("photo_tips_full", lang)
        else:
            greeting = t("welcome_back", lang)
            tips = ""
        return _twiml(
            greeting
            + t("guide", lang, allergens=user_allergens, limit=settings.daily_limit)
            + tips
            + t("help_hint", lang)
        )

    return Response(status_code=204)
```

注意：上面的 import 中有一个 `_CLEAR_TRIGGERS` 是我手误加的，实际上代码里没有这个常量。原代码中 clear 判断是直接用 set literal。让我修正 import 列表：

```python
from services.whatsapp_service import (
    _ALLERGY_PREFIX,
    _COMMA_NORMALIZE,
    _CURRENCY_PREFIX,
    _CURRENCY_RE,
    _DELETE_PREFIX,
    _DISLIKE_PREFIX,
    _GREETING_TRIGGERS,
    _HELP_TRIGGERS,
    _LANG_PREFIX,
    _LIKE_PREFIX,
    _LOCATION_PREFIX,
    _MAX_ALLERGY_LEN,
    _MAX_LOCATION_LEN,
    _MAX_QUESTION_LEN,
    _ORDER_PREFIX,
    _PUNCT_NORMALIZE,
    _TELL_ARGS_RE,
    _TELL_PREFIX,
    _TIPS_TRIGGERS,
    _WHERE_PREFIX,
    _clear_menu_context,
    _get_menu_context,
    _infer_destination_lang,
    _normalize_allergens,
    _parse_order_indices,
    _save_menu_context,
    _user_lang,
)
```

- [x] **Step 3: Commit**

```bash
git add routers/ && rtk git commit -m "feat(routers): extract /webhook route to routers/webhook.py

将 Twilio WhatsApp webhook 路由、TwiML 构造、BackgroundTask 调度提取到 routers/webhook.py。
Extracted Twilio webhook route, TwiML builder, and BackgroundTask scheduling into routers/webhook.py."
```

---

### Task 7: 重构 main.py 为纯净入口

**Files:**
- Modify: `main.py`

**目标：** 删除已提取到 auth/routers/services/ 中的所有代码，保留 lifespan、app 创建、healthz、以及测试需要的 re-export。

- [x] **Step 1: 重写 `main.py`**

```python
"""FastAPI 纯净入口：创建 App、注册路由、lifespan。

Twilio WhatsApp 业务逻辑已迁移至 routers/webhook.py 与 services/whatsapp_service.py。
"""
import logging
from contextlib import asynccontextmanager

import aiohttp
from fastapi import FastAPI
from twilio.rest import Client as TwilioClient

from config import settings
from database import init_db
from exchange_rate import fetch_rates_from_api
from knowledge_base import build_grounding_context, load_all_dishes, load_knowledge_base
from logging_conf import setup_logging
from routers.webhook import router as webhook_router
from services.whatsapp_service import (
    _clear_menu_context,
    _get_menu_context,
    _save_menu_context,
)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging(settings.log_level)
    init_db()
    try:
        count = load_knowledge_base()
        logger.info("knowledge base seeded: %d dishes", count)
    except Exception:
        logger.exception("knowledge base seed failed; continuing without it")

    app.state.http = aiohttp.ClientSession(trust_env=True)
    app.state.twilio = TwilioClient(settings.twilio_account_sid, settings.twilio_auth_token)

    app.state.menu_context = {}
    app.state.exchange_rates = await fetch_rates_from_api()
    if app.state.exchange_rates:
        logger.info("exchange rates loaded: %d currencies", len(app.state.exchange_rates))

    try:
        dishes = load_all_dishes()
        app.state.grounding = build_grounding_context(dishes) if dishes else None
    except Exception:
        logger.exception("grounding context load failed")
        app.state.grounding = None

    logger.info("app startup: model=%s limit=%d", settings.gemini_model, settings.daily_limit)
    try:
        yield
    finally:
        await app.state.http.close()
        logger.info("app shutdown")


app = FastAPI(lifespan=lifespan)
app.include_router(webhook_router)


@app.get("/healthz")
async def healthz() -> dict:
    return {"status": "ok", "model": settings.gemini_model}


# Re-export 菜单上下文函数以保持 verify_bot.py 的 import 兼容
__all__ = ["app", "lifespan", "_save_menu_context", "_get_menu_context", "_clear_menu_context"]


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
```

- [x] **Step 2: Commit**

```bash
git add main.py && rtk git commit -m "refactor(main): strip main.py to clean entry point

删除路由与业务逻辑，保留 lifespan、app 创建、healthz、以及 verify_bot 需要的 re-export。
Stripped main.py to a clean entry point; kept lifespan, app factory, healthz, and re-exports for test compat."
```

---

### Task 8: 更新 verify_bot.py 以适配模块重组

**Files:**
- Modify: `verify_bot.py`

**目标：** 确保所有 import 路径正确。由于 `main.py` 重新 export 了 `_save_menu_context` 等，大部分 import 不变。但需要检查是否有直接从 `main` import 已删除函数的情况。

- [x] **Step 1: 在 `verify_bot.py` 顶部新增 `services.whatsapp_service` 的 import（供测试中直接操作菜单上下文时使用）**

找到 `verify_bot.py` 的 import 块（约第 19-28 行），在 `import main as main_mod` 下方新增：

```python
import menu_service as menu_svc_mod
from main import app
from services.whatsapp_service import _save_menu_context
```

但等等，`verify_bot.py` 当前已经有 `import main as main_mod` 和 `from main import app`。而 `from main import _save_menu_context` 仍然有效（因为 main.py re-export 了）。所以实际上不需要改 import。

但测试中有一处：`from main import _save_menu_context, app as fastapi_app`。这个 import 仍然有效。

还有一处：`c.app.state.menu_context[user] = ...` 直接修改。这仍然有效。

但测试中 `from main import _save_menu_context, app as fastapi_app` 是用来调用 `_save_menu_context(fastapi_app, user, [...])` 的。`main.py` re-export 了这个函数，所以没问题。

实际上，我需要检查测试是否有 import 已被删除的函数。从 main.py 删除的函数：
- `_twiml` — 测试中没有直接 import
- `verify_twilio_signature` — 测试中没有直接 import（测试用 `signed_client` fixture 走路由）
- `whatsapp_webhook` — 测试中没有直接 import
- `_safe_background_run` — 测试中没有直接 import
- `_normalize_allergens` — 测试中没有直接 import
- `_user_lang` — 测试中没有直接 import
- `_infer_destination_lang` — 测试中没有直接 import
- `_parse_order_indices` — 测试中没有直接 import
- `_ALLERGY_PREFIX` 等常量 — 测试中没有直接 import

所以 `verify_bot.py` 的 import 基本不需要改！

但有一个问题：`verify_bot.py` 中 `monkeypatch.setattr(main_mod, "fetch_rates_from_api", AsyncMock(return_value={}))`。`main_mod` 是 `import main as main_mod`。由于 `main.py` 仍然有 `from exchange_rate import fetch_rates_from_api`，这个 monkeypatch 仍然有效。

所以实际上 **verify_bot.py 在 Phase 1 可能不需要任何修改**！

但为了保险，我还是在 plan 中加一个验证步骤。

- [x] **Step 1: 确认 `verify_bot.py` 的 import 兼容性**

检查 `verify_bot.py` 中是否有从 `main` import 已删除符号的情况：
Run: `grep -n "from main import\|import main" verify_bot.py`
Expected: 只有 `from main import app` 和 `import main as main_mod`。`_save_menu_context` 仍可从 `main` import。

- [x] **Step 2: 如果发现 `_save_menu_context` import 报错，更新 import 路径**

若测试出现 `ImportError: cannot import name '_save_menu_context' from 'main'`，则在 `verify_bot.py` 中把：
```python
from main import _save_menu_context, app as fastapi_app
```
改为：
```python
from services.whatsapp_service import _save_menu_context
from main import app as fastapi_app
```

但基于 re-export 设计，此步骤通常可跳过。

- [x] **Step 3: Commit（若做了修改）**

```bash
git add verify_bot.py && rtk git commit -m "test(verify_bot): update imports for module restructure

更新测试 import 路径以适配 main.py 精简后的模块结构。
Updated test imports to match the refactored module structure."
```

---

### Task 9: 全量回归测试

**Files:**
- None (只运行测试)

- [x] **Step 1: 运行全量测试**

Run: `.venv/bin/pytest verify_bot.py -v --tb=short`
Expected: 所有测试 PASS。若出现 FAIL，根据错误信息回退到对应 Task 修复。

- [x] **Step 2: 启动应用并验证健康检查**

Run: `.venv/bin/python -c "from main import app; print('import ok')"`
Expected: `import ok`

Run (后台): `timeout 5 .venv/bin/uvicorn main:app --host 0.0.0.0 --port 8000 &`
Run: `curl -s http://localhost:8000/healthz | jq .`
Expected: `{"status": "ok", "model": "..."}`

- [x] **Step 3: Commit（测试通过后标记里程碑）**

```bash
rtk git commit -m "test(verify_bot): full regression pass after Phase 1 refactor

Phase 1 后端重构完成，verify_bot.py 全量测试通过。
Phase 1 backend refactor complete; all verify_bot tests passing." --allow-empty
```

---

## Self-Review

### 1. Spec coverage

| Spec 章节 | 对应 Task |
|---|---|
| 2.2 JWT 库选择 (PyJWT) | Task 1 |
| 4.1 user_profiles 主键迁移 | Task 2 |
| 5.1 Twilio Webhook（不变） | Task 3, 6 |
| 3. 目录结构 auth/routers/services/ | Task 3, 4, 5, 6 |
| 8. Phase 1: 后端重构保 WhatsApp 兼容 | 全部 |
| 8. Phase 1 步骤 2 提取 Twilio 逻辑 | Task 3, 6 |
| 8. Phase 1 步骤 3 提取共享逻辑 | Task 5 (骨架) |
| 8. Phase 1 步骤 4 数据库迁移 | Task 2 |
| 8. Phase 1 步骤 5 验证 | Task 9 |

**无遗漏。**

### 2. Placeholder scan

- 无 "TBD", "TODO", "implement later"。
- 无 "Add appropriate error handling" 等模糊描述。
- 每个代码块都是完整可运行的内容。
- `services/shared_core.py` 是 Phase 1 的 intentionally empty skeleton，已注明 Phase 2 填充。

### 3. Type consistency

- `verify_twilio_signature(request: Request)` 签名未变。
- `_save_menu_context(app: FastAPI, ...)` 签名未变。
- `whatsapp_webhook(...)` 路由签名未变。
- 数据库函数签名未变（保留按 `whatsapp_id` 查找）。

### 4. 风险点

- **Import 循环**：`main.py` import `routers.webhook`，`routers.webhook` import `services.whatsapp_service`，`services.whatsapp_service` 不 import `main.py` 或 `routers.webhook`。无循环。
- **测试兼容**：`main.py` re-export `_save_menu_context` 等保证 `verify_bot.py` 的 import 路径仍然有效。
- **数据库迁移**：表重建脚本仅在检测到旧 schema（无 `id` 列）时执行，幂等安全。
