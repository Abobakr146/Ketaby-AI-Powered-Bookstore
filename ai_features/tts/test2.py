"""
Trial script: runs the real TTS pipeline on a page range and joins the
segment files into one audio file, adding nothing of its own.

Usage (page numbers are the PDF's physical pages, starting at 1):
    python -m ai_features.tts.test2 ai_features\tts\books\book.pdf FIRST_PAGE LAST_PAGE
    ex: python -m ai_features.tts.test2 ai_features\tts\books\71.pdf 1 3
        python -m ai_features.tts.test2 ai_features\tts\books\71.pdf 18 21
"""
import os
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

from .pipeline import AudiobookPipeline


def load_env() -> None:
    for path in (
    Path(__file__).resolve().parents[1] / ".env",
    Path(__file__).with_name(".env"),
    Path(".env"),
    ):
        if path.exists():
            for line in path.read_text(encoding="utf-8").splitlines():
                if "=" in line and not line.strip().startswith("#"):
                    key, value = line.split("=", 1)
                    os.environ.setdefault(key.strip(), value.strip().strip("\"'"))
    os.environ.setdefault("TTS_AUDIO2_DIR", "audio2")


def main() -> None:
    if len(sys.argv) != 4:
        sys.exit("Usage: python -m ai_features.tts.listen book.pdf FIRST_PAGE LAST_PAGE")
    pdf, first, last = Path(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
    load_env()
    tts = AudiobookPipeline()
    book_id = pdf.stem  # the file name is the book id in this trial

    print("Extracting text (a large book takes a while)...")
    segments = tts.prepare(book_id, pdf, refresh=True)
    wanted = [s for s in segments if first <= s["page"] <= last]
    if not wanted:
        sys.exit("No text found on these pages.")

    parts, rate = [], None
    for i, segment in enumerate(wanted, start=1):
        print(f"{i}/{len(wanted)} segment {segment['n']} ({segment['type']})")
        result = tts.get_segment_audio(book_id, segment["n"])
        audio, rate = sf.read(result["audio_path"], dtype="float32")
        parts.append(audio)

    out = tts.settings.audio_dir / f"{book_id}_p{first}-{last}.wav"
    sf.write(out, np.concatenate(parts), rate)
    print(f"Done: {out}")


if __name__ == "__main__":
    main()
