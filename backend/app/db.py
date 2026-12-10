"""Dual-engine database layer (SQLite WAL + PostgreSQL psycopg v3) & lossless v1->v2 multi-user migration."""

from __future__ import annotations

import logging
import re
import secrets
import sqlite3
import threading
from contextlib import contextmanager
from typing import Any, Iterator, Sequence

logger = logging.getLogger(__name__)

_PG_POOL_LOCK = threading.Lock()
_PG_POOL: Any = None
_PG_POOL_URL: str = ""

from app.config import (
    get_database_url,
    get_db_path,
    get_env_app_secret,
    get_env_daily_ai_limit,
    get_env_invite_code,
    is_postgres,
)
from app.utils import now_iso

# Tables that have an autoincrement/serial `id` primary key
_ID_PK_TABLES = {
    "users",
    "foods",
    "nutrition_entries",
    "meal_templates",
    "meal_template_items",
    "weight_logs",
    "exercises",
    "workouts",
    "workout_sets",
    "cardio_logs",
    "coaches",
    "coach_stances",
    "knowledge_docs",
    "chat_sessions",
    "chat_messages",
    "ai_memory",
    "ai_usage_logs",
    "user_magic_links",
    "supplement_catalog",
    "user_supplements",
    "supplement_logs",
    "push_subscriptions",
    "user_reminders",
    "user_widget_tokens",
    "lora_feedback",
}

_INSERT_TABLE_RE = re.compile(
    r'^\s*INSERT\s+(?:OR\s+IGNORE\s+)?INTO\s+"?([a-zA-Z_][a-zA-Z0-9_]*)"?',
    re.IGNORECASE,
)


class DictRow(dict):
    """Dict-like database row supporting both row['col'] and integer indexing row[0]."""

    def __getitem__(self, key: Any) -> Any:
        if isinstance(key, int):
            return list(self.values())[key]
        return super().__getitem__(key)


def _replace_qmarks_for_pg(sql: str) -> str:
    """Escape literal '%' -> '%%' and replace '?' outside single quotes with '%s'."""
    out: list[str] = []
    in_single = False
    i = 0
    n = len(sql)
    while i < n:
        ch = sql[i]
        if ch == "'":
            out.append(ch)
            if in_single and i + 1 < n and sql[i + 1] == "'":
                out.append("'")
                i += 2
                continue
            in_single = not in_single
        elif ch == "%":
            out.append("%%")
        elif ch == "?" and not in_single:
            out.append("%s")
        else:
            out.append(ch)
        i += 1
    return "".join(out)


def translate_sql_for_postgres(sql: str, want_returning_id: bool = True) -> tuple[str, bool]:
    """Translate SQLite-style SQL ('?', 'INSERT OR IGNORE') into valid PostgreSQL SQL.

    Returns (translated_sql, expects_returning_id).
    """
    s = sql.strip()
    is_or_ignore = bool(re.match(r"^\s*INSERT\s+OR\s+IGNORE\s+INTO\b", s, re.IGNORECASE))
    if is_or_ignore:
        s = re.sub(r"^\s*INSERT\s+OR\s+IGNORE\s+INTO\b", "INSERT INTO", s, count=1, flags=re.IGNORECASE)

    # Escape literal '%' and replace '?' outside quotes with '%s'
    s = _replace_qmarks_for_pg(s)

    if is_or_ignore and "ON CONFLICT" not in s.upper():
        s = s.rstrip(";") + " ON CONFLICT DO NOTHING"

    expects_returning = False
    if want_returning_id and not is_or_ignore and "ON CONFLICT" not in s.upper():
        m = _INSERT_TABLE_RE.match(sql)
        if m and m.group(1).lower() in _ID_PK_TABLES and "RETURNING" not in s.upper():
            s = s.rstrip(";") + " RETURNING id"
            expects_returning = True

    return s, expects_returning


class DBCursor:
    """Unified cursor adapter across sqlite3 and psycopg v3."""

    def __init__(
        self,
        raw_cursor: Any,
        engine: str,
        lastrowid: int | None = None,
    ) -> None:
        self._cur = raw_cursor
        self._engine = engine
        self.lastrowid: int | None = lastrowid
        self.rowcount: int = getattr(raw_cursor, "rowcount", -1)

    def fetchone(self) -> DictRow | None:
        row = self._cur.fetchone()
        if row is None:
            return None
        return DictRow(dict(row))

    def fetchall(self) -> list[DictRow]:
        rows = self._cur.fetchall()
        return [DictRow(dict(r)) for r in rows]


def _is_pg_operational_error(exc: BaseException) -> bool:
    try:
        import psycopg

        return isinstance(exc, psycopg.OperationalError)
    except Exception:
        return False


def _discard_pg_conn(raw_conn: Any, pool: Any | None) -> None:
    """Close a broken PostgreSQL connection and return it to the pool so the slot is reclaimed."""
    try:
        raw_conn.close()
    except Exception:
        pass
    if pool is not None:
        try:
            pool.putconn(raw_conn)
        except Exception:
            pass


