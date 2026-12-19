import asyncio
import base64
from io import BytesIO
from pathlib import Path
import streamlit as st
import streamlit.components.v1 as components

try:
    import edge_tts
    EDGE_TTS_AVAILABLE = True
except ImportError:
    EDGE_TTS_AVAILABLE = False

FRED_GREETING_FR = (
    "Bonjour ! Moi, c’est Fred la marmotte, un vrai Québécois de souche. "
    "Je vais t’aider à réussir tes examens de français B2 dans la bonne humeur et simplement !"
)


@st.cache_data(show_spinner=False, max_entries=200)
def _synth_edge_tts_mp3_b64(text: str, voice: str = "fr-CA-AntoineNeural") -> str:
    if not EDGE_TTS_AVAILABLE or not text.strip():
        return ""

    async def _run():
        communicate = edge_tts.Communicate(text=text, voice=voice, rate="-4%", pitch="-4Hz")
        buf = BytesIO()
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                buf.write(chunk["data"])
        return buf.getvalue()

    try:
        audio_bytes = asyncio.run(_run())
        if not audio_bytes:
            return ""
        return base64.b64encode(audio_bytes).decode("utf-8")
    except Exception:
        return ""


def speak_fred_fr(text: str = FRED_GREETING_FR, auto_play: bool = False):
    mp3_b64 = _synth_edge_tts_mp3_b64(text)
    if mp3_b64:
        auto_attr = "autoplay" if auto_play else ""
        components.html(
            f"""
            <div style="display:flex;align-items:center;gap:10px;">
                <audio controls {auto_attr} style="width:100%;height:40px;border-radius:8px;">
                    <source src="data:audio/mp3;base64,{mp3_b64}" type="audio/mp3">
                </audio>
            </div>
            """,
            height=52,
        )
        return

    safe_text = (
        text.replace("\\", "\\\\")
        .replace("'", "\\'")
        .replace('"', '\\"')
        .replace("\n", " ")
    )
    auto_js = (
        "window.addEventListener('load', () => setTimeout(speakFred, 400));"
        if auto_play else ""
    )
    components.html(
        f"""
        <button onclick="speakFred()" style="
            background:#7F1D1D;color:#FAF6EE;border:1.5px solid #5C1313;border-radius:8px;
            padding:9px 16px;cursor:pointer;font-weight:600;font-family:Georgia,serif;font-size:14px;">
            🔊 Écouter Fred (fr-CA)
        </button>
        <script>
        function speakFred() {{
            if (!('speechSynthesis' in window)) return;
            window.speechSynthesis.cancel();
            const utter = new SpeechSynthesisUtterance("{safe_text}");
            const voices = window.speechSynthesis.getVoices();
            const maleHints = ['antoine', 'jean', 'thomas', 'daniel', 'henri', 'paul', 'male'];
            const caMale = voices.find(v => v.lang.toLowerCase().startsWith('fr-ca') && maleHints.some(h => v.name.toLowerCase().includes(h)));
            const frMale = voices.find(v => v.lang.toLowerCase().startsWith('fr') && maleHints.some(h => v.name.toLowerCase().includes(h)));
            const caAny = voices.find(v => v.lang === 'fr-CA') || voices.find(v => v.lang.startsWith('fr'));
            utter.voice = caMale || frMale || caAny || null;
            utter.lang = 'fr-CA';
            utter.volume = 1.0;
            utter.rate = 0.96;
            utter.pitch = 0.80;
            window.speechSynthesis.speak(utter);
        }}
        {auto_js}
        </script>
        """,
        height=54,
    )


def _resolve_fred_media(media_path: str) -> Path | None:
    candidates = [
        Path(media_path),
        Path("assets/freddy.webp"),
        Path("assets/freddy.gif"),
    ]
    for p in candidates:
        if p.exists() and p.is_file():
            return p
    return None


@st.cache_data(show_spinner=False)
def _media_to_data_uri(path_str: str) -> tuple[str, str]:
    p = Path(path_str)
    ext = p.suffix.lower()
    mime = {
        ".webp": "image/webp",
        ".gif": "image/gif",
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
    }.get(ext, "application/octet-stream")
    b64 = base64.b64encode(p.read_bytes()).decode("utf-8")
    return mime, b64


def render_fred_card(
    title: str = "📜 Fred la marmotte",
    body_fr: str = FRED_GREETING_FR,
    vocab_5: list[str] | None = None,
    grammar_2: list[str] | None = None,
    video_path: str = "assets/freddy.webp",
    auto_play: bool = False,
    show_video: bool = True,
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
        .parchment-title {font-weight: 700; font-size: 1.15rem; margin-bottom: 10px; color: #7F1D1D;}
        .parchment-body {font-size: 1.05rem; line-height: 1.65;}
        .parchment-section {margin-top: 12px; padding-top: 10px; border-top: 1px dashed rgba(127, 29, 9, 0.35); font-size: 0.96rem;}
        .parchment-section ul {margin: 6px 0 0 0; padding-left: 18px;}
        .fred-anim-wrap {
            margin-top: 10px;
            border-radius: 12px;
            overflow: hidden;
            border: 1.5px solid #c49a5a;
            background: #f7f1e5;
        }
        .fred-anim-wrap img {
            display: block;
            width: 100%;
            height: auto;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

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

    if show_video:
        media = _resolve_fred_media(video_path)
        if media is not None:
            ext = media.suffix.lower()
            if ext in {".webp", ".gif", ".png", ".jpg", ".jpeg"}:
                mime, b64 = _media_to_data_uri(str(media))
                st.markdown(
                    f"""
                    <div class="fred-anim-wrap">
                        <img src="data:{mime};base64,{b64}" alt="Fred la marmotte" />
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            else:
                with st.expander("🎬 Voir l’animation de Fred (5 s)", expanded=False):
                    st.video(str(media), autoplay=False, loop=True, muted=True)
