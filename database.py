"""SQLite 用户档案存储。WAL + busy_timeout 保证小规模并发安全。"""

import asyncio
import datetime
import logging
import sqlite3
from collections.abc import Callable
from contextlib import contextmanager
from typing import Any

from config import settings

logger = logging.getLogger(__name__)

# 允许动态 UPDATE/INSERT 的列名白名单（防止 SQL 注入）
_ALLOWED_USER_PROFILE_COLUMNS = {
    "target_language",
    "allergen_list",
    "ui_language",
    "home_currency",
    "destination_country",
    "state",
    "disliked_ingredients",
    "liked_flavors",
    "fcm_token",
    "platform",
    "phone_number",
    "whatsapp_id",
    "auth_provider",
    "provider_user_id",
    "daily_usage_count",
    "last_reset_date",
}


@contextmanager
def _connect():
    conn = sqlite3.connect(settings.db_path, isolation_level=None, timeout=5.0)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


def init_db() -> None:
    with _connect() as conn:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=3000")
        conn.execute("PRAGMA foreign_keys=ON")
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
                liked_flavors TEXT,
                fcm_token TEXT,
                platform TEXT
            )
            """
        )
        # 旧库迁移（列级别）
        cols = {row["name"] for row in conn.execute("PRAGMA table_info(user_profiles)")}
        if "last_reset_date" not in cols:
            conn.execute("ALTER TABLE user_profiles ADD COLUMN last_reset_date DATE")
            logger.info("schema migrated: added last_reset_date column")
        if "ui_language" not in cols:
            conn.execute("ALTER TABLE user_profiles ADD COLUMN ui_language TEXT DEFAULT 'en'")
            logger.info("schema migrated: added ui_language column")
        if "home_currency" not in cols:
            conn.execute("ALTER TABLE user_profiles ADD COLUMN home_currency TEXT DEFAULT 'USD'")
            logger.info("schema migrated: added home_currency column")
        if "destination_country" not in cols:
            conn.execute("ALTER TABLE user_profiles ADD COLUMN destination_country TEXT")
            logger.info("schema migrated: added destination_country column")
        if "disliked_ingredients" not in cols:
            conn.execute("ALTER TABLE user_profiles ADD COLUMN disliked_ingredients TEXT")
            logger.info("schema migrated: added disliked_ingredients column")
        if "liked_flavors" not in cols:
            conn.execute("ALTER TABLE user_profiles ADD COLUMN liked_flavors TEXT")
            logger.info("schema migrated: added liked_flavors column")
        if "fcm_token" not in cols:
            conn.execute("ALTER TABLE user_profiles ADD COLUMN fcm_token TEXT")
            logger.info("schema migrated: added fcm_token column")
        if "platform" not in cols:
            conn.execute("ALTER TABLE user_profiles ADD COLUMN platform TEXT")
            logger.info("schema migrated: added platform column")

        # 主键迁移：whatsapp_id TEXT PK -> id INTEGER PK AUTOINCREMENT
        if "id" not in cols:
            logger.info("schema migration started: rebuilding user_profiles with auto-increment id")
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
                    liked_flavors TEXT,
                    fcm_token TEXT,
                    platform TEXT
                )
                """
            )
            conn.execute(
                """
                INSERT INTO user_profiles_new (
                    whatsapp_id, phone_number, target_language, allergen_list,
                    state, daily_usage_count, last_reset_date, last_interaction,
                    ui_language, home_currency, destination_country,
                    disliked_ingredients, liked_flavors, fcm_token, platform
                )
                SELECT
                    whatsapp_id, whatsapp_id as phone_number, target_language, allergen_list,
                    state, daily_usage_count, last_reset_date, last_interaction,
                    ui_language, home_currency, destination_country,
                    disliked_ingredients, liked_flavors, fcm_token, platform
                FROM user_profiles
                """
            )
            conn.execute("DROP TABLE user_profiles")
            conn.execute("ALTER TABLE user_profiles_new RENAME TO user_profiles")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_user_phone ON user_profiles(phone_number)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_user_whatsapp ON user_profiles(whatsapp_id)")
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_user_provider ON user_profiles(auth_provider, provider_user_id)"
            )
            conn.execute("COMMIT")
            conn.execute("PRAGMA foreign_keys = ON")
            logger.info("schema migration completed: user_profiles rebuilt with auto-increment id")

        # 菜谱知识库表
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS dish_knowledge (
                id TEXT PRIMARY KEY,
                name_local TEXT NOT NULL,
                name_en TEXT,
                name_zh TEXT,
                aliases TEXT,
                region TEXT,
                ingredients TEXT,
                allergens TEXT,
                allergens_conditional TEXT,
                is_halal INTEGER,
                spice_level INTEGER,
                tourist_friendly INTEGER,
                notes TEXT
            )
            """
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_dish_name_local ON dish_knowledge(name_local)")

        # 菜单分析历史记录（Phase 3）
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS menu_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                image_type TEXT,
                status TEXT DEFAULT 'completed',
                result_text TEXT,
                report_json TEXT,
                image_url TEXT,
                cloudinary_public_id TEXT
            )
            """
        )
        # 旧库迁移：menu_sessions 图片存储字段
        session_cols = {row["name"] for row in conn.execute("PRAGMA table_info(menu_sessions)")}
        if "image_url" not in session_cols:
            conn.execute("ALTER TABLE menu_sessions ADD COLUMN image_url TEXT")
            logger.info("schema migrated: added image_url column to menu_sessions")
        if "cloudinary_public_id" not in session_cols:
            conn.execute("ALTER TABLE menu_sessions ADD COLUMN cloudinary_public_id TEXT")
            logger.info("schema migrated: added cloudinary_public_id column to menu_sessions")

        conn.execute("CREATE INDEX IF NOT EXISTS idx_sessions_user ON menu_sessions(user_id)")
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS menu_dishes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id INTEGER NOT NULL,
                seq INTEGER,
                original_number TEXT,
                original_name TEXT,
                translated_name TEXT,
                safety TEXT,
                attributes TEXT,
                allergens TEXT
            )
            """
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_dishes_session ON menu_dishes(session_id)")

        # 收藏表（P2）
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS favorites (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                dish_id INTEGER NOT NULL,
                note TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(user_id, dish_id)
            )
            """
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_favorites_user ON favorites(user_id)")

        # 消费记录表（P2）
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                session_id INTEGER,
                dish_name TEXT NOT NULL,
                restaurant_name TEXT,
                price_original TEXT,
                price_converted TEXT,
                currency TEXT,
                note TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_orders_user ON orders(user_id)")

        # 管理后台账号（独立体系）
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS admin_accounts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                name TEXT,
                role TEXT DEFAULT 'superadmin',
                tenant_id INTEGER,
                status TEXT DEFAULT 'active',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                last_login TIMESTAMP
            )
            """
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_admin_email ON admin_accounts(email)")

        # 租户/商家（阶段2预留）
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS tenants (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                slug TEXT UNIQUE,
                logo_url TEXT,
                address TEXT,
                contact_email TEXT,
                contact_phone TEXT,
                status TEXT DEFAULT 'active',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )

        # 租户-用户关联（阶段2预留）
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS tenant_memberships (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tenant_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                role TEXT DEFAULT 'staff',
                joined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(tenant_id, user_id)
            )
            """
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_tenant_memberships_user ON tenant_memberships(user_id)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_tenant_memberships_tenant ON tenant_memberships(tenant_id)")

        # 商家菜单菜品（阶段2）
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS tenant_menu_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tenant_id INTEGER NOT NULL,
                seq INTEGER NOT NULL DEFAULT 0,
                original_name TEXT NOT NULL,
                translated_name TEXT,
                price TEXT,
                description TEXT,
                allergens TEXT,
                attributes TEXT,
                image_url TEXT,
                status TEXT DEFAULT 'active',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_tenant_menu_items_tenant ON tenant_menu_items(tenant_id)")

        # Refresh Token 黑名单（用于主动撤销）
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS refresh_token_blacklist (
                jti TEXT PRIMARY KEY,
                revoked_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )


def get_user_profile(whatsapp_id: str) -> dict[str, Any] | None:
    with _connect() as conn:
        row = conn.execute("SELECT * FROM user_profiles WHERE whatsapp_id = ?", (whatsapp_id,)).fetchone()
        return dict(row) if row else None


def get_user_profile_by_id(user_id: int) -> dict[str, Any] | None:
    with _connect() as conn:
        row = conn.execute("SELECT * FROM user_profiles WHERE id = ?", (user_id,)).fetchone()
        return dict(row) if row else None


def get_user_profile_by_provider(auth_provider: str, provider_user_id: str) -> dict[str, Any] | None:
    with _connect() as conn:
        row = conn.execute(
            "SELECT * FROM user_profiles WHERE auth_provider = ? AND provider_user_id = ?",
            (auth_provider, provider_user_id),
        ).fetchone()
        return dict(row) if row else None


def get_user_profile_by_phone(phone_number: str) -> dict[str, Any] | None:
    with _connect() as conn:
        row = conn.execute("SELECT * FROM user_profiles WHERE phone_number = ?", (phone_number,)).fetchone()
        return dict(row) if row else None


def delete_user_profile_by_id(user_id: int) -> None:
    with _connect() as conn:
        conn.execute("DELETE FROM user_profiles WHERE id = ?", (user_id,))


