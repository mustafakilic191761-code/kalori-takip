"""Seed 64 detailed gym exercises searchable in both Turkish and English."""

from __future__ import annotations

import sqlite3

from app.utils import normalize_tr, now_iso

# (name, muscle_group, equipment, aliases_for_search)
SEED_EXERCISES: list[tuple[str, str, str, str]] = [
    # Göğüs (Chest)
    ("Bench Press (Barbell)", "Göğüs", "Barbell", "bench press gogus duz bench"),
    ("Incline Bench Press (Barbell)", "Göğüs", "Barbell", "incline ust gogus egimli bench"),
    ("Incline Dumbbell Press", "Göğüs", "Dumbbell", "incline db press ust gogus dambil"),
    ("Flat Dumbbell Press", "Göğüs", "Dumbbell", "dumbbell bench press duz gogus dambil"),
    ("Machine Chest Press", "Göğüs", "Makine", "chest press makine gogus"),
    ("Incline Smith Machine Press", "Göğüs", "Smith Machine", "smith ust gogus"),
    ("Cable Fly (High-to-Low)", "Göğüs", "Kablo", "cable crossover alt gogus fly"),
    ("Pec Deck / Machine Fly", "Göğüs", "Makine", "pec deck kelebek gogus fly"),
    ("Dumbbell Fly", "Göğüs", "Dumbbell", "dambil fly gogus acis"),
    ("Chest Dips (Weighted)", "Göğüs", "Vücut Ağırlığı", "dips paralel bar gogus"),
    ("Push-Up (Şınav)", "Göğüs", "Vücut Ağırlığı", "sinav pushup gogus"),

    # Sırt (Back)
    ("Pull-Up (Barfiks)", "Sırt", "Vücut Ağırlığı", "barfiks pullup kanat sirt"),
    ("Chin-Up (Ters Tutuş Barfiks)", "Sırt", "Vücut Ağırlığı", "chinup barfiks sirt biceps"),
    ("Lat Pulldown (Geniş Tutuş)", "Sırt", "Kablo", "lat pulldown kanat cekis makine"),
    ("Close-Grip / MAG Lat Pulldown", "Sırt", "Kablo", "dar tutus lat pulldown kanat"),
    ("Barbell Row (Bent-Over Row)", "Sırt", "Barbell", "barbell row egilerek cekis sirt"),
    ("Pendlay Row", "Sırt", "Barbell", "pendlay row patlayici sirt"),
    ("Seated Cable Row", "Sırt", "Kablo", "seated row oturarak kablo cekis sirt"),
    ("Single-Arm Dumbbell Row", "Sırt", "Dumbbell", "tek kol dambil row kanat sirt"),
    ("Chest-Supported T-Bar Row", "Sırt", "Makine", "tbar row destekli sirt makine"),
    ("Machine High Row", "Sırt", "Makine", "high row ust sirt makine"),
    ("Straight-Arm Lat Pulldown", "Sırt", "Kablo", "pullover kablo duz kol kanat"),
    ("Deadlift (Conventional)", "Sırt", "Barbell", "deadlift yerden kaldiris bel sirt bacak"),
    ("Rack Pull", "Sırt", "Barbell", "rack pull ust sirt trapez"),
    ("Back Extension (Hyperextension)", "Sırt", "Vücut Ağırlığı", "bel acma hyperextension alt bel"),
    ("Barbell / Dumbbell Shrug", "Sırt", "Dumbbell", "shrug trapez omuz silkme"),

    # Omuz (Shoulders)
    ("Overhead Press (OHP Barbell)", "Omuz", "Barbell", "ohp military press omuz bar"),
    ("Seated Dumbbell Shoulder Press", "Omuz", "Dumbbell", "omuz press dambil oturarak"),
    ("Machine Shoulder Press", "Omuz", "Makine", "shoulder press omuz makine"),
    ("Dumbbell Lateral Raise", "Omuz", "Dumbbell", "lateral raise yan omuz acis"),
    ("Cable Lateral Raise", "Omuz", "Kablo", "kablo yan omuz lateral raise"),
    ("Machine Lateral Raise", "Omuz", "Makine", "makine yan omuz"),
    ("Rear Delt Cable Fly / Reverse Pec Deck", "Omuz", "Makine", "arka omuz rear delt reverse fly"),
    ("Face Pull", "Omuz", "Kablo", "face pull arka omuz rotator"),
    ("Front Raise (Dumbbell / Plate)", "Omuz", "Dumbbell", "on omuz front raise"),
    ("Upright Row (Cable / EZ-Bar)", "Omuz", "Barbell", "upright row yan omuz trapez"),

    # Bacak (Legs)
    ("Back Squat (Barbell)", "Bacak", "Barbell", "squat cokme on bacak quad"),
    ("Front Squat", "Bacak", "Barbell", "front squat on bacak quad"),
    ("Hack Squat (Makine)", "Bacak", "Makine", "hack squat on bacak quad"),
    ("Smith Machine Squat", "Bacak", "Smith Machine", "smith squat bacak"),
    ("Leg Press", "Bacak", "Makine", "leg press bacak itis"),
    ("Bulgarian Split Squat", "Bacak", "Dumbbell", "bulgarian split squat tek bacak kalca"),
    ("Walking Lunge (Dumbbell)", "Bacak", "Dumbbell", "lunge yuruyus bacak kalca"),
    ("Leg Extension", "Bacak", "Makine", "leg extension on bacak izolasyon"),
    ("Romanian Deadlift (RDL Barbell)", "Bacak", "Barbell", "rdl romanian deadlift arka bacak hamstring kalca"),
    ("Dumbbell RDL", "Bacak", "Dumbbell", "dambil rdl arka bacak hamstring"),
    ("Lying Leg Curl", "Bacak", "Makine", "lying leg curl yatarak arka bacak hamstring"),
    ("Seated Leg Curl", "Bacak", "Makine", "seated leg curl oturarak arka bacak hamstring"),
    ("Hip Thrust (Barbell / Makine)", "Bacak", "Barbell", "hip thrust kalca glute"),
    ("Hip Adductor (İç Bacak)", "Bacak", "Makine", "ic bacak adductor"),
    ("Hip Abductor (Dış Bacak / Kalça)", "Bacak", "Makine", "dis bacak kalca abductor"),
    ("Standing Calf Raise", "Bacak", "Makine", "kalf baldır ayakta calf raise"),
    ("Seated Calf Raise", "Bacak", "Makine", "kalf oturarak baldır calf"),

    # Biceps (Ön Kol / Pazu)
    ("Barbell / EZ-Bar Biceps Curl", "Biceps", "Barbell", "biceps curl ez bar on kol pazu"),
    ("Incline Dumbbell Curl", "Biceps", "Dumbbell", "incline curl egimli pazu biceps"),
    ("Hammer Curl (Dumbbell)", "Biceps", "Dumbbell", "hammer curl cekic kol brachialis"),
    ("Preacher Curl (Scott / Makine)", "Biceps", "Makine", "preacher scott curl biceps"),
    ("Cable Biceps Curl (Bayesian)", "Biceps", "Kablo", "kablo biceps bayesian curl"),

    # Triceps (Arka Kol)
    ("Triceps Rope Pushdown", "Triceps", "Kablo", "triceps pushdown halat arka kol"),
    ("Triceps Straight-Bar Pushdown", "Triceps", "Kablo", "triceps bar pushdown arka kol"),
    ("Overhead Cable Triceps Extension", "Triceps", "Kablo", "overhead triceps uzun bas arka kol"),
    ("Skullcrusher (EZ-Bar Lying Extension)", "Triceps", "Barbell", "skullcrusher alna indiris arka kol"),
    ("Close-Grip Bench Press", "Triceps", "Barbell", "dar tutus bench triceps"),

    # Karın & Core
    ("Cable Crunch", "Karın & Core", "Kablo", "kablo mekik cable crunch karin"),
    ("Hanging Leg Raise", "Karın & Core", "Vücut Ağırlığı", "hanging leg raise asilarak bacak kaldirma karin"),
    ("Ab Wheel Rollout", "Karın & Core", "Vücut Ağırlığı", "ab wheel karin tekeri core"),
    ("Plank (Saniye = Tekrar)", "Karın & Core", "Vücut Ağırlığı", "plank core karin"),
]


def seed_exercises(conn: sqlite3.Connection) -> int:
    """Idempotently seed 65+ gym exercises."""
    existing_count = conn.execute("SELECT COUNT(*) FROM exercises WHERE is_custom = 0").fetchone()[0]
    if existing_count >= len(SEED_EXERCISES):
        return existing_count

    existing_names = {
        row["name"]
        for row in conn.execute("SELECT name FROM exercises WHERE is_custom = 0").fetchall()
    }
    now = now_iso()
    batch: list[tuple] = []
    for name, muscle_group, equipment, aliases in SEED_EXERCISES:
        if name in existing_names:
            continue
        search_norm = normalize_tr(f"{name} {muscle_group} {equipment} {aliases}")
        batch.append((name, muscle_group, equipment, search_norm, now))
    if batch:
        conn.executemany(
            """
            INSERT INTO exercises (name, muscle_group, equipment, is_custom, search_norm, created_at)
            VALUES (?, ?, ?, 0, ?, ?)
            """,
            batch,
        )
    return existing_count + len(batch)
