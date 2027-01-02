# Vendored from pirlruc/github-scaffold@1.25.4 (dc4d338a0062671ee3e21fb945ca6c7edddd2408).
"""Strip an optional markdown link title from a destination."""


def strip_title(inner: str) -> str:
    """Drop an optional markdown link title from a destination."""
    text = inner.strip()
    if not text:
        return ""
    if text.startswith("<"):
        end = text.find(">")
        return text[1:end].strip() if end != -1 else text
    for quote in (' "', " '", " ("):
        idx = text.find(quote)
        if idx > 0:
            return text[:idx].strip()
    return text.split()[0]
