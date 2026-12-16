import streamlit as st
import sqlite3
import json
import random
import hashlib
import base64
import os
import time
from io import BytesIO
from datetime import datetime
from zoneinfo import ZoneInfo
from gtts import gTTS

st.set_page_config(
    page_title="TEFAQ / TCF Québec B2 — Fred la Marmotte",
    page_icon="🍁",
    layout="wide",
    initial_sidebar_state="expanded"
)

DB_NAME = "quebec_french.db"

# თუ ბაზა არ არსებობს (მაგ. Streamlit Cloud-ის პირველ ჩართვაზე), ავტომატურად ვაგენერირებთ
if not os.path.exists(DB_NAME):
    import generate_db
    generate_db.main()

def get_conn():
    conn = sqlite3.connect(DB_NAME, timeout=20.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

def hash_pw(pw: str) -> str:
    return hashlib.sha256(pw.strip().encode("utf-8")).hexdigest()

def quebec_today_str() -> str:
    return datetime.now(ZoneInfo("America/Toronto")).strftime("%Y-%m-%d")

@st.cache_data(show_spinner=False)
def get_audio_base64(text: str) -> str:
    if not text:
        return ""
    try:
        tts = gTTS(text=text, lang="fr", tld="ca")
        fp = BytesIO()
        tts.write_to_fp(fp)
        fp.seek(0)
        return base64.b64encode(fp.read()).decode("utf-8")
    except Exception:
        return ""

def render_audio_player(text: str):
    b64 = get_audio_base64(text)
    if b64:
        st.markdown(
            f'<audio controls style="width:100%; height:40px; margin:8px 0;">'
            f'<source src="data:audio/mp3;base64,{b64}" type="audio/mp3">'
            f'</audio>',
            unsafe_allow_html=True
        )

def render_syrup_bottle(liters: float):
    pct = min(max((liters / 10.0) * 100, 5), 100)
    fill_h = int(110 * (pct / 100))
    fill_y = 150 - fill_h
    svg = f"""
    <div style="text-align:center; padding:8px; background:#F7F1E5; border:2px solid #7F1D1D; border-radius:12px;">
      <svg width="90" height="165" viewBox="0 0 100 170">
        <rect x="38" y="8" width="24" height="14" rx="3" fill="#7F1D1D"/>
        <path d="M40 22 L60 22 L65 42 L82 55 L82 152 Q82 160 72 160 L28 160 Q18 160 18 152 L18 55 L35 42 Z"
              fill="#FFFDF9" stroke="#7F1D1D" stroke-width="3"/>
        <clipPath id="bottleClip">
          <path d="M21 57 L79 57 L79 151 Q79 157 71 157 L29 157 Q21 157 21 151 Z"/>
        </clipPath>
        <rect x="20" y="{fill_y}" width="60" height="{fill_h + 10}" fill="#D97706" clip-path="url(#bottleClip)"/>
        <text x="50" y="108" font-size="22" text-anchor="middle">🍁</text>
      </svg>
      <div style="font-family:Georgia,serif; font-weight:bold; color:#7F1D1D; font-size:15px;">
        {liters:.2f} L Sirop
      </div>
    </div>
    """
    st.markdown(svg, unsafe_allow_html=True)

st.markdown("""
<style>
    html, body, [class*="css"] { font-family: 'Georgia', 'Times New Roman', serif; }
    .stApp { background-color: #FAF6EE; color: #2B1B17; }
    .q-card {
        background-color: #7F1D1D;
        color: #FFFDF9;
        padding: 18px 20px;
        border-radius: 12px;
        font-size: 1.12rem;
        line-height: 1.5;
        margin-bottom: 14px;
        box-shadow: 0 3px 8px rgba(0,0,0,0.12);
    }
    div.stRadio > div {
        background-color: #F7F1E5;
        padding: 12px 16px;
        border-radius: 10px;
        border: 1.5px solid #D6C7B2;
    }
    .ans-ok { background:#DCFCE7; color:#14532D; padding:10px 14px; border-radius:8px; border-left:5px solid #16A34A; margin:6px 0; }
    .ans-bad { background:#FEE2E2; color:#7F1D1D; padding:10px 14px; border-radius:8px; border-left:5px solid #DC2626; margin:6px 0; }
    @media (max-width: 768px) {
        .q-card { font-size: 1.0rem; padding: 14px; }
    }
</style>
""", unsafe_allow_html=True)
# --- სესიის საწყისი მდგომარეობა ---
defaults = {
    "logged_in": False,
    "username": None,
    "pending_level": None,       # 'B1' ან 'B2' შესასვლელი გამოცდის შემდეგ
    "pending_syrup": 1.0,
    "placement_done": False,
    "placement_blocked": False,
    "quiz_questions": [],
    "quiz_answers": {},
    "quiz_submitted": False,
    "quiz_mode": "PLACEMENT",    # 'PLACEMENT', 'LESSON', 'B1_EXAM', 'FINAL_EXAM'
    "used_5050": set(),
    "used_hint": set(),
    "shield_active": False,
    "exam_start_time": None
}
for k, v in defaults.items():
    if k not in st.session_state:
        st.session_state[k] = v

def load_user(username: str):
    conn = get_conn()
    user = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
    if user:
        today = quebec_today_str()
        if user["last_leaf_reset"] != today:
            conn.execute(
                "UPDATE users SET leaves_left = 5, last_leaf_reset = ? WHERE username = ?",
                (today, username)
            )
            conn.commit()
            user = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
    conn.close()
    return dict(user) if user else None

def register_user(username: str, password: str, assigned_level: str, initial_syrup: float):
    username = username.strip()
    if len(username) < 3 or len(password.strip()) < 4:
        return False, "Le nom d'utilisateur (min 3) ou le mot de passe (min 4) est trop court."
    conn = get_conn()
    exists = conn.execute("SELECT 1 FROM users WHERE username = ?", (username,)).fetchone()
    if exists:
        conn.close()
        return False, "Ce nom d'utilisateur existe déjà. Choisissez-en un autre ou connectez-vous."
    today = quebec_today_str()
    conn.execute(
        """INSERT INTO users (username, password_hash, current_level, b1_lesson, b2_lesson, b1_exam_passed, syrup_liters, leaves_left, last_leaf_reset)
           VALUES (?, ?, ?, 1, 1, ?, ?, 5, ?)""",
        (username, hash_pw(password), assigned_level, 1 if assigned_level == "B2" else 0, initial_syrup, today)
    )
    conn.commit()
    conn.close()
    return True, "Compte créé avec succès !"

def authenticate_user(username: str, password: str):
    conn = get_conn()
    row = conn.execute(
        "SELECT * FROM users WHERE username = ? AND password_hash = ?",
        (username.strip(), hash_pw(password))
    ).fetchone()
    conn.close()
    return dict(row) if row else None

def fetch_placement_questions():
    """ირჩევს 40 უნიკალურ კითხვას: 30 PLACEMENT_A2 + 10 PLACEMENT_B1 (შაბლონის განმეორების გარეშე)."""
    conn = get_conn()
    a2_rows = conn.execute("SELECT * FROM questions WHERE level = 'PLACEMENT_A2' ORDER BY RANDOM() LIMIT 120").fetchall()
    b1_rows = conn.execute("SELECT * FROM questions WHERE level = 'PLACEMENT_B1' ORDER BY RANDOM() LIMIT 60").fetchall()
    conn.close()

    selected_a2 = []
    seen_q = set()
    for r in a2_rows:
        if r["question"] not in seen_q:
            seen_q.add(r["question"])
            selected_a2.append(dict(r))
        if len(selected_a2) == 30:
            break

    selected_b1 = []
    for r in b1_rows:
        if r["question"] not in seen_q:
            seen_q.add(r["question"])
            selected_b1.append(dict(r))
        if len(selected_b1) == 10:
            break

    return selected_a2 + selected_b1

def fetch_adaptive_questions(username: str, level: str, count: int = 20):
    """
    ადაპტური სწავლება (Spaced Repetition):
    - გამორიცხავს უკვე ნანახ კითხვებს (question_id), რომ არასოდეს განმეორდეს.
    - თემებს, სადაც 4-5+ სწორი პასუხია, ამცირებს წონას (0.15).
    - თემებს, სადაც შეცდომებია, უზრდის წონას (до 5.0), რომ მოუხშირდეს.
    """
    conn = get_conn()
    seen_ids = {
        r["question_id"]
        for r in conn.execute("SELECT question_id FROM user_progress WHERE username = ?", (username,)).fetchall()
    }
    topic_stats = conn.execute(
        """SELECT topic, SUM(correct_count) as c_sum, SUM(wrong_count) as w_sum
           FROM user_progress WHERE username = ? GROUP BY topic""",
        (username,)
    ).fetchall()

    topic_weights = {}
    for row in topic_stats:
        c_sum = row["c_sum"] or 0
        w_sum = row["w_sum"] or 0
        if w_sum > c_sum:
            topic_weights[row["topic"]] = 4.5
        elif c_sum >= 4 and w_sum == 0:
            topic_weights[row["topic"]] = 0.15
        else:
            topic_weights[row["topic"]] = max(0.25, 1.0 + (w_sum * 1.5) - (c_sum * 0.2))

    candidates = conn.execute(
        "SELECT * FROM questions WHERE level = ? ORDER BY RANDOM() LIMIT 600",
        (level,)
    ).fetchall()
    conn.close()

    unseen = [dict(r) for r in candidates if r["id"] not in seen_ids]
    if len(unseen) < count:
        unseen = [dict(r) for r in candidates]

    weights = [topic_weights.get(q["topic"], 1.0) for q in unseen]
    chosen = []
    pool = list(zip(unseen, weights))
    while pool and len(chosen) < count:
        items, w_list = zip(*pool)
        pick = random.choices(items, weights=w_list, k=1)[0]
        chosen.append(pick)
        pool = [(item, w) for item, w in pool if item["id"] != pick["id"]]
    return chosen

def record_answers(username: str, questions: list, user_answers: dict):
    """ინახავს პასუხების ისტორიას ადაპტური სწავლებისთვის (conn.close() გარანტირებულია)."""
    conn = get_conn()
    now_str = datetime.now(ZoneInfo("America/Toronto")).isoformat()
    for q in questions:
        qid = q["id"]
        topic = q["topic"]
        is_ok = 1 if user_answers.get(str(qid)) == q["answer"] else 0
        is_bad = 0 if is_ok else 1
        existing = conn.execute(
            "SELECT id FROM user_progress WHERE username = ? AND question_id = ?",
            (username, qid)
        ).fetchone()
        if existing:
            conn.execute(
                """UPDATE user_progress
                   SET correct_count = correct_count + ?, wrong_count = wrong_count + ?, last_seen = ?
                   WHERE id = ?""",
                (is_ok, is_bad, now_str, existing["id"])
            )
        else:
            conn.execute(
                """INSERT INTO user_progress (username, question_id, topic, correct_count, wrong_count, last_seen)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (username, qid, topic, is_ok, is_bad, now_str)
            )
    conn.commit()
    conn.close()
# --- მარცხენა პანელი (Fred la Marmotte + სტატუსი) ---
with st.sidebar:
    st.markdown("""
    <div style="text-align:center; background:#F7F1E5; padding:12px; border-radius:14px; border:2px solid #7F1D1D; margin-bottom:10px;">
        <div style="font-size:48px;">🦫🍁</div>
        <h3 style="color:#7F1D1D; margin:4px 0;">Fred la Marmotte</h3>
        <p style="font-size:13px; color:#5C4033; margin:0;">Votre guide TEFAQ / TCF Québec B2</p>
    </div>
    """, unsafe_allow_html=True)

    if st.session_state.logged_in and st.session_state.username:
        user = load_user(st.session_state.username)
        if user:
            render_syrup_bottle(user["syrup_liters"])
            leaves_icons = "🍁 " * user["leaves_left"] + "🍂 " * (5 - user["leaves_left"])
            st.markdown(f"**Feuilles du jour (Québec) :**<br>{leaves_icons} ({user['leaves_left']}/5)", unsafe_allow_html=True)
            st.markdown(f"**Niveau actif :** `{user['current_level']}`")
            if user["current_level"] == "B1":
                st.progress(min(user["b1_lesson"] / 100.0, 1.0), text=f"Leçon B1 : {user['b1_lesson']} / 100")
            else:
                st.progress(min(user["b2_lesson"] / 100.0, 1.0), text=f"Leçon B2 : {user['b2_lesson']} / 100")

            st.divider()
            if st.button("🚪 Se déconnecter", use_container_width=True):
                for key in list(defaults.keys()):
                    st.session_state[key] = defaults[key]
                st.rerun()
    else:
        render_syrup_bottle(st.session_state.pending_syrup)
        st.info("Passez d'abord le test d'évaluation (40 questions) ou connectez-vous ci-dessous.")
        with st.expander("🔑 Déjà inscrit ? Connexion"):
            login_u = st.text_input("Nom d'utilisateur", key="sb_login_u")
            login_p = st.text_input("Mot de passe", type="password", key="sb_login_p")
            if st.button("Se connecter", key="sb_login_btn", use_container_width=True):
                u_data = authenticate_user(login_u, login_p)
                if u_data:
                    st.session_state.logged_in = True
                    st.session_state.username = u_data["username"]
                    st.session_state.quiz_questions = []
                    st.session_state.quiz_answers = {}
                    st.session_state.quiz_submitted = False
                    st.rerun()
                else:
                    st.error("Identifiants incorrects.")

# --- 1. შესასვლელი გამოცდისა და რეგისტრაციის რეჟიმი (თუ არ არის შესული) ---
if not st.session_state.logged_in:
    st.title("🍁 Test de classement officiel — TEFAQ / TCF Québec")
    st.markdown("Répondez aux **40 questions** (30 grammaire A2->B1 + 10 B1->B2) pour débloquer votre parcours personnalisé.")

    if not st.session_state.quiz_questions:
        st.session_state.quiz_questions = fetch_placement_questions()
        st.session_state.quiz_answers = {}
        st.session_state.quiz_submitted = False

    if not st.session_state.quiz_submitted:
        with st.form("placement_form"):
            for idx, q in enumerate(st.session_state.quiz_questions):
                sec_tag = "Grammaire & Vocabulaire A2→B1" if idx < 30 else "Compétences B1→B2"
                st.markdown(f'<div class="q-card"><b>Question {idx + 1}/40</b> <small>({sec_tag})</small><br>{q["question"]}</div>', unsafe_allow_html=True)
                opts = json.loads(q["options"])
                choice = st.radio(
                    f"Choisissez une réponse (Q{idx + 1})",
                    opts,
                    index=None,
                    key=f"pl_q_{q['id']}",
                    label_visibility="collapsed"
                )
                st.session_state.quiz_answers[str(q["id"])] = choice

            submitted = st.form_submit_button("✅ Terminer le test de classement", use_container_width=True)
            if submitted:
                unanswered = sum(1 for q in st.session_state.quiz_questions if not st.session_state.quiz_answers.get(str(q["id"])))
                if unanswered > 0:
                    st.warning(f"Veuillez répondre à toutes les questions ({unanswered} restante(s)).")
                else:
                    st.session_state.quiz_submitted = True
                    st.rerun()

    else:
        # ქულების დათვლა
        correct_total = sum(
            1 for q in st.session_state.quiz_questions
            if st.session_state.quiz_answers.get(str(q["id"])) == q["answer"]
        )
        pct = (correct_total / len(st.session_state.quiz_questions)) * 100

        st.subheader(f"📊 Votre score : {correct_total} / 40 ({pct:.1f}%)")

        if pct < 60:
            st.error("⛔ Score insuffisant (< 60%). L'accès aux cours B1/B2 est bloqué. Révisez les bases A2 et réessayez !")
            if st.button("🔄 Recommencer un nouveau test de classement", use_container_width=True):
                st.session_state.quiz_questions = fetch_placement_questions()
                st.session_state.quiz_answers = {}
                st.session_state.quiz_submitted = False
                st.rerun()
        else:
            assigned = "B2" if pct > 80 else "B1"
            bonus_syrup = 2.0 if assigned == "B2" else 1.0
            st.session_state.pending_level = assigned
            st.session_state.pending_syrup = bonus_syrup

            st.success(f"🎉 Félicitations ! Vous avez débloqué le parcours **{assigned}** (+{bonus_syrup:.2f} L de sirop d'érable) !")
            st.markdown("### 📝 Créez votre compte pour sauvegarder votre résultat et commencer :")

            col1, col2 = st.columns(2)
            with col1:
                reg_user = st.text_input("Choisissez un nom d'utilisateur", key="reg_u_main")
                reg_pass = st.text_input("Choisissez un mot de passe", type="password", key="reg_p_main")
                if st.button("🚀 Créer mon compte et commencer le cours", use_container_width=True):
                    ok, msg = register_user(reg_user, reg_pass, assigned, bonus_syrup)
                    if ok:
                        clean_u = reg_user.strip()
                        record_answers(clean_u, st.session_state.quiz_questions, st.session_state.quiz_answers)
                        st.session_state.logged_in = True
                        st.session_state.username = clean_u
                        st.session_state.quiz_questions = []
                        st.session_state.quiz_answers = {}
                        st.session_state.quiz_submitted = False
                        st.rerun()
                    else:
                        st.error(msg)

            with col2:
                st.markdown("#### 🔍 Révision de vos réponses :")
                with st.expander("Voir le corrigé détaillé des 40 questions"):
                    for idx, q in enumerate(st.session_state.quiz_questions):
                        u_ans = st.session_state.quiz_answers.get(str(q["id"]))
                        if u_ans == q["answer"]:
                            st.markdown(f'<div class="ans-ok"><b>Q{idx+1}:</b> {q["question"]}<br>✅ Votre réponse : {u_ans}</div>', unsafe_allow_html=True)
                        else:
                            st.markdown(f'<div class="ans-bad"><b>Q{idx+1}:</b> {q["question"]}<br>❌ Votre réponse : {u_ans} | ✅ Correct : {q["answer"]}<br><i>{q["explanation"]}</i></div>', unsafe_allow_html=True)
    st.stop()
# --- 2. ავტორიზებული მოსწავლის სივრცე ---
user = load_user(st.session_state.username)
if not user:
    st.session_state.logged_in = False
    st.rerun()

def update_user_stats(username: str, syrup_delta: float = 0.0, leaf_delta: int = 0,
                      next_b1: int = None, next_b2: int = None,
                      new_level: str = None, b1_passed: int = None):
    conn = get_conn()
    cur_u = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
    new_syrup = max(0.0, round((cur_u["syrup_liters"] or 0.0) + syrup_delta, 2))
    new_leaves = max(0, min(5, (cur_u["leaves_left"] or 0) + leaf_delta))
    b1_val = next_b1 if next_b1 is not None else cur_u["b1_lesson"]
    b2_val = next_b2 if next_b2 is not None else cur_u["b2_lesson"]
    lvl_val = new_level if new_level is not None else cur_u["current_level"]
    exam_val = b1_passed if b1_passed is not None else cur_u["b1_exam_passed"]

    conn.execute(
        """UPDATE users
           SET syrup_liters = ?, leaves_left = ?, b1_lesson = ?, b2_lesson = ?,
               current_level = ?, b1_exam_passed = ?
           WHERE username = ?""",
        (new_syrup, new_leaves, b1_val, b2_val, lvl_val, exam_val, username)
    )
    conn.commit()
    conn.close()

# შემოწმება: ხომ არ ამოეწურა 5-ვე ფოთოლი დღეს
if user["leaves_left"] <= 0:
    st.error("🍂 Vous avez perdu vos 5 feuilles d'érable aujourd'hui (< 60%). Revenez demain (heure du Québec, America/Toronto) pour continuer votre apprentissage !")
    st.stop()

lvl = user["current_level"]
lesson_num = user["b1_lesson"] if lvl == "B1" else user["b2_lesson"]

# რეჟიმის განსაზღვრა: B1->B2 გადასასვლელი გამოცდა ან B2 ფინალური გამოცდა
if lvl == "B1" and lesson_num > 100 and not user["b1_exam_passed"]:
    active_mode = "B1_EXAM"
    st.title("🎓 Examen officiel de passage : B1 → B2 (40 questions)")
    st.info("Vous avez terminé les 100 leçons B1 ! Réussissez cet examen (≥ 80%) pour débloquer le parcours B2.")
elif lvl == "B2" and lesson_num > 100:
    active_mode = "FINAL_EXAM"
    st.title("🏆 Simulation Officielle TEFAQ / TCF Québec B2")
    st.info("Examen complet en 4 sections chronométrées : Compréhension orale, Compréhension écrite, Lexique/Structure et Expression.")
else:
    active_mode = "LESSON"
    st.title(f"🍁 Parcours {lvl} — Leçon {lesson_num} / 100")

# კითხვების ჩატვირთვა მიმდინარე სესიისთვის
if not st.session_state.quiz_questions or st.session_state.quiz_mode != active_mode:
    st.session_state.quiz_mode = active_mode
    st.session_state.quiz_answers = {}
    st.session_state.quiz_submitted = False
    st.session_state.used_5050 = set()
    st.session_state.used_hint = set()
    st.session_state.shield_active = False
    st.session_state.exam_start_time = time.time()

    if active_mode == "LESSON":
        st.session_state.quiz_questions = fetch_adaptive_questions(user["username"], lvl, count=20)
    elif active_mode == "B1_EXAM":
        st.session_state.quiz_questions = fetch_adaptive_questions(user["username"], "B1", count=40)
    else:
        q_b1 = fetch_adaptive_questions(user["username"], "B1", count=15)
        q_b2 = fetch_adaptive_questions(user["username"], "B2", count=35)
        st.session_state.quiz_questions = q_b1 + q_b2

# ტაიმერი ფინალური გამოცდისთვის (60 წუთი = 3600 წამი)
if active_mode == "FINAL_EXAM" and not st.session_state.quiz_submitted:
    elapsed = int(time.time() - (st.session_state.exam_start_time or time.time()))
    rem = max(0, 3600 - elapsed)
    mins, secs = divmod(rem, 60)
    st.warning(f"⏱️ Temps restant pour la simulation TEFAQ / TCF B2 : **{mins:02d}:{secs:02d}**")

# სიროფის დახმარებები (მხოლოდ გაკვეთილის რეჟიმში)
if active_mode == "LESSON" and not st.session_state.quiz_submitted:
    c_s1, c_s2 = st.columns([2, 1])
    with c_s1:
        st.caption("💡 Astuce : Utilisez votre sirop d'érable pour activer le Bouclier (seuil réduit de 80% à 75%) ou des aides par question.")
    with c_s2:
        if st.session_state.shield_active:
            st.success("🛡️ Bouclier 75% actif !")
        elif st.button("🛡️ Activer Bouclier 75% (1.50 L)", use_container_width=True):
            if user["syrup_liters"] >= 1.50:
                update_user_stats(user["username"], syrup_delta=-1.50)
                st.session_state.shield_active = True
                st.rerun()
            else:
                st.warning("Sirop insuffisant (1.50 L requis).")

# კითხვების ჩვენება
if not st.session_state.quiz_submitted:
    sections_b2 = [
        (0, 12, "Section 1 : Compréhension orale (15 min)"),
        (12, 25, "Section 2 : Compréhension écrite (20 min)"),
        (25, 38, "Section 3 : Maîtrise des structures de la langue (15 min)"),
        (38, 50, "Section 4 : Nuances pragmatiques et discours B2 (10 min)")
    ]

    for idx, q in enumerate(st.session_state.quiz_questions):
        if active_mode == "FINAL_EXAM":
            for start_i, end_i, sec_name in sections_b2:
                if idx == start_i:
                    st.subheader(f"📌 {sec_name}")

        qid = str(q["id"])
        st.markdown(
            f'<div class="q-card"><b>Question {idx + 1}/{len(st.session_state.quiz_questions)}</b> '
            f'<small>[Thème : {q["topic"]}]</small><br>{q["question"]}</div>',
            unsafe_allow_html=True
        )

        # მე-6 გაკვეთილიდან ან ფინალურ გამოცდაზე კანადური აუდიო (gTTS tld="ca" base64)
        show_audio = (active_mode == "LESSON" and lesson_num >= 6) or (active_mode == "FINAL_EXAM" and idx < 12)
        if show_audio and q.get("audio_text"):
            render_audio_player(q["audio_text"])

        # 50/50 და Indice დახმარებები (გაკვეთილზე)
        opts = json.loads(q["options"])
        if active_mode == "LESSON":
            h1, h2 = st.columns(2)
            with h1:
                if qid not in st.session_state.used_5050:
                    if st.button(f"✂️ 50/50 (0.50 L)", key=f"b50_{qid}"):
                        if user["syrup_liters"] >= 0.50:
                            update_user_stats(user["username"], syrup_delta=-0.50)
                            st.session_state.used_5050.add(qid)
                            st.rerun()
                        else:
                            st.toast("Pas assez de sirop (0.50 L) !")
            with h2:
                if qid not in st.session_state.used_hint:
                    if st.button(f"🔍 Indice (0.75 L)", key=f"bhint_{qid}"):
                        if user["syrup_liters"] >= 0.75:
                            update_user_stats(user["username"], syrup_delta=-0.75)
                            st.session_state.used_hint.add(qid)
                            st.rerun()
                        else:
                            st.toast("Pas assez de sirop (0.75 L) !")

        if qid in st.session_state.used_5050:
            wrongs = [o for o in opts if o != q["answer"]]
            kept_wrong = wrongs[0] if wrongs else ""
            opts = [o for o in opts if o in (q["answer"], kept_wrong)]

        if qid in st.session_state.used_hint:
            st.info(f"💡 Indice : {q['explanation']}")

        choice = st.radio(
            f"Réponse Q{idx + 1}",
            opts,
            index=None,
            key=f"ans_{active_mode}_{qid}",
            label_visibility="collapsed"
        )
        st.session_state.quiz_answers[qid] = choice

    if st.button("📨 Valider mes réponses", type="primary", use_container_width=True):
        missing = sum(1 for q in st.session_state.quiz_questions if not st.session_state.quiz_answers.get(str(q["id"])))
        if missing > 0:
            st.warning(f"Il reste {missing} question(s) sans réponse.")
        else:
            record_answers(user["username"], st.session_state.quiz_questions, st.session_state.quiz_answers)
            st.session_state.quiz_submitted = True
            st.rerun()

# შედეგების შეჯამება და გარჩევა
else:
    total_q = len(st.session_state.quiz_questions)
    correct_q = sum(
        1 for q in st.session_state.quiz_questions
        if st.session_state.quiz_answers.get(str(q["id"])) == q["answer"]
    )
    score_pct = (correct_q / total_q) * 100
    pass_threshold = 75.0 if (active_mode == "LESSON" and st.session_state.shield_active) else 80.0

    st.subheader(f"📊 Résultat : {correct_q} / {total_q} ({score_pct:.1f}%) — Seuil requis : {pass_threshold:.0f}%")

    if "result_applied" not in st.session_state or not st.session_state.result_applied:
        st.session_state.result_applied = True
        if score_pct < 60.0:
            update_user_stats(user["username"], leaf_delta=-1)
            st.error("🍂 Score inférieur à 60% : vous perdez 1 feuille d'érable rouge !")
        elif score_pct >= pass_threshold:
            reward = round((score_pct / 100.0) * 0.80, 2)
            if active_mode == "LESSON":
                if lvl == "B1":
                    update_user_stats(user["username"], syrup_delta=reward, next_b1=lesson_num + 1)
                else:
                    update_user_stats(user["username"], syrup_delta=reward, next_b2=lesson_num + 1)
                st.success(f"🎉 Leçon réussie ! +{reward:.2f} L de sirop d'érable ajouté !")
            elif active_mode == "B1_EXAM":
                update_user_stats(user["username"], syrup_delta=2.50, new_level="B2", b1_passed=1)
                st.balloons()
                st.success("🎓 Félicitations ! Vous avez réussi l'examen B1→B2 (+2.50 L) ! Le parcours B2 est maintenant ouvert.")
            else:
                update_user_stats(user["username"], syrup_delta=5.00)
                st.balloons()
                st.success("🏆 Félicitations ! Vous avez réussi la simulation officielle TEFAQ / TCF Québec B2 (+5.00 L) !")
        else:
            st.warning(f"⚠️ Score entre 60% et {pass_threshold:.0f}% : aucune feuille perdue, mais vous devez atteindre {pass_threshold:.0f}% pour valider cette étape.")
    # მწვანე / წითელი გარჩევა და გასახსნელი ახსნა-განმარტება
    for idx, q in enumerate(st.session_state.quiz_questions):
        qid = str(q["id"])
        u_ans = st.session_state.quiz_answers.get(qid)
        if u_ans == q["answer"]:
            st.markdown(
                f'<div class="ans-ok"><b>Q{idx+1}:</b> {q["question"]}<br>✅ Votre réponse : {u_ans}</div>',
                unsafe_allow_html=True
            )
        else:
            st.markdown(
                f'<div class="ans-bad"><b>Q{idx+1}:</b> {q["question"]}<br>❌ Votre réponse : {u_ans} | ✅ Bonne réponse : {q["answer"]}</div>',
                unsafe_allow_html=True
            )
        with st.expander(f"Voir l'explication (Q{idx+1})"):
            st.write(q["explanation"])

    if st.button("➡️ Continuer", type="primary", use_container_width=True):
        st.session_state.quiz_questions = []
        st.session_state.quiz_answers = {}
        st.session_state.quiz_submitted = False
        st.session_state.result_applied = False
        st.rerun()

