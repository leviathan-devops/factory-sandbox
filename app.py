def greet(name: str) -> str:
    return f"hello {name}"


def reverse_words(text: str) -> str:
    return " ".join(text.split()[::-1])