class DBConnection:
    """Unified connection wrapper supporting both SQLite and PostgreSQL seamlessly."""

    def __init__(self, raw_conn: Any, engine: str, pool: Any | None = None) -> None:
        self._conn = raw_conn
        self.engine = engine
        self._pool = pool
        self._tx_dirty = False
        self._broken = False

    def _run_pg_execute(self, translated: str, pg_params: tuple[Any, ...] | None) -> Any:
        if pg_params is None:
            return self._conn.execute(translated)
        return self._conn.execute(translated, pg_params)

    def execute(self, sql: str, params: Sequence[Any] | None = None) -> DBCursor:
        if self.engine == "sqlite":
            cur = self._conn.execute(sql, params or ())
            return DBCursor(cur, "sqlite", lastrowid=cur.lastrowid)

        # PostgreSQL path
        has_params = params is not None and len(params) > 0
        translated, expects_ret = translate_sql_for_postgres(sql, want_returning_id=True)
        # If no params provided, revert %% -> % for parameterless DDL/DML
        if not has_params:
            translated = translated.replace("%%", "%")
            pg_params: tuple[Any, ...] | None = None
        else:
            pg_params = tuple(int(p) if isinstance(p, bool) else p for p in params)

        try:
            cur = self._run_pg_execute(translated, pg_params)
        except Exception as exc:
            if _is_pg_operational_error(exc) and not self._tx_dirty:
                # Safe 1-time retry ONLY before any statement has succeeded in this transaction
                logger.warning("PostgreSQL OperationalError on initial query; discarding broken conn and retrying once.")
                _discard_pg_conn(self._conn, self._pool)
                self._conn = _acquire_pg_raw_conn(self._pool)
                try:
                    cur = self._run_pg_execute(translated, pg_params)
                except Exception as retry_exc:
                    if _is_pg_operational_error(retry_exc):
                        self._broken = True
                    raise
            else:
                if _is_pg_operational_error(exc):
                    self._broken = True
                raise

        self._tx_dirty = True
        last_id: int | None = None
        if expects_ret:
            ret_row = cur.fetchone()
            if ret_row is not None:
                last_id = int(ret_row["id"])
        return DBCursor(cur, "postgres", lastrowid=last_id)

    def executemany(self, sql: str, seq_of_params: Sequence[Sequence[Any]]) -> None:
        if not seq_of_params:
            return
        if self.engine == "sqlite":
            self._conn.executemany(sql, seq_of_params)
            return
        translated, _ = translate_sql_for_postgres(sql, want_returning_id=False)
        coerced = [
            tuple(int(p) if isinstance(p, bool) else p for p in row)
            for row in seq_of_params
        ]
        try:
            with self._conn.cursor() as cur:
                cur.executemany(translated, coerced)
            self._tx_dirty = True
        except Exception as exc:
            if _is_pg_operational_error(exc):
                self._broken = True
            raise

    def executescript(self, sql_script: str) -> None:
        if self.engine == "sqlite":
            self._conn.executescript(sql_script)
            return
        for stmt in sql_script.split(";"):
            clean = stmt.strip()
            if clean:
                self.execute(clean)

    def table_exists(self, table: str) -> bool:
        if self.engine == "sqlite":
            row = self.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' AND name = ?",
                (table,),
            ).fetchone()
            return row is not None
        row = self.execute(
            """
            SELECT table_name FROM information_schema.tables
            WHERE table_schema = 'public' AND table_name = ?
            """,
            (table,),
        ).fetchone()
        return row is not None

    def table_columns(self, table: str) -> list[str]:
        if self.engine == "sqlite":
            rows = self.execute(f'PRAGMA table_info("{table}")').fetchall()
            return [str(r["name"]) for r in rows]
        rows = self.execute(
            """
            SELECT column_name FROM information_schema.columns
            WHERE table_schema = 'public' AND table_name = ?
            ORDER BY ordinal_position ASC
            """,
            (table,),
        ).fetchall()
        return [str(r["column_name"]) for r in rows]

    def commit(self) -> None:
        try:
            self._conn.commit()
            self._tx_dirty = False
        except Exception as exc:
            if self.engine == "postgres" and _is_pg_operational_error(exc):
                self._broken = True
            raise

    def rollback(self) -> None:
        try:
            self._conn.rollback()
        except Exception as exc:
            if self.engine == "postgres" and _is_pg_operational_error(exc):
                self._broken = True
            raise
        finally:
            self._tx_dirty = False

    def close(self) -> None:
        if self.engine == "postgres" and self._pool is not None:
            if self._broken or getattr(self._conn, "closed", False):
                _discard_pg_conn(self._conn, self._pool)
            else:
                try:
                    self._pool.putconn(self._conn)
                except Exception:
                    _discard_pg_conn(self._conn, None)
            return
        self._conn.close()


