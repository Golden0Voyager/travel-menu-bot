"""SQLite 用户档案存储。WAL + busy_timeout 保证小规模并发安全。"""
import datetime
import logging
import sqlite3
from contextlib import contextmanager
from typing import Any

from config import settings

logger = logging.getLogger(__name__)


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
                liked_flavors TEXT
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
            conn.execute("CREATE INDEX IF NOT EXISTS idx_user_phone ON user_profiles(phone_number)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_user_whatsapp ON user_profiles(whatsapp_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_user_provider ON user_profiles(auth_provider, provider_user_id)")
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
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_dish_name_local ON dish_knowledge(name_local)"
        )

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
                report_json TEXT
            )
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_sessions_user ON menu_sessions(user_id)"
        )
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
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_dishes_session ON menu_dishes(session_id)"
        )


def get_user_profile(whatsapp_id: str) -> dict[str, Any] | None:
    with _connect() as conn:
        row = conn.execute(
            "SELECT * FROM user_profiles WHERE whatsapp_id = ?", (whatsapp_id,)
        ).fetchone()
        return dict(row) if row else None


def get_user_profile_by_id(user_id: int) -> dict[str, Any] | None:
    with _connect() as conn:
        row = conn.execute(
            "SELECT * FROM user_profiles WHERE id = ?", (user_id,)
        ).fetchone()
        return dict(row) if row else None


def get_user_profile_by_provider(auth_provider: str, provider_user_id: str) -> dict[str, Any] | None:
    with _connect() as conn:
        row = conn.execute(
            "SELECT * FROM user_profiles WHERE auth_provider = ? AND provider_user_id = ?",
            (auth_provider, provider_user_id),
        ).fetchone()
        return dict(row) if row else None


def upsert_user_by_provider(auth_provider: str, provider_user_id: str, **kwargs: Any) -> int:
    """按 OAuth provider 查找或创建用户，返回 user_id。"""
    now = datetime.datetime.now()
    with _connect() as conn:
        row = conn.execute(
            "SELECT id FROM user_profiles WHERE auth_provider = ? AND provider_user_id = ?",
            (auth_provider, provider_user_id),
        ).fetchone()
        if row:
            user_id = row["id"]
            if kwargs:
                assignments = ", ".join(f"{k} = ?" for k in kwargs)
                params = [*kwargs.values(), now, user_id]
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
        for k, v in kwargs.items():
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
    with _connect() as conn:
        if kwargs:
            assignments = ", ".join(f"{k} = ?" for k in kwargs)
            params = [*kwargs.values(), now, user_id]
            conn.execute(
                f"UPDATE user_profiles SET {assignments}, last_interaction = ? WHERE id = ?",
                params,
            )
        else:
            conn.execute(
                "UPDATE user_profiles SET last_interaction = ? WHERE id = ?",
                (now, user_id),
            )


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
        row = conn.execute(
            "SELECT * FROM menu_sessions WHERE id = ?", (session_id,)
        ).fetchone()
        return dict(row) if row else None


def get_menu_dishes_by_session(session_id: int) -> list[dict[str, Any]]:
    with _connect() as conn:
        rows = conn.execute(
            "SELECT * FROM menu_dishes WHERE session_id = ? ORDER BY seq",
            (session_id,),
        ).fetchall()
        return [dict(row) for row in rows]


if __name__ == "__main__":
    from logging_conf import setup_logging

    setup_logging(settings.log_level)
    init_db()
    print("Database initialized at", settings.db_path)
