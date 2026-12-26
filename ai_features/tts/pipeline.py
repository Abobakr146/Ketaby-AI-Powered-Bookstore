# """
# pipeline.py
# The entry point: returns the audio file for one chunk and prepares the
# next chunk in the background.
# """
# import logging
# import threading
# from concurrent.futures import ThreadPoolExecutor
# from pathlib import Path

# from .config import load_settings
# from .db import ChunkRepository
# from .engine import KokoroEngine
# from .overlap import remove_overlap
# from .storage import AudioStorage

# log = logging.getLogger(__name__)


# class AudiobookPipeline:
#     def __init__(self, settings=None, repo=None, engine=None):
#         self.settings = settings or load_settings()
#         self.repo = repo or ChunkRepository(self.settings)
#         self.engine = engine or KokoroEngine(self.settings.voice, self.settings.speed)
#         self.storage = AudioStorage(self.settings.audio_dir)
#         self._pool = ThreadPoolExecutor(max_workers=1)  # background prefetch
#         self._locks: dict[Path, threading.Lock] = {}
#         self._locks_guard = threading.Lock()

#     def get_chunk_audio(self, book_id, chunk_no: int) -> dict:
#         """audio_path is None when the chunk adds no new text (skip it)."""
#         path = self._generate(book_id, chunk_no)
#         next_no = self.repo.get_next_number(book_id, chunk_no)
#         if next_no is not None:
#             self._pool.submit(self._prefetch, book_id, next_no)
#         return {"audio_path": path, "next_chunk_no": next_no}

#     def _generate(self, book_id, chunk_no: int) -> Path | None:
#         raw = self.repo.get_text(book_id, chunk_no)
#         if raw is None:
#             raise LookupError(f"chunk {chunk_no} not found for book {book_id}")
#         previous = self.repo.get_previous_text(book_id, chunk_no)
#         text = remove_overlap(previous, raw, self.settings.min_overlap_chars)
#         if not text:
#             return None

#         path = self.storage.path_for(
#             book_id, chunk_no, text, self.settings.voice, self.settings.speed)
#         with self._locks_guard:
#             lock = self._locks.setdefault(path, threading.Lock())
#         # the lock stops a request and a prefetch generating the same file twice
#         with lock:
#             if not path.exists():
#                 self.storage.save(path, lambda tmp: self.engine.synthesize_to_file(text, tmp))
#         return path

#     def _prefetch(self, book_id, chunk_no: int) -> None:
#         try:
#             self._generate(book_id, chunk_no)
#         except Exception:
#             log.exception("prefetch failed: book=%s chunk=%s", book_id, chunk_no)






"""
pipeline.py
The entry point of the TTS feature.
1. prepare(): extracts a book's PDF into segments.json (once per book).
2. get_segment_audio(): returns one segment's audio and prepares the next.
"""
import json
import logging
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .config import load_settings
from .engine import KokoroEngine
from .extract import extract
from .storage import AudioStorage

log = logging.getLogger(__name__)


class AudiobookPipeline:
    def __init__(self, settings=None, engine=None):
        self.settings = settings or load_settings()
        self.engine = engine or KokoroEngine(self.settings.voice, self.settings.speed)
        self.storage = AudioStorage(self.settings.audio_dir)
        self._pool = ThreadPoolExecutor(max_workers=1)  # background prefetch
        self._locks: dict[Path, threading.Lock] = {}
        self._locks_guard = threading.Lock()

    def _segments_file(self, book_id) -> Path:
        # same folder as the book's audio files
        return self.storage.path_for(book_id, 0, "", "x", 1.0).parent / "segments.json"

    def prepare(self, book_id, pdf_path, refresh: bool = False) -> list[dict]:
        """Extracts the text once; refresh=True extracts it again."""
        path = self._segments_file(book_id)
        if refresh or not path.exists():
            segments = extract(str(pdf_path))
            if not segments:
                raise ValueError("No text found. A scanned PDF needs OCR first.")
            data = json.dumps(segments, ensure_ascii=False, indent=2)
            self.storage.save(path, lambda tmp: Path(tmp).write_text(data, encoding="utf-8"))
        return self.load_segments(book_id)

    def load_segments(self, book_id) -> list[dict]:
        path = self._segments_file(book_id)
        if not path.exists():
            raise LookupError(f"book {book_id} is not prepared yet")
        return json.loads(path.read_text(encoding="utf-8"))

    def get_segment_audio(self, book_id, segment_no: int) -> dict:
        """Segment numbers start at 1. next_segment_no is None at the end."""
        segments = self.load_segments(book_id)
        if not 1 <= segment_no <= len(segments):
            raise LookupError(f"segment {segment_no} not found for book {book_id}")
        segment = segments[segment_no - 1]
        path = self._generate(book_id, segment)
        next_no = None
        if segment_no < len(segments):
            next_no = segment_no + 1
            self._pool.submit(self._prefetch, book_id, segments[segment_no])
        return {"audio_path": path, "next_segment_no": next_no,
                "type": segment["type"], "page": segment["page"]}

    def _generate(self, book_id, segment: dict) -> Path:
        text, kind = segment["text"], segment["type"]
        path = self.storage.path_for(
            book_id, segment["n"], f"{kind}|{text}", self.settings.voice, self.settings.speed)
        with self._locks_guard:
            lock = self._locks.setdefault(path, threading.Lock())
        # the lock stops a request and a prefetch generating the same file twice
        with lock:
            if not path.exists():
                self.storage.save(
                    path, lambda tmp: self.engine.synthesize_to_file(text, tmp, kind))
        return path

    def _prefetch(self, book_id, segment: dict) -> None:
        try:
            self._generate(book_id, segment)
        except Exception:
            log.exception("prefetch failed: book=%s segment=%s", book_id, segment["n"])