def merge_users(whatsapp_user_id: int, app_user_id: int) -> int:
    """合并两个用户记录：以 WhatsApp 记录为基准，App 数据补充空字段。

    返回统一后的 user_id（即 WhatsApp 用户的 id）。
    """
    with _connect() as conn:
        conn.execute("BEGIN IMMEDIATE")
        try:
            wa = conn.execute("SELECT * FROM user_profiles WHERE id = ?", (whatsapp_user_id,)).fetchone()
            app = conn.execute("SELECT * FROM user_profiles WHERE id = ?", (app_user_id,)).fetchone()

            if not wa or not app:
                conn.execute("ROLLBACK")
                raise ValueError("合并失败：其中一个用户不存在")

            # 以 WhatsApp 为基准，App 数据仅补充 WhatsApp 为空的字段
            # 部分默认值在 WhatsApp 场景下应视为"未设置"
            fields = [
                "target_language",
                "allergen_list",
                "state",
                "daily_usage_count",
                "last_reset_date",
                "last_interaction",
                "ui_language",
                "home_currency",
                "destination_country",
                "disliked_ingredients",
                "liked_flavors",
            ]
            wa_default_overrides = {"ui_language": "en", "home_currency": "USD"}
            updates = {}
            for f in fields:
                wa_val = wa[f]
                app_val = app[f]
                wa_is_empty = wa_val is None or (f in wa_default_overrides and wa_val == wa_default_overrides[f])
                if wa_is_empty and app_val is not None:
                    updates[f] = app_val

            # 保留较大的 daily_usage_count（跨渠道限额累计）
            wa_count = wa["daily_usage_count"] or 0
            app_count = app["daily_usage_count"] or 0
            if app_count > wa_count:
                updates["daily_usage_count"] = app_count
                # 同时保留 App 的 last_reset_date
                if app["last_reset_date"]:
                    updates["last_reset_date"] = app["last_reset_date"]

            if updates:
                assignments = ", ".join(f"{k} = ?" for k in updates)
                params = [*updates.values(), whatsapp_user_id]
                conn.execute(
                    f"UPDATE user_profiles SET {assignments} WHERE id = ?",
                    params,
                )

            # 将 menu_sessions 的 user_id 从 app 改为 whatsapp
            conn.execute(
                "UPDATE menu_sessions SET user_id = ? WHERE user_id = ?",
                (whatsapp_user_id, app_user_id),
            )

            # 删除 App 的重复记录
            conn.execute("DELETE FROM user_profiles WHERE id = ?", (app_user_id,))

            conn.execute("COMMIT")
            logger.info(
                "users merged: wa_id=%s app_id=%s updates=%s", whatsapp_user_id, app_user_id, list(updates.keys())
            )
            return whatsapp_user_id
        except Exception:
            conn.execute("ROLLBACK")
            raise


def upsert_user_by_provider(auth_provider: str, provider_user_id: str, **kwargs: Any) -> int:
    """按 OAuth provider 查找或创建用户，返回 user_id。"""
    now = datetime.datetime.now()
    allowed_kwargs = {k: v for k, v in kwargs.items() if k in _ALLOWED_USER_PROFILE_COLUMNS}
    with _connect() as conn:
        row = conn.execute(
            "SELECT id FROM user_profiles WHERE auth_provider = ? AND provider_user_id = ?",
            (auth_provider, provider_user_id),
        ).fetchone()
        if row:
            user_id = row["id"]
            if allowed_kwargs:
                assignments = ", ".join(f"{k} = ?" for k in allowed_kwargs)
                params = [*allowed_kwargs.values(), now, user_id]
                conn.execute(
                    f"UPDATE user_profiles SET {assignments}, last_interaction = ? WHERE id = ?",
                    params,
                )
            else:
                conn.execute(
                    "UPDATE user_profiles SET last_interaction = ? WHERE id = ?",
                    (now, user_id),
                )
            return user_id

        columns = ["auth_provider", "provider_user_id", "last_interaction"]
        values = [auth_provider, provider_user_id, now]
        for k, v in allowed_kwargs.items():
            columns.append(k)
            values.append(v)
        placeholders = ", ".join("?" for _ in values)
        conn.execute(
            f"INSERT INTO user_profiles ({', '.join(columns)}) VALUES ({placeholders})",
            values,
        )
        return conn.execute("SELECT last_insert_rowid()").fetchone()[0]


