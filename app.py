import streamlit as st
import sqlite3
import json
import time
import os
import hashlib
import random
from datetime import datetime
from zoneinfo import ZoneInfo
from io import BytesIO
from gtts import gTTS

def get_qc_date():
    return datetime.now(ZoneInfo("America/Toronto")).strftime("%Y-%m-%d")

def ensure_db():
    need_build = not os.path.exists("quebec_b1.db")
    if not need_build:
        try:
            conn = sqlite3.connect("quebec_b1.db")
            u_cols = [r[1] for r in conn.execute("PRAGMA table_info(users)").fetchall()]
            q_cols = [r[1] for r in conn.execute("PRAGMA table_info(questions)").fetchall()]
            cnt = conn.execute("SELECT COUNT(*) FROM questions WHERE level='PLACEMENT'").fetchone()[0]
            conn.close()
            if "maple_leaves" not in u_cols or "explanation" not in q_cols or cnt < 1000:
                need_build = True
        except Exception:
            need_build = True
    if need_build:
        import generate_db
        generate_db.build_database()

ensure_db()

st.set_page_config(page_title="TEFAQ / TCF Québec B2 🍁", page_icon="🍁", layout="centered")

st.markdown("""
<style>
@import url('https://googleapis.com');
html, body, [class*="css"] { font-family: 'Lora', 'Georgia', serif !important; background-color: #FAF7F2; color: #2B2118; }
h1, h2, h3, .stSubheader { font-family: 'Merriweather', 'Georgia', serif !important; color: #7F1D1D !important; font-weight: 700 !important; }
.maple-header { background: linear-gradient(135deg, #7F1D1D 0%, #9B2226 100%); color: #FAF7F2; padding: 24px 28px; border-radius: 14px; border-bottom: 5px solid #CA6702; margin-bottom: 22px; box-shadow: 0 6px 16px rgba(127, 29, 29, 0.18); }
.maple-header h1 { color: #FAF7F2 !important; margin: 0; font-size: 1.85rem; }
.maple-header p { color: #F3E9DC; margin: 6px 0 0 0; font-style: italic; font-size: 0.95rem; }
div[data-testid="stForm"] { background-color: #FFFFFF; border: 1px solid #E2D6C5; border-left: 5px solid #9B2226; border-radius: 12px; padding: 24px; box-shadow: 0 4px 12px rgba(43, 33, 24, 0.06); }
.stButton > button, div[data-testid="stFormSubmitButton"] > button { background-color: #9B2226 !important; color: #FFFFFF !important; font-family: 'Merriweather', serif !important; border: none !important; border-radius: 8px !important; padding: 8px 18px !important; font-weight: 600 !important; }
.stButton > button:hover, div[data-testid="stFormSubmitButton"] > button:hover { background-color: #7F1D1D !important; }
section[data-testid="stSidebar"] { background-color: #F3ECE1 !important; border-right: 1px solid #DFD3C3; }
.syrup-box { background: #FFFDF9; border: 2px solid #D5C3AA; border-radius: 14px; padding: 18px; text-align: center; margin: 16px 0; box-shadow: 0 4px 10px rgba(155, 34, 38, 0.08); }
.wallet-card { background: #FFF8EB; border: 1.5px solid #D97706; border-radius: 10px; padding: 12px; margin-bottom: 14px; text-align: center; }
</style>
""", unsafe_allow_html=True)

