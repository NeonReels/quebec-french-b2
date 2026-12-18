import os
import sqlite3
import random
import hashlib
import base64
from io import BytesIO
from datetime import datetime
import pytz
import streamlit as st
import streamlit.components.v1 as components

try:
    from gtts import gTTS
    GTTS_AVAILABLE = True
except ImportError:
    GTTS_AVAILABLE = False

# =====================================================================
# 1. CONFIGURATION & STYLE CLASSIQUE SERIF (TEFAQ / TCF QUÉBEC)
# =====================================================================
st.set_page_config(
    page_title="TEFAQ / TCF Québec B2 — Préparation Complète",
    page_icon="🍁",
    layout="wide",
    initial_sidebar_state="expanded"
)

DB_PATH = "tefaq_quebec.db"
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

/* Bloc question — bordeaux (#7F1D1D) */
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

/* Boutons de réponse — crème (#F7F1E5) */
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

/* Barre latérale */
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
    conn.execute("""
        CREATE TABLE IF NOT EXISTS user_grammar_stats (
            user_id INTEGER NOT NULL,
            grammar_tag TEXT NOT NULL,
            streak_correct INTEGER DEFAULT 0,
            wrong_count INTEGER DEFAULT 0,
            right_count INTEGER DEFAULT 0,
            mastery_score REAL DEFAULT 0.0,
            PRIMARY KEY (user_id, grammar_tag)
        )
    """)
    conn.commit()
    conn.close()


def ensure_database_ready():
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("""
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
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS user_seen_questions (
            user_id INTEGER NOT NULL,
            question_id INTEGER NOT NULL,
            PRIMARY KEY (user_id, question_id)
        )
    """)
    conn.commit()

    tbl = cur.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='questions'"
    ).fetchone()
    q_count = 0
    if tbl:
        q_count = cur.execute("SELECT COUNT(*) FROM questions").fetchone()[0]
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


def get_quebec_today_str() -> str:
    return datetime.now(QC_TZ).strftime("%Y-%m-%d")


def refresh_daily_leaves(user_row: dict) -> dict:
    today_qc = get_quebec_today_str()
    if user_row.get("last_leaf_date") != today_qc:
        conn = get_db_connection()
        conn.execute(
            "UPDATE users SET leaves_count = 5, last_leaf_date = ? WHERE id = ?",
            (today_qc, user_row["id"])
        )
        conn.commit()
        conn.close()
        user_row["leaves_count"] = 5
        user_row["last_leaf_date"] = today_qc
    return user_row


def sync_user_to_session(user_row):
    if user_row is None:
        return
    u = dict(user_row)
    u = refresh_daily_leaves(u)
    st.session_state["authenticated"] = True
    st.session_state["user_id"] = u["id"]
    st.session_state["user_data"] = u