def update_user_profile_by_id(user_id: int, **kwargs: Any) -> None:
    now = datetime.datetime.now()
    allowed_kwargs = {k: v for k, v in kwargs.items() if k in _ALLOWED_USER_PROFILE_COLUMNS}
    with _connect() as conn:
        if allowed_kwargs:
            assignments = ", ".join(f"{k} = ?" for k in allowed_kwargs)
            params = [*allowed_kwargs.values(), now, user_id]
            conn.execute(
                f"UPDATE user_profiles SET {assignments}, last_interaction = ? WHERE id = ?",
                params,
            )
        else:
            conn.execute(
                "UPDATE user_profiles SET last_interaction = ? WHERE id = ?",
                (now, user_id),
            )


def update_user_fcm_token(user_id: int, fcm_token: str, platform: str) -> None:
    """更新用户 FCM Token（登录/Token 刷新时调用）。"""
    with _connect() as conn:
        conn.execute(
            "UPDATE user_profiles SET fcm_token = ?, platform = ?, last_interaction = ? WHERE id = ?",
            (fcm_token, platform, datetime.datetime.now(), user_id),
        )


def clear_user_fcm_token(user_id: int) -> None:
    """清除用户 FCM Token（退出登录时调用）。"""
    with _connect() as conn:
        conn.execute(
            "UPDATE user_profiles SET fcm_token = NULL, platform = NULL WHERE id = ?",
            (user_id,),
        )


def get_user_fcm_token(user_id: int) -> str | None:
    """获取用户当前 FCM Token（如有）。"""
    with _connect() as conn:
        row = conn.execute(
            "SELECT fcm_token FROM user_profiles WHERE id = ?",
            (user_id,),
        ).fetchone()
        return row["fcm_token"] if row else None


def list_users_with_fcm_token() -> list[dict[str, Any]]:
    """获取所有拥有 FCM Token 的用户列表（用于广播推送）。"""
    with _connect() as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute("SELECT id, fcm_token, platform FROM user_profiles WHERE fcm_token IS NOT NULL").fetchall()
        return [dict(r) for r in rows]


def check_and_reserve_usage_by_id(user_id: int, limit: int) -> tuple[bool, int]:
    """原子操作：按 user_id 跨天重置 → 判断是否超限 → 自增。"""
    today = datetime.date.today()
    now = datetime.datetime.now()
    with _connect() as conn:
        conn.execute("BEGIN IMMEDIATE")
        try:
            row = conn.execute(
                "SELECT daily_usage_count, last_reset_date FROM user_profiles WHERE id = ?",
                (user_id,),
            ).fetchone()

            if row is None:
                conn.execute("ROLLBACK")
                return False, 0

            count = row["daily_usage_count"] or 0
            last_reset = row["last_reset_date"]
            if isinstance(last_reset, str):
                last_reset = datetime.date.fromisoformat(last_reset)

            if last_reset != today:
                count = 0

            if count >= limit:
                conn.execute("COMMIT")
                return False, 0

            new_count = count + 1
            conn.execute(
                "UPDATE user_profiles SET daily_usage_count = ?, last_reset_date = ?, last_interaction = ? WHERE id = ?",
                (new_count, today, now, user_id),
            )
            conn.execute("COMMIT")
            return True, limit - new_count
        except Exception:
            conn.execute("ROLLBACK")
            raise


def refund_usage_by_id(user_id: int) -> bool:
    """解析失败时退还一次当日已预扣配额。仅在 last_reset_date 为今天且计数 > 0 时扣减，返回是否退还。"""
    today = datetime.date.today()
    now = datetime.datetime.now()
    with _connect() as conn:
        conn.execute("BEGIN IMMEDIATE")
        try:
            row = conn.execute(
                "SELECT daily_usage_count, last_reset_date FROM user_profiles WHERE id = ?",
                (user_id,),
            ).fetchone()
            if row is None:
                conn.execute("ROLLBACK")
                return False

            last_reset = row["last_reset_date"]
            if isinstance(last_reset, str):
                last_reset = datetime.date.fromisoformat(last_reset)
            count = row["daily_usage_count"] or 0
            if last_reset != today or count <= 0:
                conn.execute("COMMIT")
                return False

            conn.execute(
                "UPDATE user_profiles SET daily_usage_count = ?, last_interaction = ? WHERE id = ?",
                (count - 1, now, user_id),
            )
            conn.execute("COMMIT")
            return True
        except Exception:
            conn.execute("ROLLBACK")
            raise


def delete_user_profile(whatsapp_id: str) -> None:
    """彻底删除用户的所有档案数据。GDPR/PDP 合规用。"""
    with _connect() as conn:
        conn.execute("DELETE FROM user_profiles WHERE whatsapp_id = ?", (whatsapp_id,))


