import re


def greet(name: str) -> str:
    return f"hello {name}"


def reverse_words(text: str) -> str:
    return " ".join(text.split()[::-1])


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.strip().lower())
    return slug.strip("-")
