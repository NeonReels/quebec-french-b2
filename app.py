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
            cnt = conn.execute("SELECT COUNT(*) FROM questions WHERE level='PLACEMENT' AND tier=1").fetchone()[0]
            conn.close()
            if "maple_leaves" not in u_cols or "explanation" not in q_cols or cnt < 750:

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
.stApp, html, body, [class*="css"] { font-family: 'Lora', 'Georgia', serif !important; background-color: #F5EFE6 !important; color: #1C140D !important; }
h1, h2, h3, .stSubheader { font-family: 'Merriweather', 'Georgia', serif !important; color: #7F1D1D !important; font-weight: 700 !important; }
.maple-header { background: linear-gradient(135deg, #7F1D1D 0%, #9B2226 100%); color: #FAF7F2; padding: 22px 24px; border-radius: 14px; border-bottom: 5px solid #CA6702; margin-bottom: 20px; box-shadow: 0 6px 16px rgba(127, 29, 29, 0.22); }
.maple-header h1 { color: #FAF7F2 !important; margin: 0; font-size: 1.7rem; }
.maple-header p { color: #FDE68A !important; margin: 6px 0 0 0; font-style: italic; font-size: 0.95rem; }
div[data-testid="stForm"] { background-color: #FFFDF9 !important; border: 1.5px solid #D5C3AA !important; border-left: 6px solid #9B2226 !important; border-radius: 12px; padding: 20px; box-shadow: 0 4px 12px rgba(28, 20, 13, 0.08); }
div[data-testid="stRadio"] > label p { color: #7F1D1D !important; font-size: 1.08rem !important; font-weight: 700 !important; line-height: 1.45 !important; }
div[data-testid="stRadio"] div[role="radiogroup"] label { background-color: #F7F1E5 !important; border: 1.5px solid #D6C5AE !important; border-radius: 9px !important; padding: 10px 14px !important; margin-bottom: 7px !important; }
div[data-testid="stRadio"] div[role="radiogroup"] label p { color: #1A120B !important; font-size: 1.02rem !important; font-weight: 600 !important; }
.stMarkdown p, .stText, label { color: #1C140D !important; }
.stButton > button, div[data-testid="stFormSubmitButton"] > button { background-color: #9B2226 !important; color: #FFFFFF !important; font-family: 'Merriweather', serif !important; border: none !important; border-radius: 8px !important; padding: 10px 18px !important; font-weight: 700 !important; }
.stButton > button p, div[data-testid="stFormSubmitButton"] > button p { color: #FFFFFF !important; }
.stButton > button:hover, div[data-testid="stFormSubmitButton"] > button:hover { background-color: #7F1D1D !important; }
section[data-testid="stSidebar"] { background-color: #EFE6D8 !important; border-right: 1.5px solid #D5C3AA; }
section[data-testid="stSidebar"] p, section[data-testid="stSidebar"] label { color: #1C140D !important; font-weight: 600 !important; }
.syrup-box { background: #FFFDF9 !important; border: 2px solid #C8B296 !important; border-radius: 14px; padding: 18px; text-align: center; margin: 16px 0; }
.wallet-card { background: #FFF8EB !important; border: 2px solid #D97706 !important; border-radius: 10px; padding: 12px; margin-bottom: 14px; text-align: center; }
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
    st.sidebar.markdown("""
    <div style="background:#FFFDF9; border:2px solid #9B2226; border-radius:14px; padding:14px; text-align:center; box-shadow:0 4px 10px rgba(127,29,29,0.08); margin-bottom:12px;">
        <svg width="86" height="86" viewBox="0 0 100 100" xmlns="http://w3.org">
            <!-- ყურები -->
            <circle cx="28" cy="40" r="9" fill="#6F4E37"/>
            <circle cx="72" cy="40" r="9" fill="#6F4E37"/>
            <!-- თავი -->
            <ellipse cx="50" cy="56" rx="28" ry="25" fill="#8B5A2B"/>
            <!-- ლოყები -->
            <ellipse cx="38" cy="64" rx="9" ry="7" fill="#D2B48C"/>
            <ellipse cx="62" cy="64" rx="9" ry="7" fill="#D2B48C"/>
            <!-- თვალები -->
            <circle cx="40" cy="50" r="3.5" fill="#1E1B18"/>
            <circle cx="60" cy="50" r="3.5" fill="#1E1B18"/>
            <circle cx="41" cy="49" r="1.2" fill="#FFFFFF"/>
            <circle cx="61" cy="49" r="1.2" fill="#FFFFFF"/>
            <!-- ცხვირი და კბილები -->
            <ellipse cx="50" cy="58" rx="5" ry="3.5" fill="#3E2723"/>
            <rect x="46" y="65" width="3.5" height="6" rx="1" fill="#FFFFFF"/>
            <rect x="50.5" y="65" width="3.5" height="6" rx="1" fill="#FFFFFF"/>
            <!-- კვებეკური წითელი ქუდი (Tuque) -->
            <path d="M24,42 C24,20 76,20 76,42 Z" fill="#9B2226"/>
            <rect x="22" y="38" width="56" height="7" rx="3" fill="#FAF7F2" stroke="#9B2226" stroke-width="1.5"/>
            <circle cx="50" cy="17" r="7" fill="#CA6702"/>
        </svg>
        <div style="font-family:'Merriweather',serif; font-weight:700; color:#7F1D1D; font-size:0.9rem; margin-top:4px;">
            🐾 Fred la Marmotte du Québec
        </div>
        <div style="background:#F3E9DC; border-radius:10px; padding:10px; margin-top:8px; font-size:0.85rem; color:#2B2118; font-style:italic; border-left:3px solid #CA6702; text-align:left;">
            « Allô ! Moi c'est Fred. Passe ton test gratuit, puis connecte-toi pour récolter ton sirop d'érable et garder tes 5 feuilles rouges chaque jour ! »
        </div>
    </div>
    """, unsafe_allow_html=True)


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
        rows_a2 = conn.execute("SELECT id, question, options, answer, explanation FROM questions WHERE level='PLACEMENT' AND tier=1 ORDER BY RANDOM() LIMIT 30").fetchall()
        rows_b1 = conn.execute("SELECT id, question, options, answer, explanation FROM questions WHERE level='PLACEMENT' AND tier=2 ORDER BY RANDOM() LIMIT 10").fetchall()
        conn.close()
        rows = rows_a2 + rows_b1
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

elif menu == "🔐 Connexion / Inscription":
    st.subheader("🍁 Compte Étudiant — Sauvegarde et Réserve de Sirop")
    tab1, tab2 = st.tabs(["Créer un compte (Inscription)", "Se connecter (Connexion)"])

    with tab1:
        with st.form("register_form"):
            r_name = st.text_input("Prénom et Nom complet :")
            r_email = st.text_input("Adresse courriel (Email) :").strip().lower()
            r_pass = st.text_input("Mot de passe :", type="password")
            if st.form_submit_button("🍁 Créer mon compte"):
                if not r_name or not r_email or len(r_pass) < 4:
                    st.error("Veuillez remplir tous les champs (mot de passe de 4 caractères minimum).")
                else:
                    conn = get_db()
                    exists = conn.execute("SELECT email FROM users WHERE email=?", (r_email,)).fetchone()
                    if exists:
                        st.error("Ce courriel est déjà utilisé.")
                    else:
                        gp = st.session_state.guest_placement or {"placement_done": False, "access_blocked": False, "b1_lesson": 1, "b2_unlocked": False, "b2_lesson": 1, "final_unlocked": False, "syrup_liters": 0.0, "total_earned": 0.0}
                        conn.execute(
                            "INSERT INTO users (email, full_name, password_hash, placement_done, access_blocked, b1_lesson, b2_unlocked, b2_lesson, final_unlocked, syrup_liters, total_earned, maple_leaves, last_leaf_date) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 5, ?)",
                            (r_email, r_name, hash_pw(r_pass), int(gp["placement_done"]), int(gp["access_blocked"]), gp["b1_lesson"], int(gp["b2_unlocked"]), gp["b2_lesson"], int(gp["final_unlocked"]), gp.get("syrup_liters", 0.0), gp.get("total_earned", 0.0), get_qc_date())
                        )
                        conn.commit()
                        st.session_state.user_email = r_email
                        st.success(f"Bienvenue {r_name} ! Votre réserve ({gp.get('syrup_liters', 0.0):.2f} L) et vos 5 feuilles d'érable sont activées.")
                        time.sleep(1)
                        st.rerun()
                    conn.close()

    with tab2:
        with st.form("login_form"):
            l_email = st.text_input("Adresse courriel :").strip().lower()
            l_pass = st.text_input("Mot de passe :", type="password")
            if st.form_submit_button("🍁 Se connecter"):
                conn = get_db()
                row = conn.execute("SELECT password_hash FROM users WHERE email=?", (l_email,)).fetchone()
                conn.close()
                if row and row[0] == hash_pw(l_pass):
                    st.session_state.user_email = l_email
                    st.success("Connexion réussie !")
                    time.sleep(1)
                    st.rerun()
                else:
                    st.error("Courriel ou mot de passe incorrect.")
elif menu in ["2. Parcours B1 (100 Leçons)", "3. Parcours B2 (100 Leçons)"]:
    if not st.session_state.user_email:
        st.warning("🔐 **Connexion requise :** Connectez-vous pour accéder aux leçons et utiliser vos litres de sirop.")
    elif not prog or not prog["placement_done"] or prog["access_blocked"]:
        st.warning(f"🔒 {t['locked_msg']}")
    elif menu == "3. Parcours B2 (100 Leçons)" and not prog["b2_unlocked"]:
        st.warning("🔒 Ce parcours se débloque après les 100 leçons B1 ou un score > 80% au test de classement.")
    elif prog["maple_leaves"] <= 0:
        st.error("🍂 **Vous avez épuisé vos 5 feuilles d'érable rouges aujourd'hui !** (5 échecs < 60%).\n\nRevenez demain (heure du Québec) : vos 5 feuilles d'érable seront automatiquement rechargées.")
    else:
        level = "B1" if "B1" in menu else "B2"
        current_max = prog["b1_lesson"] if level == "B1" else prog["b2_lesson"]
        col_lesson = "b1_lesson" if level == "B1" else "b2_lesson"
        next_unlock_col = "b2_unlocked" if level == "B1" else "final_unlocked"

        tier_now = ((current_max - 1) // 5) + 1
        st.subheader(f"🍁 Programme intensif {level} — 100 Leçons (Palier {tier_now}/20)")
        st.progress(min(100, current_max) / 100)

        sel = st.selectbox(f"Choisissez une leçon {level} :", list(range(1, current_max + 1)), index=current_max - 1,
                           format_func=lambda x: f"Leçon {x}/100 · Palier {((x-1)//5)+1} {'🎧 + Dialogues' if x > 5 else '(Bases)'}", key=f"sel_{level}")

        k_id = f"{level}_{sel}"
        if st.session_state.active_key != k_id or st.session_state.active_qs is None:
            st.session_state.active_key = k_id
            st.session_state.active_qs = fetch_questions(level, sel, 20)
            st.session_state.lesson_review = None
            st.session_state.used_5050 = {}
            st.session_state.used_hint = {}

        if st.session_state.lesson_review and st.session_state.lesson_review["key"] == k_id:
            l_res = st.session_state.lesson_review
            render_maple_syrup_bottle(l_res["pct"], f"Récolte Leçon {sel} ({level})", l_res.get("earned_l", 0.0))

            if l_res["pct"] >= 80:
                st.success(f"Bravo ! Score : {int(l_res['pct'])}% ({l_res['correct']}/20). La leçon suivante est débloquée !")
            elif l_res["pct"] == 75 and not l_res.get("shield_used", False):
                st.warning("Score : 75% (15/20) — Il ne manquait qu'une seule bonne réponse !")
                if prog["syrup_liters"] >= 1.50:
                    if st.button("🛡️ Utiliser le Bouclier de Sirop (1.50 L) pour valider cette leçon quand même"):
                        if spend_syrup(st.session_state.user_email, 1.50):
                            l_res["shield_used"] = True
                            if sel == current_max and current_max < 100:
                                update_user_progress(st.session_state.user_email, **{col_lesson: current_max + 1})
                            elif sel == 100:
                                update_user_progress(st.session_state.user_email, **{next_unlock_col: True})
                            st.success("🛡️ Bouclier activé ! La leçon suivante est débloquée.")
                            time.sleep(1.2)
                            st.rerun()
                else:
                    st.info("Vous avez besoin de 1.50 L de sirop pour activer le Bouclier de pardon (75%).")
            elif l_res["pct"] < 60:
                rem_l = l_res.get("leaves_left", prog["maple_leaves"])
                st.error(f"🍂 **Échec (< 60%) : Vous avez perdu 1 feuille d'érable rouge !** Feuilles restantes aujourd'hui : **{rem_l} / 5**.")
            else:
                st.warning(f"Score : {int(l_res['pct'])}% ({l_res['correct']}/20). Il faut au moins 80% pour avancer, mais vous conservez votre feuille d'érable (score ≥ 60%).")

            if prog["maple_leaves"] > 0:
                if st.button("➡️ Continuer / Nouvel essai avec de nouvelles questions"):
                    st.session_state.active_qs = None
                    st.session_state.lesson_review = None
                    st.rerun()
            else:
                st.error("🍂 **Plus aucune feuille d'érable disponible pour aujourd'hui.** Revenez demain !")

            render_review_list(l_res["items"])
        else:
            qs = st.session_state.active_qs
            st.info(f"🍁 Feuilles d'érable : **{prog['maple_leaves']}/5** (1 feuille perdue si score < 60%) · Aides : **🎯 50/50 (0.50 L)** · **💡 Indice (0.75 L)** · **🛡️ Bouclier (1.50 L)**")

            ans_map = {}
            for idx, q in enumerate(qs):
                q_uid = f"{k_id}_{q['id']}_{idx}"
                st.markdown(f"**Question {idx+1} / 20**")
                if q["type"] == "audio" and q["audio"]:
                    st.caption("🎧 Écoutez l'extrait audio (Accent québécois) :")
                    st.audio(generate_ca_audio(q["audio"]), format="audio/mp3")

                c1, c2 = st.columns(2)
                with c1:
                    if q_uid not in st.session_state.used_5050:
                        if st.button("🎯 50/50 (0.50 L)", key=f"btn50_{q_uid}"):
                            if spend_syrup(st.session_state.user_email, 0.50):
                                wrongs = [o for o in q["options"] if o != q["answer"]]
                                kept_wrong = random.choice(wrongs)
                                st.session_state.used_5050[q_uid] = [o for o in q["options"] if o in (q["answer"], kept_wrong)]
                                st.rerun()
                            else:
                                st.toast("❌ Pas assez de sirop (0.50 L requis) !")
                with c2:
                    if q_uid not in st.session_state.used_hint:
                        if st.button("💡 Indice (0.75 L)", key=f"btnhint_{q_uid}"):
                            if spend_syrup(st.session_state.user_email, 0.75):
                                st.session_state.used_hint[q_uid] = q["explanation"]
                                st.rerun()
                            else:
                                st.toast("❌ Pas assez de sirop (0.75 L requis) !")

                if q_uid in st.session_state.used_hint:
                    st.info(f"💡 **Indice :** {st.session_state.used_hint[q_uid]}")

                display_opts = st.session_state.used_5050.get(q_uid, q["options"])
                ans_map[idx] = st.radio(q["question"], display_opts, index=None, key=f"rad_{q_uid}")
                st.markdown("---")

            if st.button(f"🍁 Valider la Leçon {sel} ({level})", type="primary"):
                correct = sum(1 for idx, q in enumerate(qs) if ans_map[idx] == q["answer"])
                pct = (correct / 20) * 100
                earned_l = round(pct / 100.0, 2) if pct >= 80 else 0.0
                if earned_l > 0:
                    add_syrup(st.session_state.user_email, earned_l)

                leaves_left = prog["maple_leaves"]
                if pct < 60:
                    leaves_left = lose_one_leaf(st.session_state.user_email)

                rev_items = [{"question": q["question"], "user_ans": ans_map[idx], "correct_ans": q["answer"], "explanation": q["explanation"]} for idx, q in enumerate(qs)]
                st.session_state.lesson_review = {
                    "key": k_id, "pct": pct, "correct": correct,
                    "earned_l": earned_l, "leaves_left": leaves_left,
                    "items": rev_items
                }
                if pct >= 80:
                    if sel == current_max and current_max < 100:
                        update_user_progress(st.session_state.user_email, **{col_lesson: current_max + 1})
                    elif sel == 100:
                        update_user_progress(st.session_state.user_email, **{next_unlock_col: True})
                st.rerun()

elif menu == "🏆 Classement des Érablières":
    st.subheader("🏆 Classement Officiel — Récolte de Sirop d'Érable")
    st.caption("Le classement est basé sur le volume total de sirop d'érable récolté au fil des leçons et examens.")
    conn = get_db()
    leaders = conn.execute("SELECT full_name, total_earned, b1_lesson, b2_unlocked, b2_lesson, final_unlocked FROM users ORDER BY total_earned DESC LIMIT 20").fetchall()
    conn.close()
    if not leaders:
        st.info("Aucun étudiant inscrit pour le moment.")
    else:
        for rank, row in enumerate(leaders, 1):
            medal = "🥇" if rank == 1 else ("🥈" if rank == 2 else ("🥉" if rank == 3 else f"#{rank}"))
            lvl_tag = "🎓 Diplômé B2" if row[5] else (f"🌿 B2 · Leçon {row[4]}" if row[3] else f"🌱 B1 · Leçon {row[2]}")
            st.markdown(f"**{medal} {row[0]}** — **`{row[1]:.2f} L`** de sirop · *{lvl_tag}*")
            st.markdown("---")

elif menu == "4. Examen Officiel TEFAQ / TCF B2":
    if not st.session_state.user_email or not prog or not prog["final_unlocked"]:
        st.warning("🔒 L'examen officiel se débloque après avoir validé les 100 leçons B2 sur votre compte étudiant.")
    else:
        st.subheader(f"🍁 Simulation Officielle TEFAQ / TCF B2 — Candidat : {prog['full_name']}")
        step = st.session_state.exam_step
        if step == 0:
            st.info("Structure officielle MIFI : Compréhension orale (40 min) · Compréhension écrite (60 min) · Expression écrite (60 min) · Expression orale (15 min).")
            if st.button("🍁 Démarrer l'Épreuve 1 : Compréhension orale (40 min)"):
                st.session_state.exam_step = 1
                st.session_state.exam_start = time.time()
                st.session_state.exam_qs = fetch_questions("B2", 100, 40, force_type="audio")
                st.rerun()
        elif step == 1 or step == 2:
            title_ep = "Épreuve 1 : Compréhension orale (40 min)" if step == 1 else "Épreuve 2 : Compréhension écrite (60 min)"
            limit_sec = 40 * 60 if step == 1 else 60 * 60
            rem = limit_sec - int(time.time() - st.session_state.exam_start)
            mins, secs = divmod(max(0, rem), 60)
            st.warning(f"⏱️ **{title_ep}** — Temps restant : **{mins:02d}:{secs:02d}**")
            with st.form(f"off_ep_{step}"):
                ep_ans = {}
                for i, q in enumerate(st.session_state.exam_qs):
                    st.markdown(f"**Item {i+1} / 40**")
                    if step == 1 and q["audio"]:
                        st.audio(generate_ca_audio(q["audio"]), format="audio/mp3")
                    ep_ans[i] = st.radio(q["question"], q["options"], index=None, key=f"off_{step}_{i}")
                    st.markdown("---")
                if st.form_submit_button("🍁 Valider et passer à l'épreuve suivante"):
                    correct = 0 if rem <= 0 else sum(1 for i, q in enumerate(st.session_state.exam_qs) if ep_ans[i] == q["answer"])
                    st.session_state.exam_scores[f"ep_{step}"] = int(100 + (correct / 40) * 599)
                    if step == 1:
                        st.session_state.exam_step = 2
                        st.session_state.exam_start = time.time()
                        st.session_state.exam_qs = fetch_questions("B2", 100, 40, force_type="grammar")
                    else:
                        st.session_state.exam_step = 3
                        st.session_state.exam_start = time.time()
                    st.rerun()
        elif step == 3:
            rem = (60 * 60) - int(time.time() - st.session_state.exam_start)
            mins, secs = divmod(max(0, rem), 60)
            st.warning(f"⏱️ **Épreuve 3 : Expression écrite (60 min)** — Temps restant : **{mins:02d}:{secs:02d}**")
            with st.form("off_ep_3"):
                txt_a = st.text_area("Tâche A (60 mots min.) — Suite d'un fait divers à Montréal :", height=140)
                txt_b = st.text_area("Tâche B (120 mots min.) — Argumentation sur le télétravail au Québec :", height=200)
                if st.form_submit_button("🍁 Soumettre et passer à l'Expression orale"):
                    wa, wb = len(txt_a.split()), len(txt_b.split())
                    st.session_state.exam_scores["ep_3"] = 7 if (rem <= 0 or wa < 50 or wb < 100) else min(20, 10 + (wa >= 60)*3 + (wb >= 120)*4)
                    st.session_state.exam_step = 4
                    st.session_state.exam_start = time.time()
                    st.rerun()
        elif step == 4:
            rem = (15 * 60) - int(time.time() - st.session_state.exam_start)
            mins, secs = divmod(max(0, rem), 60)
            st.warning(f"⏱️ **Épreuve 4 : Expression orale (15 min)** — Temps restant : **{mins:02d}:{secs:02d}**")
            with st.form("off_ep_4"):
                oral_prep = st.text_area("Transcrivez vos arguments et questions (Section A + Section B, 80 mots min.) :", height=180)
                if st.form_submit_button("🍁 Terminer l'examen et voir mon attestation"):
                    st.session_state.exam_scores["ep_4"] = 14 if (rem > 0 and len(oral_prep.split()) >= 70) else 8
                    st.session_state.exam_step = 5
                    st.rerun()
        elif step == 5:
            sc = st.session_state.exam_scores
            co, ce, ee, eo = sc.get("ep_1", 0), sc.get("ep_2", 0), sc.get("ep_3", 0), sc.get("ep_4", 0)
            passed_b2 = (co >= 400 and ce >= 400 and ee >= 10 and eo >= 10)
            avg_pct = int(((co/699)*100 + (ce/699)*100 + (ee/20)*100 + (eo/20)*100) / 4)
            bonus_l = 5.0 if passed_b2 else 0.0
            if bonus_l > 0 and not st.session_state.exam_scores.get("bonus_paid"):
                add_syrup(st.session_state.user_email, bonus_l)
                st.session_state.exam_scores["bonus_paid"] = True
            render_maple_syrup_bottle(avg_pct, f"Attestation Officielle — {prog['full_name']}", bonus_l if bonus_l > 0 else None)
            st.write(f"- **Compréhension orale :** {co} / 699")
            st.write(f"- **Compréhension écrite :** {ce} / 699")
            st.write(f"- **Expression écrite :** {ee} / 20")
            st.write(f"- **Expression orale :** {eo} / 20")
            if passed_b2:
                st.balloons()
                st.success(f"🍁 FÉLICITATIONS {prog['full_name']} ! Niveau B2 validé (+5.00 L de sirop d'or ajoutés) !")
            else:
                st.error("Seuil minimal B2 non atteint dans toutes les épreuves.")
            if st.button("🔄 Repasser une session officielle"):
                st.session_state.exam_step = 0
                st.session_state.exam_scores = {}
                st.rerun()
