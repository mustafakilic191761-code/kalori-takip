"""SQLite WAL + FTS5 database layer for Kalori Takip."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from typing import Iterator

from app.config import get_db_path
from app.utils import now_iso

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS profile (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    name TEXT NOT NULL DEFAULT 'Mustafa',
    age INTEGER NOT NULL DEFAULT 22,
    gender TEXT NOT NULL DEFAULT 'male',
    height_cm REAL NOT NULL DEFAULT 178.0,
    current_weight_kg REAL NOT NULL DEFAULT 82.0,
    target_weight_kg REAL NOT NULL DEFAULT 74.0,
    weekly_loss_target_kg REAL NOT NULL DEFAULT 0.6,
    activity_level TEXT NOT NULL DEFAULT 'moderate',
    training_days_per_week INTEGER NOT NULL DEFAULT 5,
    daily_step_goal INTEGER NOT NULL DEFAULT 10000,
    meal_pattern TEXT NOT NULL DEFAULT '3_ogun',
    supplements TEXT NOT NULL DEFAULT 'Kreatin, Whey',
    allergies TEXT NOT NULL DEFAULT '',
    bmr INTEGER NOT NULL DEFAULT 1828,
    tdee INTEGER NOT NULL DEFAULT 2760,
    target_calories INTEGER NOT NULL DEFAULT 2100,
    target_protein_g INTEGER NOT NULL DEFAULT 175,
    target_carbs_g INTEGER NOT NULL DEFAULT 215,
    target_fat_g INTEGER NOT NULL DEFAULT 60,
    target_fiber_g INTEGER NOT NULL DEFAULT 30,
    target_water_ml INTEGER NOT NULL DEFAULT 3500,
    manual_macros INTEGER NOT NULL DEFAULT 0,
    onboarding_completed INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS foods (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    brand TEXT NOT NULL DEFAULT '',
    market_tag TEXT NOT NULL DEFAULT 'Genel',
    category TEXT NOT NULL DEFAULT 'Genel',
    is_custom INTEGER NOT NULL DEFAULT 0,
    is_favorite INTEGER NOT NULL DEFAULT 0,
    calories_per_100g REAL NOT NULL DEFAULT 0,
    protein_per_100g REAL NOT NULL DEFAULT 0,
    carbs_per_100g REAL NOT NULL DEFAULT 0,
    fat_per_100g REAL NOT NULL DEFAULT 0,
    fiber_per_100g REAL NOT NULL DEFAULT 0,
    sodium_mg_per_100g REAL NOT NULL DEFAULT 0,
    default_state TEXT NOT NULL DEFAULT 'raw',
    cooked_weight_ratio REAL NOT NULL DEFAULT 1.0,
    unit_name TEXT NOT NULL DEFAULT 'porsiyon',
    unit_grams REAL NOT NULL DEFAULT 100.0,
    search_norm TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_foods_search_norm ON foods(search_norm);
CREATE INDEX IF NOT EXISTS idx_foods_category ON foods(category);
CREATE INDEX IF NOT EXISTS idx_foods_market ON foods(market_tag);

CREATE TABLE IF NOT EXISTS nutrition_entries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    meal_type TEXT NOT NULL DEFAULT 'ogle',
    status TEXT NOT NULL DEFAULT 'eaten',
    food_id INTEGER NULL REFERENCES foods(id) ON DELETE SET NULL,
    food_name TEXT NOT NULL,
    grams REAL NOT NULL DEFAULT 100.0,
    state TEXT NOT NULL DEFAULT 'raw',
    unit_count REAL NULL,
    calories REAL NOT NULL DEFAULT 0,
    protein_g REAL NOT NULL DEFAULT 0,
    carbs_g REAL NOT NULL DEFAULT 0,
    fat_g REAL NOT NULL DEFAULT 0,
    fiber_g REAL NOT NULL DEFAULT 0,
    sodium_mg REAL NOT NULL DEFAULT 0,
    logged_at TEXT NULL,
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_nutrition_entries_date ON nutrition_entries(date);
CREATE INDEX IF NOT EXISTS idx_nutrition_entries_date_status ON nutrition_entries(date, status);

CREATE TABLE IF NOT EXISTS daily_metrics (
    date TEXT PRIMARY KEY,
    water_ml INTEGER NOT NULL DEFAULT 0,
    steps INTEGER NOT NULL DEFAULT 0,
    sleep_hours REAL NULL,
    sleep_quality INTEGER NULL,
    salt_level TEXT NOT NULL DEFAULT 'normal',
    stress_level INTEGER NULL,
    notes TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS meal_templates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    meal_type TEXT NOT NULL DEFAULT 'ogle',
    created_at TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS meal_template_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    template_id INTEGER NOT NULL REFERENCES meal_templates(id) ON DELETE CASCADE,
    food_id INTEGER NOT NULL REFERENCES foods(id) ON DELETE CASCADE,
    grams REAL NOT NULL DEFAULT 100.0,
    state TEXT NOT NULL DEFAULT 'raw'
);
CREATE INDEX IF NOT EXISTS idx_template_items_tid ON meal_template_items(template_id);

CREATE TABLE IF NOT EXISTS weight_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL UNIQUE,
    weight_kg REAL NOT NULL,
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_weight_logs_date ON weight_logs(date);

CREATE TABLE IF NOT EXISTS exercises (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    muscle_group TEXT NOT NULL,
    equipment TEXT NOT NULL DEFAULT 'Serbest Ağırlık',
    is_custom INTEGER NOT NULL DEFAULT 0,
    search_norm TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_exercises_search_norm ON exercises(search_norm);
CREATE INDEX IF NOT EXISTS idx_exercises_muscle ON exercises(muscle_group);

CREATE TABLE IF NOT EXISTS workouts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    start_time TEXT NOT NULL DEFAULT '17:30',
    title TEXT NOT NULL DEFAULT 'Antrenman',
    duration_min INTEGER NOT NULL DEFAULT 60,
    energy_score INTEGER NULL,
    sleep_hours REAL NULL,
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_workouts_date ON workouts(date);

CREATE TABLE IF NOT EXISTS workout_sets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    workout_id INTEGER NOT NULL REFERENCES workouts(id) ON DELETE CASCADE,
    exercise_id INTEGER NOT NULL REFERENCES exercises(id) ON DELETE CASCADE,
    exercise_name TEXT NOT NULL,
    set_number INTEGER NOT NULL DEFAULT 1,
    weight_kg REAL NOT NULL DEFAULT 0,
    reps INTEGER NOT NULL DEFAULT 0,
    rpe REAL NULL,
    is_warmup INTEGER NOT NULL DEFAULT 0,
    notes TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_workout_sets_wid ON workout_sets(workout_id);
CREATE INDEX IF NOT EXISTS idx_workout_sets_eid ON workout_sets(exercise_id);

CREATE TABLE IF NOT EXISTS cardio_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    workout_id INTEGER NOT NULL REFERENCES workouts(id) ON DELETE CASCADE,
    cardio_type TEXT NOT NULL DEFAULT 'Eğimli Yürüyüş',
    duration_min INTEGER NOT NULL DEFAULT 20,
    fasted INTEGER NOT NULL DEFAULT 0,
    distance_km REAL NULL,
    kcal_est REAL NULL,
    notes TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_cardio_logs_wid ON cardio_logs(workout_id);

CREATE TABLE IF NOT EXISTS coaches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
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
);

CREATE TABLE IF NOT EXISTS coach_stances (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    coach_id INTEGER NOT NULL REFERENCES coaches(id) ON DELETE CASCADE,
    topic TEXT NOT NULL,
    stance TEXT NOT NULL,
    summary TEXT NOT NULL,
    detail TEXT NOT NULL,
    UNIQUE(coach_id, topic)
);
CREATE INDEX IF NOT EXISTS idx_coach_stances_topic ON coach_stances(topic);

CREATE TABLE IF NOT EXISTS knowledge_docs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    slug TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    category TEXT NOT NULL,
    tags TEXT NOT NULL DEFAULT '',
    summary TEXT NOT NULL DEFAULT '',
    content TEXT NOT NULL,
    source_ref TEXT NOT NULL DEFAULT '',
    search_norm TEXT NOT NULL DEFAULT ''
);

CREATE VIRTUAL TABLE IF NOT EXISTS knowledge_fts USING fts5(
    title,
    category,
    tags,
    summary,
    content,
    search_norm,
    content='knowledge_docs',
    content_rowid='id',
    tokenize='unicode61 remove_diacritics 2'
);

CREATE TRIGGER IF NOT EXISTS knowledge_docs_ai AFTER INSERT ON knowledge_docs BEGIN
    INSERT INTO knowledge_fts(rowid, title, category, tags, summary, content, search_norm)
    VALUES (new.id, new.title, new.category, new.tags, new.summary, new.content, new.search_norm);
END;

CREATE TRIGGER IF NOT EXISTS knowledge_docs_ad AFTER DELETE ON knowledge_docs BEGIN
    INSERT INTO knowledge_fts(knowledge_fts, rowid, title, category, tags, summary, content, search_norm)
    VALUES ('delete', old.id, old.title, old.category, old.tags, old.summary, old.content, old.search_norm);
END;

CREATE TRIGGER IF NOT EXISTS knowledge_docs_au AFTER UPDATE ON knowledge_docs BEGIN
    INSERT INTO knowledge_fts(knowledge_fts, rowid, title, category, tags, summary, content, search_norm)
    VALUES ('delete', old.id, old.title, old.category, old.tags, old.summary, old.content, old.search_norm);
    INSERT INTO knowledge_fts(rowid, title, category, tags, summary, content, search_norm)
    VALUES (new.id, new.title, new.category, new.tags, new.summary, new.content, new.search_norm);
END;

CREATE TABLE IF NOT EXISTS chat_sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL DEFAULT 'Yeni Sohbet',
    created_at TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS chat_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id INTEGER NOT NULL REFERENCES chat_sessions(id) ON DELETE CASCADE,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    model_used TEXT NOT NULL DEFAULT '',
    rag_sources_json TEXT NOT NULL DEFAULT '[]',
    coach_refs_json TEXT NOT NULL DEFAULT '[]',
    web_sources_json TEXT NOT NULL DEFAULT '[]',
    memory_updates_json TEXT NOT NULL DEFAULT '[]',
    context_snapshot TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_chat_messages_sid ON chat_messages(session_id);

CREATE TABLE IF NOT EXISTS ai_memory (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    category TEXT NOT NULL DEFAULT 'genel',
    fact TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'auto',
    created_at TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS ai_settings (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    provider TEXT NOT NULL DEFAULT 'ollama',
    ollama_url TEXT NOT NULL DEFAULT 'http://127.0.0.1:11434',
    ollama_model TEXT NOT NULL DEFAULT 'qwen2.5:7b',
    api_base_url TEXT NOT NULL DEFAULT '',
    api_key TEXT NOT NULL DEFAULT '',
    api_model TEXT NOT NULL DEFAULT '',
    tone TEXT NOT NULL DEFAULT 'samimi',
    temperature REAL NOT NULL DEFAULT 0.65,
    enable_auto_web_search INTEGER NOT NULL DEFAULT 0,
    coach_persona_notes TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS lora_feedback (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    message_id INTEGER NOT NULL REFERENCES chat_messages(id) ON DELETE CASCADE,
    rating INTEGER NOT NULL,
    ideal_response TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT '',
    UNIQUE(message_id)
);
"""


