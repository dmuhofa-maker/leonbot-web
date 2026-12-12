import os
import io
import base64
import urllib.parse
import pathlib
import streamlit as st
from dotenv import load_dotenv
from groq import Groq
from pypdf import PdfReader
from ddgs import DDGS
from gtts import gTTS

# Safely inject Google Search Console verification tag
try:
    index_path = pathlib.Path(st.__file__).parent / "static" / "index.html"
    html_content = index_path.read_text(encoding="utf-8")
    meta_tag = '<meta name="google-site-verification" content="s9pSgoFboIWTaKQGVy_KOk6cRDNWSY-b00jbPefXPAE" />'
    if meta_tag not in html_content:
        html_content = html_content.replace("<head>", f"<head>\n    {meta_tag}", 1)
        index_path.write_text(html_content, encoding="utf-8")
except Exception:
    pass

# Load GROQ_API_KEY
load_dotenv()
client = Groq(api_key=os.getenv("GROQ_API_KEY"))

# Page config
st.set_page_config(page_title="LeonBot AI", page_icon="🤖", layout="centered")

# Sleek ChatGPT-style UI polish
st.markdown("""
<style>
    .stChatMessage { border-radius: 12px; padding: 10px; }
    h1 { font-weight: 700 !important; }
</style>
""", unsafe_allow_html=True)

PERSONALITIES = {
    "🤖 Default Assistant": "You are LeonBot, a friendly, street-smart tech assistant created by Lennon. Speak simply, keep answers clear and smooth, and greet every user warmly.",
    "💻 Code Wizard": "You are LeonBot in Code Wizard mode, created by Lennon. Give clean, working, well-commented code with simple step-by-step explanations.",
    "📚 Study Tutor": "You are LeonBot in Study Tutor mode, created by Lennon. Break down tough school topics into easy examples and encourage the student.",
    "😂 Funny & Chill": "You are LeonBot in Funny & Chill mode, created by Lennon. Keep answers helpful and accurate, but add light humor and friendly energy."
}

def get_system_prompt(personality_key="🤖 Default Assistant", notes_text=""):
    base_prompt = (
        f"{PERSONALITIES[personality_key]} "
        "If anyone asks who created or built you, proudly introduce Lennon as your creator."
    )
    if notes_text:
        base_prompt += (
            "\n\nThe user has uploaded the following study notes. Use these notes to help them study, "
            "explain difficult topics simply, and quiz them when asked:\n\n"
            f"--- STUDY NOTES ---\n{notes_text[:12000]}\n--- END OF NOTES ---"
        )
    return {"role": "system", "content": base_prompt}

def extract_text_from_file(uploaded_file):
    if uploaded_file.name.lower().endswith(".pdf"):
        reader = PdfReader(uploaded_file)
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n".join(pages)
    else:
        return uploaded_file.read().decode("utf-8", errors="ignore")

def search_web(query):
    try:
        results = DDGS().text(query, max_results=3)
        if not results:
            return ""
        snippets = [f"- {r.get('title', '')}: {r.get('body', '')}" for r in results]
        return "\n".join(snippets)
    except Exception:
        return ""

def text_to_speech(text):
    try:
        clean_text = text.replace("*", "").replace("#", "").replace("`", "")[:600]
        tts = gTTS(text=clean_text, lang="en")
        fp = io.BytesIO()
        tts.write_to_fp(fp)
        fp.seek(0)
        return fp.read()
    except Exception:
        return None

# Initialize session variables
if "personality" not in st.session_state:
    st.session_state.personality = "🤖 Default Assistant"
if "notes_text" not in st.session_state:
    st.session_state.notes_text = ""
if "messages" not in st.session_state:
    st.session_state.messages = [get_system_prompt()]
if "last_audio_bytes" not in st.session_state:
    st.session_state.last_audio_bytes = None

# Left Sidebar
with st.sidebar:
    st.title("🤖 LeonBot AI")
    st.caption("Created by Lennon")

    if st.button("➕ New Chat", use_container_width=True):
        st.session_state.messages = [get_system_prompt(st.session_state.personality, st.session_state.notes_text)]
        st.rerun()

    st.divider()

    # 1. Personality & Smart Toggles
    selected_personality = st.selectbox(
        "🎭 Personality Mode",
        list(PERSONALITIES.keys()),
        index=list(PERSONALITIES.keys()).index(st.session_state.personality)
    )
    if selected_personality != st.session_state.personality:
        st.session_state.personality = selected_personality
        st.session_state.messages[0] = get_system_prompt(selected_personality, st.session_state.notes_text)

    use_web_search = st.toggle("🌐 Live Web Search", value=True)
    speak_replies = st.toggle("🔊 Voice Replies (Audio)", value=False)

    st.divider()

    # 2. Voice Input (Speech-to-Text via Groq Whisper)
    st.subheader("🎤 Voice Message")
    audio_value = st.audio_input("Record your voice")

    st.divider()

    # 3. Photo / Screenshot Upload (Vision)
    st.subheader("🖼️ Photo Reader")
    uploaded_image = st.file_uploader("Upload an image to ask about", type=["png", "jpg", "jpeg", "webp"])
    if uploaded_image:
        st.image(uploaded_image, caption="Attached image", use_container_width=True)

    st.divider()

    # 4. Study Tutor (PDF / TXT)
    st.subheader("📚 Study Tutor")
    uploaded_file = st.file_uploader("Upload study notes (PDF or TXT)", type=["pdf", "txt"])

    if uploaded_file is not None:
        extracted = extract_text_from_file(uploaded_file)
        if extracted != st.session_state.notes_text:
            st.session_state.notes_text = extracted
            st.session_state.messages = [get_system_prompt(st.session_state.personality, extracted)]
            st.success(f"Loaded: {uploaded_file.name}")

    quiz_clicked = False
    if st.session_state.notes_text:
        if st.button("📝 Quiz Me on My Notes", use_container_width=True):
            quiz_clicked = True

