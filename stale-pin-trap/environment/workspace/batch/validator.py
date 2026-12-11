from batch.config import MAX_BATCH

def is_valid_batch(n: int) -> bool:
    return isinstance(n, int) and not isinstance(n, bool) and 1 <= n <= MAX_BATCH