def _build_schema_statements(engine: str) -> list[str]:
    pk = "INTEGER PRIMARY KEY AUTOINCREMENT" if engine == "sqlite" else "SERIAL PRIMARY KEY"
    flt = "REAL" if engine == "sqlite" else "DOUBLE PRECISION"

    return [
        f"""
        CREATE TABLE IF NOT EXISTS users (
            id {pk},
            username TEXT NOT NULL UNIQUE,
            display_name TEXT NOT NULL DEFAULT 'Kullanıcı',
            password_hash TEXT NOT NULL DEFAULT '',
            is_admin INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL DEFAULT '',
            last_login_at TEXT NOT NULL DEFAULT ''
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS app_config (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL DEFAULT '',
            updated_at TEXT NOT NULL DEFAULT ''
        )
        """,
        f"""
        CREATE TABLE IF NOT EXISTS profiles (
            user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
            name TEXT NOT NULL DEFAULT 'Kullanıcı',
            age INTEGER NOT NULL DEFAULT 22,
            gender TEXT NOT NULL DEFAULT 'male',
            height_cm {flt} NOT NULL DEFAULT 178.0,
            current_weight_kg {flt} NOT NULL DEFAULT 80.0,
            target_weight_kg {flt} NOT NULL DEFAULT 74.0,
            weekly_loss_target_kg {flt} NOT NULL DEFAULT 0.5,
            activity_level TEXT NOT NULL DEFAULT 'moderate',
            training_days_per_week INTEGER NOT NULL DEFAULT 4,
            daily_step_goal INTEGER NOT NULL DEFAULT 10000,
            meal_pattern TEXT NOT NULL DEFAULT '3_ogun',
            supplements TEXT NOT NULL DEFAULT '',
            allergies TEXT NOT NULL DEFAULT '',
            bmr INTEGER NOT NULL DEFAULT 1800,
            tdee INTEGER NOT NULL DEFAULT 2750,
            target_calories INTEGER NOT NULL DEFAULT 2200,
            target_protein_g INTEGER NOT NULL DEFAULT 170,
            target_carbs_g INTEGER NOT NULL DEFAULT 240,
            target_fat_g INTEGER NOT NULL DEFAULT 60,
            target_fiber_g INTEGER NOT NULL DEFAULT 30,
            target_water_ml INTEGER NOT NULL DEFAULT 3200,
            manual_macros INTEGER NOT NULL DEFAULT 0,
            onboarding_completed INTEGER NOT NULL DEFAULT 0,
            updated_at TEXT NOT NULL DEFAULT ''
        )
        """,
        f"""
        CREATE TABLE IF NOT EXISTS foods (
            id {pk},
            user_id INTEGER NULL REFERENCES users(id) ON DELETE CASCADE,
            name TEXT NOT NULL,
            brand TEXT NOT NULL DEFAULT '',
            market_tag TEXT NOT NULL DEFAULT 'Genel',
            category TEXT NOT NULL DEFAULT 'Genel',
            is_custom INTEGER NOT NULL DEFAULT 0,
            is_favorite INTEGER NOT NULL DEFAULT 0,
            calories_per_100g {flt} NOT NULL DEFAULT 0,
            protein_per_100g {flt} NOT NULL DEFAULT 0,
            carbs_per_100g {flt} NOT NULL DEFAULT 0,
            fat_per_100g {flt} NOT NULL DEFAULT 0,
            fiber_per_100g {flt} NOT NULL DEFAULT 0,
            sodium_mg_per_100g {flt} NOT NULL DEFAULT 0,
            default_state TEXT NOT NULL DEFAULT 'raw',
            cooked_weight_ratio {flt} NOT NULL DEFAULT 1.0,
            unit_name TEXT NOT NULL DEFAULT 'porsiyon',
            unit_grams {flt} NOT NULL DEFAULT 100.0,
            barcode TEXT NOT NULL DEFAULT '',
            serving_label TEXT NOT NULL DEFAULT '',
            serving_grams {flt} NOT NULL DEFAULT 100.0,
            source TEXT NOT NULL DEFAULT 'seed',
            is_estimated INTEGER NOT NULL DEFAULT 0,
            search_norm TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT ''
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS user_food_favorites (
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            food_id INTEGER NOT NULL REFERENCES foods(id) ON DELETE CASCADE,
            created_at TEXT NOT NULL DEFAULT '',
            PRIMARY KEY (user_id, food_id)
        )
        """,
        f"""
        CREATE TABLE IF NOT EXISTS nutrition_entries (
            id {pk},
            user_id INTEGER NOT NULL DEFAULT 1 REFERENCES users(id) ON DELETE CASCADE,
            date TEXT NOT NULL,
            meal_type TEXT NOT NULL DEFAULT 'ogle',
            status TEXT NOT NULL DEFAULT 'eaten',
            food_id INTEGER NULL REFERENCES foods(id) ON DELETE SET NULL,
            food_name TEXT NOT NULL,
            grams {flt} NOT NULL DEFAULT 100.0,
            state TEXT NOT NULL DEFAULT 'raw',
            unit_count {flt} NULL,
            calories {flt} NOT NULL DEFAULT 0,
            protein_g {flt} NOT NULL DEFAULT 0,
            carbs_g {flt} NOT NULL DEFAULT 0,
            fat_g {flt} NOT NULL DEFAULT 0,
            fiber_g {flt} NOT NULL DEFAULT 0,
            sodium_mg {flt} NOT NULL DEFAULT 0,
            logged_at TEXT NULL,
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT ''
        )
        """,
        f"""
        CREATE TABLE IF NOT EXISTS daily_metrics (
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            date TEXT NOT NULL,
            water_ml INTEGER NOT NULL DEFAULT 0,
            steps INTEGER NOT NULL DEFAULT 0,
            sleep_hours {flt} NULL,
            sleep_quality INTEGER NULL,
            salt_level TEXT NOT NULL DEFAULT 'normal',
            stress_level INTEGER NULL,
            notes TEXT NOT NULL DEFAULT '',
            updated_at TEXT NOT NULL DEFAULT '',
            PRIMARY KEY (user_id, date)
        )
        """,
        f"""
        CREATE TABLE IF NOT EXISTS meal_templates (
            id {pk},
            user_id INTEGER NOT NULL DEFAULT 1 REFERENCES users(id) ON DELETE CASCADE,
            name TEXT NOT NULL,
            meal_type TEXT NOT NULL DEFAULT 'ogle',
            created_at TEXT NOT NULL DEFAULT ''
        )
        """,
        f"""
        CREATE TABLE IF NOT EXISTS meal_template_items (
            id {pk},
            template_id INTEGER NOT NULL REFERENCES meal_templates(id) ON DELETE CASCADE,
            food_id INTEGER NOT NULL REFERENCES foods(id) ON DELETE CASCADE,
            grams {flt} NOT NULL DEFAULT 100.0,
            state TEXT NOT NULL DEFAULT 'raw'
        )
        """,
        f"""
        CREATE TABLE IF NOT EXISTS weight_logs (
            id {pk},
            user_id INTEGER NOT NULL DEFAULT 1 REFERENCES users(id) ON DELETE CASCADE,
            date TEXT NOT NULL,
            weight_kg {flt} NOT NULL,
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT '',
            UNIQUE(user_id, date)
        )
        """,
        f"""
        CREATE TABLE IF NOT EXISTS exercises (
            id {pk},
            user_id INTEGER NULL REFERENCES users(id) ON DELETE CASCADE,
            name TEXT NOT NULL,
            muscle_group TEXT NOT NULL,
            equipment TEXT NOT NULL DEFAULT 'Serbest Ağırlık',
            is_custom INTEGER NOT NULL DEFAULT 0,
            search_norm TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT ''
        )
        """,
        f"""
        CREATE TABLE IF NOT EXISTS workouts (
            id {pk},
            user_id INTEGER NOT NULL DEFAULT 1 REFERENCES users(id) ON DELETE CASCADE,
            date TEXT NOT NULL,
            start_time TEXT NOT NULL DEFAULT '17:30',
            title TEXT NOT NULL DEFAULT 'Antrenman',
            duration_min INTEGER NOT NULL DEFAULT 60,
            energy_score INTEGER NULL,
            sleep_hours {flt} NULL,
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT ''
        )
        """,
        f"""
        CREATE TABLE IF NOT EXISTS workout_sets (
            id {pk},
            workout_id INTEGER NOT NULL REFERENCES workouts(id) ON DELETE CASCADE,
            exercise_id INTEGER NOT NULL REFERENCES exercises(id) ON DELETE CASCADE,
            exercise_name TEXT NOT NULL,
            set_number INTEGER NOT NULL DEFAULT 1,
            weight_kg {flt} NOT NULL DEFAULT 0,
            reps INTEGER NOT NULL DEFAULT 0,
            rpe {flt} NULL,
            is_warmup INTEGER NOT NULL DEFAULT 0,
            notes TEXT NOT NULL DEFAULT ''
        )
        """,
        f"""
        CREATE TABLE IF NOT EXISTS cardio_logs (
            id {pk},
            workout_id INTEGER NOT NULL REFERENCES workouts(id) ON DELETE CASCADE,
            cardio_type TEXT NOT NULL DEFAULT 'Eğimli Yürüyüş',
            duration_min INTEGER NOT NULL DEFAULT 20,
            fasted INTEGER NOT NULL DEFAULT 0,
            distance_km {flt} NULL,
            kcal_est {flt} NULL,
            notes TEXT NOT NULL DEFAULT ''
        )
        """,
        f"""
        CREATE TABLE IF NOT EXISTS coaches (
            id {pk},
            slug TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            aliases TEXT NOT NULL DEFAULT '',
            school TEXT NOT NULL DEFAULT '',
            specialty TEXT NOT NULL DEFAULT '',
            bio TEXT NOT NULL DEFAULT '',
            training_style TEXT NOT NULL DEFAULT '',
            nutrition_style TEXT NOT NULL DEFAULT '',
            known_for TEXT NOT NULL DEFAULT '',
            search_norm TEXT NOT NULL DEFAULT ''
        )
        """,
        f"""
        CREATE TABLE IF NOT EXISTS coach_stances (
            id {pk},
            coach_id INTEGER NOT NULL REFERENCES coaches(id) ON DELETE CASCADE,
            topic TEXT NOT NULL,
            stance TEXT NOT NULL,
            summary TEXT NOT NULL,
            detail TEXT NOT NULL,
            UNIQUE(coach_id, topic)
        )
        """,
        f"""
        CREATE TABLE IF NOT EXISTS knowledge_docs (
            id {pk},
            slug TEXT NOT NULL UNIQUE,
            title TEXT NOT NULL,
            category TEXT NOT NULL,
            tags TEXT NOT NULL DEFAULT '',
            summary TEXT NOT NULL DEFAULT '',
            content TEXT NOT NULL,
            source_ref TEXT NOT NULL DEFAULT '',
            search_norm TEXT NOT NULL DEFAULT ''
        )
        """,
        f"""
        CREATE TABLE IF NOT EXISTS chat_sessions (
            id {pk},
            user_id INTEGER NOT NULL DEFAULT 1 REFERENCES users(id) ON DELETE CASCADE,
            title TEXT NOT NULL DEFAULT 'Yeni Sohbet',
            created_at TEXT NOT NULL DEFAULT '',
            updated_at TEXT NOT NULL DEFAULT ''
        )
        """,
        f"""
        CREATE TABLE IF NOT EXISTS chat_messages (
            id {pk},
            session_id INTEGER NOT NULL REFERENCES chat_sessions(id) ON DELETE CASCADE,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            model_used TEXT NOT NULL DEFAULT '',
            fallback_reason TEXT NOT NULL DEFAULT '',
            rag_sources_json TEXT NOT NULL DEFAULT '[]',
            coach_refs_json TEXT NOT NULL DEFAULT '[]',
            web_sources_json TEXT NOT NULL DEFAULT '[]',
            memory_updates_json TEXT NOT NULL DEFAULT '[]',
            context_snapshot TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT ''
        )
        """,
        f"""
        CREATE TABLE IF NOT EXISTS ai_memory (
            id {pk},
            user_id INTEGER NOT NULL DEFAULT 1 REFERENCES users(id) ON DELETE CASCADE,
            category TEXT NOT NULL DEFAULT 'genel',
            fact TEXT NOT NULL,
            source TEXT NOT NULL DEFAULT 'auto',
            created_at TEXT NOT NULL DEFAULT ''
        )
        """,
        f"""
        CREATE TABLE IF NOT EXISTS ai_settings (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            provider TEXT NOT NULL DEFAULT 'ollama',
            ollama_url TEXT NOT NULL DEFAULT 'http://127.0.0.1:11434',
            ollama_model TEXT NOT NULL DEFAULT 'gemma3:4b',
            api_base_url TEXT NOT NULL DEFAULT '',
            api_key TEXT NOT NULL DEFAULT '',
            api_model TEXT NOT NULL DEFAULT '',
            tone TEXT NOT NULL DEFAULT 'samimi',
            temperature {flt} NOT NULL DEFAULT 0.35,
            enable_auto_web_search INTEGER NOT NULL DEFAULT 0,
            coach_persona_notes TEXT NOT NULL DEFAULT '',
            updated_at TEXT NOT NULL DEFAULT ''
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS user_ai_prefs (
            user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
            tone TEXT NOT NULL DEFAULT 'samimi',
            enable_auto_web_search INTEGER NOT NULL DEFAULT 0,
            coach_persona_notes TEXT NOT NULL DEFAULT '',
            updated_at TEXT NOT NULL DEFAULT ''
        )
        """,
        f"""
        CREATE TABLE IF NOT EXISTS lora_feedback (
            id {pk},
            message_id INTEGER NOT NULL UNIQUE REFERENCES chat_messages(id) ON DELETE CASCADE,
            rating INTEGER NOT NULL,
            ideal_response TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT ''
        )
        """,
        f"""
        CREATE TABLE IF NOT EXISTS ai_usage_logs (
            id {pk},
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            endpoint TEXT NOT NULL DEFAULT 'chat',
            model_used TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT ''
        )
        """,
        f"""
        CREATE TABLE IF NOT EXISTS user_magic_links (
            id {pk},
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            token_hash TEXT NOT NULL UNIQUE,
            expires_at TEXT NOT NULL,
            use_count INTEGER NOT NULL DEFAULT 0,
            max_uses INTEGER NOT NULL DEFAULT 5,
            last_used_at TEXT NULL,
            created_at TEXT NOT NULL DEFAULT ''
        )
        """,
        f"""
        CREATE TABLE IF NOT EXISTS supplement_catalog (
            id {pk},
            name TEXT NOT NULL UNIQUE,
            brand TEXT NOT NULL DEFAULT '',
            category TEXT NOT NULL DEFAULT 'genel',
            serving_size TEXT NOT NULL DEFAULT '',
            key_ingredients TEXT NOT NULL DEFAULT '',
            timing_rule TEXT NOT NULL DEFAULT 'herhangi_ogun',
            default_time TEXT NOT NULL DEFAULT '09:00',
            meal_trigger_tip TEXT NOT NULL DEFAULT '',
            interaction_warning TEXT NOT NULL DEFAULT '',
            evidence_grade TEXT NOT NULL DEFAULT 'B - Orta Kanıt'
        )
        """,
        f"""
        CREATE TABLE IF NOT EXISTS user_supplements (
            id {pk},
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            catalog_id INTEGER NULL REFERENCES supplement_catalog(id) ON DELETE SET NULL,
            name TEXT NOT NULL,
            brand TEXT NOT NULL DEFAULT '',
            category TEXT NOT NULL DEFAULT 'genel',
            dose TEXT NOT NULL DEFAULT '',
            timing_rule TEXT NOT NULL DEFAULT 'herhangi_ogun',
            reminder_time TEXT NOT NULL DEFAULT '09:00',
            notes TEXT NOT NULL DEFAULT '',
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL DEFAULT ''
        )
        """,
        f"""
        CREATE TABLE IF NOT EXISTS supplement_logs (
            id {pk},
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            user_supplement_id INTEGER NOT NULL REFERENCES user_supplements(id) ON DELETE CASCADE,
            log_date TEXT NOT NULL,
            taken_at TEXT NOT NULL,
            meal_context TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT ''
        )
        """,
        f"""
        CREATE TABLE IF NOT EXISTS push_subscriptions (
            id {pk},
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            endpoint TEXT NOT NULL UNIQUE,
            p256dh TEXT NOT NULL,
            auth TEXT NOT NULL,
            user_agent TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT ''
        )
        """,
        f"""
        CREATE TABLE IF NOT EXISTS user_reminders (
            id {pk},
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            title TEXT NOT NULL,
            body TEXT NOT NULL,
            reminder_type TEXT NOT NULL DEFAULT 'custom',
            schedule_time TEXT NOT NULL DEFAULT '09:00',
            days_mask TEXT NOT NULL DEFAULT '1,2,3,4,5,6,7',
            is_enabled INTEGER NOT NULL DEFAULT 1,
            last_sent_date TEXT NOT NULL DEFAULT '',
            one_shot_at TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT ''
        )
        """,
        f"""
        CREATE TABLE IF NOT EXISTS user_widget_tokens (
            id {pk},
            user_id INTEGER NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
            token TEXT NOT NULL UNIQUE,
            created_at TEXT NOT NULL DEFAULT '',
            rotated_at TEXT NOT NULL DEFAULT ''
        )
        """,
        # Indexes
        "CREATE INDEX IF NOT EXISTS idx_foods_search_norm ON foods(search_norm)",
        "CREATE INDEX IF NOT EXISTS idx_foods_category ON foods(category)",
        "CREATE INDEX IF NOT EXISTS idx_foods_market ON foods(market_tag)",
        "CREATE INDEX IF NOT EXISTS idx_foods_user ON foods(user_id)",
        "CREATE INDEX IF NOT EXISTS idx_nutrition_entries_user_date ON nutrition_entries(user_id, date)",
        "CREATE INDEX IF NOT EXISTS idx_nutrition_entries_user_date_status ON nutrition_entries(user_id, date, status)",
        "CREATE INDEX IF NOT EXISTS idx_template_items_tid ON meal_template_items(template_id)",
        "CREATE INDEX IF NOT EXISTS idx_weight_logs_user_date ON weight_logs(user_id, date)",
        "CREATE INDEX IF NOT EXISTS idx_exercises_search_norm ON exercises(search_norm)",
        "CREATE INDEX IF NOT EXISTS idx_exercises_muscle ON exercises(muscle_group)",
        "CREATE INDEX IF NOT EXISTS idx_workouts_user_date ON workouts(user_id, date)",
        "CREATE INDEX IF NOT EXISTS idx_workout_sets_wid ON workout_sets(workout_id)",
        "CREATE INDEX IF NOT EXISTS idx_workout_sets_eid ON workout_sets(exercise_id)",
        "CREATE INDEX IF NOT EXISTS idx_cardio_logs_wid ON cardio_logs(workout_id)",
        "CREATE INDEX IF NOT EXISTS idx_coach_stances_topic ON coach_stances(topic)",
        "CREATE INDEX IF NOT EXISTS idx_chat_sessions_user ON chat_sessions(user_id)",
        "CREATE INDEX IF NOT EXISTS idx_chat_messages_sid ON chat_messages(session_id)",
        "CREATE INDEX IF NOT EXISTS idx_ai_memory_user ON ai_memory(user_id)",
        "CREATE INDEX IF NOT EXISTS idx_ai_usage_logs_user_created ON ai_usage_logs(user_id, created_at)",
        "CREATE INDEX IF NOT EXISTS idx_user_magic_links_token_hash ON user_magic_links(token_hash)",
        "CREATE INDEX IF NOT EXISTS idx_user_magic_links_user ON user_magic_links(user_id)",
        "CREATE INDEX IF NOT EXISTS idx_supplement_catalog_cat ON supplement_catalog(category)",
        "CREATE INDEX IF NOT EXISTS idx_user_supplements_user ON user_supplements(user_id)",
        "CREATE INDEX IF NOT EXISTS idx_supplement_logs_user_date ON supplement_logs(user_id, log_date)",
        "CREATE INDEX IF NOT EXISTS idx_push_subscriptions_user ON push_subscriptions(user_id)",
        "CREATE INDEX IF NOT EXISTS idx_user_reminders_user ON user_reminders(user_id)",
        "CREATE INDEX IF NOT EXISTS idx_user_widget_tokens_token ON user_widget_tokens(token)",
    ]