def _connect() -> sqlite3.Connection:
    db_path = get_db_path()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), timeout=15.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.execute("PRAGMA busy_timeout=5000;")
    return conn


@contextmanager
def get_conn() -> Iterator[sqlite3.Connection]:
    conn = _connect()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    """Create schema, default rows, and run idempotent seeders."""
    with get_conn() as conn:
        conn.executescript(SCHEMA_SQL)

        now = now_iso()
        # Default profile row (id = 1)
        row = conn.execute("SELECT id FROM profile WHERE id = 1").fetchone()
        if row is None:
            conn.execute(
                """
                INSERT INTO profile (
                    id, name, age, gender, height_cm, current_weight_kg, target_weight_kg,
                    weekly_loss_target_kg, activity_level, training_days_per_week,
                    daily_step_goal, meal_pattern, supplements, allergies,
                    bmr, tdee, target_calories, target_protein_g, target_carbs_g,
                    target_fat_g, target_fiber_g, target_water_ml,
                    manual_macros, onboarding_completed, updated_at
                ) VALUES (
                    1, 'Mustafa', 22, 'male', 178.0, 82.0, 74.0,
                    0.6, 'moderate', 5,
                    10000, '3_ogun', 'Kreatin, Whey', '',
                    1828, 2760, 2100, 175, 215,
                    60, 30, 3500,
                    0, 0, ?
                )
                """,
                (now,),
            )

        # Default AI settings row (id = 1)
        ai_row = conn.execute("SELECT id FROM ai_settings WHERE id = 1").fetchone()
        if ai_row is None:
            conn.execute(
                """
                INSERT INTO ai_settings (
                    id, provider, ollama_url, ollama_model,
                    api_base_url, api_key, api_model,
                    tone, temperature, enable_auto_web_search,
                    coach_persona_notes, updated_at
                ) VALUES (
                    1, 'ollama', 'http://127.0.0.1:11434', 'qwen2.5:7b',
                    '', '', '',
                    'samimi', 0.65, 0,
                    '', ?
                )
                """,
                (now,),
            )

        # Run seeders lazily imported to avoid circular deps
        from app.seed_coaches import seed_coaches
        from app.seed_exercises import seed_exercises
        from app.seed_foods import seed_foods
        from app.seed_knowledge import seed_knowledge

        seed_foods(conn)
        seed_exercises(conn)
        seed_coaches(conn)
        seed_knowledge(conn)
