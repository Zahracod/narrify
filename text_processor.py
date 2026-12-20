import io
import re
from pptx import Presentation
from pypdf import PdfReader
from docx import Document


def prepare_text(text: str) -> str:
    """Clean extra whitespace while preserving paragraphs and punctuation."""
    cleaned = (text or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    lines = [" ".join(line.split()) for line in cleaned.split("\n")]
    return "\n".join(line for line in lines if line)


def extract_text_from_uploaded_file(uploaded_file) -> str:
    """Extract readable text from .txt, .pdf, or .pptx uploaded files."""
    if uploaded_file is None:
        return ""

    file_name = (uploaded_file.name or "").lower()
    raw_bytes = uploaded_file.getvalue()

    if file_name.endswith(".txt"):
        return prepare_text(raw_bytes.decode("utf-8", errors="ignore"))

    if file_name.endswith(".pdf"):
        reader = PdfReader(io.BytesIO(raw_bytes))
        pages_text = []
        for page in reader.pages:
            page_content = page.extract_text() or ""
            if page_content.strip():
                pages_text.append(page_content)
        return prepare_text("\n\n".join(pages_text))

    if file_name.endswith(".docx"):
        doc = Document(io.BytesIO(raw_bytes))
        paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
        return prepare_text("\n\n".join(paragraphs))

    if file_name.endswith(".pptx"):
        presentation = Presentation(io.BytesIO(raw_bytes))
        slides_text = []
        for idx, slide in enumerate(presentation.slides, start=1):
            slide_parts = []
            for shape in slide.shapes:
                if shape.has_text_frame:
                    txt = shape.text_frame.text.strip()
                    if txt:
                        slide_parts.append(txt)
            if slide_parts:
                slides_text.append(f"Slide {idx}:\n" + "\n".join(slide_parts))
        return prepare_text("\n\n".join(slides_text))

    raise ValueError("Unsupported file type. Please upload a .txt, .pdf,.docx, or .pptx file.")


def detect_narration_profile(text: str, available_profiles: list[str]) -> str:
    """Suggest a matching voice profile from story/lecture keywords."""
    if not available_profiles:
        return ""

    default_profile = available_profiles[0]
    cleaned = (text or "").lower()
    if not cleaned.strip():
        return default_profile

    tokens = set(re.findall(r"[\w\u0600-\u06FF]+", cleaned))

    female_markers = {
        "she", "her", "hers", "girl", "woman", "mother", "mom", "sister", "aunt", "grandmother",
        "princess", "lady", "bride", "daughter",
        "هي", "فتاة", "بنت", "امرأة", "أم", "أخت", "خالة", "عمة", "جدة", "أميرة", "سيدة", "ابنة"
    }
    male_markers = {
        "he", "him", "his", "boy", "man", "father", "dad", "brother", "uncle", "grandfather",
        "king", "knight", "son",
        "هو", "ولد", "صبي", "رجل", "أب", "أخ", "خال", "عم", "جد", "ملك", "فارس", "ابن"
    }
    child_markers = {
        "child", "kid", "little", "toddler", "toy", "playground", "bedtime",
        "طفل", "صغير", "لعبة", "روضة", "حكاية"
    }
    teen_markers = {
        "teen", "teenager", "highschool", "school", "college", "student", "youth",
        "مراهق", "مراهقة", "شاب", "شابة", "مدرسة", "جامعة", "طالب", "طالبة"
    }
    elderly_markers = {
        "old", "elderly", "aged", "ancient", "wisdom", "memory", "memories", "grandfather", "grandmother",
        "عجوز", "مسن", "كبير", "شيخ", "حكمة", "ذكريات", "جد", "جدة"
    }

    female_score = sum(1 for w in female_markers if w in tokens)
    male_score = sum(1 for w in male_markers if w in tokens)
    gender = "Female" if female_score > male_score else "Male"

    if any(w in tokens for w in child_markers):
        age_stage = "Child"
    elif any(w in tokens for w in elderly_markers):
        age_stage = "Elderly"
    elif any(w in tokens for w in teen_markers):
        age_stage = "Teen"
    else:
        age_stage = "Young Adult"

    for profile in available_profiles:
        p_low = profile.lower()
        if age_stage.lower() in p_low and gender.lower() in p_low:
            return profile

    for profile in available_profiles:
        if age_stage.lower() in profile.lower():
            return profile

    for profile in available_profiles:
        if gender.lower() in profile.lower():
            return profile

    return default_profile


def split_text_for_speakers(text: str) -> list[str]:
    """Separate quoted dialogue from surrounding narration so voices switch cleanly."""
    cleaned = prepare_text(text)
    if not cleaned:
        return []

    # Separate quoted spans ("...", “...”, «...») from non-quoted text
    quote_pattern = re.compile(r'("[^"]*"|“[^”]*”|«[^»]*»)')
    segments: list[str] = []

    paragraphs = [p.strip() for p in cleaned.split("\n") if p.strip()]
    for para in paragraphs:
        tokens = quote_pattern.split(para)
        for tok in tokens:
            piece = tok.strip()
            if not piece:
                continue

            # If this piece is a quoted dialogue block, keep it as its own segment
            if quote_pattern.fullmatch(piece):
                segments.append(piece)
            else:
                # Split narration into sentences
                sentences = re.split(r"(?<=[.!?؟…])\s+", piece)
                for sent in sentences:
                    s = sent.strip()
                    if s:
                        segments.append(s)

    return segments if segments else [cleaned]


def detect_segment_voice(
    segment: str,
    available_profiles: list[str],
    narrator_profile: str,
    previous_segment: str = "",
    next_segment: str = "",
) -> str:
    """Assign character voices to quoted dialogue and keep narration on the host/narrator voice."""
    if not available_profiles:
        return narrator_profile

    base_voice = narrator_profile if narrator_profile in available_profiles else available_profiles[0]
    current_text = (segment or "").strip()
    if not current_text:
        return base_voice

    female_profiles = [p for p in available_profiles if "female" in p.lower()]
    male_profiles = [p for p in available_profiles if "male" in p.lower()]

    def _pick_fixed_voice(pool: list[str], character_key: str) -> str:
        if not pool:
            return base_voice
        candidates = [p for p in pool if p != base_voice] or pool
        idx = sum(ord(ch) for ch in character_key) % len(candidates)
        return candidates[idx]

    female_names = {
        "maya", "emma", "sarah", "anna", "claire", "lily", "sophia", "olivia", "chloe", "hannah",
        "سارة", "ليلى", "مريم", "نور", "فاطمة", "هنا", "سلمى", "جنى"
    }
    male_names = {
        "liam", "noah", "david", "adam", "lucas", "jack", "henry", "oliver", "daniel", "sam",
        "ليام", "آدم", "عمر", "كريم", "يوسف", "طارق", "زيد", "أحمد"
    }

    speech_verbs = (
        r"said|replied|asked|answered|whispered|shouted|added|murmured|cried|explained|"
        r"قال|قالت|يقول|تقول|أجاب|أجابت|سأل|سألت|همس|همست|صرخ|صرخت"
    )

    def _attribute_speaker(text_str: str) -> str | None:
        t_low = (text_str or "").lower()
        if not t_low.strip():
            return None

        # 1. Elder / old man / grandfather speaker with speech verb
        if re.search(
            rf"\b(old man|grandfather|grandpa|عجوز|مسن|جد)\b[^.!?]{{0,35}}\b({speech_verbs})\b|\b({speech_verbs})\b[^.!?]{{0,35}}\b(old man|grandfather|grandpa|عجوز|مسن|جد)\b",
            t_low,
        ):
            calm_male = [
                p for p in male_profiles
                if "deep" in p.lower() or "calm" in p.lower() or "soft" in p.lower()
            ]
            return _pick_fixed_voice(calm_male or male_profiles, "speaker_elder_male")

        # 2. Female character name paired with a speech verb
        for fname in sorted(female_names):
            if re.search(rf"\b({speech_verbs})\b[^.!?]{{0,35}}\b{re.escape(fname)}\b", t_low) or re.search(
                rf"\b{re.escape(fname)}\b[^.!?]{{0,25}}\b({speech_verbs})\b", t_low
            ):
                return _pick_fixed_voice(female_profiles, f"speaker_female_{fname}")

        # 3. Male character name paired with a speech verb
        for mname in sorted(male_names):
            if re.search(rf"\b({speech_verbs})\b[^.!?]{{0,35}}\b{re.escape(mname)}\b", t_low) or re.search(
                rf"\b{re.escape(mname)}\b[^.!?]{{0,25}}\b({speech_verbs})\b", t_low
            ):
                return _pick_fixed_voice(male_profiles, f"speaker_male_{mname}")

        # 4. Role paired with a speech verb
        if re.search(rf"\b({speech_verbs})\b[^.!?]{{0,30}}\b(mother|mom|sister|daughter|girl|woman|أم|أخت|بنت|فتاة|امرأة)\b", t_low):
            return _pick_fixed_voice(female_profiles, "speaker_female_role")

        if re.search(rf"\b({speech_verbs})\b[^.!?]{{0,30}}\b(father|dad|brother|son|boy|man|أب|أخ|ابن|ولد|رجل)\b", t_low):
            return _pick_fixed_voice(male_profiles, "speaker_male_role")

        return None

    is_quoted_dialogue = current_text.startswith(('"', "“", "«")) and current_text.endswith(('"', "”", "»"))

    # Only quoted dialogue switches to a character voice; narration stays on the host/narrator voice
    if is_quoted_dialogue:
        # Check the immediately following tag first (e.g., `"..." replied Maya as she...`)
        next_speaker = _attribute_speaker(next_segment)
        if next_speaker:
            return next_speaker

        # Otherwise check the immediately preceding segment
        prev_speaker = _attribute_speaker(previous_segment)
        if prev_speaker:
            return prev_speaker

    return base_voice