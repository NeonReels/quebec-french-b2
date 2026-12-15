import streamlit as st
import sqlite3
import json
import time
from io import BytesIO
from gtts import gTTS
import os
if not os.path.exists("quebec_b1.db"):
    import generate_db
    generate_db.build_database()

st.set_page_config(page_title="TEFAQ / TCF Québec B2 🍁", page_icon="🍁", layout="centered")

st.markdown("""
<style>
@import url('https://googleapis.com');
html, body, [class*="css"] { font-family: 'Lora', 'Georgia', serif !important; background-color: #FAF7F2; color: #2B2118; }
h1, h2, h3, .stSubheader { font-family: 'Merriweather', 'Georgia', serif !important; color: #7F1D1D !important; font-weight: 700 !important; }
.maple-header { background: linear-gradient(135deg, #7F1D1D 0%, #9B2226 100%); color: #FAF7F2; padding: 24px 28px; border-radius: 12px; border-bottom: 4px solid #CA6702; margin-bottom: 24px; box-shadow: 0 4px 12px rgba(127, 29, 29, 0.15); }
.maple-header h1 { color: #FAF7F2 !important; margin: 0; font-size: 1.8rem; }
.maple-header p { color: #F3E9DC; margin: 6px 0 0 0; font-style: italic; font-size: 0.95rem; }
div[data-testid="stForm"] { background-color: #FFFFFF; border: 1px solid #E2D6C5; border-left: 5px solid #9B2226; border-radius: 10px; padding: 22px; box-shadow: 0 2px 8px rgba(43, 33, 24, 0.05); }
.stButton > button, div[data-testid="stFormSubmitButton"] > button { background-color: #9B2226 !important; color: #FFFFFF !important; font-family: 'Merriweather', serif !important; border: none !important; border-radius: 8px !important; padding: 10px 24px !important; font-weight: 600 !important; }
.stButton > button:hover, div[data-testid="stFormSubmitButton"] > button:hover { background-color: #7F1D1D !important; }
section[data-testid="stSidebar"] { background-color: #F3ECE1 !important; border-right: 1px solid #DFD3C3; }
.status-badge { display: inline-block; background-color: #EFE5D8; color: #7F1D1D; border: 1px solid #D5C3AA; padding: 6px 14px; border-radius: 20px; font-size: 0.88rem; font-weight: 600; margin-bottom: 16px; }
.exam-card { background-color: #FFFDF9; border: 2px solid #9B2226; border-radius: 10px; padding: 18px; margin-bottom: 16px; }
</style>
""", unsafe_allow_html=True)

def load_json(filename):
    with open(filename, "r", encoding="utf-8") as f:
        return json.load(f)

langs = load_json("languages.json")
data = load_json("data.json")
t = langs["fr"]

def get_db():
    return sqlite3.connect("quebec_b1.db")

def get_progress():
    conn = get_db()
    c = conn.cursor()
    c.execute("INSERT OR IGNORE INTO user_progress (user_id) VALUES ('default_student')")
    conn.commit()
    row = c.execute("SELECT placement_done, access_blocked, b1_lesson, b2_unlocked, b2_lesson, final_unlocked FROM user_progress WHERE user_id='default_student'").fetchone()
    conn.close()
    return {
        "placement_done": bool(row[0]), "access_blocked": bool(row[1]),
        "b1_lesson": row[2], "b2_unlocked": bool(row[3]),
        "b2_lesson": row[4], "final_unlocked": bool(row[5])
    }

def update_progress(**kwargs):
    conn = get_db()
    c = conn.cursor()
    for k, v in kwargs.items():
        val = int(v) if isinstance(v, bool) else v
        c.execute(f"UPDATE user_progress SET {k} = ? WHERE user_id='default_student'", (val,))
    conn.commit()
    conn.close()

