"""Name normalisation used to group spelling variants of the same site/sponsor."""
import re
import unicodedata

# Legal / generic words that do not identify the organisation.
_NOISE = {"a/s", "aps", "ltd", "inc", "gmbh", "ag", "the", "of", "de", "og"}


def strip_accents(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def normalize_name(raw: str | None) -> str | None:
    """Lowercase, strip accents/punctuation, drop legal suffixes, collapse spaces.

    Returns None for empty input so callers can flag it as missing.
    """
    if raw is None or not raw.strip():
        return None
    # Danish letters first: NFKD would turn "å" into "a", but "Aarhus" is the same city as "Århus".
    text = raw.lower().replace("ø", "o").replace("æ", "ae").replace("å", "aa")
    text = strip_accents(text)
    text = re.sub(r"[^\w\s/]", " ", text)
    tokens = [t for t in text.split() if t not in _NOISE]
    return " ".join(tokens) or None