def update_user_profile(whatsapp_id: str, **kwargs: Any) -> None:
    now = datetime.datetime.now()
    with _connect() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO user_profiles (whatsapp_id, last_interaction) VALUES (?, ?)",
            (whatsapp_id, now),
        )
        allowed = {k: v for k, v in kwargs.items() if k in _ALLOWED_USER_PROFILE_COLUMNS}
        if allowed:
            assignments = ", ".join(f"{k} = ?" for k in allowed)
            params = [*allowed.values(), now, whatsapp_id]
            conn.execute(
                f"UPDATE user_profiles SET {assignments}, last_interaction = ? WHERE whatsapp_id = ?",
                params,
            )
        else:
            conn.execute(
                "UPDATE user_profiles SET last_interaction = ? WHERE whatsapp_id = ?",
                (now, whatsapp_id),
            )


def check_and_reserve_usage(whatsapp_id: str, limit: int) -> tuple[bool, int]:
    """原子操作：跨天重置 → 判断是否超限 → 自增。

    返回 (是否放行, 本日剩余额度)。
    """
    today = datetime.date.today()
    now = datetime.datetime.now()
    with _connect() as conn:
        conn.execute("BEGIN IMMEDIATE")
        try:
            row = conn.execute(
                "SELECT daily_usage_count, last_reset_date FROM user_profiles WHERE whatsapp_id = ?",
                (whatsapp_id,),
            ).fetchone()

            if row is None:
                conn.execute(
                    "INSERT INTO user_profiles (whatsapp_id, daily_usage_count, last_reset_date, last_interaction) "
                    "VALUES (?, 1, ?, ?)",
                    (whatsapp_id, today, now),
                )
                conn.execute("COMMIT")
                return True, limit - 1

            count = row["daily_usage_count"] or 0
            last_reset = row["last_reset_date"]
            if isinstance(last_reset, str):
                last_reset = datetime.date.fromisoformat(last_reset)

            if last_reset != today:
                count = 0  # 跨天，重置

            if count >= limit:
                conn.execute("COMMIT")
                return False, 0

            new_count = count + 1
            conn.execute(
                "UPDATE user_profiles SET daily_usage_count = ?, last_reset_date = ?, last_interaction = ? "
                "WHERE whatsapp_id = ?",
                (new_count, today, now, whatsapp_id),
            )
            conn.execute("COMMIT")
            return True, limit - new_count
        except Exception:
            conn.execute("ROLLBACK")
            raise


def get_remaining_quota(whatsapp_id: str, limit: int) -> int:
    """只读查询：当前用户今日剩余额度。跨天则视为未使用。"""
    today = datetime.date.today()
    with _connect() as conn:
        row = conn.execute(
            "SELECT daily_usage_count, last_reset_date FROM user_profiles WHERE whatsapp_id = ?",
            (whatsapp_id,),
        ).fetchone()
        if row is None:
            return limit
        count = row["daily_usage_count"] or 0
        last_reset = row["last_reset_date"]
        if isinstance(last_reset, str):
            last_reset = datetime.date.fromisoformat(last_reset)
        if last_reset != today:
            return limit
        return max(0, limit - count)


# ========== Phase 3: 菜单分析历史 ==========


def create_menu_session(
    user_id: int,
    image_type: str,
    status: str,
    result_text: str,
    report_json: str | None,
) -> int:
    """创建分析会话记录，返回 session_id。"""
    with _connect() as conn:
        conn.execute(
            "INSERT INTO menu_sessions (user_id, image_type, status, result_text, report_json) VALUES (?, ?, ?, ?, ?)",
            (user_id, image_type, status, result_text, report_json),
        )
        return conn.execute("SELECT last_insert_rowid()").fetchone()[0]


def create_menu_dish(
    session_id: int,
    seq: int,
    original_number: str | None,
    original_name: str,
    translated_name: str,
    safety: str,
    attributes: str | None,
    allergens: str | None,
) -> None:
    with _connect() as conn:
        conn.execute(
            "INSERT INTO menu_dishes (session_id, seq, original_number, original_name, translated_name, safety, attributes, allergens) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (session_id, seq, original_number, original_name, translated_name, safety, attributes, allergens),
        )


def get_menu_sessions_by_user(user_id: int, limit: int = 20) -> list[dict[str, Any]]:
    with _connect() as conn:
        rows = conn.execute(
            "SELECT * FROM menu_sessions WHERE user_id = ? ORDER BY created_at DESC, id DESC LIMIT ?",
            (user_id, limit),
        ).fetchall()
        return [dict(row) for row in rows]


def get_menu_session_by_id(session_id: int) -> dict[str, Any] | None:
    with _connect() as conn:
        row = conn.execute("SELECT * FROM menu_sessions WHERE id = ?", (session_id,)).fetchone()
        return dict(row) if row else None


