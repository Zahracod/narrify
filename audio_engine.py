import asyncio
import os
import edge_tts

VOICE_PROFILES = {
    "Podcast Host (Male - Natural)": {
        "voice_en": "en-US-ChristopherNeural",
        "voice_ar": "ar-SA-HamedNeural",
        "default_rate": -4,
        "default_pitch": -1,
    },
    "Podcast Host (Female - Natural)": {
        "voice_en": "en-US-AriaNeural",
        "voice_ar": "ar-EG-SalmaNeural",
        "default_rate": -4,
        "default_pitch": 0,
    },
    "Co-Host / Guest (Male - Warm)": {
        "voice_en": "en-GB-RyanNeural",
        "voice_ar": "ar-SA-HamedNeural",
        "default_rate": -3,
        "default_pitch": -1,
    },
    "Co-Host / Guest (Female - Warm)": {
        "voice_en": "en-GB-SoniaNeural",
        "voice_ar": "ar-EG-SalmaNeural",
        "default_rate": -3,
        "default_pitch": 0,
    },
    "Storyteller / Calm (Male - Deep)": {
        "voice_en": "en-US-SteffanNeural",
        "voice_ar": "ar-SA-HamedNeural",
        "default_rate": -6,
        "default_pitch": -3,
    },
    "Storyteller / Calm (Female - Soft)": {
        "voice_en": "en-GB-LibbyNeural",
        "voice_ar": "ar-EG-SalmaNeural",
        "default_rate": -5,
        "default_pitch": -1,
    },
}


def format_rate(rate_percent: int) -> str:
    sign = "+" if rate_percent >= 0 else ""
    return f"{sign}{rate_percent}%"


def format_pitch(pitch_hz: int) -> str:
    sign = "+" if pitch_hz >= 0 else ""
    return f"{sign}{pitch_hz}Hz"


async def _synthesize_bytes(text: str, voice: str, rate: str, pitch: str) -> bytes:
    communicate = edge_tts.Communicate(text=text, voice=voice, rate=rate, pitch=pitch)
    audio_chunks = bytearray()
    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            audio_chunks.extend(chunk["data"])
    return bytes(audio_chunks)


def generate_speech(
    text: str,
    voice_profile: str = "Podcast Host (Male - Natural)",
    lang: str = "en",
    rate_percent: int | None = None,
    pitch_hz: int | None = None,
    output_file: str = "narrify_podcast.mp3",
) -> str:
    """Generate a single continuous MP3 audio file from text."""
    cleaned = (text or "").strip()
    if not cleaned:
        raise ValueError("Please enter or upload some text before generating audio.")

    fallback_key = next(iter(VOICE_PROFILES.keys()))
    profile = VOICE_PROFILES.get(voice_profile, VOICE_PROFILES[fallback_key])
    chosen_voice = profile["voice_ar"] if lang == "ar" else profile["voice_en"]

    final_rate = profile["default_rate"] if rate_percent is None else rate_percent
    final_pitch = profile["default_pitch"] if pitch_hz is None else pitch_hz

    audio_bytes = asyncio.run(
        _synthesize_bytes(
            text=cleaned,
            voice=chosen_voice,
            rate=format_rate(final_rate),
            pitch=format_pitch(final_pitch),
        )
    )
    with open(output_file, "wb") as f:
        f.write(audio_bytes)
    return os.path.abspath(output_file)


def generate_podcast_episode(
    segments_with_voices: list[tuple[str, str]],
    lang: str = "en",
    rate_percent: int | None = None,
    pitch_hz: int | None = None,
    output_file: str = "narrify_podcast.mp3",
) -> tuple[str, list[dict]]:
    """Combine multi-speaker segments into one continuous podcast MP3 and return speaker log."""
    if not segments_with_voices:
        raise ValueError("No text segments available to generate podcast.")

    fallback_key = next(iter(VOICE_PROFILES.keys()))
    combined_audio = bytearray()
    speaker_log = []

    async def _build_all() -> None:
        for index, (segment_text, profile_name) in enumerate(segments_with_voices, start=1):
            cleaned_segment = (segment_text or "").strip()
            if not cleaned_segment:
                continue

            profile = VOICE_PROFILES.get(profile_name, VOICE_PROFILES[fallback_key])
            chosen_voice = profile["voice_ar"] if lang == "ar" else profile["voice_en"]

            # Keep pacing and pitch subtle so transitions sound natural rather than robotic
            seg_rate = profile["default_rate"] if rate_percent is None else int((rate_percent + profile["default_rate"]) / 2)
            seg_pitch = profile["default_pitch"] if pitch_hz is None else int((pitch_hz + profile["default_pitch"]) / 2)

            part_bytes = await _synthesize_bytes(
                text=cleaned_segment,
                voice=chosen_voice,
                rate=format_rate(seg_rate),
                pitch=format_pitch(seg_pitch),
            )
            combined_audio.extend(part_bytes)
            speaker_log.append(
                {
                    "part": index,
                    "voice": profile_name,
                    "text": cleaned_segment,
                }
            )

    asyncio.run(_build_all())

    if not combined_audio:
        raise ValueError("Could not generate audio from the provided text.")

    with open(output_file, "wb") as f:
        f.write(bytes(combined_audio))

    return os.path.abspath(output_file), speaker_log