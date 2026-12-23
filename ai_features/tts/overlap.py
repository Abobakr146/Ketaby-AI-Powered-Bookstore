"""
overlap.py
Removes the text a chunk repeats from the end of the previous chunk,
so the listener does not hear the same sentences twice.
"""


def remove_overlap(previous: str | None, current: str, min_chars: int = 20) -> str:
    current = current.strip()
    if not previous:
        return current
    previous = previous.strip()

    # try the longest possible overlap first
    for size in range(min(len(previous), len(current)), min_chars - 1, -1):
        if previous.endswith(current[:size]):
            # if the cut falls inside a word, keep the whole word
            while 0 < size < len(current) and current[size - 1].isalnum() and current[size].isalnum():
                size -= 1
            return current[size:].strip()
    return current