def get_menu_dishes_by_session(session_id: int) -> list[dict[str, Any]]:
    with _connect() as conn:
        rows = conn.execute(
            "SELECT * FROM menu_dishes WHERE session_id = ? ORDER BY seq",
            (session_id,),
        ).fetchall()
        return [dict(row) for row in rows]


def get_menu_dish_by_session_and_seq(session_id: int, seq: int) -> dict[str, Any] | None:
    """按 session_id + seq 查单条菜品记录。"""
    with _connect() as conn:
        row = conn.execute(
            "SELECT * FROM menu_dishes WHERE session_id = ? AND seq = ?",
            (session_id, seq),
        ).fetchone()
        return dict(row) if row else None


# ========== Favorites CRUD ==========


def create_favorite(user_id: int, dish_id: int, note: str | None = None) -> int:
    """创建收藏记录，返回 favorite_id。"""
    with _connect() as conn:
        try:
            conn.execute(
                "INSERT INTO favorites (user_id, dish_id, note) VALUES (?, ?, ?)",
                (user_id, dish_id, note),
            )
            return conn.execute("SELECT last_insert_rowid()").fetchone()[0]
        except sqlite3.IntegrityError:
            # 已存在，返回现有记录 id
            row = conn.execute(
                "SELECT id FROM favorites WHERE user_id = ? AND dish_id = ?",
                (user_id, dish_id),
            ).fetchone()
            return row["id"] if row else 0


def delete_favorite(user_id: int, dish_id: int) -> None:
    """删除收藏记录。"""
    with _connect() as conn:
        conn.execute(
            "DELETE FROM favorites WHERE user_id = ? AND dish_id = ?",
            (user_id, dish_id),
        )


def get_favorites_by_user(user_id: int) -> list[dict[str, Any]]:
    """查询用户收藏列表，JOIN menu_dishes 返回菜品名称。"""
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT f.id, f.dish_id, f.note, f.created_at,
                   d.original_name, d.translated_name
            FROM favorites f
            JOIN menu_dishes d ON f.dish_id = d.id
            WHERE f.user_id = ?
            ORDER BY f.created_at DESC
            """,
            (user_id,),
        ).fetchall()
        return [dict(row) for row in rows]


# ========== Orders CRUD ==========


def create_order(
    user_id: int,
    dish_name: str,
    restaurant_name: str | None = None,
    price_original: str | None = None,
    price_converted: str | None = None,
    currency: str | None = None,
    note: str | None = None,
    session_id: int | None = None,
) -> int:
    """创建消费记录，返回 order_id。"""
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO orders (user_id, session_id, dish_name, restaurant_name, price_original, price_converted, currency, note)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (user_id, session_id, dish_name, restaurant_name, price_original, price_converted, currency, note),
        )
        return conn.execute("SELECT last_insert_rowid()").fetchone()[0]


def get_orders_by_user(user_id: int, limit: int = 50, offset: int = 0) -> list[dict[str, Any]]:
    """分页查询用户消费记录。"""
    with _connect() as conn:
        rows = conn.execute(
            "SELECT * FROM orders WHERE user_id = ? ORDER BY created_at DESC LIMIT ? OFFSET ?",
            (user_id, limit, offset),
        ).fetchall()
        return [dict(row) for row in rows]


def delete_order(order_id: int) -> None:
    """删除单条消费记录。"""
    with _connect() as conn:
        conn.execute("DELETE FROM orders WHERE id = ?", (order_id,))


# ========== 级联删除（GDPR/PDP 合规）==========


def delete_user_data_cascade(user_id: int) -> None:
    """彻底删除用户的所有数据：档案、菜单历史、收藏、消费记录。"""
    with _connect() as conn:
        conn.execute("BEGIN IMMEDIATE")
        try:
            # 1. 删除收藏
            conn.execute("DELETE FROM favorites WHERE user_id = ?", (user_id,))
            # 2. 删除消费记录
            conn.execute("DELETE FROM orders WHERE user_id = ?", (user_id,))
            # 3. 删除菜品明细（通过 menu_sessions 级联）
            session_ids = conn.execute("SELECT id FROM menu_sessions WHERE user_id = ?", (user_id,)).fetchall()
            for sid in session_ids:
                conn.execute("DELETE FROM menu_dishes WHERE session_id = ?", (sid["id"],))
            # 4. 删除菜单会话
            conn.execute("DELETE FROM menu_sessions WHERE user_id = ?", (user_id,))
            # 5. 删除用户档案
            conn.execute("DELETE FROM user_profiles WHERE id = ?", (user_id,))
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise


# ========== Admin Account CRUD ==========


def get_admin_by_email(email: str) -> dict[str, Any] | None:
    with _connect() as conn:
        row = conn.execute("SELECT * FROM admin_accounts WHERE email = ?", (email,)).fetchone()
        return dict(row) if row else None


def get_admin_by_id(admin_id: int) -> dict[str, Any] | None:
    with _connect() as conn:
        row = conn.execute("SELECT * FROM admin_accounts WHERE id = ?", (admin_id,)).fetchone()
        return dict(row) if row else None


def create_admin_account(
    email: str,
    password_hash: str,
    name: str | None = None,
    role: str = "superadmin",
    tenant_id: int | None = None,
) -> int:
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO admin_accounts (email, password_hash, name, role, tenant_id)
            VALUES (?, ?, ?, ?, ?)
            """,
            (email, password_hash, name, role, tenant_id),
        )
        return conn.execute("SELECT last_insert_rowid()").fetchone()[0]