def fetch_questions(level, lesson_num, limit=20, force_type=None):
    tier = min(20, ((lesson_num - 1) // 5) + 1)
    conn = get_db()
    c = conn.cursor()
    if force_type:
        rows = c.execute("SELECT id, q_type, audio_text, question, options, answer FROM questions WHERE level = ? AND q_type = ? ORDER BY RANDOM() LIMIT ?", (level, force_type, limit)).fetchall()
    elif lesson_num <= 5:
        rows = c.execute("SELECT id, q_type, audio_text, question, options, answer FROM questions WHERE level = ? AND tier = ? AND q_type IN ('vocab', 'grammar') ORDER BY RANDOM() LIMIT ?", (level, tier, limit)).fetchall()
    else:
        rows = c.execute("SELECT id, q_type, audio_text, question, options, answer FROM questions WHERE level = ? AND tier = ? ORDER BY RANDOM() LIMIT ?", (level, tier, limit)).fetchall()
    conn.close()
    return [{"id": r[0], "type": r[1], "audio": r[2], "question": r[3], "options": json.loads(r[4]), "answer": r[5]} for r in rows]

@st.cache_data
def generate_ca_audio(text):
    tts = gTTS(text=text, lang="fr", tld="ca")
    fp = BytesIO()
    tts.write_to_fp(fp)
    fp.seek(0)
    return fp

prog = get_progress()
for k, default in [("active_qs", None), ("active_key", None), ("exam_step", 0), ("exam_start", None), ("exam_qs", []), ("exam_scores", {})]:
    if k not in st.session_state:
        st.session_state[k] = default

st.markdown(f'<div class="maple-header"><h1>🍁 {t["app_title"]}</h1><p>Portail académique d\'immersion linguistique — Québec, Canada (200 000 exercices)</p></div>', unsafe_allow_html=True)

if prog["access_blocked"]:
    status_txt = "🔒 Accès restreint (< 60% au test de classement)"
elif prog["final_unlocked"]:
    status_txt = "🍁 B1 & B2 validés — Éligible à l'examen officiel TEFAQ / TCF Québec"
elif prog["b2_unlocked"]:
    status_txt = f"🌿 Parcours B2 : Leçon {prog['b2_lesson']} / 100 (Palier {(prog['b2_lesson']-1)//5 + 1}/20)"
elif prog["placement_done"]:
    status_txt = f"🌱 Parcours B1 : Leçon {prog['b1_lesson']} / 100 (Palier {(prog['b1_lesson']-1)//5 + 1}/20)"
else:
    status_txt = "📝 Étape requise : Test de classement (40 questions)"

st.markdown(f'<div class="status-badge">{status_txt}</div>', unsafe_allow_html=True)

st.sidebar.markdown("### 🍁 Navigation")
menu = st.sidebar.radio("Navigation", [
    "1. Test de classement (40 Q)",
    "2. Parcours B1 (100 Leçons)",
    "3. Parcours B2 (100 Leçons)",
    "4. Examen Officiel TEFAQ / TCF B2"
], label_visibility="collapsed")

def render_lesson_module(level, current_max, col_lesson, next_unlock_col):
    tier_now = ((current_max - 1) // 5) + 1
    st.subheader(f"🍁 Programme intensif {level} — 100 Leçons (Difficulté : Palier {tier_now}/20)")
    st.progress(min(100, current_max) / 100)
    sel = st.selectbox(f"Leçon {level} débloquée :", list(range(1, current_max + 1)), index=current_max - 1,
                       format_func=lambda x: f"Leçon {x}/100 · Palier {((x-1)//5)+1} {'🎧 + Dialogues' if x > 5 else '(Bases)'}", key=f"sel_{level}")
    k_id = f"{level}_{sel}"
    if st.session_state.active_key != k_id or st.session_state.active_qs is None:
        st.session_state.active_key = k_id
        st.session_state.active_qs = fetch_questions(level, sel, 20)
    qs = st.session_state.active_qs
    st.info(f"🎯 Seuil de réussite requis : **80% minimum (16 / 20 bonnes réponses)** pour débloquer la suite.")
    with st.form(f"form_{k_id}"):
        ans_map = {}
        for idx, q in enumerate(qs):
            st.markdown(f"**Question {idx+1} / 20**")
            if q["type"] == "audio" and q["audio"]:
                st.caption("🎧 Écoutez l'extrait audio (Accent québécois) :")
                st.audio(generate_ca_audio(q["audio"]), format="audio/mp3")
            ans_map[idx] = st.radio(q["question"], q["options"], index=None, key=f"r_{k_id}_{q['id']}_{idx}")
            st.markdown("---")
        if st.form_submit_button(f"🍁 Soumettre la Leçon {sel} ({level})"):
            correct = sum(1 for idx, q in enumerate(qs) if ans_map[idx] == q["answer"])
            pct = (correct / 20) * 100
            if pct >= 80:
                st.balloons()
                st.success(f"Félicitations ! Score : {int(pct)}% ({correct}/20). Leçon {sel} validée !")
                if sel == current_max and current_max < 100:
                    update_progress(**{col_lesson: current_max + 1})
                elif sel == 100:
                    update_progress(**{next_unlock_col: True})
                st.session_state.active_qs = None
                time.sleep(1.5)
                st.rerun()
            else:
                st.error(f"Score : {int(pct)}% ({correct}/20). Minimum 80% requis. De nouvelles questions aléatoires ont été tirées !")
                st.session_state.active_qs = None
                time.sleep(2)
                st.rerun()

if menu == "1. Test de classement (40 Q)":
    st.subheader(f"🍂 {t['welcome_placement']} ({len(data['placement_test'])} questions)")
    with st.form("placement_form"):
        user_answers = {}
        for idx, q in enumerate(data["placement_test"]):
            user_answers[idx] = st.radio(f"**{idx+1}. {q['question']}**", q["options"], index=None, key=f"pt_{idx}")
            st.markdown("---")
        if st.form_submit_button(f"🍁 {t['submit_btn']}"):
            correct = sum(1 for idx, q in enumerate(data["placement_test"]) if user_answers[idx] == q["answer"])
            score = (correct / len(data["placement_test"])) * 100
            if score < 60:
                update_progress(placement_done=True, access_blocked=True, b2_unlocked=False)
                st.error(t["fail_msg"].format(score=int(score)))
            elif 60 <= score <= 80:
                update_progress(placement_done=True, access_blocked=False, b1_lesson=1, b2_unlocked=False)
                st.success(t["b1_msg"].format(score=int(score)))
            else:
                update_progress(placement_done=True, access_blocked=False, b1_lesson=100, b2_unlocked=True, b2_lesson=1)
                st.success(t["b2_msg"].format(score=int(score)))

elif menu == "2. Parcours B1 (100 Leçons)":
    if not prog["placement_done"] or prog["access_blocked"]:
        st.warning(f"🔒 {t['locked_msg']}")
    else:
        render_lesson_module("B1", prog["b1_lesson"], "b1_lesson", "b2_unlocked")

elif menu == "3. Parcours B2 (100 Leçons)":
    if not prog["b2_unlocked"]:
        st.warning("🔒 Ce parcours se débloque après les 100 leçons B1 ou un score > 80% au test de classement.")
    else:
        render_lesson_module("B2", prog["b2_lesson"], "b2_lesson", "final_unlocked")

elif menu == "4. Examen Officiel TEFAQ / TCF B2":
    if not prog["final_unlocked"]:
        st.warning("🔒 L'examen officiel se débloque uniquement après la validation complète du niveau B2 (Leçon 100).")
    else:
        st.subheader("🍁 Simulation Officielle — TEFAQ / TCF Québec (Niveau B2)")
        st.markdown("""
        <div class="exam-card">
        <b>Structure officielle de l'examen du Ministère (MIFI Québec) :</b><br>
        1. <b>Compréhension orale :</b> 40 minutes (40 questions audio québécoises)<br>
        2. <b>Compréhension écrite :</b> 60 minutes (40 questions de lecture et grammaire)<br>
        3. <b>Expression écrite :</b> 60 minutes (2 tâches rédigées : 60 mots min. + 120 mots min.)<br>
        4. <b>Expression orale :</b> 15 minutes (Section A : Prise d'information + Section B : Argumentation)
        </div>
        """, unsafe_allow_html=True)

        step = st.session_state.exam_step
        if step == 0:
            if st.button("🍁 Démarrer la session officielle (Épreuve 1 : Compréhension orale - 40 min)"):
                st.session_state.exam_step = 1
                st.session_state.exam_start = time.time()
                st.session_state.exam_qs = fetch_questions("B2", 100, 40, force_type="audio")
                st.rerun()

        elif step == 1 or step == 2:
            title_ep = "Épreuve 1 : Compréhension orale (40 min)" if step == 1 else "Épreuve 2 : Compréhension écrite (60 min)"
            limit_sec = 40 * 60 if step == 1 else 60 * 60
            rem = limit_sec - int(time.time() - st.session_state.exam_start)
            mins, secs = divmod(max(0, rem), 60)
            st.warning(f"⏱️ **{title_ep}** — Temps officiel restant : **{mins:02d}:{secs:02d}**")
            with st.form(f"official_ep_{step}"):
                ep_ans = {}
                for i, q in enumerate(st.session_state.exam_qs):
                    st.markdown(f"**Item {i+1} / 40**")
                    if step == 1 and q["audio"]:
                        st.audio(generate_ca_audio(q["audio"]), format="audio/mp3")
                    ep_ans[i] = st.radio(q["question"], q["options"], index=None, key=f"off_{step}_{i}")
                    st.markdown("---")
                if st.form_submit_button("🍁 Valider et passer à l'épreuve suivante"):
                    if rem <= 0:
                        score_699 = 300
                    else:
                        correct = sum(1 for i, q in enumerate(st.session_state.exam_qs) if ep_ans[i] == q["answer"])
                        score_699 = int(100 + (correct / 40) * 599)
                    st.session_state.exam_scores[f"ep_{step}"] = score_699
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
            st.warning(f"⏱️ **Épreuve 3 : Expression écrite (60 min)** — Temps officiel restant : **{mins:02d}:{secs:02d}**")
            with st.form("official_ep_3"):
                st.markdown("**Tâche A (60 mots min.) :** Un autobus de la STM s'est retrouvé bloqué dans une tempête de neige à Montréal. Rédigez la suite de l'article.")
                txt_a = st.text_area("Votre texte (Tâche A) :", height=140)
                st.markdown("**Tâche B (120 mots min.) :** Le télétravail permanent nuit-il à l'intégration linguistique des nouveaux arrivants au Québec ?")
                txt_b = st.text_area("Votre texte (Tâche B) :", height=200)
                if st.form_submit_button("🍁 Soumettre les rédactions et passer à l'Expression orale"):
                    words_a, words_b = len(txt_a.split()), len(txt_b.split())
                    if rem <= 0 or words_a < 50 or words_b < 100:
                        note_20 = 7
                    else:
                        note_20 = min(20, 10 + (words_a >= 60) * 3 + (words_b >= 120) * 4)
                    st.session_state.exam_scores["ep_3"] = note_20
                    st.session_state.exam_step = 4
                    st.session_state.exam_start = time.time()
                    st.rerun()

        elif step == 4:
            rem = (15 * 60) - int(time.time() - st.session_state.exam_start)
            mins, secs = divmod(max(0, rem), 60)
            st.warning(f"⏱️ **Épreuve 4 : Expression orale (15 min)** — Temps officiel restant : **{mins:02d}:{secs:02d}**")
            st.info("🎙️ **Section A (5 min) :** Louer un appartement 4 ½ à Québec (5 questions).\n\n🎙️ **Section B (10 min) :** Convaincre un collègue de participer au bénévolat cet hiver.")
            with st.form("official_ep_4"):
                oral_prep = st.text_area("Vos arguments et questions clés (80 mots min.) :", height=180)
                if st.form_submit_button("🍁 Terminer l'examen officiel et générer l'attestation"):
                    words_o = len(oral_prep.split())
                    note_o = 14 if (rem > 0 and words_o >= 70) else 8
                    st.session_state.exam_scores["ep_4"] = note_o
                    st.session_state.exam_step = 5
                    st.rerun()

        elif step == 5:
            sc = st.session_state.exam_scores
            co, ce, ee, eo = sc.get("ep_1", 0), sc.get("ep_2", 0), sc.get("ep_3", 0), sc.get("ep_4", 0)
            passed_b2 = (co >= 400 and ce >= 400 and ee >= 10 and eo >= 10)
            st.subheader("📜 Résultats Officiels — Échelle québécoise (MIFI)")
            st.write(f"- **Compréhension orale :** {co} / 699")
            st.write(f"- **Compréhension écrite :** {ce} / 699")
            st.write(f"- **Expression écrite :** {ee} / 20")
            st.write(f"- **Expression orale :** {eo} / 20")
            if passed_b2:
                st.balloons()
                st.success("🍁 FÉLICITATIONS ! Niveau B2 (Niveau 7-8 de l'Échelle québécoise) validé !")
            else:
                st.error("Seuil minimal B2 non atteint.")
            if st.button("🔄 Repasser une nouvelle session officielle"):
                st.session_state.exam_step = 0
                st.session_state.exam_scores = {}
                st.rerun()
