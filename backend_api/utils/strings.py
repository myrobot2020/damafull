import re
from typing import Any, List, Set

STOPWORDS = frozenset(
    "a an and are as at be but by do for from get got has have he her him his how "
    "if in into is it its just me my no nor not now of on or our out own she so "
    "some than that the their them then there these they this those through to too "
    "very was we were what when where which who will with would you your".split()
)

CHAT_SUBSTANTIVE_HINT = re.compile(
    r"\b(?:"
    r"what|why|when|where|who|whom|which|"
    r"how\s+(?:do|does|did|can|could|should|would|is|are|was|were|many|much|long|far|often|come|work)"
    r"|explain|meaning|define|sutta|suttas|dhamma|buddha|"
    r"noble|eightfold|path|meditation|jhana|karma|rebirth|nibbana|nirvana|teach|teaching|"
    r"compare|difference|according|chapter|verse|quote|paraphrase|discourse|canon"
    r"|an\d+\s*\.|c?an\s*\d"
    r")\b",
    re.I,
)

CHAT_GREETING_PHRASES = frozenset(
    {
        "hi", "hello", "hey", "yo", "sup", "howdy", "greetings", "hi there", "hey there",
        "hello there", "good morning", "good afternoon", "good evening", "good day",
        "thanks", "thank you", "thankyou", "thx", "ty", "ok", "okay", "ok thanks",
        "okay thanks", "thanks a lot", "thank you so much", "tysm", "bye", "goodbye",
        "see you", "cya", "later", "whats up", "what's up", "wassup", "how are you",
        "how are u", "how r u", "nice to meet you", "morning", "evening", "afternoon",
    }
)

def normalize_suttaid_an1(raw: Any) -> str:
    """Canonical form: 'AN 1.5.8'"""
    s = str(raw or "").strip()
    if not s:
        return ""
    s = re.sub(r"^AN\s*", "AN ", s, flags=re.I).strip()
    if s.upper().startswith("AN ") and len(s) > 3:
        return "AN " + s[3:].strip()
    if re.match(r"^\d", s):
        return "AN " + s
    return s

def normalize_suttaid_an2(raw: Any) -> str:
    """Canonical form: 'AN 2.1.2'"""
    s = str(raw or "").strip()
    if not s:
        return ""
    if re.match(r"^AN\s+", s, flags=re.I):
        tail = re.sub(r"^AN\s+", "", s, flags=re.I).strip()
        return ("AN " + tail) if tail else ""
    return "AN " + s

def normalize_commentary_id(raw: Any) -> str:
    """Canonical form: 'cAN 1.5.8'"""
    s = str(raw or "").strip()
    if not s:
        return ""
    s = re.sub(r"^c\s*an\s*", "cAN ", s, flags=re.I).strip()
    if s.lower().startswith("can") and not s.startswith("cAN "):
        s = "cAN " + s[3:].strip()
    return s

def preview_text(text: str, limit: int = 1600) -> str:
    s = (text or "").strip()
    if not s:
        return ""
    if len(s) <= limit:
        return s
    return s[:limit].rstrip() + "…"

def tokenize_query(q: str, stopwords: Set[str] = STOPWORDS) -> List[str]:
    tokens = []
    for t in re.findall(r"[a-zA-Z0-9']+", (q or "").lower()):
        if t in stopwords:
            continue
        if len(t) >= 3 or t.isdigit():
            tokens.append(t)
    return tokens[:12]

def normalize_chat_probe(q: str) -> str:
    t = (q or "").strip().lower()
    t = re.sub(r"[!?.]+$", "", t)
    t = re.sub(r"\s+", " ", t)
    return t

def construct_sc_url(suttaid: str) -> str:
    """Best-effort SuttaCentral URL construction."""
    if not suttaid:
        return ""
    # Remove 'AN ' prefix and replace spaces with dots
    slug = suttaid.lower()
    if slug.startswith("an "):
        slug = slug[3:]
    slug = slug.strip().replace(" ", ".")
    if not slug.startswith("an"):
        slug = "an" + slug
    return f"https://suttacentral.net/{slug}/en/sujato"

def is_chat_only_message(question: str) -> bool:
    q = (question or "").strip()
    if not q or len(q) > 140:
        return False
    if re.search(r"\d", q):
        return False
    low = q.lower()
    if "?" in q and not re.search(r"how\s+are\s+you", low):
        return False
    if CHAT_SUBSTANTIVE_HINT.search(low):
        return False
    norm = normalize_chat_probe(q)
    if norm in CHAT_GREETING_PHRASES:
        return True
    if len(norm) <= 10:
        tokens = re.findall(r"[a-z']+", norm)
        if not tokens:
            return False
        small = frozenset(
            {"hi", "hey", "hello", "yo", "sup", "there", "you", "thanks", "thank", "thx", "ty", "ok", "okay", "yes", "no", "hm", "hmm", "cool", "nice", "great", "good", "well", "morning", "afternoon", "evening", "day", "bye", "welcome", "back", "again", "a", "the", "to", "so", "very", "just", "im", "i", "am", "are", "is", "it", "me", "my", "we"}
        )
        if len(tokens) <= 5 and all(t in small for t in tokens):
            return True
    return False
