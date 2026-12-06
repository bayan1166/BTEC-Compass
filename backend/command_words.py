"""Local lexical learning hints only: no AI, grading or assignment generation."""
import json
from pathlib import Path
import re
import unicodedata

CATALOG = Path(__file__).resolve().parents[1] / "data" / "command_words.json"
MAX_CRITERION_CHARS = 20_000


def load_guide():
    """Fresh public learning content; never cache teacher text or checklist state."""
    entries = json.loads(CATALOG.read_text(encoding="utf-8"))
    if not isinstance(entries, list) or not entries:
        raise ValueError("Learning guide unavailable.")
    seen = set()
    for entry in entries:
        if (not isinstance(entry, dict) or not isinstance(entry.get("id"), str)
                or not entry["id"] or entry["id"] in seen
                or not isinstance(entry.get("aliases"), list) or not entry["aliases"]
                or any(not isinstance(a, str) or not a.strip() for a in entry["aliases"])):
            raise ValueError("Learning guide unavailable.")
        seen.add(entry["id"])
        for field in ("name", "definition", "evidence", "example", "contrast", "checklist", "questions"):
            pair = entry.get(field)
            if not isinstance(pair, dict) or set(pair) != {"en", "ar"}:
                raise ValueError("Learning guide unavailable.")
            if field in ("checklist", "questions"):
                if any(not isinstance(v, list) or not v
                       or any(not isinstance(s, str) or not s.strip() for s in v) for v in pair.values()):
                    raise ValueError("Learning guide unavailable.")
                if len(pair["en"]) != len(pair["ar"]):
                    raise ValueError("Learning guide unavailable.")
            elif any(not isinstance(v, str) or not v.strip() for v in pair.values()):
                raise ValueError("Learning guide unavailable.")
    return entries


def normalize_word(value):
    value = unicodedata.normalize("NFKC", value).casefold()
    value = re.sub("[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640]", "", value)
    return value.translate(str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ى": "ي"}))


def detect_command_words(criterion):
    """Return possible whole-word matches, not an interpretation of a criterion.

    Preserve input verbatim. Shared Arabic translations, multiple terms, negation
    and meta-language never silently collapse into one asserted instruction.
    Unknown terms and over-limit input are explicitly unsupported, not guessed.
    """
    if not isinstance(criterion, str) or not criterion.strip():
        return {"matches": [], "status": "unknown", "reason": "no_match"}
    if len(criterion) > MAX_CRITERION_CHARS:
        return {"matches": [], "status": "unknown", "reason": "too_long"}
    aliases = {}
    for entry in load_guide():
        for alias in entry["aliases"]:
            aliases.setdefault(normalize_word(alias), []).append(entry["id"])
    tokens = re.findall(r"[^\W\d_]+", normalize_word(criterion), re.UNICODE)
    matches = []
    shared_alias = False
    for token in tokens:
        # A conservative attached Arabic "and", not stemming or substring search.
        key = token
        if key not in aliases and key.startswith("و") and re.fullmatch("[\u0621-\u064a]+", key):
            key = key[1:]
        found = aliases.get(key, [])
        shared_alias |= len(found) > 1
        for identifier in found:
            if identifier not in matches:
                matches.append(identifier)
    context_terms = {"not", "never", "avoid", "without", "no", "mean", "means", "meaning",
                     "word", "term", "لا", "ليس", "لم", "لن", "دون", "بدون", "كلمة", "معني", "مصطلح"}
    if not matches:
        status, reason = "unknown", "no_match"
    elif shared_alias:
        status, reason = "ambiguous", "shared_translation"
    elif (context_terms.intersection(tokens) or re.search("[<>]", criterion)
          or re.search(r"\b(?:don['’]t|doesn['’]t|shouldn['’]t|mustn['’]t|can['’]t|cannot)\b",
                       normalize_word(criterion))):
        status, reason = "ambiguous", "context"
    elif len(matches) > 1:
        status, reason = "multiple", "multiple_commands"
    else:
        status, reason = "single", "possible_match"
    return {"matches": matches, "status": status, "reason": reason}
