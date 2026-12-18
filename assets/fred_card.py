from pathlib import Path
import streamlit as st
import streamlit.components.v1 as components

FRED_GREETING_FR = (
    "Bonjour ! Moi, c’est Fred la marmotte, un vrai Québécois de souche. "
    "Je vais t’aider à réussir tes examens de français B2 dans la bonne humeur et simplement !"
)


def speak_fred_fr(text: str = FRED_GREETING_FR, auto_play: bool = False):
    safe_text = (
        text.replace("\\", "\\\\")
        .replace("'", "\\'")
        .replace('"', '\\"')
        .replace("\n", " ")
    )
    auto_js = (
        "window.addEventListener('load', () => setTimeout(speakFred, 400));"
        if auto_play
        else ""
    )
    components.html(
        f"""
        <button onclick="speakFred()" style="
            background:#7F1D1D;color:#FAF6EE;border:1.5px solid #5C1313;border-radius:8px;
            padding:8px 16px;cursor:pointer;font-weight:600;font-family:Georgia,serif;">
            🔊 Écouter Fred (fr-CA)
        </button>
        <script>
        function speakFred() {{
            if (!('speechSynthesis' in window)) return;
            window.speechSynthesis.cancel();
            const utter = new SpeechSynthesisUtterance("{safe_text}");
            const voices = window.speechSynthesis.getVoices();
            const caVoice = voices.find(v => v.lang === 'fr-CA') || voices.find(v => v.lang.startsWith('fr'));
            if (caVoice) utter.voice = caVoice;
            utter.lang = 'fr-CA';
            utter.rate = 0.98;
            window.speechSynthesis.speak(utter);
        }}
        {auto_js}
        </script>
        """,
        height=52,
    )


def render_fred_card(
    title: str = "📜 Fred la marmotte",
    body_fr: str = FRED_GREETING_FR,
    vocab_5: list[str] | None = None,
    grammar_2: list[str] | None = None,
    video_path: str = "assets/freddy.mp4",
    auto_play: bool = False,
):
    st.markdown(
        """
        <style>
        .parchment-card {
            background: linear-gradient(180deg, #fbf3dc 0%, #f1dfb3 100%);
            border: 2px solid #c49a5a;
            border-radius: 14px;
            padding: 20px 22px;
            box-shadow: 0 8px 20px rgba(60, 38, 15, 0.14), inset 0 0 28px rgba(166, 120, 62, 0.22);
            font-family: "Lora", Georgia, "Times New Roman", serif;
            color: #3a2410;
        }
        .parchment-title {
            font-weight: 700;
            font-size: 1.15rem;
            margin-bottom: 10px;
            color: #7F1D1D;
        }
        .parchment-body {
            font-size: 1.05rem;
            line-height: 1.65;
        }
        .parchment-section {
            margin-top: 12px;
            padding-top: 10px;
            border-top: 1px dashed rgba(127, 29, 29, 0.35);
            font-size: 0.96rem;
        }
        .parchment-section ul {
            margin: 6px 0 0 0;
            padding-left: 18px;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    col_video, col_paper = st.columns([1, 1.55], vertical_alignment="center")

    with col_video:
        vid = Path(video_path)
        if vid.exists():
            st.video(str(vid), autoplay=True, loop=True, muted=True)
        else:
            st.warning("Ajoutez la vidéo : `assets/freddy.mp4`")

    with col_paper:
        extra_html = ""
        if vocab_5:
            items = "".join(f"<li>{w}</li>" for w in vocab_5[:5])
            extra_html += f"<div class='parchment-section'><strong>5 nouveaux mots :</strong><ul>{items}</ul></div>"
        if grammar_2:
            items = "".join(f"<li>{g}</li>" for g in grammar_2[:2])
            extra_html += f"<div class='parchment-section'><strong>2 règles de grammaire :</strong><ul>{items}</ul></div>"

        st.markdown(
            f"""
            <div class="parchment-card">
                <div class="parchment-title">{title}</div>
                <div class="parchment-body">{body_fr}</div>
                {extra_html}
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.write("")
        speak_fred_fr(body_fr, auto_play=auto_play)