def update_admin_last_login(admin_id: int) -> None:
    now = datetime.datetime.now()
    with _connect() as conn:
        conn.execute(
            "UPDATE admin_accounts SET last_login = ? WHERE id = ?",
            (now, admin_id),
        )


_COMMON_PASSWORDS = {"password", "123456", "changeme", "changeme_now", "admin", "qwerty", "letmein"}


def seed_default_admin() -> None:
    """如果 admin_accounts 表为空且环境变量配置了默认账号，自动创建超级管理员。"""
    from config import settings

    if not settings.admin_default_email or not settings.admin_default_password:
        return

    with _connect() as conn:
        count = conn.execute("SELECT COUNT(*) FROM admin_accounts").fetchone()[0]
        if count > 0:
            return

    password = settings.admin_default_password
    if password.lower() in _COMMON_PASSWORDS:
        logger.warning("Default admin password is weak. Change it immediately.")

    import auth.admin_auth as admin_auth

    hashed = admin_auth.hash_password(password)
    admin_id = create_admin_account(
        email=settings.admin_default_email,
        password_hash=hashed,
        name="Super Admin",
        role="superadmin",
    )
    logger.info("seed_default_admin: created superadmin id=%s email=%s", admin_id, settings.admin_default_email)


# ========== Tenant CRUD ==========


def create_tenant(
    name: str,
    slug: str,
    logo_url: str | None = None,
    address: str | None = None,
    contact_email: str | None = None,
    contact_phone: str | None = None,
) -> int:
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO tenants (name, slug, logo_url, address, contact_email, contact_phone)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (name, slug, logo_url, address, contact_email, contact_phone),
        )
        return conn.execute("SELECT last_insert_rowid()").fetchone()[0]


def get_tenant_by_id(tenant_id: int) -> dict[str, Any] | None:
    with _connect() as conn:
        row = conn.execute("SELECT * FROM tenants WHERE id = ?", (tenant_id,)).fetchone()
        return dict(row) if row else None


def get_tenant_by_slug(slug: str) -> dict[str, Any] | None:
    with _connect() as conn:
        row = conn.execute("SELECT * FROM tenants WHERE slug = ?", (slug,)).fetchone()
        return dict(row) if row else None


def list_tenants(limit: int = 20, offset: int = 0) -> list[dict[str, Any]]:
    with _connect() as conn:
        rows = conn.execute(
            "SELECT * FROM tenants ORDER BY id DESC LIMIT ? OFFSET ?",
            (limit, offset),
        ).fetchall()
        return [dict(r) for r in rows]


def count_tenants() -> int:
    with _connect() as conn:
        return conn.execute("SELECT COUNT(*) FROM tenants").fetchone()[0]


def update_tenant(tenant_id: int, **fields: Any) -> None:
    allowed = {"name", "slug", "logo_url", "address", "contact_email", "contact_phone", "status"}
    updates = {k: v for k, v in fields.items() if k in allowed and v is not None}
    if not updates:
        return
    set_clause = ", ".join(f"{k} = ?" for k in updates)
    values = list(updates.values()) + [tenant_id]
    with _connect() as conn:
        conn.execute(f"UPDATE tenants SET {set_clause} WHERE id = ?", values)


# ========== Tenant Admin CRUD ==========


def list_tenant_admins(tenant_id: int) -> list[dict[str, Any]]:
    with _connect() as conn:
        rows = conn.execute(
            "SELECT * FROM admin_accounts WHERE tenant_id = ? ORDER BY id DESC",
            (tenant_id,),
        ).fetchall()
        return [dict(r) for r in rows]


def delete_admin_account(admin_id: int) -> None:
    with _connect() as conn:
        conn.execute("DELETE FROM admin_accounts WHERE id = ?", (admin_id,))


# ========== Tenant Menu Item CRUD ==========


