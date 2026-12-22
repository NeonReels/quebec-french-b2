import asyncio
import hashlib
import hmac
import json
import logging
import os
import random
import re
import secrets
import sqlite3
import unicodedata
from datetime import datetime
from io import BytesIO
from pathlib import Path

import pytz
import streamlit as st

try:
    from gtts import gTTS

    GTTS_AVAILABLE = True
except ImportError:
    GTTS_AVAILABLE = False

try:
    import edge_tts

    EDGE_TTS_AVAILABLE = True
except ImportError:
    edge_tts = None
    EDGE_TTS_AVAILABLE = False

try:
    from assets.question_engine import (
        build_session_quiz,
        generate_parametric_questions,
        load_question_bank,
    )

    QUESTION_ENGINE_AVAILABLE = True
except Exception:
    QUESTION_ENGINE_AVAILABLE = False

PLACEMENT_PASS_THRESHOLD_PERCENT = 70.0
# Passer à False pour réactiver les contrôles d’accès et l’authentification.
DEV_OPEN_ACCESS = True
DEV_DEMO_USERNAME = "__dev_open_access_demo__"

# =====================================================================
# 1. CONFIGURATION & STYLE CLASSIQUE SERIF (TEFAQ / TCF QUÉBEC)
# =====================================================================
st.set_page_config(
    page_title="TEFAQ / TCF Québec B2 — Préparation Complète",
    page_icon="🍁",
    layout="wide",
    initial_sidebar_state="expanded",
)

DB_PATH = "tefaq_quebec.db"
QUESTIONS_BANK_PATH = "assets/questions_bank.json"
QC_TZ = pytz.timezone("America/Toronto")

CUSTOM_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Lora:ital,wght@0,400;0,600;0,700;1,400&family=Playfair+Display:wght@600;700&display=swap');
html, body, [class*="css"] {
    font-family: 'Lora', Georgia, 'Times New Roman', serif !important;
    background-color: #FAF6EE;
    color: #1F1916;
}
h1, h2, h3, h4 {
    font-family: 'Playfair Display', Georgia, serif !important;
    color: #7F1D1D !important;
}
.question-card {
    background-color: #7F1D1D;
    color: #FAF6EE;
    padding: 24px 28px;
    border-radius: 12px;
    border: 2px solid #5C1313;
    box-shadow: 0 6px 18px rgba(127, 29, 29, 0.22);
    margin-bottom: 18px;
    font-size: 1.18rem;
    line-height: 1.65;
}
.question-meta {
    font-size: 0.85rem;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: #FDE68A;
    margin-bottom: 8px;
    font-weight: 600;
}
div[data-testid="stVerticalBlock"] div.stButton > button {
    background-color: #F7F1E5 !important;
    color: #1F1916 !important;
    border: 1.5px solid #D6C7B2 !important;
    border-radius: 10px !important;
    padding: 14px 18px !important;
    font-family: 'Lora', Georgia, serif !important;
    font-size: 1.05rem !important;
    text-align: left !important;
    transition: all 0.18s ease-in-out;
    box-shadow: 0 2px 5px rgba(0,0,0,0.04);
}
div[data-testid="stVerticalBlock"] div.stButton > button:hover {
    background-color: #EFE5D1 !important;
    border-color: #7F1D1D !important;
    color: #7F1D1D !important;
    transform: translateY(-1px);
}
section[data-testid="stSidebar"] {
    background-color: #F3EAD8 !important;
    border-right: 1.5px solid #DFD1B8;
}
.stat-box {
    background-color: #F7F1E5;
    border: 1.5px solid #D6C7B2;
    border-radius: 10px;
    padding: 12px 14px;
    margin-bottom: 10px;
    text-align: center;
}
.stat-value {
    font-size: 1.35rem;
    font-weight: 700;
    color: #7F1D1D;
}
.stat-label {
    font-size: 0.85rem;
    color: #574B41;
}
.explanation-box {
    background-color: #F7F1E5;
    border-left: 5px solid #D97706;
    padding: 14px 18px;
    border-radius: 8px;
    margin-top: 12px;
    color: #1F1916;
}
</style>
"""
st.markdown(CUSTOM_CSS, unsafe_allow_html=True)


# =====================================================================
# 2. BASE DE DONNÉES SQLITE (DELETE + FULL) & AUTO-GÉNÉRATION
# =====================================================================
def get_db_connection():
    conn = sqlite3.connect(DB_PATH, timeout=30.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=DELETE;")
    conn.execute("PRAGMA synchronous=FULL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


def ensure_adaptive_tables():
    conn = get_db_connection()
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS user_grammar_stats (
            user_id INTEGER NOT NULL,
            grammar_tag TEXT NOT NULL,
            streak_correct INTEGER DEFAULT 0,
            wrong_count INTEGER DEFAULT 0,
            right_count INTEGER DEFAULT 0,
            mastery_score REAL DEFAULT 0.0,
            PRIMARY KEY (user_id, grammar_tag)
        )
        """
    )
    conn.commit()
    conn.close()


def ensure_database_ready():
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            current_stage TEXT DEFAULT 'b1',
            b1_lesson INTEGER DEFAULT 1,
            b2_lesson INTEGER DEFAULT 1,
            b1_exam_passed INTEGER DEFAULT 0,
            b2_purchased INTEGER DEFAULT 0,
            syrup_liters REAL DEFAULT 2.50,
            leaves_count INTEGER DEFAULT 5,
            last_leaf_date TEXT,
            shield_active INTEGER DEFAULT 0,
            streak_days INTEGER DEFAULT 0,
            total_correct INTEGER DEFAULT 0,
            total_answered INTEGER DEFAULT 0,
            created_at TEXT
        )
        """
    )
    user_columns = {
        row["name"] for row in cur.execute("PRAGMA table_info(users)").fetchall()
    }
    if "recovery_code_hash" not in user_columns:
        cur.execute("ALTER TABLE users ADD COLUMN recovery_code_hash TEXT")
    if "b1_exam_passed" not in user_columns:
        cur.execute("ALTER TABLE users ADD COLUMN b1_exam_passed INTEGER DEFAULT 0")
    if "b2_purchased" not in user_columns:
        cur.execute("ALTER TABLE users ADD COLUMN b2_purchased INTEGER DEFAULT 0")
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS user_seen_questions (
            user_id INTEGER NOT NULL,
            question_id INTEGER NOT NULL,
            PRIMARY KEY (user_id, question_id)
        )
        """
    )
    conn.commit()
    tbl = cur.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='questions'"
    ).fetchone()
    q_count = cur.execute("SELECT COUNT(*) FROM questions").fetchone()[0] if tbl else 0
    conn.close()

    if not tbl or q_count == 0:
        try:
            import generate_db

            with st.spinner("Génération initiale de la banque de questions TEFAQ / TCF Québec..."):
                generate_db.main()
        except Exception as e:
            st.error(f"Impossible d'initialiser la base de questions via generate_db.py : {e}")

    ensure_adaptive_tables()


def hash_password(password: str) -> str:
    return hashlib.sha256(password.strip().encode("utf-8")).hexdigest()


def hash_recovery_code(recovery_code: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", recovery_code.strip().casefold().encode("utf-8"), salt, 200_000
    )
    return f"pbkdf2_sha256${salt.hex()}${digest.hex()}"


def verify_recovery_code(recovery_code: str, stored_hash: str | None) -> bool:
    if not stored_hash:
        return False
    try:
        algorithm, salt_hex, digest_hex = stored_hash.split("$")
        if algorithm != "pbkdf2_sha256":
            return False
        expected = bytes.fromhex(digest_hex)
        actual = hashlib.pbkdf2_hmac(
            "sha256",
            recovery_code.strip().casefold().encode("utf-8"),
            bytes.fromhex(salt_hex),
            200_000,
        )
        return hmac.compare_digest(actual, expected)
    except ValueError:
        return False


def _validate_recovery_code(recovery_code: str) -> bool:
    return len(recovery_code.strip()) >= 8


def get_quebec_today_str() -> str:
    return datetime.now(QC_TZ).strftime("%Y-%m-%d")


def refresh_daily_leaves(user_row: dict) -> dict:
    today_qc = get_quebec_today_str()
    if user_row.get("last_leaf_date") != today_qc:
        conn = get_db_connection()
        conn.execute(
            "UPDATE users SET leaves_count = 5, last_leaf_date = ? WHERE id = ?",
            (today_qc, user_row["id"]),
        )
        conn.commit()
        conn.close()
        user_row["leaves_count"] = 5
        user_row["last_leaf_date"] = today_qc
    return user_row


