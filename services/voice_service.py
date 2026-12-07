import re
from services.language_service import SUPPORTED_LANGUAGES


def get_voice_config(lang_code: str) -> dict:
    """Return Web Speech API BCP-47 locale and voice metadata for the given language."""
    info = SUPPORTED_LANGUAGES.get(lang_code, SUPPORTED_LANGUAGES["en"])
    return {
        "language": lang_code,
        "name": info["name"],
        "native": info["native"],
        "bcp47": info["bcp47"],
    }


def prepare_text_for_speech(text: str) -> str:
    """Strip markdown formatting and tables so browser TTS reads responses naturally."""
    if not text:
        return ""
    # Remove markdown table separator rows
    cleaned = re.sub(r"\|[-:\s|]+\|", " ", text)
    # Replace pipe characters with pauses
    cleaned = cleaned.replace("|", ", ")
    # Remove markdown links [label](url) -> label
    cleaned = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", cleaned)
    # Remove markdown symbols
    cleaned = re.sub(r"[#*_`~>]", "", cleaned)
    # Collapse whitespace
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned
