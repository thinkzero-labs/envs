def prorate_cents(total_cents: int, weights: list[int]) -> list[int]:
    """Split total_cents across weights. Starter float rounding fails conservation and >53-bit ints."""
    if total_cents < 0 or not weights or sum(weights) <= 0:
        raise ValueError('invalid inputs')
    s = sum(weights)
    return [round(total_cents * w / s) for w in weights]