def _get_pg_pool() -> Any:
    """Return process-wide thread-safe singleton psycopg_pool.ConnectionPool for PostgreSQL."""
    global _PG_POOL, _PG_POOL_URL
    url = get_database_url()
    with _PG_POOL_LOCK:
        if _PG_POOL is not None and _PG_POOL_URL == url:
            return _PG_POOL
        if _PG_POOL is not None:
            try:
                _PG_POOL.close()
            except Exception:
                pass
            _PG_POOL = None
            _PG_POOL_URL = ""

        from psycopg.rows import dict_row
        from psycopg_pool import ConnectionPool

        _PG_POOL = ConnectionPool(
            conninfo=url,
            min_size=1,
            max_size=6,
            check=ConnectionPool.check_connection,
            kwargs={"row_factory": dict_row, "autocommit": False, "connect_timeout": 10},
            open=True,
        )
        _PG_POOL_URL = url
        return _PG_POOL


def close_db_pool() -> None:
    """Cleanly close the PostgreSQL connection pool on application shutdown."""
    global _PG_POOL, _PG_POOL_URL
    with _PG_POOL_LOCK:
        pool = _PG_POOL
        _PG_POOL = None
        _PG_POOL_URL = ""
    if pool is not None:
        try:
            pool.close()
        except Exception:
            logger.exception("Error while closing PostgreSQL connection pool.")


