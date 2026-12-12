"""Lyrics text helpers. Lyrics are used exactly as given; only the Romanian cedilla letters are fixed."""

_CEDILLA_TO_COMMA = str.maketrans({"ş": "ș", "ţ": "ț", "Ş": "Ș", "Ţ": "Ț"})


def normalise(text: str) -> str:
    """ş ţ Ş Ţ (cedilla) → ș ț Ș Ț (comma below); Windows line endings → \\n."""
    return text.replace("\r\n", "\n").translate(_CEDILLA_TO_COMMA)
