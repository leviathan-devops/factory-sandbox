def greet(name: str) -> str:
    return f"hello {name}"


def truncate_label(text: str, max_len: int) -> str:
    if max_len < 1:
        raise ValueError("max_len must be >= 1")
    if len(text) <= max_len:
        return text
    if max_len <= 3:
        return text[:max_len]
    return text[:max_len - 3] + "..."