def create_tenant_menu_item(
    tenant_id: int,
    seq: int,
    original_name: str,
    translated_name: str | None = None,
    price: str | None = None,
    description: str | None = None,
    allergens: str | None = None,
    attributes: str | None = None,
    image_url: str | None = None,
) -> int:
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO tenant_menu_items
            (tenant_id, seq, original_name, translated_name, price, description, allergens, attributes, image_url)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (tenant_id, seq, original_name, translated_name, price, description, allergens, attributes, image_url),
        )
        return conn.execute("SELECT last_insert_rowid()").fetchone()[0]


def get_tenant_menu_item(item_id: int) -> dict[str, Any] | None:
    with _connect() as conn:
        row = conn.execute("SELECT * FROM tenant_menu_items WHERE id = ?", (item_id,)).fetchone()
        return dict(row) if row else None


def list_tenant_menu_items(tenant_id: int, status: str | None = None) -> list[dict[str, Any]]:
    with _connect() as conn:
        if status:
            rows = conn.execute(
                "SELECT * FROM tenant_menu_items WHERE tenant_id = ? AND status = ? ORDER BY seq ASC, id ASC",
                (tenant_id, status),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM tenant_menu_items WHERE tenant_id = ? ORDER BY seq ASC, id ASC",
                (tenant_id,),
            ).fetchall()
        return [dict(r) for r in rows]


def update_tenant_menu_item(item_id: int, **fields: Any) -> None:
    allowed = {
        "seq",
        "original_name",
        "translated_name",
        "price",
        "description",
        "allergens",
        "attributes",
        "image_url",
        "status",
    }
    updates = {k: v for k, v in fields.items() if k in allowed and v is not None}
    if not updates:
        return
    set_clause = ", ".join(f"{k} = ?" for k in updates)
    values = list(updates.values()) + [item_id]
    with _connect() as conn:
        conn.execute(f"UPDATE tenant_menu_items SET {set_clause} WHERE id = ?", values)


def delete_tenant_menu_item(item_id: int) -> None:
    with _connect() as conn:
        conn.execute("DELETE FROM tenant_menu_items WHERE id = ?", (item_id,))


# ========== Refresh Token Blacklist ==========


def revoke_refresh_token(jti: str) -> None:
    """将 refresh token jti 加入黑名单。"""
    with _connect() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO refresh_token_blacklist (jti) VALUES (?)",
            (jti,),
        )


def is_refresh_token_revoked(jti: str) -> bool:
    """检查 refresh token jti 是否在黑名单中。"""
    with _connect() as conn:
        row = conn.execute("SELECT 1 FROM refresh_token_blacklist WHERE jti = ?", (jti,)).fetchone()
        return row is not None


def cleanup_expired_revoked_tokens(before_date: str) -> int:
    """清理指定日期之前的撤销记录，返回删除数量。"""
    with _connect() as conn:
        cursor = conn.execute(
            "DELETE FROM refresh_token_blacklist WHERE revoked_at < ?",
            (before_date,),
        )
        return cursor.rowcount


# ========== Async wrappers for critical paths ==========
# 以下函数将同步 DB 调用放到线程池中执行，避免阻塞 async 事件循环。
# 仅对高频/时间敏感路径做包装，不全量重构。


def _to_thread(func: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
    """在线程池中执行同步函数。"""
    try:
        _ = asyncio.get_running_loop()
    except RuntimeError:
        # 无非事件循环（如同步脚本、测试），直接同步执行
        return func(*args, **kwargs)
    return asyncio.to_thread(func, *args, **kwargs)


async def get_user_profile_async(whatsapp_id: str) -> dict[str, Any] | None:
    return await _to_thread(get_user_profile, whatsapp_id)


async def check_and_reserve_usage_async(whatsapp_id: str, limit: int) -> tuple[bool, int]:
    return await _to_thread(check_and_reserve_usage, whatsapp_id, limit)


async def update_user_profile_async(whatsapp_id: str, **kwargs: Any) -> None:
    return await _to_thread(update_user_profile, whatsapp_id, **kwargs)


async def get_user_profile_by_id_async(user_id: int) -> dict[str, Any] | None:
    return await _to_thread(get_user_profile_by_id, user_id)


async def check_and_reserve_usage_by_id_async(user_id: int, limit: int) -> tuple[bool, int]:
    return await _to_thread(check_and_reserve_usage_by_id, user_id, limit)


async def refund_usage_by_id_async(user_id: int) -> bool:
    return await _to_thread(refund_usage_by_id, user_id)


def _main_cli() -> None:
    from logging_conf import setup_logging

    setup_logging(settings.log_level)
    init_db()
    print("Database initialized at", settings.db_path)


if __name__ == "__main__":  # pragma: no cover
    _main_cli()
