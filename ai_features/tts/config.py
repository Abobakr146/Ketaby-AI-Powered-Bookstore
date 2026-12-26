# """
# config.py
# Reads all TTS settings from environment variables, so nothing about the
# database schema or the server is hard-coded.
# """
# import os
# from dataclasses import dataclass
# from pathlib import Path


# @dataclass(frozen=True)
# class Settings:
#     db_url: str
#     chunks_table: str      # may include a schema, e.g. "public.chunks"
#     book_id_column: str
#     chunk_no_column: str
#     text_column: str
#     audio_dir: Path
#     voice: str
#     speed: float
#     min_overlap_chars: int


# def load_settings() -> Settings:
#     # os.environ[...] raises KeyError if a required value is missing
#     env = os.environ
#     return Settings(
#         db_url=env["DATABASE_URL"],
#         chunks_table=env["TTS_CHUNKS_TABLE"],
#         book_id_column=env["TTS_BOOK_ID_COLUMN"],
#         chunk_no_column=env["TTS_CHUNK_NO_COLUMN"],
#         text_column=env["TTS_TEXT_COLUMN"],
#         audio_dir=Path(env["TTS_AUDIO_DIR"]),
#         voice=env.get("TTS_VOICE", "am_michael"),   # American female voice
#         speed=float(env.get("TTS_SPEED", "1.0")),
#         # shorter matches are treated as coincidence, not overlap
#         min_overlap_chars=int(env.get("TTS_MIN_OVERLAP_CHARS", "20")),
#     )










"""
config.py
Reads the TTS settings from environment variables.
"""
import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    audio_dir: Path
    voice: str
    speed: float


def load_settings() -> Settings:
    env = os.environ
    return Settings(
        audio_dir=Path(env["TTS_AUDIO2_DIR"]),     # required
        voice=env.get("TTS_VOICE", "am_michael"),  # American male voice
        speed=float(env.get("TTS_SPEED", "0.9")),
    )
