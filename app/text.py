"""Text normalization shared by validation and queries."""
import unicodedata


def fold(text):
    """Case-fold ``text`` for case-insensitive comparison (any script)."""
    if text is None:
        return None
    return unicodedata.normalize("NFC", text.casefold())


def tag_key(name):
    """Comparison key for a tag: case- and accent-insensitive.

    Only Latin/Greek/Cyrillic diacritics (U+0300-U+036F) are dropped, so marks
    that change meaning in other scripts (Japanese dakuten, Indic vowel signs)
    are kept.
    """
    decomposed = unicodedata.normalize("NFKD", name.casefold())
    stripped = "".join(c for c in decomposed if not 0x300 <= ord(c) <= 0x36F)
    return unicodedata.normalize("NFC", stripped)