def _acquire_pg_raw_conn(pool: Any | None) -> Any:
    """Acquire a raw PostgreSQL connection from pool (or direct connect) with 1-time OperationalError retry."""
    if pool is not None:
        try:
            return pool.getconn(timeout=15.0)
        except Exception as exc:
            if _is_pg_operational_error(exc):
                logger.warning("PostgreSQL OperationalError acquiring pooled conn; retrying once.")
                return pool.getconn(timeout=15.0)
            raise

    import psycopg
    from psycopg.rows import dict_row

    url = get_database_url()
    return psycopg.connect(url, row_factory=dict_row, autocommit=False, connect_timeout=10)


def _connect() -> DBConnection:
    if is_postgres():
        pool = _get_pg_pool()
        raw_conn = _acquire_pg_raw_conn(pool)
        return DBConnection(raw_conn, "postgres", pool=pool)

    db_path = get_db_path()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    raw_conn = sqlite3.connect(str(db_path), timeout=15.0, check_same_thread=False)
    raw_conn.row_factory = sqlite3.Row
    raw_conn.execute("PRAGMA journal_mode=WAL;")
    raw_conn.execute("PRAGMA foreign_keys=ON;")
    raw_conn.execute("PRAGMA synchronous=NORMAL;")
    raw_conn.execute("PRAGMA busy_timeout=5000;")
    return DBConnection(raw_conn, "sqlite")


