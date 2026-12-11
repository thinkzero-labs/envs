def make_slug(text: str) -> str:
    # BUG: fails to strip/collapse repeated whitespace
    return text.lower().replace(' ', '-')