def sync_user_to_session(user_row):
    if user_row is None:
        return
    u = refresh_daily_leaves(dict(user_row))
    st.session_state["authenticated"] = True
    st.session_state["user_id"] = u["id"]
    st.session_state["user_data"] = u


def load_user_by_id(user_id: int):
    conn = get_db_connection()
    row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def can_access_b2(user: dict) -> bool:
    return user.get("b1_exam_passed") == 1 and user.get("b2_purchased") == 1


def b2_access_message(user: dict) -> str:
    missing = []
    if user.get("b1_exam_passed") != 1:
        missing.append("réussir l’examen final B1")
    if user.get("b2_purchased") != 1:
        missing.append("acheter l’accès B2")
    if not missing:
        return "L’accès B2 est autorisé."
    return f"L’accès B2 est verrouillé. Il faut {' et '.join(missing)}."


def register_user(
    username: str,
    password: str,
    current_stage: str = "b1",
    recovery_code: str = "",
):
    clean_user = username.strip().lower()
    if len(clean_user) < 3 or len(password.strip()) < 4:
        return False, "Le nom d'utilisateur (min. 3 caractères) et le mot de passe (min. 4 caractères) sont requis."
    if not _validate_recovery_code(recovery_code):
        return False, "Le code de récupération doit contenir au moins 8 caractères."
    if current_stage not in ("b1", "b2"):
        return False, (
            "Accès refusé : un test de classement valide "
            f"(≥ {PLACEMENT_PASS_THRESHOLD_PERCENT:g} %) est requis pour créer un compte."
        )
    if current_stage == "b2" and not DEV_OPEN_ACCESS:
        return False, b2_access_message(
            {"b1_exam_passed": 0, "b2_purchased": 0}
        )
    conn = get_db_connection()
    try:
        today_qc = get_quebec_today_str()
        pw_hash = hash_password(password)
        recovery_hash = hash_recovery_code(recovery_code)
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO users (
                username, password_hash, recovery_code_hash, current_stage,
                b1_lesson, b2_lesson, syrup_liters, leaves_count, last_leaf_date,
                shield_active, created_at
            ) VALUES (?, ?, ?, ?, 1, 1, 2.50, 5, ?, 0, ?)
            """,
            (
                clean_user,
                pw_hash,
                recovery_hash,
                current_stage,
                today_qc,
                datetime.now(QC_TZ).isoformat(),
            ),
        )
        conn.commit()
        new_id = cur.lastrowid
        row = conn.execute("SELECT * FROM users WHERE id = ?", (new_id,)).fetchone()
        conn.close()
        if row:
            sync_user_to_session(row)
            return True, "Compte créé avec succès ! Bienvenue dans votre espace d'entraînement."
        return False, "Erreur lors de la lecture du nouveau profil."
    except sqlite3.IntegrityError:
        conn.close()
        return False, "Ce nom d'utilisateur est déjà utilisé."
    except Exception as e:
        conn.close()
        return False, f"Erreur de base de données : {e}"


def ensure_demo_user() -> dict:
    username = DEV_DEMO_USERNAME
    conn = get_db_connection()
    row = conn.execute(
        "SELECT * FROM users WHERE username = ?",
        (username,),
    ).fetchone()
    if row:
        conn.close()
        return dict(row)

    today_qc = get_quebec_today_str()
    cursor = conn.execute(
        """
        INSERT INTO users (
            username, password_hash, current_stage, b1_lesson, b2_lesson,
            b1_exam_passed, b2_purchased, syrup_liters, leaves_count,
            last_leaf_date, shield_active, streak_days, total_correct,
            total_answered, created_at
        ) VALUES (?, ?, 'b1', 1, 1, 0, 0, 2.50, 5, ?, 0, 0, 0, 0, ?)
        """,
        (
            username,
            hash_password(secrets.token_urlsafe(32)),
            today_qc,
            datetime.now(QC_TZ).isoformat(),
        ),
    )
    conn.commit()
    row = conn.execute(
        "SELECT * FROM users WHERE id = ?",
        (cursor.lastrowid,),
    ).fetchone()
    conn.close()
    if not row:
        raise RuntimeError("Impossible de créer le compte de démonstration.")
    return dict(row)


def login_user(username: str, password: str):
    clean_user = username.strip().lower()
    pw_hash = hash_password(password)
    conn = get_db_connection()
    row = conn.execute(
        "SELECT * FROM users WHERE username = ? AND password_hash = ?",
        (clean_user, pw_hash),
    ).fetchone()
    conn.close()
    if row:
        sync_user_to_session(row)
        return True, "Connexion réussie."
    return False, "Nom d'utilisateur ou mot de passe incorrect."


def save_recovery_code(user_id: int, recovery_code: str):
    if not _validate_recovery_code(recovery_code):
        return False, "Le code de récupération doit contenir au moins 8 caractères."
    conn = get_db_connection()
    cur = conn.execute(
        "UPDATE users SET recovery_code_hash = ? WHERE id = ?",
        (hash_recovery_code(recovery_code), user_id),
    )
    conn.commit()
    conn.close()
    if cur.rowcount:
        return True, "Code de récupération enregistré."
    return False, "Profil introuvable."


def reset_password(username: str, recovery_code: str, new_password: str):
    clean_user = username.strip().lower()
    if len(new_password.strip()) < 4:
        return False, "Le mot de passe doit contenir au moins 4 caractères."
    conn = get_db_connection()
    row = conn.execute(
        "SELECT id, recovery_code_hash FROM users WHERE username = ?",
        (clean_user,),
    ).fetchone()
    if not row or not verify_recovery_code(recovery_code, row["recovery_code_hash"]):
        conn.close()
        return False, "Nom d'utilisateur ou code de récupération incorrect."
    conn.execute(
        "UPDATE users SET password_hash = ? WHERE id = ?",
        (hash_password(new_password), row["id"]),
    )
    conn.commit()
    conn.close()
    return True, "Mot de passe réinitialisé. Vous pouvez maintenant vous connecter."


def save_user_progress(user_data: dict):
    conn = get_db_connection()
    conn.execute(
        """
        UPDATE users
        SET current_stage = ?, b1_lesson = ?, b2_lesson = ?,
            b1_exam_passed = ?, b2_purchased = ?, syrup_liters = ?,
            leaves_count = ?, last_leaf_date = ?, shield_active = ?,
            streak_days = ?, total_correct = ?, total_answered = ?
        WHERE id = ?
        """,
        (
            user_data["current_stage"],
            user_data["b1_lesson"],
            user_data["b2_lesson"],
            int(user_data["b1_exam_passed"]),
            int(user_data["b2_purchased"]),
            round(float(user_data["syrup_liters"]), 2),
            int(user_data["leaves_count"]),
            user_data["last_leaf_date"],
            int(user_data["shield_active"]),
            int(user_data["streak_days"]),
            int(user_data["total_correct"]),
            int(user_data["total_answered"]),
            int(user_data["id"]),
        ),
    )
    conn.commit()
    conn.close()
    st.session_state["user_data"] = dict(user_data)


def update_grammar_mastery(user_id: int, grammar_tag: str, is_correct: bool):
    ensure_adaptive_tables()
    tag = grammar_tag or "GENERAL"
    conn = get_db_connection()
    row = conn.execute(
        "SELECT streak_correct, wrong_count, right_count, mastery_score "
        "FROM user_grammar_stats WHERE user_id = ? AND grammar_tag = ?",
        (user_id, tag),
    ).fetchone()
    if row:
        streak = row["streak_correct"] + 1 if is_correct else 0
        wrong = row["wrong_count"] + (0 if is_correct else 1)
        right = row["right_count"] + (1 if is_correct else 0)
        mastery = max(0.0, min(1.0, row["mastery_score"] + (0.18 if is_correct else -0.35)))
    else:
        streak = 1 if is_correct else 0
        wrong = 0 if is_correct else 1
        right = 1 if is_correct else 0
        mastery = 0.2 if is_correct else 0.0
    conn.execute(
        """
        INSERT INTO user_grammar_stats (user_id, grammar_tag, streak_correct, wrong_count, right_count, mastery_score)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(user_id, grammar_tag) DO UPDATE SET
            streak_correct = excluded.streak_correct,
            wrong_count = excluded.wrong_count,
            right_count = excluded.right_count,
            mastery_score = excluded.mastery_score
        """,
        (user_id, tag, streak, wrong, right, mastery),
    )
    conn.commit()
    conn.close()


for key, default_val in [
    ("authenticated", False),
    ("user_id", None),
    ("user_data", None),
    ("guest_placement_active", False),
    ("guest_placement_done", False),
    ("guest_placement_blocked", False),
    ("current_stage", "b1"),
    ("recommended_stage", "b1"),
    ("engine_seen_ids", []),
    ("engine_weak_topics", []),
]:
    if key not in st.session_state:
        st.session_state[key] = default_val

ensure_database_ready()

if st.session_state["authenticated"] and st.session_state["user_id"] and not st.session_state["user_data"]:
    reloaded = load_user_by_id(st.session_state["user_id"])
    if reloaded:
        sync_user_to_session(reloaded)


# =====================================================================
# 3. BOUTEILLE DE SIROP D'ÉRABLE SVG & AUDIO CANADIEN ISOLÉ (gTTS tld="ca")
# =====================================================================
def render_syrup_bottle_svg(liters: float, max_liters: float = 5.0) -> str:
    pct = max(0.0, min(1.0, liters / max_liters))
    liquid_height = int(125 * pct)
    liquid_y = 175 - liquid_height
    return f"""
    <div style="text-align:center; padding: 6px 0;">
      <svg width="120" height="195" viewBox="0 0 120 195" xmlns="http://www.w3.org/2000/svg">
        <rect x="46" y="8" width="28" height="14" rx="3" fill="#7F1D1D"/>
        <rect x="49" y="22" width="22" height="24" fill="#F7F1E5" stroke="#5C4033" stroke-width="2.5"/>
        <path d="M 71 28 C 92 28, 92 54, 73 54" fill="none" stroke="#5C4033" stroke-width="4"/>
        <path d="M 49 46 L 24 68 L 24 172 Q 24 182 34 182 L 86 182 Q 96 182 96 172 L 96 68 L 71 46 Z" fill="#FAF6EE" stroke="#5C4033" stroke-width="2.5"/>
        <clipPath id="bottleClip">
          <path d="M 49 48 L 26 69 L 26 171 Q 26 180 35 180 L 85 180 Q 94 180 94 171 L 94 69 L 71 48 Z"/>
        </clipPath>
        <rect x="20" y="{liquid_y}" width="80" height="{liquid_height + 10}" fill="#D97706" opacity="0.88" clip-path="url(#bottleClip)"/>
        <rect x="35" y="92" width="50" height="52" rx="6" fill="#F7F1E5" stroke="#7F1D1D" stroke-width="1.5"/>
        <text x="60" y="114" font-size="16" text-anchor="middle">🍁</text>
        <text x="60" y="133" font-family="Georgia, serif" font-size="11" font-weight="bold" fill="#7F1D1D" text-anchor="middle">{liters:.2f} L</text>
      </svg>
    </div>
    """


@st.cache_data(show_spinner=False, max_entries=1000)
def generate_french_audio(text: str) -> bytes:
    if not GTTS_AVAILABLE or not text.strip():
        return b""
    try:
        clean_text = text.replace("___", " ... ")
        tts = gTTS(text=clean_text, lang="fr", tld="ca", slow=False)
        audio = BytesIO()
        tts.write_to_fp(audio)
        return audio.getvalue()
    except Exception:
        logging.exception("French audio generation failed")
        return b""


def render_audio_player(text: str, question_key: str):
    audio = generate_french_audio(text)
    if audio:
        st.audio(audio, format="audio/mpeg")
    else:
        st.caption(f"🔊 Audio indisponible pour cette question ({question_key}).")


@st.cache_data(show_spinner=False, max_entries=100)
def generate_french_dialogue_audio(turns: tuple[tuple[str, str], ...]) -> bytes:
    if not EDGE_TTS_AVAILABLE or not turns:
        return b""

    voices = {
        "masculin": "fr-CA-AntoineNeural",
        "féminin": "fr-CA-SylvieNeural",
    }

    async def synthesize_dialogue() -> bytes:
        audio_parts = []
        for gender, text in turns:
            voice = voices.get(gender)
            if not voice:
                raise ValueError(f"Genre de voix non reconnu : {gender}")
            communicator = edge_tts.Communicate(text=text, voice=voice)
            async for chunk in communicator.stream():
                if chunk.get("type") == "audio":
                    audio_parts.append(chunk["data"])
        return b"".join(audio_parts)

    try:
        return asyncio.run(synthesize_dialogue())
    except Exception:
        logging.exception("French dialogue audio generation failed")
        return b""


def render_dialogue_audio_player(dialogue: list[dict], question_key: str):
    turns = tuple((turn["gender"], turn["text"]) for turn in dialogue)
    if not EDGE_TTS_AVAILABLE:
        st.caption(
            f"Audio à deux voix indisponible : la synthèse vocale n’est pas installée ({question_key})."
        )
        return
    audio = generate_french_dialogue_audio(turns)
    if audio:
        st.audio(audio, format="audio/mpeg")
    else:
        st.caption(f"Audio à deux voix indisponible ({question_key}).")


def load_b1_lessons() -> list[dict]:
    lessons_directory = Path(__file__).parent / "lessons"
    lessons = []
    required_keys = {
        "id",
        "level",
        "title",
        "vocabulary",
        "grammar",
        "listening",
        "quiz",
        "writing_task",
    }

    for lesson_path in sorted(lessons_directory.glob("*.json")):
        try:
            lesson = json.loads(lesson_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            logging.exception("Impossible de lire la leçon %s", lesson_path)
            raise
        if not isinstance(lesson, dict) or lesson.get("level") != "B1":
            continue
        if not required_keys.issubset(lesson):
            raise ValueError(f"Structure incomplète dans la leçon {lesson_path.name}.")
        for section in ("vocabulary", "grammar", "listening", "quiz"):
            if not isinstance(lesson[section], list):
                raise ValueError(
                    f"La section {section} de {lesson_path.name} doit être une liste."
                )
        if not isinstance(lesson["writing_task"], dict):
            raise ValueError(
                f"La tâche écrite de {lesson_path.name} doit être un objet."
            )
        if any(not isinstance(item, dict) for item in lesson["listening"]):
            raise ValueError(
                f"Contenu invalide dans la section listening de {lesson_path.name}."
            )

        listening_by_id = {item.get("id"): item for item in lesson["listening"]}
        sections = (
            ("vocabulary", lesson["vocabulary"]),
            ("grammar", lesson["grammar"]),
            ("listening", lesson["listening"]),
            ("quiz", lesson["quiz"]),
            ("writing_task", [lesson["writing_task"]]),
        )
        for section_name, section_items in sections:
            for item in section_items:
                if not isinstance(item, dict):
                    raise ValueError(
                        f"Contenu invalide dans {section_name} de {lesson_path.name}."
                    )
                mode = item.get("media_mode")
                if mode == "text_only":
                    if item.get("audio_enabled") is not False:
                        raise ValueError(
                            f"Le contenu textuel de {lesson_path.name} ne peut pas activer l’audio."
                        )
                    if section_name == "quiz" and "audio_ref" in item:
                        raise ValueError(
                            f"La question {item.get('id')} de {lesson_path.name} ne peut pas référencer un audio."
                        )
                elif mode == "audio_only":
                    if (
                        item.get("audio_enabled") is not True
                        or item.get("show_transcript_before_answer") is not False
                    ):
                        raise ValueError(
                            f"Les réglages audio de {lesson_path.name} ne respectent pas la confidentialité de la transcription."
                        )
                    if section_name == "listening":
                        if "dialogue" in item:
                            dialogue = item["dialogue"]
                            if (
                                not isinstance(dialogue, list)
                                or len(dialogue) < 2
                                or any(
                                    not isinstance(turn, dict)
                                    or turn.get("gender") not in {"masculin", "féminin"}
                                    or not turn.get("text")
                                    for turn in dialogue
                                )
                                or len({turn["gender"] for turn in dialogue}) < 2
                                or any(
                                    dialogue[index]["gender"]
                                    == dialogue[index - 1]["gender"]
                                    for index in range(1, len(dialogue))
                                )
                            ):
                                raise ValueError(
                                    f"Le dialogue de {lesson_path.name} doit contenir au moins deux voix de genres distincts."
                                )
                        elif not item.get("audio_text"):
                            raise ValueError(
                                f"Le bloc audio {item.get('id')} de {lesson_path.name} est vide."
                            )
                    if section_name == "quiz":
                        audio_item = listening_by_id.get(item.get("audio_ref"))
                        if (
                            not audio_item
                            or audio_item.get("media_mode") != "audio_only"
                            or audio_item.get("audio_enabled") is not True
                            or not (
                                audio_item.get("audio_text")
                                or audio_item.get("dialogue")
                            )
                        ):
                            raise ValueError(
                                f"La question {item.get('id')} de {lesson_path.name} référence un audio introuvable."
                            )
                else:
                    raise ValueError(
                        f"Mode média non reconnu dans la leçon {lesson_path.name}."
                    )
        lessons.append(lesson)

    return lessons


# =====================================================================
# 5. SÉLECTION ADAPTATIVE (SQLITE + ENGINE / JSON / PARAMÉTRIQUE)
# =====================================================================
def _normalize_engine_item(item: dict) -> dict:
    opts = list(item.get("options") or [])
    ans_idx = int(item.get("answer_index", 0))
    correct_opt = opts[ans_idx] if 0 <= ans_idx < len(opts) else (opts[0] if opts else "")
    padded = (opts + ["", "", "", ""])[:4]
    return {
        "id": item.get("id", 0),
        "level": item.get("level", "A2"),
        "category": item.get("topic", "GENERAL"),
        "question_text": item.get("question", ""),
        "audio_text": item.get("question", ""),
        "option_a": padded[0],
        "option_b": padded[1],
        "option_c": padded[2],
        "option_d": padded[3],
        "correct_option": correct_opt,
        "explanation": item.get("explanation", ""),
    }


QUESTION_DIFFICULTY_ORDER = {
    "B1": {
        "cause évidente": 0,
        "conséquence": 1,
        "but": 2,
        "opposition": 3,
        "subjonctif / concession": 4,
    },
    "B2": {
        "articulateurs logiques": 0,
        "addition formelle": 1,
        "pronoms & locutions": 2,
        "pronoms relatifs b2": 3,
        "discours rapporté": 4,
        "subjonctif & nuances b2": 5,
        "concession soutenue": 6,
    },
}


def order_questions_by_difficulty(questions: list[dict], level: str):
    category_order = QUESTION_DIFFICULTY_ORDER.get(level, {})
    if not category_order:
        return questions
    return sorted(
        questions,
        key=lambda question: (
            category_order.get((question.get("category") or "").casefold(), len(category_order)),
            question.get("id", 0),
        ),
    )


def fetch_session_questions(user_id: int | None, level_filter: str, count: int = 20):
    if not os.path.exists(DB_PATH):
        return []
    conn = get_db_connection()
    cur = conn.cursor()
    tbl = cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='questions'").fetchone()
    if not tbl:
        conn.close()
        return []

    def normalize_question_text(text: str):
        return " ".join(
            "".join(char for char in text.casefold() if char.isalnum() or char.isspace()).split()
        )

    if user_id is not None:
        ensure_adaptive_tables()
        stats_rows = cur.execute(
            "SELECT grammar_tag, streak_correct, wrong_count, mastery_score "
            "FROM user_grammar_stats WHERE user_id = ?",
            (user_id,),
        ).fetchall()
        stats_map = {r["grammar_tag"]: dict(r) for r in stats_rows}
        seen_ids = {
            r["question_id"]
            for r in cur.execute("SELECT question_id FROM user_seen_questions WHERE user_id = ?", (user_id,)).fetchall()
        }
        rows = cur.execute(
            "SELECT * FROM questions WHERE level = ? ORDER BY RANDOM() LIMIT ?",
            (level_filter, max(count * 35, 600)),
        ).fetchall()
        conn.close()

        weighted = []
        for r in rows:
            q = dict(r)
            tag = q.get("category") or "GENERAL"
            st_row = stats_map.get(tag, {"streak_correct": 0, "wrong_count": 0, "mastery_score": 0.0})
            weight = 1.0 + (st_row["wrong_count"] * 2.2)
            if q["id"] not in seen_ids:
                weight += 1.5
            if st_row["streak_correct"] >= 5:
                weight *= 0.12
            elif st_row["streak_correct"] >= 3:
                weight *= 0.25
            weight *= max(0.15, 1.15 - st_row["mastery_score"])
            weighted.append((weight, q))

        selected, used_templates, used_ids, used_question_texts = [], set(), set(), set()
        while len(selected) < count and weighted:
            candidates = [
                (w, q)
                for (w, q) in weighted
                if q["id"] not in used_ids
                and (q.get("template_id") or f"q_{q['id']}") not in used_templates
                and normalize_question_text(q.get("question_text") or "") not in used_question_texts
            ]
            if not candidates:
                candidates = [
                    (w, q)
                    for (w, q) in weighted
                    if q["id"] not in used_ids
                    and normalize_question_text(q.get("question_text") or "") not in used_question_texts
                ]
            if not candidates:
                candidates = [(w, q) for (w, q) in weighted if q["id"] not in used_ids]
            if not candidates:
                break
            total_w = sum(w for w, _ in candidates)
            pick = random.uniform(0, total_w if total_w > 0 else len(candidates))
            acc = 0.0
            chosen = candidates[-1][1]
            for w, q in candidates:
                acc += w if total_w > 0 else 1.0
                if acc >= pick:
                    chosen = q
                    break
            selected.append(chosen)
            used_ids.add(chosen["id"])
            used_templates.add(chosen.get("template_id") or f"q_{chosen['id']}")
            used_question_texts.add(normalize_question_text(chosen.get("question_text") or ""))
        return order_questions_by_difficulty(selected, level_filter)

    rows = cur.execute(
        "SELECT * FROM questions WHERE level = ? ORDER BY RANDOM() LIMIT ?",
        (level_filter, max(count * 25, 400)),
    ).fetchall()
    conn.close()
    selected, used_templates, used_ids, used_question_texts = [], set(), set(), set()
    for r in rows:
        item = dict(r)
        tpl = item.get("template_id") or f"q_{item['id']}"
        normalized_text = normalize_question_text(item.get("question_text") or "")
        if (
            tpl not in used_templates
            and item["id"] not in used_ids
            and normalized_text not in used_question_texts
        ):
            used_templates.add(tpl)
            used_ids.add(item["id"])
            used_question_texts.add(normalized_text)
            selected.append(item)
            if len(selected) == count:
                break
    return order_questions_by_difficulty(selected, level_filter)


def fetch_placement_40_questions():
    def normalize_question_text(text: str):
        return " ".join(
            "".join(char for char in text.casefold() if char.isalnum() or char.isspace()).split()
        )

    part_a2_b1 = fetch_session_questions(None, "A2_B1_ENTRY", count=30)
    if len(part_a2_b1) < 30:
        part_a2_b1 += fetch_session_questions(None, "B1", count=30 - len(part_a2_b1))
    part_b1_b2 = fetch_session_questions(None, "B1_B2_ENTRY", count=10)
    if len(part_b1_b2) < 10:
        part_b1_b2 += fetch_session_questions(None, "B2", count=10 - len(part_b1_b2))

    combined, seen_tpl, seen_ids, seen_questions = [], set(), set(), set()
    for q in part_a2_b1 + part_b1_b2:
        tpl = q.get("template_id") or f"q_{q['id']}"
        normalized_text = normalize_question_text(q.get("question_text") or "")
        if tpl not in seen_tpl and q["id"] not in seen_ids and normalized_text not in seen_questions:
            seen_tpl.add(tpl)
            seen_ids.add(q["id"])
            seen_questions.add(normalized_text)
            combined.append(q)

    if len(combined) < 40:
        placement_path = os.path.join(os.path.dirname(__file__), "data.json")
        if os.path.exists(placement_path):
            with open(placement_path, encoding="utf-8") as placement_file:
                placement_data = json.load(placement_file).get("placement_test", [])
            for index, item in enumerate(placement_data):
                normalized_text = (
                    normalize_question_text(item["question"])
                    if isinstance(item, dict) and isinstance(item.get("question"), str)
                    else ""
                )
                if (
                    len(combined) >= 40
                    or not isinstance(item, dict)
                    or not isinstance(item.get("question"), str)
                    or not isinstance(item.get("options"), list)
                    or len(item["options"]) < 2
                    or item.get("answer") not in item["options"]
                    or normalized_text in seen_questions
                ):
                    continue
                options = list(item["options"])
                random.shuffle(options)
                position = len(combined)
                if position < 20:
                    level, category = "A2", "Vocabulaire et grammaire de base"
                elif position < 35:
                    level, category = "B1", "Grammaire et compréhension intermédiaires"
                else:
                    level, category = "B2", "Grammaire avancée"
                combined.append(
                    {
                        "id": -(index + 1),
                        "level": level,
                        "category": category,
                        "question_text": item["question"],
                        "audio_text": item["question"],
                        "option_a": options[0],
                        "option_b": options[1],
                        "option_c": options[2] if len(options) > 2 else "",
                        "option_d": options[3] if len(options) > 3 else "",
                        "correct_option": item["answer"],
                        "explanation": item.get("explanation", ""),
                    }
                )
                seen_questions.add(normalized_text)

    if len(combined) < 40 and QUESTION_ENGINE_AVAILABLE:
        missing = 40 - len(combined)
        bank = load_question_bank(QUESTIONS_BANK_PATH)
        seed = random.randint(1, 10_000_000)
        engine_items = build_session_quiz(
            bank=bank,
            seen_ids=st.session_state.get("engine_seen_ids", []),
            weak_topics=st.session_state.get("engine_weak_topics", []),
            n_a2=max(1, int(missing * 0.75)),
            n_b1=max(0, missing - max(1, int(missing * 0.75))),
            seed=seed,
        )
        if not engine_items:
            engine_items = generate_parametric_questions(
                count_a2=max(1, int(missing * 0.75)),
                count_b1=max(0, missing - max(1, int(missing * 0.75))),
                seed=seed,
            )
        for item in engine_items[:missing]:
            normalized = _normalize_engine_item(item)
            normalized_text = normalize_question_text(normalized.get("question_text") or "")
            if normalized_text not in seen_questions:
                combined.append(normalized)
                seen_questions.add(normalized_text)

    return combined[:40]


def mark_question_seen(user_id: int, question_id: int):
    conn = get_db_connection()
    conn.execute(
        "INSERT OR IGNORE INTO user_seen_questions (user_id, question_id) VALUES (?, ?)",
        (user_id, question_id),
    )
    conn.commit()
    conn.close()


# =====================================================================
# 6. TEST DE PLACEMENT D'ENTRÉE (40 QUESTIONS AVANT INSCRIPTION) & AUTH
# =====================================================================
def render_guest_placement_test():
    st.markdown(
        "<h2 style='text-align:center;'>📝 Test de classement initial (40 questions progressives : A2 à B2)</h2>",
        unsafe_allow_html=True,
    )
    if "guest_questions" not in st.session_state or not st.session_state["guest_questions"]:
        st.session_state["guest_questions"] = fetch_placement_40_questions()
        st.session_state["guest_index"] = 0
        st.session_state["guest_score"] = 0
        st.session_state["guest_answered"] = False
        st.session_state["guest_selected_opt"] = None

    q_list = st.session_state["guest_questions"]
    if not q_list:
        st.error("Aucune question disponible. Vérifiez que `generate_db.py` ou `assets/questions_bank.json` est présent.")
        if st.button("Retour à l'accueil"):
            st.session_state["guest_placement_active"] = False
            st.rerun()
        return

    idx = st.session_state["guest_index"]
    if idx >= len(q_list):
        total_q = len(q_list)
        score = st.session_state["guest_score"]
        pct = (score / total_q) * 100 if total_q else 0
        if pct < PLACEMENT_PASS_THRESHOLD_PERCENT and not DEV_OPEN_ACCESS:
            st.session_state["guest_placement_blocked"] = True
            st.session_state["guest_placement_done"] = False
            st.session_state["guest_placement_active"] = False
            st.error(
                f"⛔ Score : {score}/{total_q} ({pct:.1f}%). "
                f"Accès bloqué (< {PLACEMENT_PASS_THRESHOLD_PERCENT:g} %)."
            )
            return
        current_stage = "b1"
        st.session_state["guest_placement_blocked"] = False
        st.session_state["current_stage"] = current_stage
        st.session_state["recommended_stage"] = current_stage
        st.session_state["placement_stage_selection"] = current_stage
        st.session_state["guest_placement_done"] = True
        st.session_state["guest_placement_active"] = False
        st.success(
            f"🎉 Score : {score}/{total_q} ({pct:.1f}%) — Parcours B1 débloqué."
        )
        if st.button("Aller à la création de compte ➡️", use_container_width=True):
            st.rerun()
        return

    curr_q = q_list[idx]
    st.progress((idx + 1) / len(q_list), text=f"Question {idx + 1} sur {len(q_list)}")
    st.markdown(
        f"<div class='question-card'><div class='question-meta'>{curr_q.get('level', 'A2_B1_ENTRY')}</div>{curr_q['question_text']}</div>",
        unsafe_allow_html=True,
    )
    render_audio_player(curr_q.get("audio_text") or curr_q["question_text"], f"guest_{idx}")

    for letter, opt_text in [
        ("A", curr_q["option_a"]),
        ("B", curr_q["option_b"]),
        ("C", curr_q["option_c"]),
        ("D", curr_q["option_d"]),
    ]:
        if not opt_text:
            continue
        if st.button(
            f"{letter}. {opt_text}",
            key=f"g_opt_{idx}_{letter}",
            use_container_width=True,
            disabled=st.session_state.get("guest_answered", False),
        ):
            st.session_state["guest_answered"] = True
            st.session_state["guest_selected_opt"] = opt_text
            is_correct = opt_text == curr_q["correct_option"]
            if is_correct:
                st.session_state["guest_score"] += 1
            else:
                topic = curr_q.get("category") or "GENERAL"
                if topic not in st.session_state["engine_weak_topics"]:
                    st.session_state["engine_weak_topics"].append(topic)
            qid = curr_q.get("id")
            if qid is not None and qid not in st.session_state["engine_seen_ids"]:
                st.session_state["engine_seen_ids"].append(qid)
            st.rerun()

    if st.session_state.get("guest_answered"):
        selected = st.session_state.get("guest_selected_opt")
        correct = curr_q["correct_option"]
        if selected == correct:
            st.success(f"✅ Bonne réponse : **{correct}**")
        else:
            st.error(f"❌ Mauvaise réponse ({selected}). Attendu : **{correct}**")
        if curr_q.get("explanation"):
            with st.expander("Explication", expanded=True):
                st.write(curr_q["explanation"])
        if st.button("Question suivante ➡️", use_container_width=True):
            st.session_state["guest_index"] += 1
            st.session_state["guest_answered"] = False
            st.session_state["guest_selected_opt"] = None
            st.rerun()


def render_auth_screen():
    if DEV_OPEN_ACCESS:
        st.info("Mode développement : accès direct au compte de démonstration.")
        return

    if st.session_state.get("guest_placement_active"):
        render_guest_placement_test()
        return

    st.markdown("<h1 style='text-align:center;'>🍁 TEFAQ / TCF Québec — Préparation B2</h1>", unsafe_allow_html=True)
    st.info(
        "Bonjour ! Commencez par le test de classement. Une réussite (au moins 70 %) ouvre le parcours B1. L’accès au niveau B2 reste verrouillé jusqu’à la réussite de l’examen final B1 et l’achat de l’accès B2. Les exercices visent à vous préparer à l’examen officiel — notamment au TCF Canada ou au TEF Canada, selon votre objectif."
    )
    st.info(
        f"Il faut obtenir au moins **{PLACEMENT_PASS_THRESHOLD_PERCENT:g} %** "
        "au test de 40 questions pour commencer les leçons B1."
    )
    st.divider()

    if st.session_state.get("guest_placement_blocked"):
        st.error(
            f"⛔ Accès bloqué : score < {PLACEMENT_PASS_THRESHOLD_PERCENT:g} % au test A2/B1."
        )
        if st.button("🔄 Repasser le test de classement (40 questions)", use_container_width=True):
            st.session_state["guest_questions"] = []
            st.session_state["guest_placement_blocked"] = False
            st.session_state["guest_placement_active"] = True
            st.rerun()
    elif st.session_state.get("guest_placement_done"):
        if st.session_state.get("placement_stage_selection") != "b1":
            st.session_state["placement_stage_selection"] = "b1"
        st.radio(
            "Mode disponible",
            options=("b1",),
            format_func=lambda _stage: "B1 — Leçons guidées",
            key="placement_stage_selection",
            horizontal=True,
        )
        st.button(
            "B2 — Examen complet 🔒",
            disabled=True,
            use_container_width=True,
        )
        st.warning(
            b2_access_message(
                {"b1_exam_passed": 0, "b2_purchased": 0}
            )
        )
    else:
        if st.button("🎯 Passer le test de classement gratuit (40 questions)", use_container_width=True):
            st.session_state["guest_placement_active"] = True
            st.session_state["guest_questions"] = []
            st.rerun()

    tab_login, tab_reset, tab_reg = st.tabs(
        ["🔑 Connexion", "🔄 Mot de passe oublié / Réinitialiser", "📝 Inscription"]
    )
    with tab_login:
        with st.form("login_form"):
            u_login = st.text_input("Nom d'utilisateur")
            p_login = st.text_input("Mot de passe", type="password")
            if st.form_submit_button("Se connecter", use_container_width=True):
                ok, msg = login_user(u_login, p_login)
                if ok:
                    st.rerun()
                else:
                    st.error(msg)
    with tab_reset:
        with st.form("password_reset_form"):
            u_reset = st.text_input("Nom d'utilisateur")
            recovery_code = st.text_input("Code de récupération", type="password")
            p_reset = st.text_input("Nouveau mot de passe", type="password")
            p_reset_confirm = st.text_input("Confirmer le mot de passe", type="password")
            if st.form_submit_button("Réinitialiser le mot de passe", use_container_width=True):
                if p_reset != p_reset_confirm:
                    st.error("Les mots de passe ne correspondent pas.")
                else:
                    ok, msg = reset_password(u_reset, recovery_code, p_reset)
                    if ok:
                        st.success(msg)
                    else:
                        st.error(msg)
    with tab_reg:
        if not st.session_state.get("guest_placement_done"):
            st.warning(
                f"Réussissez d'abord le test de classement "
                f"(≥ {PLACEMENT_PASS_THRESHOLD_PERCENT:g} %) pour créer un compte."
            )
        else:
            stage_to_assign = "b1"
            with st.form("register_form"):
                u_reg = st.text_input("Nom d'utilisateur")
                p_reg = st.text_input("Mot de passe", type="password")
                recovery_reg = st.text_input(
                    "Code de récupération (à conserver)", type="password"
                )
                if st.form_submit_button("Créer mon compte", use_container_width=True):
                    ok, msg = register_user(
                        u_reg,
                        p_reg,
                        current_stage=stage_to_assign,
                        recovery_code=recovery_reg,
                    )
                    if ok:
                        st.rerun()
                    else:
                        st.error(msg)


# =====================================================================
# 7. INTERFACE PRINCIPALE D'ENTRAÎNEMENT
# =====================================================================
def reset_guided_lesson_state():
    for key in (
        "guided_lesson_id",
        "guided_question_index",
        "guided_score",
        "guided_answered",
        "guided_selected_option",
        "guided_result_recorded",
        "guided_result_passed",
    ):
        st.session_state.pop(key, None)


WRITING_SPELLING_FIXES = {
    "accreditation": "accréditation",
    "accreditations": "accréditations",
    "apres": "après",
    "competence": "compétence",
    "competences": "compétences",
    "deja": "déjà",
    "delai": "délai",
    "demarche": "démarche",
    "demarches": "démarches",
    "diplome": "diplôme",
    "diplomes": "diplômes",
    "equipe": "équipe",
    "experience": "expérience",
    "experiences": "expériences",
    "etude": "étude",
    "etudes": "études",
    "metier": "métier",
    "metiers": "métiers",
    "preavis": "préavis",
    "proprietaire": "propriétaire",
    "quebec": "Québec",
    "regle": "règle",
    "regles": "règles",
    "reussir": "réussir",
    "reussite": "réussite",
    "specialite": "spécialité",
    "verifie": "vérifie",
    "verifient": "vérifient",
    "verifier": "vérifier",
    "verifies": "vérifies",
    "verifiez": "vérifiez",
    "verifions": "vérifions",
}

WRITING_GRAMMAR_FORMS = {
    "subjonctif_present_verifier": (
        "vérifie",
        "vérifies",
        "vérifiions",
        "vérifiiez",
        "vérifient",
    ),
    "conditionnel_present_postuler": (
        "postulerais",
        "postulerait",
        "postulerions",
        "postuleriez",
        "postuleraient",
    ),
}


def _normalize_french_word(word: str) -> str:
    decomposed = unicodedata.normalize("NFD", word.casefold())
    return "".join(char for char in decomposed if unicodedata.category(char) != "Mn")


def analyze_guided_writing(response: str, lesson: dict) -> dict:
    words = re.findall(r"[^\W\d_]+", response, flags=re.UNICODE)
    normalized_words = {_normalize_french_word(word) for word in words}
    vocabulary_hits = []
    for item in lesson["vocabulary"]:
        normalized_term = _normalize_french_word(item["word"])
        variants = {normalized_term, f"{normalized_term}s"}
        if normalized_term == "bail":
            variants.add("baux")
        if normalized_term == "cv":
            variants.add("cvs")
        if normalized_words.intersection(variants):
            vocabulary_hits.append(item["word"])

    grammar_id = lesson["grammar"][0]["id"] if lesson["grammar"] else ""
    grammar_forms = WRITING_GRAMMAR_FORMS.get(grammar_id, ())
    normalized_forms = {_normalize_french_word(form) for form in grammar_forms}
    grammar_present = bool(normalized_words.intersection(normalized_forms))

    spelling_errors = []
    seen_errors = set()
    for word in words:
        normalized_word = word.casefold()
        correction = WRITING_SPELLING_FIXES.get(normalized_word)
        if correction and normalized_word not in seen_errors:
            spelling_errors.append((word, correction))
            seen_errors.add(normalized_word)

    sentence_count = len(re.findall(r"[.!?]+", response))
    if words and sentence_count == 0:
        sentence_count = 1
    return {
        "idea_present": len(normalized_words) >= 3 and bool(vocabulary_hits),
        "vocabulary_hits": vocabulary_hits,
        "grammar_present": grammar_present,
        "spelling_errors": spelling_errors,
        "sentence_count": sentence_count,
    }


def render_guided_writing_task(lesson: dict):
    lesson_id = lesson["id"]
    response_key = f"guided_writing_{lesson_id}"
    st.subheader("Tâche écrite")
    st.write(lesson["writing_task"]["instruction"])
    response = st.text_area(
        "Votre texte",
        key=response_key,
        height=120,
    )
    if st.button("Vérifier ma réponse", key=f"check_writing_{lesson_id}"):
        st.session_state[f"writing_feedback_{lesson_id}"] = {
            "response": response,
            "details": analyze_guided_writing(response, lesson),
        }

    feedback = st.session_state.get(f"writing_feedback_{lesson_id}")
    if not feedback:
        return
    if feedback["response"] != response:
        st.caption("Votre texte a changé. Vérifiez-le de nouveau pour actualiser le retour.")
        return

    details = feedback["details"]
    st.markdown("#### Retour structuré")
    if details["idea_present"]:
        st.success(
            "Idée principale présente et compréhensible. "
            "Validation satisfaisante : aucune feuille n’est retirée pour cette tâche."
        )
    else:
        st.info(
            "Idée principale à préciser. Ajoutez une idée complète et un mot lié à la leçon. "
            "Cette vérification ne retire jamais de feuille."
        )

    found_words = ", ".join(details["vocabulary_hits"]) or "aucun mot repéré"
    st.write(
        f"Vocabulaire de la leçon repéré : {found_words} "
        f"({len(details['vocabulary_hits'])} mot(s) sur au moins 2 demandés)."
    )
    grammar_status = "forme repérée" if details["grammar_present"] else "forme non repérée"
    st.write(f"Grammaire ciblée : {grammar_status}.")
    st.write(
        f"Longueur estimée : {details['sentence_count']} phrase(s) "
        "(la consigne en demande de 3 à 4)."
    )

    st.markdown("**Orthographe et accents simples**")
    if details["spelling_errors"]:
        for incorrect, correction in details["spelling_errors"]:
            st.write(f"« {incorrect} » → « {correction} »")
    else:
        st.write("Aucune faute simple d’orthographe ou d’accent repérée.")

    st.markdown("**Rappel de grammaire**")
    for item in lesson["grammar"]:
        st.write(item["explanation"])
    st.markdown("**Rappel de vocabulaire**")
    for item in lesson["vocabulary"]:
        st.write(f"**{item['word']}** : {item['definition']}")


def render_guided_lesson(user: dict, lessons: list[dict] | None = None):
    if lessons is None:
        try:
            lessons = load_b1_lessons()
        except (OSError, ValueError, json.JSONDecodeError) as error:
            st.error(f"Impossible de charger les leçons B1 : {error}")
            return

    if not lessons:
        st.error("Aucune leçon B1 n’a été trouvée dans le dossier lessons.")
        return

    progress_lesson = max(1, int(user.get("b1_lesson", 1)))
    unlocked_count = min(progress_lesson, len(lessons))
    selected_lesson = st.session_state.get("guided_lesson_selection", progress_lesson)
    selected_lesson = min(max(int(selected_lesson), 1), unlocked_count)
    lesson_index = selected_lesson - 1
    is_review = selected_lesson < progress_lesson
    lesson = lessons[lesson_index]

    if progress_lesson > len(lessons):
        if user.get("b1_exam_passed") == 1:
            st.success("Vous avez terminé le parcours B1 et réussi l’examen final.")
        else:
            st.success("Vous avez terminé toutes les leçons B1 disponibles.")
            st.info("Réussissez l’examen final B1 pour valider votre parcours.")
            if st.button("Passer l’examen final B1 ➡️", use_container_width=True):
                st.session_state["b1_exam_active"] = True
                st.session_state["b1_exam_result_recorded"] = False
                start_new_session(user)
                st.rerun()

    if not is_review and st.session_state.get("guided_lesson_id") != lesson["id"]:
        reset_guided_lesson_state()
        st.session_state["guided_lesson_id"] = lesson["id"]
        st.session_state["guided_question_index"] = 0
        st.session_state["guided_score"] = 0
        st.session_state["guided_answered"] = False
        st.session_state["guided_selected_option"] = None
        st.session_state["guided_result_recorded"] = False

    st.title(lesson["title"])
    status = "consultation" if is_review else "en cours"
    st.caption(f"Leçon B1 {selected_lesson} sur {len(lessons)} — {status}")

    st.subheader("Vocabulaire")
    for item in lesson["vocabulary"]:
        st.markdown(f"**{item['word']}** — {item['definition']}")
        st.caption(item["example"])

    st.subheader("Grammaire")
    for item in lesson["grammar"]:
        st.markdown(f"**{item['title']}**")
        st.write(item["explanation"])
        st.write(item["example"])

    st.subheader("Compréhension orale")
    for item in lesson["listening"]:
        st.write(item["instruction"])
        if item["media_mode"] == "audio_only":
            if "dialogue" in item:
                render_dialogue_audio_player(
                    item["dialogue"],
                    f"{lesson['id']}_{item['id']}",
                )
            else:
                render_audio_player(
                    item["audio_text"],
                    f"{lesson['id']}_{item['id']}",
                )
        elif item.get("audio_text"):
            st.write(item["audio_text"])

    render_guided_writing_task(lesson)

    quiz = lesson["quiz"]
    if is_review:
        st.subheader("Quiz — consultation")
        for question in quiz:
            st.markdown(f"**{question['question']}**")
            if question["media_mode"] == "audio_only":
                st.caption(
                    "L’enregistrement associé se trouve dans la section « Compréhension orale »."
                )
            st.write("Choix : " + " · ".join(question["options"]))
            st.write(f"Réponse : {question['answer']}")
            st.write(question["explanation"])
        return

    question_index = st.session_state["guided_question_index"]
    if question_index < len(quiz):
        question = quiz[question_index]
        st.subheader("Quiz")
        st.progress(
            (question_index + 1) / len(quiz),
            text=f"Question {question_index + 1} sur {len(quiz)}",
        )
        st.markdown(
            f"<div class='question-card'>{question['question']}</div>",
            unsafe_allow_html=True,
        )
        if question["media_mode"] == "audio_only":
            st.caption(
                "L’enregistrement associé se trouve dans la section « Compréhension orale »."
            )

        if not st.session_state["guided_answered"]:
            for option_index, option in enumerate(question["options"]):
                if st.button(
                    option,
                    key=f"guided_{lesson['id']}_{question_index}_{option_index}",
                    use_container_width=True,
                ):
                    is_correct = option == question["answer"]
                    st.session_state["guided_answered"] = True
                    st.session_state["guided_selected_option"] = option
                    if is_correct:
                        st.session_state["guided_score"] += 1
                        user["total_correct"] += 1
                        user["syrup_liters"] = round(
                            min(5.0, user["syrup_liters"] + 0.05), 2
                        )
                    user["total_answered"] += 1
                    update_grammar_mastery(
                        user["id"],
                        f"LECON_B1_{lesson['id']}",
                        is_correct,
                    )
                    save_user_progress(user)
                    st.rerun()
        else:
            selected = st.session_state["guided_selected_option"]
            if selected == question["answer"]:
                st.success(f"Bonne réponse : **{question['answer']}**")
            else:
                st.error(f"Réponse attendue : **{question['answer']}**")
            st.write(question["explanation"])
            if st.button("Question suivante ➡️", use_container_width=True):
                st.session_state["guided_question_index"] += 1
                st.session_state["guided_answered"] = False
                st.session_state["guided_selected_option"] = None
                st.rerun()
        return

    if not st.session_state["guided_result_recorded"]:
        score = st.session_state["guided_score"]
        percentage = score / len(quiz) * 100 if quiz else 0
        pass_threshold = 75.0 if user["shield_active"] else 80.0
        passed = percentage >= pass_threshold
        if passed:
            user["syrup_liters"] = round(
                min(5.0, user["syrup_liters"] + 0.35), 2
            )
        else:
            user["leaves_count"] = max(0, user["leaves_count"] - 1)
            user["shield_active"] = 0
        save_user_progress(user)
        st.session_state["guided_result_recorded"] = True
        st.session_state["guided_result_passed"] = passed

    percentage = st.session_state["guided_score"] / len(quiz) * 100 if quiz else 0
    if st.session_state["guided_result_passed"]:
        st.success(f"Leçon réussie ({percentage:.1f} %). +0,35 L de sirop d’érable !")
        if st.button("Continuer le parcours ➡️", use_container_width=True):
            user["b1_lesson"] = min(100, user["b1_lesson"] + 1)
            save_user_progress(user)
            st.session_state["guided_lesson_selection_next"] = min(
                user["b1_lesson"], len(lessons)
            )
            reset_guided_lesson_state()
            st.rerun()
    else:
        st.error(f"Seuil non atteint ({percentage:.1f} %). -1 feuille 🍂.")
        if st.button("Recommencer la leçon", use_container_width=True):
            reset_guided_lesson_state()
            st.rerun()


def start_new_session(user: dict):
    stage = (
        "b1_b2_exam"
        if st.session_state.get("b1_exam_active")
        else user["current_stage"]
    )
    if stage == "b1":
        q_list = fetch_session_questions(user["id"], "B1", count=20)
    elif stage == "b1_b2_exam":
        q_list = fetch_session_questions(user["id"], "B1_B2_ENTRY", count=20) or fetch_session_questions(
            user["id"], "B2", count=20
        )
    elif stage == "b2":
        q_list = fetch_session_questions(user["id"], "B2", count=20)
    else:
        q_list = fetch_session_questions(user["id"], "B2", count=25)

    st.session_state["quiz_questions"] = q_list
    st.session_state["quiz_index"] = 0
    st.session_state["quiz_score"] = 0
    st.session_state["quiz_answered"] = False
    st.session_state["quiz_selected_opt"] = None
    st.session_state["hidden_options"] = []
    st.session_state["show_hint"] = False


def render_main_app():
    user = load_user_by_id(st.session_state["user_id"])
    if not user:
        st.session_state["authenticated"] = False
        st.rerun()
        return

    user = refresh_daily_leaves(user)
    st.session_state["user_data"] = user
    has_b2_access = DEV_OPEN_ACCESS or can_access_b2(user)
    if not has_b2_access and user["current_stage"] != "b1":
        user["current_stage"] = "b1"
        save_user_progress(user)
        st.session_state["quiz_questions"] = []
        st.session_state["b1_exam_active"] = False
        reset_guided_lesson_state()

    guided_lessons = None
    guided_lesson_error = None
    with st.sidebar:
        st.markdown(f"### 👤 {user['username']}")
        leaves = int(user["leaves_count"])
        st.markdown(
            f"<div class='stat-box'><div class='stat-value'>{'🍁 ' * leaves}{'🍂 ' * (5 - leaves)}</div>"
            f"<div class='stat-label'>Feuilles ({leaves}/5)</div></div>",
            unsafe_allow_html=True,
        )
        st.markdown(render_syrup_bottle_svg(float(user["syrup_liters"])), unsafe_allow_html=True)
        available_stages = ("b1", "b2") if has_b2_access else ("b1",)
        if st.session_state.get("training_mode_selection") not in available_stages:
            st.session_state["training_mode_selection"] = (
                user["current_stage"]
                if user["current_stage"] in available_stages
                else "b1"
            )
        selected_stage = st.radio(
            "Mode ou niveau",
            options=available_stages,
            format_func=lambda stage: (
                "B1 — Leçons guidées" if stage == "b1" else "B2 — Examen complet"
            ),
            key="training_mode_selection",
        )
        if not has_b2_access:
            st.button(
                "B2 — Examen complet 🔒",
                disabled=True,
                use_container_width=True,
            )
            st.warning(b2_access_message(user))
        if selected_stage == "b1" and not st.session_state.get("b1_exam_active"):
            try:
                guided_lessons = load_b1_lessons()
            except (OSError, ValueError, json.JSONDecodeError) as error:
                guided_lesson_error = error
                guided_lessons = []
            if guided_lessons:
                unlocked_count = min(
                    max(1, int(user.get("b1_lesson", 1))),
                    len(guided_lessons),
                )
                lesson_options = tuple(range(1, unlocked_count + 1))
                next_selection = st.session_state.pop(
                    "guided_lesson_selection_next", None
                )
                if next_selection is not None:
                    st.session_state["guided_lesson_selection"] = min(
                        max(1, int(next_selection)), unlocked_count
                    )
                elif (
                    st.session_state.get("guided_lesson_selection")
                    not in lesson_options
                ):
                    st.session_state["guided_lesson_selection"] = min(
                        max(1, int(user.get("b1_lesson", 1))),
                        unlocked_count,
                    )
                st.selectbox(
                    "Leçon B1",
                    options=lesson_options,
                    key="guided_lesson_selection",
                    format_func=lambda number: (
                        f"Leçon {number} — {guided_lessons[number - 1]['title']}"
                        + (
                            " (validée)"
                            if number < user["b1_lesson"]
                            else " (en cours)"
                        )
                    ),
                )
        with st.expander("Code de récupération"):
            st.caption("Créez ou remplacez le code utilisé pour réinitialiser votre mot de passe.")
            with st.form("recovery_code_form"):
                recovery_code = st.text_input("Nouveau code (8 caractères minimum)", type="password")
                if st.form_submit_button("Enregistrer le code"):
                    ok, msg = save_recovery_code(user["id"], recovery_code)
                    if ok:
                        st.success(msg)
                    else:
                        st.error(msg)
        if st.button("🚪 Se déconnecter", use_container_width=True):
            for k in list(st.session_state.keys()):
                del st.session_state[k]
            st.rerun()

    if selected_stage != user["current_stage"]:
        user["current_stage"] = selected_stage
        save_user_progress(user)
        st.session_state["quiz_questions"] = []
        st.session_state["b1_exam_active"] = False
        reset_guided_lesson_state()
        st.rerun()
        return

    if not DEV_OPEN_ACCESS and leaves <= 0 and not user["shield_active"]:
        st.warning("Vous avez utilisé vos 5 feuilles quotidiennes. Revenez demain à minuit (heure du Québec).")
        return

    if user["current_stage"] == "b1" and not st.session_state.get(
        "b1_exam_active"
    ):
        if guided_lesson_error:
            st.error(f"Impossible de charger les leçons B1 : {guided_lesson_error}")
            return
        render_guided_lesson(user, guided_lessons)
        return

    if "quiz_questions" not in st.session_state or not st.session_state["quiz_questions"]:
        start_new_session(user)

    q_list = st.session_state.get("quiz_questions", [])
    if not q_list:
        st.error("Aucune question trouvée dans `tefaq_quebec.db`.")
        return

    idx = st.session_state.get("quiz_index", 0)
    st.divider()

    if idx >= len(q_list):
        total_q = len(q_list)
        score = st.session_state.get("quiz_score", 0)
        pct = (score / total_q) * 100 if total_q else 0
        pass_threshold = 75.0 if user["shield_active"] else 80.0
        is_b1_exam = (
            user["current_stage"] == "b1"
            and st.session_state.get("b1_exam_active")
        )
        if is_b1_exam:
            if not st.session_state.get("b1_exam_result_recorded"):
                passed = pct >= pass_threshold
                if passed:
                    user["b1_exam_passed"] = 1
                    user["syrup_liters"] = round(
                        min(5.0, user["syrup_liters"] + 0.35), 2
                    )
                else:
                    user["leaves_count"] = max(0, user["leaves_count"] - 1)
                    user["shield_active"] = 0
                save_user_progress(user)
                st.session_state["b1_exam_result_passed"] = passed
                st.session_state["b1_exam_result_recorded"] = True

            if st.session_state["b1_exam_result_passed"]:
                st.success(
                    f"✅ Examen B1 réussi ({pct:.1f} %). +0,35 L de sirop d’érable !"
                )
            else:
                st.error(f"❌ Seuil non atteint ({pct:.1f} %). -1 feuille 🍂.")
            if st.button("Retour au parcours B1", use_container_width=True):
                st.session_state["b1_exam_active"] = False
                st.session_state["quiz_questions"] = []
                st.rerun()
            return

        if pct >= pass_threshold:
            st.success(f"✅ Session validée ({pct:.1f} %). +0.35 L de sirop d'érable !")
            user["syrup_liters"] = round(min(5.0, user["syrup_liters"] + 0.35), 2)
            if user["current_stage"] == "b1":
                user["b1_lesson"] = min(100, user["b1_lesson"] + 1)
            elif user["current_stage"] == "b2":
                user["b2_lesson"] = min(100, user["b2_lesson"] + 1)
        else:
            st.error(f"❌ Seuil non atteint ({pct:.1f} %). -1 feuille 🍂.")
            user["leaves_count"] = max(0, user["leaves_count"] - 1)
            user["shield_active"] = 0
        save_user_progress(user)
        if st.button("Continuer le parcours ➡️", use_container_width=True):
            start_new_session(user)
            st.rerun()
        return

    curr_q = q_list[idx]
    st.progress((idx + 1) / len(q_list), text=f"Question {idx + 1} sur {len(q_list)}")
    st.markdown(
        f"<div class='question-card'><div class='question-meta'>{curr_q.get('level', 'B1')}</div>{curr_q['question_text']}</div>",
        unsafe_allow_html=True,
    )
    render_audio_player(curr_q.get("audio_text") or curr_q["question_text"], f"user_{user['id']}_{idx}")

    for letter, opt_text in [
        ("A", curr_q["option_a"]),
        ("B", curr_q["option_b"]),
        ("C", curr_q["option_c"]),
        ("D", curr_q["option_d"]),
    ]:
        if st.button(
            f"{letter}. {opt_text}",
            key=f"opt_{idx}_{letter}",
            use_container_width=True,
            disabled=st.session_state.get("quiz_answered", False),
        ):
            st.session_state["quiz_answered"] = True
            st.session_state["quiz_selected_opt"] = opt_text
            user["total_answered"] += 1
            is_correct = opt_text == curr_q["correct_option"]
            if is_correct:
                st.session_state["quiz_score"] += 1
                user["total_correct"] += 1
                user["syrup_liters"] = round(min(5.0, user["syrup_liters"] + 0.05), 2)
            update_grammar_mastery(user["id"], curr_q.get("category") or "GENERAL", is_correct)
            mark_question_seen(user["id"], curr_q["id"])
            save_user_progress(user)
            st.rerun()

    if st.session_state.get("quiz_answered"):
        selected = st.session_state.get("quiz_selected_opt")
        correct = curr_q["correct_option"]
        if selected == correct:
            st.success(f"✅ Bonne réponse : **{correct}**")
        else:
            st.error(f"❌ Incorrect ({selected}). Attendu : **{correct}**")
        if curr_q.get("explanation"):
            st.markdown(
                f"<div class='explanation-box'><strong>Explication :</strong> {curr_q['explanation']}</div>",
                unsafe_allow_html=True,
            )
        if st.button("Question suivante ➡️", use_container_width=True):
            st.session_state["quiz_index"] += 1
            st.session_state["quiz_answered"] = False
            st.session_state["quiz_selected_opt"] = None
            st.rerun()


# =====================================================================
# 8. POINT D'ENTRÉE
# =====================================================================
if DEV_OPEN_ACCESS:
    sync_user_to_session(ensure_demo_user())
elif (st.session_state.get("user_data") or {}).get("username") == DEV_DEMO_USERNAME:
    st.session_state["authenticated"] = False
    st.session_state["user_id"] = None
    st.session_state["user_data"] = None
    for key in ("quiz_questions", "training_mode_selection", "b1_exam_active"):
        st.session_state.pop(key, None)
    reset_guided_lesson_state()

if st.session_state.get("authenticated") and st.session_state.get("user_id"):
    render_main_app()
else:
    render_auth_screen()