def render_maple_syrup_bottle(pct, label="Récolte de sirop d'érable", liters_gained=None):
    pct = max(0, min(100, int(pct)))
    fill_h = int((pct / 100.0) * 120)
    fill_y = 185 - fill_h
    syrup_color = "#B45309" if pct >= 80 else ("#D97706" if pct >= 60 else "#F59E0B")
    liters_badge = f"<div style='color:#15803D; font-weight:700; margin-top:6px;'>+{liters_gained:.2f} L ajoutés à votre réserve !</div>" if (liters_gained is not None and liters_gained > 0) else ""
    st.markdown(f"""
    <div class="syrup-box">
        <div style="font-family: 'Merriweather', serif; color: #7F1D1D; font-weight: 700; margin-bottom: 8px;">
            🍁 {label} : {pct}%
        </div>
        <svg width="110" height="205" viewBox="0 0 110 205" xmlns="http://w3.org">
            <defs>
                <clipPath id="bottleClip">
                    <path d="M43,20 L67,20 L67,45 C85,55 92,75 92,100 L92,175 C92,183 85,188 77,188 L33,188 C25,188 18,183 18,175 L18,100 C18,75 25,55 43,45 Z"/>
                </clipPath>
            </defs>
            <path d="M43,20 L67,20 L67,45 C85,55 92,75 92,100 L92,175 C92,183 85,188 77,188 L33,188 C25,188 18,183 18,175 L18,100 C18,75 25,55 43,45 Z" fill="#F5EFE6" stroke="#78350F" stroke-width="3"/>
            <rect x="15" y="{fill_y}" width="80" height="{fill_h + 10}" fill="{syrup_color}" clip-path="url(#bottleClip)"/>
            <rect x="40" y="8" width="30" height="13" rx="3" fill="#7F1D1D"/>
            <path d="M67,28 C82,28 84,48 67,52" fill="none" stroke="#78350F" stroke-width="4"/>
            <rect x="30" y="95" width="50" height="52" rx="6" fill="#FAF7F2" stroke="#9B2226" stroke-width="1.5" opacity="0.92"/>
            <text x="55" y="117" font-size="16" text-anchor="middle">🍁</text>
            <text x="55" y="137" font-family="Georgia, serif" font-size="13" font-weight="bold" fill="#7F1D1D" text-anchor="middle">{pct}%</text>
        </svg>
        {liters_badge}
    </div>
    """, unsafe_allow_html=True)

def load_json(filename):
    with open(filename, "r", encoding="utf-8") as f:
        return json.load(f)

langs = load_json("languages.json")
t = langs["fr"]

def get_db():
    return sqlite3.connect("quebec_b1.db")

def hash_pw(pw):
    return hashlib.sha256(pw.encode("utf-8")).hexdigest()

def get_user_progress(email):
    conn = get_db()
    row = conn.execute("SELECT full_name, placement_done, access_blocked, b1_lesson, b2_unlocked, b2_lesson, final_unlocked, syrup_liters, total_earned, maple_leaves, last_leaf_date FROM users WHERE email=?", (email,)).fetchone()
    if not row:
        conn.close()
        return None
    leaves = row[9]
    last_date = row[10]
    today_qc = get_qc_date()
    if last_date != today_qc:
        leaves = 5
        conn.execute("UPDATE users SET maple_leaves = 5, last_leaf_date = ? WHERE email=?", (today_qc, email))
        conn.commit()
    conn.close()
    return {
        "full_name": row[0], "placement_done": bool(row[1]), "access_blocked": bool(row[2]),
        "b1_lesson": row[3], "b2_unlocked": bool(row[4]), "b2_lesson": row[5],
        "final_unlocked": bool(row[6]), "syrup_liters": round(row[7], 2),
        "total_earned": round(row[8], 2), "maple_leaves": leaves
    }

def update_user_progress(email, **kwargs):
    if not email:
        return
    conn = get_db()
    c = conn.cursor()
    for k, v in kwargs.items():
        val = int(v) if isinstance(v, bool) else v
        c.execute(f"UPDATE users SET {k} = ? WHERE email=?", (val, email))
    conn.commit()
    conn.close()

def lose_one_leaf(email):
    if not email:
        return 5
    prog = get_user_progress(email)
    new_leaves = max(0, prog["maple_leaves"] - 1)
    conn = get_db()
    conn.execute("UPDATE users SET maple_leaves = ?, last_leaf_date = ? WHERE email=?", (new_leaves, get_qc_date(), email))
    conn.commit()
    conn.close()
    return new_leaves

def add_syrup(email, liters):
    if not email or liters <= 0:
        return
    conn = get_db()
    conn.execute("UPDATE users SET syrup_liters = ROUND(syrup_liters + ?, 2), total_earned = ROUND(total_earned + ?, 2) WHERE email=?", (liters, liters, email))
    conn.commit()
    conn.close()