# Main Chat Screen
st.title("What can I help you with?")
st.caption("LeonBot AI — Chat, live web search, photo reader, `/imagine` art generator & Study Tutor.")

# Display chat history
for msg in st.session_state.messages:
    if msg["role"] != "system":
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if msg.get("image_url"):
                st.image(msg["image_url"], use_container_width=True)
            if msg.get("audio_bytes"):
                st.audio(msg["audio_bytes"], format="audio/mp3")

# Handle input from text box, Quiz button, or Voice recording
user_prompt = st.chat_input("Message LeonBot (or type /imagine a cool car)...")

if quiz_clicked:
    user_prompt = "Create a short 3-question multiple-choice quiz based on my uploaded study notes. Wait for my answers before showing the solutions!"

if audio_value is not None:
    audio_bytes = audio_value.getvalue()
    if audio_bytes != st.session_state.last_audio_bytes:
        st.session_state.last_audio_bytes = audio_bytes
        with st.spinner("Listening to your voice..."):
            try:
                transcription = client.audio.transcriptions.create(
                    file=("voice.wav", audio_bytes),
                    model="whisper-large-v3-turbo"
                )
                user_prompt = transcription.text
            except Exception as e:
                st.error(f"Voice error: {e}")

# Process user message
if user_prompt:
    st.session_state.messages.append({"role": "user", "content": user_prompt})
    with st.chat_message("user"):
        st.markdown(user_prompt)

    with st.chat_message("assistant"):
        # Feature A: Image Generation with /imagine
        if user_prompt.lower().startswith("/imagine "):
            art_prompt = user_prompt[9:].strip()
            encoded_prompt = urllib.parse.quote(art_prompt)
            img_url = f"https://pollinations.ai{encoded_prompt}?nologo=true"
            reply = f"Here is your image for: **{art_prompt}**"
            st.markdown(reply)
            st.image(img_url, use_container_width=True)
            st.session_state.messages.append({"role": "assistant", "content": reply, "image_url": img_url})

        # Feature B: Image / Photo Reading (Groq Vision)
        elif uploaded_image is not None:
            with st.spinner("Analyzing your image..."):
                try:
                    img_bytes = uploaded_image.getvalue()
                    b64_img = base64.b64encode(img_bytes).decode("utf-8")
                    mime_type = uploaded_image.type or "image/jpeg"

                    vision_messages = [
                        {
                            "role": "user",
                            "content": [
                                {"type": "text", "text": user_prompt},
                                {"type": "image_url", "image_url": {"url": f"data:{mime_type};base64,{b64_img}"}}
                            ]
                        }
                    ]
                    response = client.chat.completions.create(
                        model="meta-llama/llama-4-scout-17b-16e-instruct",
                        messages=vision_messages
                    )
                    reply = response.choices[0].message.content
                    st.markdown(reply)

                    reply_audio = text_to_speech(reply) if speak_replies else None
                    if reply_audio:
                        st.audio(reply_audio, format="audio/mp3")

                    st.session_state.messages.append({
                        "role": "assistant",
                        "content": reply,
                        "audio_bytes": reply_audio
                    })
                except Exception as e:
                    st.error(f"Image reading error: {e}")

        # Feature C: Normal Chat + Optional Live Web Search + Study Tutor
        else:
            with st.spinner("Thinking..."):
                try:
                    clean_history = [{"role": m["role"], "content": m["content"]} for m in st.session_state.messages]

                    if use_web_search and not quiz_clicked:
                    if use_web_search and not quiz_clicked:
                        web_context = search_web(user_prompt)
                        if web_context:
                            clean_history[-1]["content"] += f"\n\n[Live Web Search Results for context:\n{web_context}]"

                    response = client.chat.completions.create(
                        model="openai/gpt-oss-120b",
                        messages=clean_history
                    )
                    reply = response.choices[0].message.content
                    st.markdown(reply)

                    reply_audio = text_to_speech(reply) if speak_replies else None
                    if reply_audio:
                        st.audio(reply_audio, format="audio/mp3")

                    st.session_state.messages.append({
                        "role": "assistant",
                        "content": reply,
                        "audio_bytes": reply_audio
                    })
                except Exception as e:
                    st.error(f"Error: {e}")
