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

MALE_VOICES_FR_CA = [
    "fr-CA-AntoineNeural",
    "fr-CA-JeanNeural",
    "fr-FR-HenriNeural",
]


@st.cache_data(show_spinner=False, max_entries=200)
def _synth_fred_male_mp3_b64(text: str) -> str:
    if not text.strip() or not EDGE_TTS_AVAILABLE:
        return ""

    for voice in MALE_VOICES_FR_CA:
        async def _run(v=voice):
            communicate = edge_tts.Communicate(text=text, voice=v, rate="-6%", pitch="-14Hz")
            buf = BytesIO()
            async for chunk in communicate.stream():
                if chunk["type"] == "audio":
                    buf.write(chunk["data"])
            return buf.getvalue()

        try:
            audio_bytes = asyncio.run(_run())
            if audio_bytes:
                return base64.b64encode(audio_bytes).decode("utf-8")
        except Exception:
            continue

    return ""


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
    auto_play: bool = True,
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

    mp3_b64 = _synth_fred_male_mp3_b64(body_fr) if show_video else ""
    media = _resolve_fred_media(video_path) if show_video else None
    data_uri = ""
    if media is not None and media.suffix.lower() in {".webp", ".gif", ".png", ".jpg", ".jpeg"}:
        mime, b64 = _media_to_data_uri(str(media))
        data_uri = f"data:{mime};base64,{b64}"

    safe_text = (
        body_fr.replace("\\", "\\\\")
        .replace("'", "\\'")
        .replace('"', '\\"')
        .replace("\n", " ")
    )

    auto_attr = "autoplay" if auto_play else ""
    if mp3_b64:
        audio_html = (
            f'<audio id="fred-audio" controls {auto_attr} style="flex:1;height:40px;border-radius:8px;">'
            f'<source src="data:audio/mp3;base64,{mp3_b64}" type="audio/mp3">'
            f"</audio>"
        )
    else:
        audio_html = (
            f'<button type="button" onclick="playFred()" style="'
            f'flex:1;background:#7F1D1D;color:#FAF6EE;border:1.5px solid #5C1313;border-radius:8px;'
            f'padding:9px 14px;cursor:pointer;font-weight:600;font-family:Georgia,serif;font-size:13px;">'
            f'🔊 Écouter Fred (voix homme)</button>'
        )

    components.html(
        f"""
        <div style="display:flex;flex-direction:column;gap:10px;align-items:center;">
            <div style="display:flex;align-items:center;gap:8px;width:100%;">
                {audio_html}
                <button id="fred-stop-btn" type="button" onclick="stopFred()" style="
                    background:#5C4033;color:#FAF6EE;border:1.5px solid #3a2410;border-radius:8px;
                    padding:9px 12px;cursor:pointer;font-weight:600;font-family:Georgia,serif;font-size:13px;white-space:nowrap;">
                    ⏹ Stop
                </button>
                <button id="fred-mute-btn" type="button" onclick="toggleFredMute()" style="
                    background:#7F1D1D;color:#FAF6EE;border:1.5px solid #5C1313;border-radius:8px;
                    padding:9px 12px;cursor:pointer;font-weight:600;font-family:Georgia,serif;font-size:13px;white-space:nowrap;">
                    🔇 Mute
                </button>
            </div>
            <div id="fred-anim-box" style="display:{"block" if data_uri else "none"};width:100%;max-width:420px;">
                <img id="fred-anim-img" src="{data_uri}" alt="Fred la marmotte"
                     style="display:none;width:100%;height:auto;border-radius:12px;border:1.5px solid #c49a5a;" />
                <canvas id="fred-freeze-canvas"
                        style="display:block;width:100%;height:auto;border-radius:12px;border:1.5px solid #c49a5a;"></canvas>
            </div>
        </div>
        <script>
        const DATA_URI = "{data_uri}";
        const audioEl = document.getElementById("fred-audio");
        const imgEl = document.getElementById("fred-anim-img");
        const canvas = document.getElementById("fred-freeze-canvas");
        const muteBtn = document.getElementById("fred-mute-btn");
        let isMuted = false;

        function captureCurrentFrameToCanvas() {{
            if (!canvas || !imgEl || !imgEl.naturalWidth) return;
            canvas.width = imgEl.naturalWidth;
            canvas.height = imgEl.naturalHeight;
            const ctx = canvas.getContext("2d");
            ctx.drawImage(imgEl, 0, 0);
        }}

        function setAnimationActive(active) {{
            if (!DATA_URI || !imgEl || !canvas) return;
            if (active) {{
                // Reload data URI so animated WebP/GIF restarts cleanly while speaking
                imgEl.src = "";
                imgEl.src = DATA_URI;
                imgEl.style.display = "block";
                canvas.style.display = "none";
            }} else {{
                captureCurrentFrameToCanvas();
                canvas.style.display = "block";
                imgEl.style.display = "none";
            }}
        }}

        function syncMuteLabel() {{
            if (!muteBtn) return;
            muteBtn.textContent = isMuted ? "🔊 Unmute" : "🔇 Mute";
        }}

        function pickMaleVoice() {{
            const voices = (window.speechSynthesis && window.speechSynthesis.getVoices()) || [];
            const maleHints = ["antoine", "jean", "thomas", "daniel", "henri", "paul", "male", "homme", "yves", "nicolas"];
            return (
                voices.find(v => v.lang.toLowerCase().startsWith("fr-ca") && maleHints.some(h => v.name.toLowerCase().includes(h))) ||
                voices.find(v => v.lang.toLowerCase().startsWith("fr") && maleHints.some(h => v.name.toLowerCase().includes(h))) ||
                voices.find(v => v.lang.toLowerCase().startsWith("fr")) ||
                null
            );
        }}

        function speakBrowserMaleTTS() {{
            if (!("speechSynthesis" in window)) return;
            window.speechSynthesis.cancel();
            const utter = new SpeechSynthesisUtterance("{safe_text}");
            const voice = pickMaleVoice();
            if (voice) utter.voice = voice;
            utter.lang = "fr-CA";
            utter.pitch = 0.65;
            utter.rate = 0.94;
            utter.volume = isMuted ? 0 : 1;
            utter.onstart = () => setAnimationActive(true);
            utter.onend = () => setAnimationActive(false);
            utter.onerror = () => setAnimationActive(false);
            window.speechSynthesis.speak(utter);
        }}

        function playFred() {{
            if (audioEl) {{
                audioEl.currentTime = 0;
                audioEl.play().catch(() => speakBrowserMaleTTS());
            }} else {{
                speakBrowserMaleTTS();
            }}
        }}

        function stopFred() {{
            if (audioEl) {{
                audioEl.pause();
                audioEl.currentTime = 0;
            }}
            if ("speechSynthesis" in window) {{
                window.speechSynthesis.cancel();
            }}
            setAnimationActive(false);
        }}

        function toggleFredMute() {{
            isMuted = !isMuted;
            if (audioEl) audioEl.muted = isMuted;
            if (isMuted && "speechSynthesis" in window) {{
                window.speechSynthesis.cancel();
                setAnimationActive(false);
            }}
            syncMuteLabel();
        }}

        if (imgEl && DATA_URI) {{
            imgEl.addEventListener("load", () => {{
                if (canvas && canvas.width === 0 && imgEl.naturalWidth) {{
                    captureCurrentFrameToCanvas();
                }}
            }}, {{ once: true }});
        }}

        if (audioEl) {{
            audioEl.addEventListener("play", () => setAnimationActive(true));
            audioEl.addEventListener("ended", () => setAnimationActive(false));
            audioEl.addEventListener("pause", () => {{
                if (audioEl.ended || audioEl.currentTime === 0) setAnimationActive(false);
            }});
            if ({str(bool(auto_play)).lower()}) {{
                audioEl.play().catch(() => {{}});
            }}
        }}
        </script>
        """,
        height=560 if data_uri else 76,
    )
