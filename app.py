import hashlib
import hmac
import json
import logging
import os
import random
import secrets
import sqlite3
from datetime import datetime
from io import BytesIO

import pytz
import streamlit as st

try:
    from gtts import gTTS

    GTTS_AVAILABLE = True
except ImportError:
    GTTS_AVAILABLE = False

try:
    from assets.fred_card import FRED_GREETING_FR, render_fred_card

    FRED_CARD_AVAILABLE = True
except Exception:
    FRED_CARD_AVAILABLE = False
    FRED_GREETING_FR = (
        "Bonjour ! Moi, c’est Fred la marmotte, un vrai Québécois de souche. "
        "Je vais t’aider à réussir tes examens de français B2 dans la bonne humeur et simplement !"
    )

try:
    from assets.question_engine import (
        build_session_quiz,
        generate_parametric_questions,
        load_question_bank,
    )

    QUESTION_ENGINE_AVAILABLE = True
except Exception:
    QUESTION_ENGINE_AVAILABLE = False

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
        return False, "Accès refusé : un test de classement valide (≥ 60 %) est requis pour créer un compte."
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
        SET current_stage = ?, b1_lesson = ?, b2_lesson = ?, syrup_liters = ?,
            leaves_count = ?, last_leaf_date = ?, shield_active = ?,
            streak_days = ?, total_correct = ?, total_answered = ?
        WHERE id = ?
        """,
        (
            user_data["current_stage"],
            user_data["b1_lesson"],
            user_data["b2_lesson"],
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
    ("fred_mood", "welcome"),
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


# =====================================================================
# 4. FRED LA MARMOTTE — WEBP/GIF + PARCHEMIN + AUDIO FR-CA
# =====================================================================
FRED_PHRASES = {
    "welcome": FRED_GREETING_FR,
    "placement": (
        f"{FRED_GREETING_FR} Pour commencer les leçons de niveau B1, il faut obtenir au moins "
        "60 % au test de classement de 40 questions."
    ),
    "correct": "Ben voyons donc, t’es ben bon ! Continue comme ça, tu vas tout casser au TEFAQ !",
    "wrong": "Lâche pas la patate ! Même au cœur de l’hiver gaspésien, on apprend de ses erreurs.",
    "hint": "Psst ! Regarde ben l’indice : le sens de la phrase va t’éclairer tout de suite !",
    "shield": "Bouclier activé ! Ton 75 % est garanti, même si la question est corsée comme un hiver à Québec.",
    "exam": "C’est le grand jour ! Respire un bon coup d’air frais du Saint-Laurent et montre ce que tu vaux !",
    "lesson_progress": (
        "Avant ta première leçon, voici comment progresser : tu as cinq feuilles par jour. "
        "Chaque bonne réponse ajoute 0,05 litre de sirop. Une session réussie ajoute 0,35 litre "
        "si tu obtiens au moins 80 % (ou 75 % avec le bouclier). Si tu rates la session, tu perds "
        "une feuille; tes feuilles reviennent chaque jour."
    ),
}

FRED_STUDY_VOCAB = [
    "un dépanneur — commerce de proximité. « Je passerai au dépanneur après le travail. »",
    "achalandé — très fréquenté. « Le métro est achalandé à l’heure de pointe. »",
    "un enjeu — question importante. « L’accès au logement est un enjeu majeur. »",
    "un échéancier — calendrier des étapes. « L’échéancier prévoit une consultation en juin. »",
    "faire valoir — présenter ou défendre. « Elle a fait valoir son expérience devant le comité. »",
]

FRED_STUDY_GRAMMAR = [
    "Bien que + subjonctif : « Bien que les coûts augmentent, le projet demeure nécessaire. »",
    "Si + imparfait → conditionnel présent : « Si la ville investissait, le service serait plus accessible. »",
]

FRED_LESSON_STUDY_SETS = [
    {"vocab": FRED_STUDY_VOCAB, "grammar": FRED_STUDY_GRAMMAR},
    {
        "vocab": [
            "une pénurie — un manque important. « La région connaît une pénurie de logements. »",
            "abordable — dont le prix reste accessible. « La ville cherche des logements abordables. »",
            "une démarche — une série d’étapes à suivre. « La demande exige une démarche en ligne. »",
            "un service de garde — un service qui accueille les enfants. « Le service de garde ouvre à sept heures. »",
            "mettre en œuvre — réaliser un plan ou une mesure. « Le conseil mettra le programme en œuvre. »",
        ],
        "grammar": [
            "Avant que + subjonctif : « Avant que le service ouvre, les employés vérifient les locaux. »",
            "Si + plus-que-parfait → conditionnel passé : « Si la ville avait agi, elle aurait évité le retard. »",
        ],
    },
    {
        "vocab": [
            "la main-d’œuvre — l’ensemble des personnes qui travaillent. « La main-d’œuvre manque dans la région. »",
            "une cotisation — une somme versée régulièrement. « La cotisation annuelle doit être payée en juin. »",
            "un renouvellement — le fait de prolonger une entente ou un document. « Le renouvellement du permis est automatique. »",
            "se conformer à — respecter une règle. « Les entreprises doivent se conformer au règlement. »",
            "une échéance — la date limite d’une démarche. « L’échéance approche à grands pas. »",
        ],
        "grammar": [
            "Après que + indicatif : « Après que le comité a voté, la mesure est entrée en vigueur. »",
            "Le gérondif exprime la simultanéité : « En étudiant le dossier, elle a repéré une erreur. »",
        ],
    },
    {
        "vocab": [
            "un approvisionnement — l’action de fournir ce qui est nécessaire. « L’approvisionnement en eau est assuré. »",
            "une retombée — une conséquence, souvent positive. « Le projet aura des retombées locales. »",
            "un recours — une démarche pour contester une décision. « Le citoyen peut déposer un recours. »",
            "une subvention — une aide financière. « L’organisme a reçu une subvention municipale. »",
            "susciter — provoquer une réaction ou un intérêt. « La proposition suscite un débat. »",
        ],
        "grammar": [
            "Pour que + subjonctif : « Le service adapte ses horaires pour que chacun puisse participer. »",
            "Dont remplace un complément introduit par de : « Voici le projet dont nous parlons. »",
        ],
    },
    {
        "vocab": [
            "un dédommagement — une somme versée pour compenser un préjudice. « Le client réclame un dédommagement. »",
            "une fluctuation — une variation qui n’est pas constante. « Le prix connaît des fluctuations. »",
            "un désaccord — une opposition d’opinions. « Les deux groupes ont exprimé leur désaccord. »",
            "une mesure transitoire — une solution temporaire. « Une mesure transitoire sera appliquée. »",
            "s’avérer — se révéler après vérification. « Cette solution s’est avérée efficace. »",
        ],
        "grammar": [
            "Le discours indirect au passé transpose le futur en conditionnel : « Il a dit qu’il reviendrait. »",
            "Le plus-que-parfait marque une action antérieure à un autre fait passé : « Elle avait déjà répondu. »",
        ],
    },
]


def render_fred_ui(
    mood: str = "welcome",
    auto_play: bool = False,
    vocab_5: list[str] | None = None,
    grammar_2: list[str] | None = None,
    speech_text: str | None = None,
):
    phrase = FRED_PHRASES.get(mood, FRED_GREETING_FR)
    media_path = "assets/freddy.webp" if os.path.exists("assets/freddy.webp") else "assets/freddy.gif"
    if FRED_CARD_AVAILABLE:
        render_fred_card(
            title="📜 Fred la marmotte",
            body_fr=phrase,
            vocab_5=vocab_5,
            grammar_2=grammar_2,
            speech_text=speech_text,
            video_path=media_path,
            auto_play=auto_play,
            show_video=True,
        )
    else:
        st.markdown(
            f"<div class='explanation-box'><strong>📜 Fred la marmotte :</strong> « {phrase} »</div>",
            unsafe_allow_html=True,
        )
        if vocab_5:
            st.markdown("**5 nouveaux mots :**")
            for item in vocab_5[:5]:
                st.markdown(f"- {item}")
        if grammar_2:
            st.markdown("**Règles de grammaire :**")
            for rule in grammar_2[:2]:
                st.markdown(f"- {rule}")


def fred_lesson_presentation(lesson_number: int, completed: bool = False):
    if lesson_number == 1 and not completed:
        return "lesson_progress", None, None, None
    if lesson_number < 2:
        return None, None, None, None
    if lesson_number % 2 == 0 and not completed:
        set_index = ((lesson_number // 2) - 1) % len(FRED_LESSON_STUDY_SETS)
        study_set = FRED_LESSON_STUDY_SETS[set_index]
        speech = (
            f"Leçon {lesson_number}. Voici cinq nouveaux mots et deux règles de grammaire. "
            + " ".join(study_set["vocab"] + study_set["grammar"])
        )
        return "welcome", study_set["vocab"], study_set["grammar"], speech
    if lesson_number >= 3 and lesson_number % 2 == 1:
        set_index = ((lesson_number - 3) // 2) % len(FRED_LESSON_STUDY_SETS)
        grammar = FRED_LESSON_STUDY_SETS[set_index]["grammar"]
        when = "Après" if completed else "Avant"
        speech = f"{when} la leçon {lesson_number}, reprenons les règles vues juste avant. " + " ".join(grammar)
        return "welcome", None, grammar, speech
    return None, None, None, None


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
        if pct < 60.0:
            st.session_state["guest_placement_blocked"] = True
            st.session_state["guest_placement_done"] = False
            st.session_state["guest_placement_active"] = False
            st.error(f"⛔ Score : {score}/{total_q} ({pct:.1f}%). Accès bloqué (< 60 %).")
            return
        current_stage = "b2" if pct >= 90.0 else "b1"
        st.session_state["guest_placement_blocked"] = False
        st.session_state["current_stage"] = current_stage
        st.session_state["recommended_stage"] = current_stage
        st.session_state["guest_placement_done"] = True
        st.session_state["guest_placement_active"] = False
        st.success(f"🎉 Score : {score}/{total_q} ({pct:.1f}%) — Parcours {current_stage.upper()} débloqué !")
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
    if st.session_state.get("guest_placement_active"):
        render_guest_placement_test()
        return

    st.markdown("<h1 style='text-align:center;'>🍁 TEFAQ / TCF Québec — Préparation B2</h1>", unsafe_allow_html=True)
    render_fred_ui("placement", auto_play=True)
    st.info("Il faut obtenir au moins **60 %** au test de 40 questions pour commencer les leçons B1.")
    st.divider()

    if st.session_state.get("guest_placement_blocked"):
        st.error("⛔ Accès bloqué : score < 60 % au test A2/B1.")
        if st.button("🔄 Repasser le test de classement (40 questions)", use_container_width=True):
            st.session_state["guest_questions"] = []
            st.session_state["guest_placement_blocked"] = False
            st.session_state["guest_placement_active"] = True
            st.rerun()
    elif st.session_state.get("guest_placement_done"):
        st.info(f"🎯 Parcours débloqué : **{st.session_state.get('current_stage', 'b1').upper()}**")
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
            st.warning("Réussissez d'abord le test de classement (≥ 60 %) pour créer un compte.")
        else:
            stage_to_assign = st.session_state.get("current_stage", "b1")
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
def start_new_session(user: dict):
    stage = user["current_stage"]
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
    is_learning_stage = stage in {"b1", "b2"}
    lesson_key = "b1_lesson" if stage == "b1" else "b2_lesson"
    st.session_state["quiz_lesson_number"] = user[lesson_key] if is_learning_stage else None
    st.session_state["fred_lesson_intro_pending"] = is_learning_stage
    st.session_state["fred_mood"] = "exam" if "exam" in stage else "welcome"


def render_main_app():
    user = load_user_by_id(st.session_state["user_id"])
    if not user:
        st.session_state["authenticated"] = False
        st.rerun()
        return

    user = refresh_daily_leaves(user)
    st.session_state["user_data"] = user

    with st.sidebar:
        st.markdown(f"### 👤 {user['username']}")
        leaves = int(user["leaves_count"])
        st.markdown(
            f"<div class='stat-box'><div class='stat-value'>{'🍁 ' * leaves}{'🍂 ' * (5 - leaves)}</div>"
            f"<div class='stat-label'>Feuilles ({leaves}/5)</div></div>",
            unsafe_allow_html=True,
        )
        st.markdown(render_syrup_bottle_svg(float(user["syrup_liters"])), unsafe_allow_html=True)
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

    if leaves <= 0 and not user["shield_active"]:
        st.warning("Vous avez utilisé vos 5 feuilles quotidiennes. Revenez demain à minuit (heure du Québec).")
        return

    if "quiz_questions" not in st.session_state or not st.session_state["quiz_questions"]:
        start_new_session(user)

    q_list = st.session_state.get("quiz_questions", [])
    if not q_list:
        st.error("Aucune question trouvée dans `tefaq_quebec.db`.")
        return

    idx = st.session_state.get("quiz_index", 0)
    lesson_key = "b1_lesson" if user["current_stage"] == "b1" else "b2_lesson"
    lesson_number = st.session_state.get("quiz_lesson_number") or user[lesson_key]
    lesson_complete = idx >= len(q_list)
    presentation = (None, None, None, None)
    if user["current_stage"] in {"b1", "b2"}:
        if st.session_state.get("fred_lesson_intro_pending") and not lesson_complete:
            presentation = fred_lesson_presentation(lesson_number)
            st.session_state["fred_lesson_intro_pending"] = False
        elif lesson_complete:
            presentation = fred_lesson_presentation(lesson_number, completed=True)

    mood, vocab_5, grammar_2, speech_text = presentation
    render_fred_ui(
        mood or st.session_state.get("fred_mood", "welcome"),
        auto_play=False,
        vocab_5=vocab_5,
        grammar_2=grammar_2,
        speech_text=speech_text,
    )
    st.divider()

    if idx >= len(q_list):
        total_q = len(q_list)
        score = st.session_state.get("quiz_score", 0)
        pct = (score / total_q) * 100 if total_q else 0
        pass_threshold = 75.0 if user["shield_active"] else 80.0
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
                st.session_state["fred_mood"] = "correct"
                user["total_correct"] += 1
                user["syrup_liters"] = round(min(5.0, user["syrup_liters"] + 0.05), 2)
            else:
                st.session_state["fred_mood"] = "wrong"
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
if st.session_state.get("authenticated") and st.session_state.get("user_id"):
    render_main_app()
else:
    render_auth_screen()
