"""
test_tts.py
Tries the TTS service on a real book: generates audio for its first chunks.

Run:
    python -m ai_features.tts.test_tts BOOK_ID            # first 3 chunks
    python -m ai_features.tts.test_tts BOOK_ID 10         # first 10 chunks
"""
import logging
import os
import sys
import time
from pathlib import Path

from .pipeline import AudiobookPipeline


def load_env(path=Path(__file__).resolve().parents[1] / ".env") -> None:
    # minimal .env reader, so no extra package is needed
    if not path.exists():
        sys.exit(f"Missing {path}. Rename env.example to .env and fill it in.")
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit("Usage: python test_tts.py BOOK_ID [HOW_MANY_CHUNKS]")
    book_id = sys.argv[1]
    count = int(sys.argv[2]) if len(sys.argv) > 2 else 3

    logging.basicConfig(level=logging.WARNING)  # shows prefetch errors
    load_env()
    tts = AudiobookPipeline()

    # -1 is below any chunk number, so this returns the book's first chunk
    chunk_no = tts.repo.get_next_number(book_id, -1)
    if chunk_no is None:
        sys.exit(f"No chunks found for book {book_id}")

    for _ in range(count):
        start = time.perf_counter()
        result = tts.get_chunk_audio(book_id, chunk_no)
        seconds = time.perf_counter() - start
        print(f"chunk {chunk_no}: {result['audio_path']}  ({seconds:.1f}s)")
        chunk_no = result["next_chunk_no"]
        if chunk_no is None:
            break


if __name__ == "__main__":
    main()
