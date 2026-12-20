import streamlit as st
from audio_engine import VOICE_PROFILES, generate_podcast_episode, generate_speech
from text_processor import (
    detect_narration_profile,
    detect_segment_voice,
    extract_text_from_uploaded_file,
    split_text_for_speakers,
)

st.set_page_config(page_title="Narrify", page_icon="🎧", layout="centered")

st.title("Narrify")
st.caption("Turn stories, novels, and lecture files into a continuous podcast episode.")

input_mode = st.radio(
    "Choose input method",
    ["Paste or type text", "Upload file (.txt, .pdf, .docx, .pptx)"],
    horizontal=True,
)

source_text = ""

if input_mode == "Paste or type text":
    source_text = st.text_area(
        "Enter story, novel, or lecture text",
        height=180,
        placeholder="Paste or write your story, scene, or lecture notes here...",
    )
else:
    uploaded_file = st.file_uploader(
        "Upload a lecture or story file (.txt, .pdf, .docx, .pptx)",
        type=["txt", "pdf", "docx", "pptx"],
    )
    if uploaded_file is not None:
        try:
            source_text = extract_text_from_uploaded_file(uploaded_file)
            st.text_area("Extracted text preview", value=source_text, height=180)
        except Exception as err:
            st.error(f"Could not read file: {err}")

profile_keys = list(VOICE_PROFILES.keys())
auto_detect = st.checkbox("Auto-detect suggested host/narrator voice from text", value=True)

suggested_profile = (
    detect_narration_profile(source_text, profile_keys) if auto_detect else profile_keys[0]
)
default_index = profile_keys.index(suggested_profile) if suggested_profile in profile_keys else 0

if auto_detect and source_text.strip():
    st.info(f"Suggested main voice based on context: **{suggested_profile}**")

col1, col2 = st.columns(2)

with col1:
    selected_voice = st.selectbox(
        "Main host / narrator voice",
        profile_keys,
        index=default_index,
    )

with col2:
    language_choice = st.selectbox(
        "Podcast language",
        options=[("English", "en"), ("Arabic", "ar")],
        format_func=lambda item: item[0],
        index=0,
    )

col3, col4 = st.columns(2)
base_profile = VOICE_PROFILES[selected_voice]

with col3:
    rate_percent = st.slider(
        "Speaking pace (%)",
        min_value=-20,
        max_value=15,
        value=int(base_profile["default_rate"]),
        step=1,
    )

with col4:
    pitch_hz = st.slider(
        "Voice pitch (Hz)",
        min_value=-10,
        max_value=10,
        value=int(base_profile["default_pitch"]),
        step=1,
    )

multi_speaker_podcast = st.checkbox(
    "Switch voices automatically across speakers in the podcast",
    value=True,
)

generate_clicked = st.button("Generate Podcast Episode", use_container_width=True)

if generate_clicked:
    try:
        if multi_speaker_podcast:
            raw_segments = split_text_for_speakers(source_text)
            if not raw_segments:
                raise ValueError("Please enter or upload some text before generating a podcast.")

            segments_with_voices = [
                (
                    seg,
                    detect_segment_voice(
                        seg,
                        profile_keys,
                        selected_voice,
                        previous_segment=raw_segments[i - 1] if i > 0 else "",
                        next_segment=raw_segments[i + 1] if i + 1 < len(raw_segments) else "",
                    ),
                )
                for i, seg in enumerate(raw_segments)
            ]

            with st.spinner("Producing your continuous podcast episode..."):
                podcast_path, speaker_log = generate_podcast_episode(
                    segments_with_voices=segments_with_voices,
                    lang=language_choice[1],
                    rate_percent=rate_percent,
                    pitch_hz=pitch_hz,
                    output_file="narrify_podcast.mp3",
                )

            st.success("Podcast episode ready!")
            st.audio(podcast_path, format="audio/mp3")

            with open(podcast_path, "rb") as audio_file:
                st.download_button(
                    label="Download Podcast MP3",
                    data=audio_file.read(),
                    file_name="narrify_podcast.mp3",
                    mime="audio/mpeg",
                    use_container_width=True,
                )

            with st.expander("Speaker & Script Breakdown"):
                for entry in speaker_log:
                    st.markdown(f"**Part {entry['part']}** — `{entry['voice']}`")
                    st.write(entry["text"])
        else:
            with st.spinner("Producing your podcast episode..."):
                podcast_path = generate_speech(
                    text=source_text,
                    voice_profile=selected_voice,
                    lang=language_choice[1],
                    rate_percent=rate_percent,
                    pitch_hz=pitch_hz,
                    output_file="narrify_podcast.mp3",
                )

            st.success("Podcast episode ready!")
            st.audio(podcast_path, format="audio/mp3")

            with open(podcast_path, "rb") as audio_file:
                st.download_button(
                    label="Download Podcast MP3",
                    data=audio_file.read(),
                    file_name="narrify_podcast.mp3",
                    mime="audio/mpeg",
                    use_container_width=True,
                )
    except ValueError as err:
        st.warning(str(err))
    except Exception as err:
        st.error(f"Could not generate podcast: {err}")