def spend_syrup(email, cost):
    prog = get_user_progress(email)
    if not prog or prog["syrup_liters"] < cost:
        return False
    conn = get_db()
    conn.execute("UPDATE users SET syrup_liters = ROUND(syrup_liters - ?, 2) WHERE email=?", (cost, email))
    conn.commit()
    conn.close()
    return True

def fetch_questions(level, lesson_num, limit=20, force_type=None):
    tier = min(20, ((lesson_num - 1) // 5) + 1)
    conn = get_db()
    c = conn.cursor()
    if force_type:
        rows = c.execute("SELECT id, q_type, audio_text, question, options, answer, explanation FROM questions WHERE level = ? AND q_type = ? ORDER BY RANDOM() LIMIT ?", (level, force_type, limit)).fetchall()
    elif lesson_num <= 5:
        rows = c.execute("SELECT id, q_type, audio_text, question, options, answer, explanation FROM questions WHERE level = ? AND tier = ? AND q_type IN ('vocab', 'grammar') ORDER BY RANDOM() LIMIT ?", (level, tier, limit)).fetchall()
    else:
        rows = c.execute("SELECT id, q_type, audio_text, question, options, answer, explanation FROM questions WHERE level = ? AND tier = ? ORDER BY RANDOM() LIMIT ?", (level, tier, limit)).fetchall()
    conn.close()
    return [{"id": r[0], "type": r[1], "audio": r[2], "question": r[3], "options": json.loads(r[4]), "answer": r[5], "explanation": r[6]} for r in rows]

@st.cache_data
def generate_ca_audio(text):
    tts = gTTS(text=text, lang="fr", tld="ca")
    fp = BytesIO()
    tts.write_to_fp(fp)
    fp.seek(0)
    return fp
defaults = {
    "user_email": None, "guest_placement": None, "placement_qs": None,
    "placement_review": None, "active_qs": None, "active_key": None,
    "lesson_review": None, "used_5050": {}, "used_hint": {},
    "exam_step": 0, "exam_start": None, "exam_qs": [], "exam_scores": {}
}
for k, v in defaults.items():
    if k not in st.session_state:
        st.session_state[k] = v

st.markdown(f'<div class="maple-header"><h1>🍁 {t["app_title"]}</h1><p>Portail académique d\'immersion linguistique — Québec, Canada</p></div>', unsafe_allow_html=True)

prog = get_user_progress(st.session_state.user_email) if st.session_state.user_email else st.session_state.guest_placement

st.sidebar.markdown("### 🍁 Espace Étudiant")
if st.session_state.user_email and prog:
    l_cnt = prog["maple_leaves"]
    leaves_visual = ("🍁 " * l_cnt) + ("🍂 " * (5 - l_cnt))
    st.sidebar.markdown(f"""
    <div class="wallet-card">
        <div style="font-weight:700; color:#7F1D1D;">👤 {prog['full_name']}</div>
        <div style="font-size:1.15rem; margin:6px 0;" title="Feuilles d'érable restantes">{leaves_visual} ({l_cnt}/5)</div>
        <div style="font-size:1.2rem; font-weight:700; color:#B45309;">🍯 Réserve : {prog['syrup_liters']:.2f} L</div>
        <div style="font-size:0.78rem; color:#5C4033;">Total récolté : {prog['total_earned']:.2f} L</div>
    </div>
    """, unsafe_allow_html=True)
    if st.sidebar.button("Se déconnecter"):
        st.session_state.user_email = None
        st.session_state.guest_placement = None
        st.rerun()
else:
    st.sidebar.info("Mode invité (Test gratuit). Connectez-vous pour cumuler vos litres de sirop et vos 5 feuilles quotidiennes !")

menu = st.sidebar.radio("Navigation", [
    "1. Test de classement (40 Q)",
    "🔐 Connexion / Inscription",
    "2. Parcours B1 (100 Leçons)",
    "3. Parcours B2 (100 Leçons)",
    "🏆 Classement des Érablières",
    "4. Examen Officiel TEFAQ / TCF B2"
])

def render_review_list(review_items):
    st.markdown("### 📋 Révision détaillée de vos réponses")
    for idx, item in enumerate(review_items):
        is_ok = item["user_ans"] == item["correct_ans"]
        icon = "✅" if is_ok else "❌"
        st.markdown(f"**{idx+1}. {item['question']}**")
        if is_ok:
            st.markdown(f"<span style='color:#15803D;'>{icon} Votre réponse : <b>{item['user_ans']}</b></span>", unsafe_allow_html=True)
        else:
            u_txt = item['user_ans'] if item['user_ans'] else "Aucune réponse"
            st.markdown(f"<span style='color:#B91C1C;'>{icon} Votre réponse : <b>{u_txt}</b></span> · <span style='color:#15803D;'>Bonne réponse : <b>{item['correct_ans']}</b></span>", unsafe_allow_html=True)
        with st.expander("💡 Voir l'explication (Pourquoi ?)"):
            st.write(item["explanation"])
        st.markdown("---")

if menu == "1. Test de classement (40 Q)":
    if st.session_state.placement_qs is None:
        conn = get_db()
        rows = conn.execute("SELECT id, question, options, answer, explanation FROM questions WHERE level='PLACEMENT' ORDER BY RANDOM() LIMIT 40").fetchall()
        conn.close()
        st.session_state.placement_qs = [{"id": r[0], "question": r[1], "options": json.loads(r[2]), "answer": r[3], "explanation": r[4]} for r in rows]

    p_qs = st.session_state.placement_qs
    st.subheader(f"🍂 {t['welcome_placement']} (40 questions aléatoires)")

    if st.session_state.placement_review:
        res = st.session_state.placement_review
        render_maple_syrup_bottle(res["score"], "Résultat du Test de classement", res["earned_l"])
        if res["score"] < 60:
            st.error(t["fail_msg"].format(score=int(res["score"])))
        elif res["score"] <= 80:
            st.success(t["b1_msg"].format(score=int(res["score"])))
        else:
            st.success(t["b2_msg"].format(score=int(res["score"])))

        if not st.session_state.user_email and res["score"] >= 60:
            st.warning("🔐 **Étape suivante :** Créez votre compte dans **« Connexion / Inscription »** pour sauvegarder vos litres de sirop et vos leçons !")

        if st.button("🔄 Refaire un nouveau tirage de 40 questions"):
            st.session_state.placement_qs = None
            st.session_state.placement_review = None
            st.rerun()

        render_review_list(res["items"])
    else:
        with st.form("placement_form"):
            user_answers = {}
            for idx, q in enumerate(p_qs):
                user_answers[idx] = st.radio(f"**{idx+1}. {q['question']}**", q["options"], index=None, key=f"pt_{q['id']}_{idx}")
                st.markdown("---")
            if st.form_submit_button(f"🍁 {t['submit_btn']}"):
                correct = sum(1 for idx, q in enumerate(p_qs) if user_answers[idx] == q["answer"])
                score = (correct / 40) * 100
                earned_l = round(score / 100.0, 2) if score >= 60 else 0.0
                review_items = [{"question": q["question"], "user_ans": user_answers[idx], "correct_ans": q["answer"], "explanation": q["explanation"]} for idx, q in enumerate(p_qs)]
                st.session_state.placement_review = {"score": score, "earned_l": earned_l, "items": review_items}

                if st.session_state.user_email:
                    update_user_progress(st.session_state.user_email, placement_done=True, access_blocked=(score < 60),
                                         b1_lesson=(100 if score > 80 else 1), b2_unlocked=(score > 80))
                    if earned_l > 0:
                        add_syrup(st.session_state.user_email, earned_l)
                else:
                    st.session_state.guest_placement = {
                        "placement_done": True, "access_blocked": score < 60,
                        "b1_lesson": 100 if score > 80 else 1, "b2_unlocked": score > 80,
                        "b2_lesson": 1, "final_unlocked": False,
                        "syrup_liters": earned_l, "total_earned": earned_l, "maple_leaves": 5
                    }
                st.rerun()