def load_user_by_id(user_id: int):
    conn = get_db_connection()
    row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def register_user(username: str, password: str, current_stage: str = "b1"):
    clean_user = username.strip().lower()
    if len(clean_user) < 3 or len(password.strip()) < 4:
        return False, "Le nom d'utilisateur (min. 3 caractères) et le mot de passe (min. 4 caractères) sont requis."
    if current_stage not in ("b1", "b2"):
        return False, "Accès refusé : un test de classement valide (≥ 60 %) est requis pour créer un compte."
    conn = get_db_connection()
    try:
        today_qc = get_quebec_today_str()
        pw_hash = hash_password(password)
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO users (
                username, password_hash, current_stage, b1_lesson, b2_lesson,
                syrup_liters, leaves_count, last_leaf_date, shield_active, created_at
            ) VALUES (?, ?, ?, 1, 1, 2.50, 5, ?, 0, ?)
        """, (clean_user, pw_hash, current_stage, today_qc, datetime.now(QC_TZ).isoformat()))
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
        (clean_user, pw_hash)
    ).fetchone()
    conn.close()
    if row:
        sync_user_to_session(row)
        return True, "Connexion réussie."
    return False, "Nom d'utilisateur ou mot de passe incorrect."


def save_user_progress(user_data: dict):
    conn = get_db_connection()
    conn.execute("""
        UPDATE users SET
            current_stage = ?,
            b1_lesson = ?,
            b2_lesson = ?,
            syrup_liters = ?,
            leaves_count = ?,
            last_leaf_date = ?,
            shield_active = ?,
            streak_days = ?,
            total_correct = ?,
            total_answered = ?
        WHERE id = ?
    """, (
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
        int(user_data["id"])
    ))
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

    conn.execute("""
        INSERT INTO user_grammar_stats
            (user_id, grammar_tag, streak_correct, wrong_count, right_count, mastery_score)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(user_id, grammar_tag) DO UPDATE SET
            streak_correct = excluded.streak_correct,
            wrong_count = excluded.wrong_count,
            right_count = excluded.right_count,
            mastery_score = excluded.mastery_score
    """, (user_id, tag, streak, wrong, right, mastery))
    conn.commit()
    conn.close()


# Initialisation de l'état de session
for key, default_val in [
    ("authenticated", False),
    ("user_id", None),
    ("user_data", None),
    ("guest_placement_active", False),
    ("guest_placement_done", False),
    ("guest_placement_blocked", False),
    ("current_stage", "b1"),
    ("recommended_stage", "b1"),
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
        <path d="M 49 46 L 24 68 L 24 172 Q 24 182 34 182 L 86 182 Q 96 182 96 172 L 96 68 L 71 46 Z"
              fill="#FAF6EE" stroke="#5C4033" stroke-width="2.5"/>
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
def generate_french_audio_b64(text: str) -> str:
    if not GTTS_AVAILABLE or not text:
        return ""
    try:
        clean_text = text.replace("___", " ... ")
        tts = gTTS(text=clean_text, lang="fr", tld="ca", slow=False)
        buf = BytesIO()
        tts.write_to_fp(buf)
        buf.seek(0)
        return base64.b64encode(buf.read()).decode("utf-8")
    except Exception:
        return ""


def render_audio_player(text: str, question_key: str):
    b64 = generate_french_audio_b64(text)
    digest = hashlib.md5(f"{question_key}:{text}".encode("utf-8")).hexdigest()[:12]
    if b64:
        audio_html = f"""
        <div id="audio-wrap-{digest}" style="margin: 6px 0 12px 0;">
          <audio id="player-{digest}" controls preload="none"
                 style="width: 100%; height: 38px; border-radius: 8px;">
            <source src="data:audio/mp3;base64,{b64}" type="audio/mp3">
          </audio>
        </div>
        """
        components.html(audio_html, height=54)
    else:
        st.caption(f"🔊 Audio indisponible pour cette question ({question_key}).")

# =====================================================================
# 4. FRED LA MARMOTTE 3D (THREE.JS — VUE FRONTALE, TUQUE ROUGE, ÉCHARPE #D97706)
# =====================================================================
MARMOT_PHRASES = {
    "welcome": "Allô ! Moi c’est Fred la Marmotte de Val-d’Espoir. Prêt à décrocher ton B2 au Québec ?",
    "correct": "Ben voyons donc, t’es ben bon ! Continue comme ça, tu vas tout casser au TEFAQ !",
    "wrong": "Lâche pas la patate ! Même au cœur de l’hiver gaspésien, on apprend de ses erreurs.",
    "hint": "Psst ! Regarde ben l’indice : le sens de la phrase va t’éclairer tout de suite !",
    "shield": "Bouclier activé ! Ton 75 % est garanti, même si la question est corsée comme un hiver à Québec.",
    "exam": "C’est le grand jour ! Respire un bon coup d’air frais du Saint-Laurent et montre ce que tu vaux !"
}


def render_fred_marmotte_3d(mood: str = "welcome"):
    phrase = MARMOT_PHRASES.get(mood, MARMOT_PHRASES["welcome"])
    html_code = f"""
    <div style="background:#F7F1E5; border:1.5px solid #D6C7B2; border-radius:12px; padding:10px; text-align:center;">
      <div id="fred-canvas" style="width:100%; height:210px; margin:0 auto;"></div>
      <div style="background:#FAF6EE; border:1px solid #7F1D1D; border-radius:8px; padding:8px 10px; margin-top:6px;
                  font-family:Georgia, serif; font-size:0.9rem; color:#1F1916; line-height:1.4;">
        <strong style="color:#7F1D1D;">Fred la Marmotte :</strong> « {phrase} »
      </div>
    </div>
    <script src="https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js"></script>
    <script>
      (function() {{
        const container = document.getElementById('fred-canvas');
        if (!container || typeof THREE === 'undefined') return;
        const w = container.clientWidth || 240;
        const h = 210;

        const scene = new THREE.Scene();
        scene.background = new THREE.Color(0xF7F1E5);

        const camera = new THREE.PerspectiveCamera(38, w / h, 0.1, 100);
        camera.position.set(0, 0.35, 5.1);
        camera.lookAt(0, 0.25, 0);

        const renderer = new THREE.WebGLRenderer({{ antialias: true }});
        renderer.setSize(w, h);
        container.appendChild(renderer.domElement);

        const hemiLight = new THREE.HemisphereLight(0xffffff, 0x8b6f4e, 1.05);
        hemiLight.position.set(0, 5, 3);
        scene.add(hemiLight);

        const dirLight = new THREE.DirectionalLight(0xfff5e4, 0.9);
        dirLight.position.set(2.5, 4, 5);
        scene.add(dirLight);

        const fred = new THREE.Group();

        const furMat = new THREE.MeshStandardMaterial({{ color: 0x7A4B2A, roughness: 0.85 }});
        const bellyMat = new THREE.MeshStandardMaterial({{ color: 0xC69C6D, roughness: 0.9 }});
        const noseMat = new THREE.MeshStandardMaterial({{ color: 0x1F1612, roughness: 0.4 }});
        const eyeMat = new THREE.MeshStandardMaterial({{ color: 0x111111, roughness: 0.2 }});
        const whiteMat = new THREE.MeshStandardMaterial({{ color: 0xFFFFFF, roughness: 0.3 }});
        const toothMat = new THREE.MeshStandardMaterial({{ color: 0xFFFDF7, roughness: 0.3 }});
        const tuqueRedMat = new THREE.MeshStandardMaterial({{ color: 0xB91C1C, roughness: 0.75 }});
        const tuqueTrimMat = new THREE.MeshStandardMaterial({{ color: 0x7F1D1D, roughness: 0.8 }});
        const scarfMat = new THREE.MeshStandardMaterial({{ color: 0xD97706, roughness: 0.7 }});

        const body = new THREE.Mesh(new THREE.SphereGeometry(0.95, 28, 24), furMat);
        body.scale.set(1.0, 1.15, 0.88);
        body.position.set(0, -0.65, 0);
        fred.add(body);

        const belly = new THREE.Mesh(new THREE.SphereGeometry(0.72, 24, 20), bellyMat);
        belly.scale.set(0.92, 1.05, 0.55);
        belly.position.set(0, -0.68, 0.52);
        fred.add(belly);

        const head = new THREE.Mesh(new THREE.SphereGeometry(0.76, 28, 24), furMat);
        head.scale.set(1.06, 0.96, 0.95);
        head.position.set(0, 0.55, 0.05);
        fred.add(head);

        const cheekL = new THREE.Mesh(new THREE.SphereGeometry(0.28, 18, 16), bellyMat);
        cheekL.position.set(-0.26, 0.36, 0.65);
        fred.add(cheekL);

        const cheekR = new THREE.Mesh(new THREE.SphereGeometry(0.28, 18, 16), bellyMat);
        cheekR.position.set(0.26, 0.36, 0.65);
        fred.add(cheekR);

        const toothL = new THREE.Mesh(new THREE.BoxGeometry(0.11, 0.17, 0.06), toothMat);
        toothL.position.set(-0.065, 0.21, 0.80);
        fred.add(toothL);

        const toothR = new THREE.Mesh(new THREE.BoxGeometry(0.11, 0.17, 0.06), toothMat);
        toothR.position.set(0.065, 0.21, 0.80);
        fred.add(toothR);

        const nose = new THREE.Mesh(new THREE.SphereGeometry(0.12, 16, 14), noseMat);
        nose.scale.set(1.25, 0.9, 0.9);
        nose.position.set(0, 0.48, 0.82);
        fred.add(nose);

        const eyeL = new THREE.Mesh(new THREE.SphereGeometry(0.10, 16, 16), eyeMat);
        eyeL.position.set(-0.27, 0.67, 0.69);
        fred.add(eyeL);

        const eyeR = new THREE.Mesh(new THREE.SphereGeometry(0.10, 16, 16), eyeMat);
        eyeR.position.set(0.27, 0.67, 0.69);
        fred.add(eyeR);

        const glintL = new THREE.Mesh(new THREE.SphereGeometry(0.032, 10, 10), whiteMat);
        glintL.position.set(-0.24, 0.70, 0.77);
        fred.add(glintL);

        const glintR = new THREE.Mesh(new THREE.SphereGeometry(0.032, 10, 10), whiteMat);
        glintR.position.set(0.30, 0.70, 0.77);
        fred.add(glintR);

        const earL = new THREE.Mesh(new THREE.SphereGeometry(0.17, 14, 14), furMat);
        earL.position.set(-0.68, 0.88, 0.0);
        fred.add(earL);

        const earR = new THREE.Mesh(new THREE.SphereGeometry(0.17, 14, 14), furMat);
        earR.position.set(0.68, 0.88, 0.0);
        fred.add(earR);

        const tuqueDome = new THREE.Mesh(
          new THREE.SphereGeometry(0.75, 24, 18, 0, Math.PI * 2, 0, Math.PI * 0.56),
          tuqueRedMat
        );
        tuqueDome.position.set(0, 0.74, 0.03);
        fred.add(tuqueDome);

        const tuqueCuff = new THREE.Mesh(new THREE.TorusGeometry(0.71, 0.13, 14, 28), tuqueTrimMat);
        tuqueCuff.rotation.x = Math.PI / 2;
        tuqueCuff.position.set(0, 0.92, 0.03);
        fred.add(tuqueCuff);

        const pompom = new THREE.Mesh(new THREE.SphereGeometry(0.21, 16, 16), whiteMat);
        pompom.position.set(0, 1.54, 0.0);
        fred.add(pompom);

        const scarfRing = new THREE.Mesh(new THREE.TorusGeometry(0.66, 0.16, 14, 28), scarfMat);
        scarfRing.rotation.x = Math.PI / 2 + 0.08;
        scarfRing.position.set(0, 0.04, 0.08);
        fred.add(scarfRing);

        const scarfTail1 = new THREE.Mesh(new THREE.BoxGeometry(0.24, 0.68, 0.08), scarfMat);
        scarfTail1.position.set(0.36, -0.34, 0.68);
        scarfTail1.rotation.z = -0.14;
        fred.add(scarfTail1);

        const scarfTail2 = new THREE.Mesh(new THREE.BoxGeometry(0.20, 0.52, 0.07), scarfMat);
        scarfTail2.position.set(0.50, -0.28, 0.62);
        scarfTail2.rotation.z = -0.26;
        fred.add(scarfTail2);

        const pawL = new THREE.Mesh(new THREE.SphereGeometry(0.21, 14, 14), furMat);
        pawL.scale.set(0.9, 1.2, 0.8);
        pawL.position.set(-0.78, -0.45, 0.45);
        fred.add(pawL);

        const pawR = new THREE.Mesh(new THREE.SphereGeometry(0.21, 14, 14), furMat);
        pawR.scale.set(0.9, 1.2, 0.8);
        pawR.position.set(0.78, -0.45, 0.45);
        fred.add(pawR);

        scene.add(fred);

        let t = 0;
        function animate() {{
          requestAnimationFrame(animate);
          t += 0.035;
          fred.position.y = Math.sin(t) * 0.04;
          fred.rotation.z = Math.sin(t * 0.7) * 0.035;
          fred.rotation.y = Math.sin(t * 0.5) * 0.06;
          renderer.render(scene, camera);
        }}
        animate();
      }})();
    </script>
    """
    components.html(html_code, height=300)

# =====================================================================
# 5. SÉLECTION ADAPTATIVE & DÉDUPLIQUÉE DES QUESTIONS
# =====================================================================
def fetch_session_questions(user_id: int | None, level_filter: str, count: int = 20):
    if not os.path.exists(DB_PATH):
        return []
    conn = get_db_connection()
    cur = conn.cursor()

    tbl = cur.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='questions'"
    ).fetchone()
    if not tbl:
        conn.close()
        return []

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
            for r in cur.execute(
                "SELECT question_id FROM user_seen_questions WHERE user_id = ?",
                (user_id,),
            ).fetchall()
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

        selected = []
        used_templates = set()
        used_ids = set()
        while len(selected) < count and weighted:
            candidates = [
                (w, q) for (w, q) in weighted
                if q["id"] not in used_ids and (q.get("template_id") or f"q_{q['id']}") not in used_templates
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
        return selected

    rows = cur.execute(
        "SELECT * FROM questions WHERE level = ? ORDER BY RANDOM() LIMIT ?",
        (level_filter, max(count * 25, 400)),
    ).fetchall()
    conn.close()

    selected = []
    used_templates = set()
    used_ids = set()
    for r in rows:
        item = dict(r)
        tpl = item.get("template_id") or f"q_{item['id']}"
        if tpl not in used_templates and item["id"] not in used_ids:
            used_templates.add(tpl)
            used_ids.add(item["id"])
            selected.append(item)
            if len(selected) == count:
                break

    if len(selected) < count:
        for r in rows:
            item = dict(r)
            if item["id"] not in used_ids:
                used_ids.add(item["id"])
                selected.append(item)
                if len(selected) == count:
                    break
    return selected


def fetch_placement_40_questions():
    part_a2_b1 = fetch_session_questions(None, "A2_B1_ENTRY", count=30)
    if len(part_a2_b1) < 30:
        part_a2_b1 += fetch_session_questions(None, "B1", count=30 - len(part_a2_b1))

    part_b1_b2 = fetch_session_questions(None, "B1_B2_ENTRY", count=10)
    if len(part_b1_b2) < 10:
        part_b1_b2 += fetch_session_questions(None, "B2", count=10 - len(part_b1_b2))

    combined = []
    seen_tpl = set()
    seen_ids = set()
    for q in part_a2_b1 + part_b1_b2:
        tpl = q.get("template_id") or f"q_{q['id']}"
        if tpl not in seen_tpl and q["id"] not in seen_ids:
            seen_tpl.add(tpl)
            seen_ids.add(q["id"])
            combined.append(q)
    return combined[:40]


def mark_question_seen(user_id: int, question_id: int):
    conn = get_db_connection()
    conn.execute(
        "INSERT OR IGNORE INTO user_seen_questions (user_id, question_id) VALUES (?, ?)",
        (user_id, question_id)
    )
    conn.commit()
    conn.close()

# =====================================================================
# 6. TEST DE PLACEMENT D'ENTRÉE (40 QUESTIONS AVANT INSCRIPTION) & AUTH
# =====================================================================
def render_guest_placement_test():
    st.markdown("<h2 style='text-align:center;'>📝 Test de classement initial (40 questions : 30 A2→B1 + 10 B1→B2)</h2>", unsafe_allow_html=True)

    if "guest_questions" not in st.session_state or not st.session_state["guest_questions"]:
        st.session_state["guest_questions"] = fetch_placement_40_questions()
        st.session_state["guest_index"] = 0
        st.session_state["guest_score"] = 0
        st.session_state["guest_answered"] = False
        st.session_state["guest_selected_opt"] = None

    q_list = st.session_state["guest_questions"]
    if not q_list:
        st.error("Aucune question disponible. Vérifiez que `generate_db.py` a bien créé les questions.")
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

            st.markdown(
                f"<div class='question-card'>"
                f"<div class='question-meta'>Résultat du test de classement — Accès bloqué</div>"
                f"Vous avez obtenu <strong>{score} / {total_q} ({pct:.1f}%)</strong>.<br>"
                f"Votre niveau de base <strong>A2</strong> est insuffisant (&lt; 60 %). "
                f"L'inscription et l'accès aux cours sont bloqués."
                f"</div>",
                unsafe_allow_html=True
            )
            st.error(
                "⛔ Connaissances de base A2 insuffisantes (< 60 %). "
                "Vous ne pouvez pas vous inscrire ni poursuivre les cours. "
                "Vous pouvez uniquement repasser le test de classement."
            )
            if st.button("🔄 Repasser le test de classement", use_container_width=True):
                st.session_state["guest_questions"] = fetch_placement_40_questions()
                st.session_state["guest_index"] = 0
                st.session_state["guest_score"] = 0
                st.session_state["guest_answered"] = False
                st.session_state["guest_selected_opt"] = None
                st.session_state["guest_placement_blocked"] = False
                st.session_state["guest_placement_done"] = False
                st.session_state["guest_placement_active"] = True
                st.rerun()
            return

        if pct > 80.0:
            current_stage = "b2"
            course_label = "Cours B2 (accès direct)"
        else:
            current_stage = "b1"
            course_label = "Cours B1 (100 leçons)"

        st.session_state["guest_placement_blocked"] = False
        st.session_state["current_stage"] = current_stage
        st.session_state["recommended_stage"] = current_stage
        st.session_state["guest_placement_done"] = True
        st.session_state["guest_placement_active"] = False

        st.markdown(
            f"<div class='question-card'>"
            f"<div class='question-meta'>Résultat du test de classement</div>"
            f"Vous avez obtenu <strong>{score} / {total_q} ({pct:.1f}%)</strong>.<br>"
            f"Parcours débloqué : <strong>{course_label}</strong> (<code>current_stage = '{current_stage}'</code>)."
            f"</div>",
            unsafe_allow_html=True
        )
        st.success(f"🎉 Inscription débloquée ! Votre compte démarrera sur le **{course_label}**.")
        if st.button("Aller à la création de compte ➡️", use_container_width=True):
            st.rerun()
        return

    curr_q = q_list[idx]
    st.progress((idx + 1) / len(q_list), text=f"Question {idx + 1} sur {len(q_list)} · {curr_q.get('category', 'Grammaire')}")

    st.markdown(
        f"<div class='question-card'>"
        f"<div class='question-meta'>{curr_q.get('level', 'A2_B1_ENTRY')} · {curr_q.get('category', 'TEFAQ Québec')}</div>"
        f"{curr_q['question_text']}"
        f"</div>",
        unsafe_allow_html=True
    )

    audio_src = curr_q.get("audio_text") or curr_q["question_text"]
    render_audio_player(audio_src, f"guest_{idx}_{curr_q.get('id', idx)}")

    options = [
        ("A", curr_q["option_a"]),
        ("B", curr_q["option_b"]),
        ("C", curr_q["option_c"]),
        ("D", curr_q["option_d"]),
    ]

    for letter, opt_text in options:
        disabled = st.session_state.get("guest_answered", False)
        if st.button(f"{letter}. {opt_text}", key=f"g_opt_{idx}_{letter}", use_container_width=True, disabled=disabled):
            st.session_state["guest_answered"] = True
            st.session_state["guest_selected_opt"] = opt_text
            if opt_text == curr_q["correct_option"]:
                st.session_state["guest_score"] += 1
            st.rerun()

    if st.session_state.get("guest_answered"):
        selected = st.session_state.get("guest_selected_opt")
        correct = curr_q["correct_option"]
        if selected == correct:
            st.success(f"✅ Bonne réponse : **{correct}**")
        else:
            st.error(f"❌ Mauvaise réponse. Vous avez choisi : **{selected}**. Réponse attendue : **{correct}**")

        if curr_q.get("explanation"):
            st.markdown(
                f"<div class='explanation-box'><strong>Explication :</strong> {curr_q['explanation']}</div>",
                unsafe_allow_html=True
            )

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
    st.markdown(
        "<p style='text-align:center; font-size:1.1rem; color:#574B41;'>"
        "Préparation structurée aux examens linguistiques du Québec (Parcours B1 → B2)"
        "</p>",
        unsafe_allow_html=True
    )

    col_left, col_center, col_right = st.columns([1, 1.45, 1])
    with col_center:
        render_fred_marmotte_3d("welcome")

        if st.session_state.get("guest_placement_blocked"):
            st.error(
                "⛔ Accès bloqué : votre score au test de classement était inférieur à 60 % "
                "(connaissances de base A2 insuffisantes). L'inscription est désactivée."
            )
            if st.button("🔄 Repasser le test de classement (40 questions)", use_container_width=True):
                st.session_state["guest_questions"] = fetch_placement_40_questions()
                st.session_state["guest_index"] = 0
                st.session_state["guest_score"] = 0
                st.session_state["guest_answered"] = False
                st.session_state["guest_selected_opt"] = None
                st.session_state["guest_placement_blocked"] = False
                st.session_state["guest_placement_done"] = False
                st.session_state["guest_placement_active"] = True
                st.rerun()
        elif st.session_state.get("guest_placement_done"):
            rec = st.session_state.get("current_stage", "b1").upper()
            st.info(f"🎯 Résultat du test d'entrée enregistré : votre parcours démarrera directement au niveau **{rec}**.")
        else:
            if st.button("🎯 Passer le test de classement gratuit (40 questions) avant de s'inscrire", use_container_width=True):
                st.session_state["guest_placement_active"] = True
                st.session_state["guest_questions"] = []
                st.rerun()

        tab_login, tab_reg = st.tabs(["🔑 Connexion", "📝 Inscription"])

        with tab_login:
            with st.form("login_form", clear_on_submit=False):
                u_login = st.text_input("Nom d'utilisateur", key="login_user")
                p_login = st.text_input("Mot de passe", type="password", key="login_pass")
                submitted_login = st.form_submit_button("Se connecter", use_container_width=True)
                if submitted_login:
                    ok, msg = login_user(u_login, p_login)
                    if ok:
                        st.success(msg)
                        st.rerun()
                    else:
                        st.error(msg)

        with tab_reg:
            if st.session_state.get("guest_placement_blocked"):
                st.error("⛔ Inscription bloquée : score < 60 % au test A2/B1. Repassez le test pour débloquer l'inscription.")
            elif not st.session_state.get("guest_placement_done"):
                st.warning("Veuillez d'abord réussir le test de classement (≥ 60 %) pour débloquer l'inscription.")
            else:
                stage_to_assign = st.session_state.get("current_stage", "b1")
                with st.form("register_form", clear_on_submit=False):
                    u_reg = st.text_input("Choisissez un nom d'utilisateur", key="reg_user")
                    p_reg = st.text_input("Choisissez un mot de passe", type="password", key="reg_pass")
                    st.caption(f"Parcours attribué : **{stage_to_assign.upper()}**")
                    submitted_reg = st.form_submit_button("Créer mon compte et commencer", use_container_width=True)
                    if submitted_reg:
                        ok, msg = register_user(u_reg, p_reg, current_stage=stage_to_assign)
                        if ok:
                            st.success(msg)
                            st.rerun()
                        else:
                            st.error(msg)

# =====================================================================
# 7. INTERFACE PRINCIPALE D'ENTRAÎNEMENT & MÉCANIQUE DES LEÇONS / EXAMENS
# =====================================================================
def start_new_session(user: dict):
    stage = user["current_stage"]
    if stage == "b1":
        q_list = fetch_session_questions(user["id"], "B1", count=20)
    elif stage == "b1_b2_exam":
        q_list = fetch_session_questions(user["id"], "B1_B2_ENTRY", count=20)
        if not q_list:
            q_list = fetch_session_questions(user["id"], "B2", count=20)
    elif stage == "b2":
        q_list = fetch_session_questions(user["id"], "B2", count=20)
    else:  # final_b2_exam
        q_list = fetch_session_questions(user["id"], "B2", count=25)

    st.session_state["quiz_questions"] = q_list
    st.session_state["quiz_index"] = 0
    st.session_state["quiz_score"] = 0
    st.session_state["quiz_answered"] = False
    st.session_state["quiz_selected_opt"] = None
    st.session_state["hidden_options"] = []
    st.session_state["show_hint"] = False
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
        stage_names = {
            "b1": f"Parcours B1 — Leçon {user['b1_lesson']} / 100",
            "b1_b2_exam": "Examen de passage B1 → B2",
            "b2": f"Parcours B2 — Leçon {user['b2_lesson']} / 100",
            "final_b2_exam": "Examen final officiel B2"
        }
        st.info(f"**Étape :** {stage_names.get(user['current_stage'], user['current_stage'])}")

        leaves = int(user["leaves_count"])
        leaves_visual = "🍁 " * leaves + "🍂 " * (5 - leaves)
        st.markdown(
            f"<div class='stat-box'><div class='stat-value'>{leaves_visual}</div>"
            f"<div class='stat-label'>Feuilles quotidiennes ({leaves}/5 · Heure du Québec)</div></div>",
            unsafe_allow_html=True
        )

        st.markdown(render_syrup_bottle_svg(float(user["syrup_liters"])), unsafe_allow_html=True)

        st.markdown("#### 🧪 Coups de pouce (Sirop d'érable)")
        col_b1, col_b2 = st.columns(2)
        with col_b1:
            if st.button("50/50\n(0.50 L)", use_container_width=True, disabled=user["syrup_liters"] < 0.50):
                q_list = st.session_state.get("quiz_questions", [])
                idx = st.session_state.get("quiz_index", 0)
                if q_list and idx < len(q_list) and not st.session_state.get("quiz_answered"):
                    curr_q = q_list[idx]
                    opts = [curr_q["option_a"], curr_q["option_b"], curr_q["option_c"], curr_q["option_d"]]
                    wrong_opts = [o for o in opts if o != curr_q["correct_option"]]
                    st.session_state["hidden_options"] = random.sample(wrong_opts, min(2, len(wrong_opts)))
                    user["syrup_liters"] = round(user["syrup_liters"] - 0.50, 2)
                    save_user_progress(user)
                    st.rerun()

        with col_b2:
            if st.button("Indice\n(0.75 L)", use_container_width=True, disabled=user["syrup_liters"] < 0.75):
                if not st.session_state.get("show_hint"):
                    st.session_state["show_hint"] = True
                    st.session_state["fred_mood"] = "hint"
                    user["syrup_liters"] = round(user["syrup_liters"] - 0.75, 2)
                    save_user_progress(user)
                    st.rerun()

        shield_label = "🛡️ Bouclier 75% ACTIVÉ" if user["shield_active"] else "🛡️ Bouclier 75% (1.50 L)"
        if st.button(shield_label, use_container_width=True, disabled=bool(user["shield_active"]) or user["syrup_liters"] < 1.50):
            user["shield_active"] = 1
            user["syrup_liters"] = round(user["syrup_liters"] - 1.50, 2)
            st.session_state["fred_mood"] = "shield"
            save_user_progress(user)
            st.rerun()

        st.divider()
        render_fred_marmotte_3d(st.session_state.get("fred_mood", "welcome"))

        st.divider()
        if st.button("🚪 Se déconnecter", use_container_width=True):
            for k in list(st.session_state.keys()):
                del st.session_state[k]
            st.rerun()

    st.markdown("<h2>🍁 Préparation TEFAQ & TCF Québec (Niveau B2)</h2>", unsafe_allow_html=True)

    if leaves <= 0 and not user["shield_active"]:
        st.warning(
            "Vous avez utilisé vos 5 feuilles rouges pour aujourd'hui (fuseau horaire America/Toronto). "
            "De nouvelles feuilles seront disponibles à minuit, heure du Québec !"
        )
        return

    if "quiz_questions" not in st.session_state or not st.session_state["quiz_questions"]:
        start_new_session(user)

    q_list = st.session_state.get("quiz_questions", [])
    if not q_list:
        st.error("Aucune question trouvée dans `tefaq_quebec.db`. Vérifiez `generate_db.py`.")
        return

    idx = st.session_state.get("quiz_index", 0)

    if idx >= len(q_list):
        total_q = len(q_list)
        score = st.session_state.get("quiz_score", 0)
        pct = (score / total_q) * 100 if total_q else 0
        pass_threshold = 75.0 if user["shield_active"] else 80.0

        st.markdown(
            f"<div class='question-card'>"
            f"<div class='question-meta'>Bilan de la session</div>"
            f"Score obtenu : <strong>{score} sur {total_q}</strong> ({pct:.1f} %).<br>"
            f"Seuil de réussite requis : <strong>{pass_threshold:.0f} %</strong>"
            f"</div>",
            unsafe_allow_html=True
        )

        if pct >= pass_threshold:
            st.success("Félicitations ! Étape validée avec succès. +0.35 L de sirop d'érable !")
            user["syrup_liters"] = round(min(5.0, user["syrup_liters"] + 0.35), 2)
            stage = user["current_stage"]
            if stage == "b1":
                if user["b1_lesson"] < 100:
                    user["b1_lesson"] += 1
                else:
                    user["current_stage"] = "b1_b2_exam"
            elif stage == "b1_b2_exam":
                user["current_stage"] = "b2"
            elif stage == "b2":
                if user["b2_lesson"] < 100:
                    user["b2_lesson"] += 1
                else:
                    user["current_stage"] = "final_b2_exam"
            elif stage == "final_b2_exam":
                st.balloons()
                st.success("🏆 Félicitations ! Vous avez complété l'intégralité du programme TEFAQ / TCF Québec B2 !")
        else:
            st.error("Seuil non atteint. Vous perdez 1 feuille d'érable 🍂.")
            user["leaves_count"] = max(0, user["leaves_count"] - 1)

        user["shield_active"] = 0
        save_user_progress(user)

        if st.button("Continuer le parcours ➡️", use_container_width=True):
            start_new_session(user)
            st.rerun()
        return

    curr_q = q_list[idx]
    st.progress((idx + 1) / len(q_list), text=f"Question {idx + 1} sur {len(q_list)} · Catégorie : {curr_q.get('category', 'Grammaire')}")

    st.markdown(
        f"<div class='question-card'>"
        f"<div class='question-meta'>{curr_q.get('level', 'B1')} · {curr_q.get('category', 'TEFAQ Québec')}</div>"
        f"{curr_q['question_text']}"
        f"</div>",
        unsafe_allow_html=True
    )

    audio_src = curr_q.get("audio_text") or curr_q["question_text"]
    render_audio_player(audio_src, f"user_{user['id']}_{idx}_{curr_q.get('id', idx)}")

    if st.session_state.get("show_hint") and curr_q.get("hint"):
        st.info(f"💡 **Indice de Fred :** {curr_q['hint']}")

    options = [
        ("A", curr_q["option_a"]),
        ("B", curr_q["option_b"]),
        ("C", curr_q["option_c"]),
        ("D", curr_q["option_d"]),
    ]
    hidden_opts = set(st.session_state.get("hidden_options", []))

    for letter, opt_text in options:
        if opt_text in hidden_opts:
            continue
        disabled = st.session_state.get("quiz_answered", False)
        if st.button(f"{letter}. {opt_text}", key=f"opt_{idx}_{letter}", use_container_width=True, disabled=disabled):
            st.session_state["quiz_answered"] = True
            st.session_state["quiz_selected_opt"] = opt_text
            user["total_answered"] += 1
            is_correct = (opt_text == curr_q["correct_option"])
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
            st.success(f"✅ Bonne réponse ! **{correct}** (+0.05 L 🍁)")
        else:
            st.error(f"❌ Incorrect. Vous avez choisi : **{selected}**. Bonne réponse : **{correct}**")

        if curr_q.get("explanation"):
            st.markdown(
                f"<div class='explanation-box'><strong>Explication :</strong> {curr_q['explanation']}</div>",
                unsafe_allow_html=True
            )

        if st.button("Question suivante ➡️", use_container_width=True):
            st.session_state["quiz_index"] += 1
            st.session_state["quiz_answered"] = False
            st.session_state["quiz_selected_opt"] = None
            st.session_state["hidden_options"] = []
            st.session_state["show_hint"] = False
            st.rerun()

# =====================================================================
# 8. POINT D'ENTRÉE
# =====================================================================
if st.session_state.get("authenticated") and st.session_state.get("user_id"):
    render_main_app()
else:
    render_auth_screen()
