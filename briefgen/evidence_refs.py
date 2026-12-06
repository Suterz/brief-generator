"""Resolve source witnesses to unique half-open offsets in the frozen text."""
import re


_TOKENS = re.compile(r"■[A-Za-z](?!\w)|[+−-]?\d+(?:[.,]\d+)*(?:[eE][+−-]?\d+)?|[^\W\d]+|\S")
_TYPOGRAPHY = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"', "−": "-"})


def _tokens(text):
    for match in _TOKENS.finditer(text or ""):
        token = match[0]
        if re.fullmatch(r"■[A-Za-z]", token):
            continue  # Explicit OCR marker, never remove unmarked variables.
        yield token.translate(_TYPOGRAPHY), match.start(), match.end()


def quote_key(text):
    return " ".join(token for token, _, _ in _tokens(text))


def resolve_quote(source, quote):
    """Return the unique original substring location, or None."""
    wanted = tuple(token for token, _, _ in _tokens(quote))
    if not wanted or not any(char.isalnum() for token in wanted for char in token):
        return None
    tokens = list(_tokens(source))
    values = tuple(token for token, _, _ in tokens)
    length = len(wanted)
    found = None
    for start in range(len(values) - length + 1):
        if values[start:start + length] != wanted:
            continue
        if found is not None:
            return None
        found = tokens[start][1], tokens[start + length - 1][2]
    return found
