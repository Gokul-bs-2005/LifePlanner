import re
from typing import Dict, Tuple

SUPPORTED_LANGUAGES: Dict[str, Dict[str, str]] = {
    "en": {"name": "English", "native": "English", "bcp47": "en-IN"},
    "kn": {"name": "Kannada", "native": "ಕನ್ನಡ", "bcp47": "kn-IN"},
    "hi": {"name": "Hindi", "native": "हिन्दी", "bcp47": "hi-IN"},
    "ta": {"name": "Tamil", "native": "தமிழ்", "bcp47": "ta-IN"},
    "te": {"name": "Telugu", "native": "తెలుగు", "bcp47": "te-IN"},
    "ml": {"name": "Malayalam", "native": "മലയാളം", "bcp47": "ml-IN"},
    "mr": {"name": "Marathi", "native": "मराठी", "bcp47": "mr-IN"},
    "bn": {"name": "Bengali", "native": "বাংলা", "bcp47": "bn-IN"},
    "gu": {"name": "Gujarati", "native": "ગુજરાતી", "bcp47": "gu-IN"},
    "pa": {"name": "Punjabi", "native": "ਪੰਜਾਬੀ", "bcp47": "pa-IN"},
    "ur": {"name": "Urdu", "native": "اردو", "bcp47": "ur-PK"},
    "es": {"name": "Spanish", "native": "Español", "bcp47": "es-ES"},
    "fr": {"name": "French", "native": "Français", "bcp47": "fr-FR"},
    "de": {"name": "German", "native": "Deutsch", "bcp47": "de-DE"},
}

SCRIPT_RANGES = [
    ("kn", r"[\u0C80-\u0CFF]"),
    ("ta", r"[\u0B80-\u0BFF]"),
    ("te", r"[\u0C00-\u0C7F]"),
    ("ml", r"[\u0D00-\u0D7F]"),
    ("bn", r"[\u0980-\u09FF]"),
    ("gu", r"[\u0A80-\u0AFF]"),
    ("pa", r"[\u0A00-\u0A7F]"),
    ("ur", r"[\u0600-\u06FF]"),
    ("hi", r"[\u0900-\u097F]"),
]

# Romanized / mixed-language keyword hints
ROMANIZED_HINTS = {
    "kn": [
        "naanu", "nanu", "ivattu", "hogbeku", "madbeku", "beku", "illa", "maadi",
        "nimma", "nanna", "olle", "dinachari", "kelasa", "belagge", "sanje", "ratri",
    ],
    "hi": [
        "mujhe", "aaj", "kal", "karni", "karna", "hai", "hain", "nahi", "mera",
        "meri", "kaam", "padhai", "samay", "subah", "shaam", "thak", "baje",
    ],
    "ta": [
        "naan", "inniku", "poganum", "pannanum", "venum", "illa", "enna", "velai",
        "kaalai", "maalai", "padippu",
    ],
    "te": [
        "nenu", "ivala", "vellali", "cheyali", "kavali", "ledu", "pani", "poddu",
    ],
    "es": ["hola", "tengo", "quiero", "hoy", "mañana", "tarea", "tiempo", "gracias"],
    "fr": ["bonjour", "je suis", "aujourd'hui", "demain", "travail", "merci", "temps"],
    "de": ["hallo", "heute", "morgen", "arbeit", "zeit", "danke", "aufgabe"],
}

# Common regional/mixed-language normalization map for rule-based fallback
MIXED_PHRASE_MAP = {
    "ivattu": "today",
    "naale": "tomorrow",
    "naanu": "I",
    "hogbeku": "need to go",
    "madbeku": "need to complete",
    "kelasa": "work",
    "sanje": "evening",
    "belagge": "morning",
    "aaj": "today",
    "kal": "tomorrow",
    "kaam": "work",
    "padhai": "study",
    "subah": "morning",
    "shaam": "evening",
    "inniku": "today",
    "poganum": "need to go",
    "pannanum": "need to do",
}


def detect_language(text: str, default: str = "en") -> Tuple[str, bool]:
    """
    Detect primary language code and whether the input is mixed/romanized.
    Returns (lang_code, is_mixed).
    """
    if not text or not text.strip():
        return default, False

    for code, pattern in SCRIPT_RANGES:
        if re.search(pattern, text):
            # Check for Marathi-specific Devanagari words if Devanagari matched
            if code == "hi" and any(w in text for w in ("माझं", "माझी", "आहे", "आहेत", "उद्या", "मला", "करायचं")):
                return "mr", False
            return code, False

    lowered = text.lower()
    tokens = set(re.findall(r"[a-z']+", lowered))
    best_lang = None
    best_hits = 0
    for lang_code, hints in ROMANIZED_HINTS.items():
        hits = len(tokens.intersection(hints))
        if hits > best_hits:
            best_hits = hits
            best_lang = lang_code

    if best_lang and best_hits >= 1:
        return best_lang, True

    return default, False


def normalize_mixed_text(text: str) -> str:
    """Translate common Romanized regional tokens to English keywords for fallback intent parsing."""
    words = text.split()
    normalized = []
    for w in words:
        clean = re.sub(r"[^a-zA-Z]", "", w).lower()
        if clean in MIXED_PHRASE_MAP:
            normalized.append(MIXED_PHRASE_MAP[clean])
        else:
            normalized.append(w)
    return " ".join(normalized)


def get_language_name(code: str) -> str:
    return SUPPORTED_LANGUAGES.get(code, SUPPORTED_LANGUAGES["en"])["name"]


def get_greeting(lang_code: str, name: str, time_of_day: str = "morning") -> str:
    greetings = {
        "en": f"Good {time_of_day}, {name}! Here is your personalized life plan.",
        "kn": f"ಶುಭ { 'ಮುಂಜಾನೆ' if time_of_day == 'morning' else 'ಸಂಜೆ' }, {name}! ನಿಮ್ಮ ಇಂದಿನ ವೈಯಕ್ತಿಕ ಯೋಜನೆ ಇಲ್ಲಿದೆ.",
        "hi": f"नमस्ते {name}! आज की आपकी व्यक्तिगत योजना यहाँ है।",
        "ta": f"வணக்கம் {name}! இன்றைய உங்கள் தனிப்பட்ட திட்டம் இதோ.",
        "te": f"నమస్కారం {name}! ఈ రోజు మీ వ్యక్తిగత ప్రణాళిక ఇక్కడ ఉంది.",
        "ml": f"നമസ്കാരം {name}! ഇന്നത്തെ നിങ്ങളുടെ വ്യക്തിഗത പ്ലാൻ ഇതാ.",
        "mr": f"नमस्कार {name}! आजची तुमची वैयक्तिक योजना येथे आहे.",
        "es": f"¡Hola {name}! Aquí tienes tu plan personal para hoy.",
        "fr": f"Bonjour {name} ! Voici votre programme personnalisé pour aujourd'hui.",
        "de": f"Hallo {name}! Hier ist dein persönlicher Tagesplan.",
    }
    return greetings.get(lang_code, greetings["en"])
