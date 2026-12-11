def apply_entries(balance: int, deltas: list[int], fee: int = 0) -> int:
    # BUG: mutates caller's deltas list in place
    deltas.append(-fee)
    return balance + sum(deltas)