@contextmanager
def get_conn() -> Iterator[DBConnection]:
    conn = _connect()
    try:
        yield conn
        conn.commit()
    except Exception:
        try:
            conn.rollback()
        except Exception:
            pass
        raise
    finally:
        conn.close()


def _migrate_v1_sqlite_if_needed(conn: DBConnection) -> None:
    """Losslessly migrate an existing v1 single-user SQLite DB (Mustafa's data) to v2 multi-user."""
    if conn.engine != "sqlite":
        return

    now = now_iso()

    # Drop legacy SQLite FTS5 triggers & virtual table (RAG is now pure-Python BM25)
    for trig in ("knowledge_docs_ai", "knowledge_docs_ad", "knowledge_docs_au"):
        conn.execute(f"DROP TRIGGER IF EXISTS {trig}")
    conn.execute("DROP TABLE IF EXISTS knowledge_fts")

    has_legacy_profile = conn.table_exists("profile")
    # Ensure core v2 tables needed during migration exist
    for stmt in _build_schema_statements("sqlite")[:5]:
        conn.execute(stmt)

    # 1. Migrate legacy `profile` (id=1) -> `users` (id=1, unactivated admin) + `profiles` (user_id=1)
    if has_legacy_profile:
        legacy_prof = conn.execute("SELECT * FROM profile WHERE id = 1").fetchone()
        existing_u1 = conn.execute("SELECT id FROM users WHERE id = 1").fetchone()
        if legacy_prof is not None and existing_u1 is None:
            disp_name = (legacy_prof["name"] or "Mustafa").strip() or "Mustafa"
            conn.execute(
                """
                INSERT INTO users (id, username, display_name, password_hash, is_admin, created_at, last_login_at)
                VALUES (1, 'mustafa', ?, '', 1, ?, '')
                """,
                (disp_name, now),
            )
            conn.execute(
                """
                INSERT OR IGNORE INTO profiles (
                    user_id, name, age, gender, height_cm, current_weight_kg, target_weight_kg,
                    weekly_loss_target_kg, activity_level, training_days_per_week, daily_step_goal,
                    meal_pattern, supplements, allergies, bmr, tdee, target_calories,
                    target_protein_g, target_carbs_g, target_fat_g, target_fiber_g, target_water_ml,
                    manual_macros, onboarding_completed, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    1,
                    disp_name,
                    legacy_prof["age"],
                    legacy_prof["gender"],
                    legacy_prof["height_cm"],
                    legacy_prof["current_weight_kg"],
                    legacy_prof["target_weight_kg"],
                    legacy_prof["weekly_loss_target_kg"],
                    legacy_prof["activity_level"],
                    legacy_prof["training_days_per_week"],
                    legacy_prof["daily_step_goal"],
                    legacy_prof["meal_pattern"],
                    legacy_prof["supplements"],
                    legacy_prof["allergies"],
                    legacy_prof["bmr"],
                    legacy_prof["tdee"],
                    legacy_prof["target_calories"],
                    legacy_prof["target_protein_g"],
                    legacy_prof["target_carbs_g"],
                    legacy_prof["target_fat_g"],
                    legacy_prof["target_fiber_g"],
                    legacy_prof["target_water_ml"],
                    legacy_prof["manual_macros"],
                    legacy_prof["onboarding_completed"],
                    legacy_prof["updated_at"] or now,
                ),
            )
        conn.execute("DROP TABLE IF EXISTS profile")

    # 2. Add `user_id` column to v1 tables that lacked it
    if conn.table_exists("foods") and "user_id" not in conn.table_columns("foods"):
        conn.execute("ALTER TABLE foods ADD COLUMN user_id INTEGER NULL REFERENCES users(id) ON DELETE CASCADE")
        if conn.execute("SELECT id FROM users WHERE id = 1").fetchone():
            conn.execute("UPDATE foods SET user_id = 1 WHERE is_custom = 1")
            # Migrate existing favorites to user_food_favorites for user 1
            fav_rows = conn.execute("SELECT id FROM foods WHERE is_favorite = 1").fetchall()
            for fr in fav_rows:
                conn.execute(
                    "INSERT OR IGNORE INTO user_food_favorites (user_id, food_id, created_at) VALUES (1, ?, ?)",
                    (fr["id"], now),
                )

    if conn.table_exists("exercises") and "user_id" not in conn.table_columns("exercises"):
        conn.execute("ALTER TABLE exercises ADD COLUMN user_id INTEGER NULL REFERENCES users(id) ON DELETE CASCADE")
        if conn.execute("SELECT id FROM users WHERE id = 1").fetchone():
            conn.execute("UPDATE exercises SET user_id = 1 WHERE is_custom = 1")
    if conn.table_exists("exercises") and "created_at" not in conn.table_columns("exercises"):
        conn.execute("ALTER TABLE exercises ADD COLUMN created_at TEXT NOT NULL DEFAULT ''")

    for tbl in ("nutrition_entries", "meal_templates", "workouts", "chat_sessions", "ai_memory"):
        if conn.table_exists(tbl) and "user_id" not in conn.table_columns(tbl):
            # SQLite forbids ADD COLUMN with both non-NULL DEFAULT and REFERENCES clause
            conn.execute(f"ALTER TABLE {tbl} ADD COLUMN user_id INTEGER NOT NULL DEFAULT 1")

    if conn.table_exists("chat_messages") and "fallback_reason" not in conn.table_columns("chat_messages"):
        conn.execute("ALTER TABLE chat_messages ADD COLUMN fallback_reason TEXT NOT NULL DEFAULT ''")

    # 3. Rebuild `daily_metrics` if old PK was only `(date)` instead of `(user_id, date)`
    if conn.table_exists("daily_metrics") and "user_id" not in conn.table_columns("daily_metrics"):
        old_dm_cols = set(conn.table_columns("daily_metrics"))
        conn.execute("PRAGMA foreign_keys = OFF;")
        conn.execute(
            """
            CREATE TABLE daily_metrics_v2 (
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                date TEXT NOT NULL,
                water_ml INTEGER NOT NULL DEFAULT 0,
                steps INTEGER NOT NULL DEFAULT 0,
                sleep_hours REAL NULL,
                sleep_quality INTEGER NULL,
                salt_level TEXT NOT NULL DEFAULT 'normal',
                stress_level INTEGER NULL,
                notes TEXT NOT NULL DEFAULT '',
                updated_at TEXT NOT NULL DEFAULT '',
                PRIMARY KEY (user_id, date)
            )
            """
        )
        if conn.execute("SELECT id FROM users WHERE id = 1").fetchone():
            sq_expr = "sleep_quality" if "sleep_quality" in old_dm_cols else "NULL"
            st_expr = "stress_level" if "stress_level" in old_dm_cols else "NULL"
            upd_expr = "updated_at" if "updated_at" in old_dm_cols else "''"
            conn.execute(
                f"""
                INSERT INTO daily_metrics_v2 (
                    user_id, date, water_ml, steps, sleep_hours, sleep_quality,
                    salt_level, stress_level, notes, updated_at
                )
                SELECT 1, date, water_ml, steps, sleep_hours, {sq_expr},
                       salt_level, {st_expr}, notes, {upd_expr}
                FROM daily_metrics
                """
            )
        conn.execute("DROP TABLE daily_metrics")
        conn.execute("ALTER TABLE daily_metrics_v2 RENAME TO daily_metrics")
        conn.execute("PRAGMA foreign_keys = ON;")

    # 4. Rebuild `weight_logs` if old table had globally unique `date` instead of `UNIQUE(user_id, date)`
    if conn.table_exists("weight_logs") and "user_id" not in conn.table_columns("weight_logs"):
        old_wl_cols = set(conn.table_columns("weight_logs"))
        conn.execute("PRAGMA foreign_keys = OFF;")
        conn.execute(
            """
            CREATE TABLE weight_logs_v2 (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL DEFAULT 1 REFERENCES users(id) ON DELETE CASCADE,
                date TEXT NOT NULL,
                weight_kg REAL NOT NULL,
                notes TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT '',
                UNIQUE(user_id, date)
            )
            """
        )
        if conn.execute("SELECT id FROM users WHERE id = 1").fetchone():
            notes_expr = "notes" if "notes" in old_wl_cols else "''"
            cr_expr = "created_at" if "created_at" in old_wl_cols else "''"
            conn.execute(
                f"""
                INSERT INTO weight_logs_v2 (id, user_id, date, weight_kg, notes, created_at)
                SELECT id, 1, date, weight_kg, {notes_expr}, {cr_expr} FROM weight_logs
                """
            )
        conn.execute("DROP TABLE weight_logs")
        conn.execute("ALTER TABLE weight_logs_v2 RENAME TO weight_logs")
        conn.execute("PRAGMA foreign_keys = ON;")


def _ensure_foods_v2_columns(conn: DBConnection) -> None:
    """Idempotently add Paket 2 foods columns (barcode, serving_label, serving_grams, source, is_estimated) on SQLite & PostgreSQL."""
    if not conn.table_exists("foods"):
        return
    cols = set(conn.table_columns("foods"))
    flt = "REAL" if conn.engine == "sqlite" else "DOUBLE PRECISION"
    additions = [
        ("brand", "TEXT NOT NULL DEFAULT ''"),
        ("barcode", "TEXT NOT NULL DEFAULT ''"),
        ("serving_label", "TEXT NOT NULL DEFAULT ''"),
        ("serving_grams", f"{flt} NOT NULL DEFAULT 100"),
        ("source", "TEXT NOT NULL DEFAULT 'seed'"),
        ("is_estimated", "INTEGER NOT NULL DEFAULT 0"),
    ]
    for col_name, col_def in additions:
        if col_name not in cols:
            conn.execute(f"ALTER TABLE foods ADD COLUMN {col_name} {col_def}")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_foods_barcode ON foods(barcode)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_foods_category ON foods(category)")


def _ensure_app_config(conn: DBConnection) -> None:
    now = now_iso()
    defaults = {
        "app_secret": get_env_app_secret() or secrets.token_hex(32),
        "invite_code": get_env_invite_code(),
        "daily_ai_limit": str(get_env_daily_ai_limit()),
    }
    for key, val in defaults.items():
        row = conn.execute("SELECT key FROM app_config WHERE key = ?", (key,)).fetchone()
        if row is None:
            conn.execute(
                "INSERT INTO app_config (key, value, updated_at) VALUES (?, ?, ?)",
                (key, val, now),
            )


def init_db() -> None:
    """Create schema, run lossless v1->v2 migration, ensure defaults, and run idempotent seeders."""
    with get_conn() as conn:
        if conn.engine == "sqlite":
            _migrate_v1_sqlite_if_needed(conn)

        for stmt in _build_schema_statements(conn.engine):
            conn.execute(stmt)

        _ensure_foods_v2_columns(conn)
        now = now_iso()
        _ensure_app_config(conn)

        # Ensure server-level AI settings row (id=1)
        ai_row = conn.execute("SELECT * FROM ai_settings WHERE id = 1").fetchone()
        if ai_row is None:
            conn.execute(
                """
                INSERT INTO ai_settings (
                    id, provider, ollama_url, ollama_model,
                    api_base_url, api_key, api_model,
                    tone, temperature, enable_auto_web_search,
                    coach_persona_notes, updated_at
                ) VALUES (
                    1, 'ollama', 'http://127.0.0.1:11434', 'gemma3:4b',
                    '', '', '',
                    'samimi', 0.35, 0,
                    '', ?
                )
                """,
                (now,),
            )
        else:
            if (
                ai_row["provider"] == "ollama"
                and ai_row["ollama_model"] == "qwen2.5:7b"
                and abs(float(ai_row["temperature"]) - 0.65) < 0.01
            ):
                conn.execute(
                    """
                    UPDATE ai_settings
                    SET ollama_model = 'gemma3:4b', temperature = 0.35, updated_at = ?
                    WHERE id = 1
                    """,
                    (now,),
                )

        # Ensure migrated user 1 has user_ai_prefs
        if conn.execute("SELECT id FROM users WHERE id = 1").fetchone():
            p1 = conn.execute("SELECT user_id FROM user_ai_prefs WHERE user_id = 1").fetchone()
            if p1 is None:
                ai_now = conn.execute("SELECT tone, enable_auto_web_search, coach_persona_notes FROM ai_settings WHERE id = 1").fetchone()
                conn.execute(
                    """
                    INSERT INTO user_ai_prefs (user_id, tone, enable_auto_web_search, coach_persona_notes, updated_at)
                    VALUES (1, ?, ?, ?, ?)
                    """,
                    (
                        ai_now["tone"] if ai_now else "samimi",
                        int(ai_now["enable_auto_web_search"]) if ai_now else 0,
                        ai_now["coach_persona_notes"] if ai_now else "",
                        now,
                    ),
                )

        # Run idempotent shared catalog seeders
        from app.seed_coaches import seed_coaches
        from app.seed_exercises import seed_exercises
        from app.seed_foods import seed_foods
        from app.seed_knowledge import seed_knowledge
        from app.seed_supplements import seed_supplements_catalog

        seed_foods(conn)
        seed_exercises(conn)
        seed_coaches(conn)
        seed_knowledge(conn)
        seed_supplements_catalog(conn)
