"""
pipeline.py
The entry point: returns the audio file for one chunk and prepares the
next chunk in the background.
"""
import logging
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .config import load_settings
from .db import ChunkRepository
from .engine import KokoroEngine
from .overlap import remove_overlap
from .storage import AudioStorage

log = logging.getLogger(__name__)


class AudiobookPipeline:
    def __init__(self, settings=None, repo=None, engine=None):
        self.settings = settings or load_settings()
        self.repo = repo or ChunkRepository(self.settings)
        self.engine = engine or KokoroEngine(self.settings.voice, self.settings.speed)
        self.storage = AudioStorage(self.settings.audio_dir)
        self._pool = ThreadPoolExecutor(max_workers=1)  # background prefetch
        self._locks: dict[Path, threading.Lock] = {}
        self._locks_guard = threading.Lock()

    def get_chunk_audio(self, book_id, chunk_no: int) -> dict:
        """audio_path is None when the chunk adds no new text (skip it)."""
        path = self._generate(book_id, chunk_no)
        next_no = self.repo.get_next_number(book_id, chunk_no)
        if next_no is not None:
            self._pool.submit(self._prefetch, book_id, next_no)
        return {"audio_path": path, "next_chunk_no": next_no}

    def _generate(self, book_id, chunk_no: int) -> Path | None:
        raw = self.repo.get_text(book_id, chunk_no)
        if raw is None:
            raise LookupError(f"chunk {chunk_no} not found for book {book_id}")
        previous = self.repo.get_previous_text(book_id, chunk_no)
        text = remove_overlap(previous, raw, self.settings.min_overlap_chars)
        if not text:
            return None

        path = self.storage.path_for(
            book_id, chunk_no, text, self.settings.voice, self.settings.speed)
        with self._locks_guard:
            lock = self._locks.setdefault(path, threading.Lock())
        # the lock stops a request and a prefetch generating the same file twice
        with lock:
            if not path.exists():
                self.storage.save(path, lambda tmp: self.engine.synthesize_to_file(text, tmp))
        return path

    def _prefetch(self, book_id, chunk_no: int) -> None:
        try:
            self._generate(book_id, chunk_no)
        except Exception:
            log.exception("prefetch failed: book=%s chunk=%s", book_id, chunk_no)
