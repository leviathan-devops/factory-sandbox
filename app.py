def greet(name: str) -> str:
    return f"hello {name}"


def clamp_value(value: float, low: float, high: float) -> float:
    if low > high:
        raise ValueError("low must not be greater than high")
    if value < low:
        return low
    if value > high:
        return high
    return value
