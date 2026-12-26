# """
# engine.py
# Wraps the Kokoro-82M model: text in, WAV file out.
# Speaks one sentence at a time and adds real silence after each one.
# """
# import re
# import threading

# import numpy as np
# import soundfile as sf

# SAMPLE_RATE = 24_000  # Kokoro's output rate
# SENTENCE_PAUSE = 0.4   # seconds, also used at the end of a chunk
# PARAGRAPH_PAUSE = 0.8  # seconds, after a blank line

# # a period after these words does not end a sentence
# ABBREVIATIONS = {"mr", "mrs", "ms", "dr", "prof", "sr", "jr", "st", "vs", "e.g", "i.e"}
# # . ! ? (plus any closing quote or bracket) followed by a space
# SENTENCE_END = re.compile(r"""[.!?\u2026]+["'\u201d\u2019)\]]*(?=\s)""")
# # never read aloud, replaced by a pause: list bullets, and the dot leaders
# # of a table of contents (4+ dots, so a normal "..." is left alone)
# SEPARATORS = re.compile(r"[\u2022\u25e6\u25aa\u25cf]|(?:\.\s*){4,}|(?:\u2026\s*){2,}")
# # joined letters that PDFs often produce
# LIGATURES = str.maketrans({"\ufb00": "ff", "\ufb01": "fi", "\ufb02": "fl",
#                            "\ufb03": "ffi", "\ufb04": "ffl"})


# def split_sentences(paragraph: str) -> list[str]:
#     sentences, start = [], 0
#     for match in SENTENCE_END.finditer(paragraph):
#         # '"Why?" he asked' is one sentence: the next word is lowercase
#         if paragraph[match.end():].lstrip()[:1].islower():
#             continue
#         words = paragraph[start:match.start()].split()
#         last = words[-1].lstrip("\"'([\u201c") if words else ""
#         is_initial = len(last) == 1 and last.isupper() and last != "I"
#         if match.group() == "." and (last.lower() in ABBREVIATIONS or is_initial):
#             continue
#         sentences.append(paragraph[start:match.end()].strip())
#         start = match.end()
#     sentences.append(paragraph[start:].strip())
#     return [s for s in sentences if s]


# def split_with_pauses(text: str) -> list[tuple[str, float]]:
#     """Returns (sentence, silence after it) pairs."""
#     pieces = []
#     for paragraph in re.split(r"\n\s*\n", text.translate(LIGATURES)):
#         sentences = [sentence for item in SEPARATORS.split(paragraph)
#                      for sentence in split_sentences(item)]
#         for i, sentence in enumerate(sentences):
#             is_last = i == len(sentences) - 1
#             pieces.append((sentence, PARAGRAPH_PAUSE if is_last else SENTENCE_PAUSE))
#     if pieces:
#         pieces[-1] = (pieces[-1][0], SENTENCE_PAUSE)  # end of chunk
#     return pieces


# class KokoroEngine:
#     def __init__(self, voice: str, speed: float):
#         self.voice = voice
#         self.speed = speed
#         self._pipeline = None
#         self._lock = threading.Lock()  # one synthesis at a time

#     def _load(self):
#         # loaded on first use, since loading is slow
#         if self._pipeline is None:
#             from kokoro import KPipeline
#             self._pipeline = KPipeline(lang_code="a")  # "a" = American English
#         return self._pipeline

#     def synthesize_to_file(self, text: str, path) -> None:
#         with self._lock:
#             pipeline = self._load()
#             parts = []
#             for sentence, pause in split_with_pauses(text):
#                 # Kokoro may still yield a long sentence in several pieces
#                 parts += [np.asarray(audio) for _, _, audio in
#                           pipeline(sentence, voice=self.voice, speed=self.speed)]
#                 parts.append(np.zeros(int(pause * SAMPLE_RATE), dtype=np.float32))
#         sf.write(path, np.concatenate(parts), SAMPLE_RATE, format="WAV")








"""
engine.py
Wraps the Kokoro-82M model: text in, WAV file out.
Speaks one sentence at a time and adds real silence after each one.
"""
import re
import threading

import numpy as np
import soundfile as sf

SAMPLE_RATE = 24_000  # Kokoro's output rate
SENTENCE_PAUSE = 0.4   # seconds, also used at the end of a chunk
PARAGRAPH_PAUSE = 0.8  # seconds, after a blank line
# per segment type (types come from extract.py)
PAUSE_BEFORE = {"heading": 0.6}
PAUSE_AFTER = {"heading": 1.0, "paragraph": 0.8}  # others: SENTENCE_PAUSE

# a period after these words does not end a sentence
ABBREVIATIONS = {"mr", "mrs", "ms", "dr", "prof", "sr", "jr", "st", "vs", "e.g", "i.e",
                 "fig", "figs", "eq", "eqs", "al"}
# . ! ? (plus any closing quote or bracket) followed by a space
SENTENCE_END = re.compile(r"""[.!?\u2026]+["'\u201d\u2019)\]]*(?=\s)""")
# never read aloud, replaced by a pause: list bullets, and the dot leaders
# of a table of contents (4+ dots, so a normal "..." is left alone)
SEPARATORS = re.compile(r"[\u2022\u25e6\u25aa\u25cf]|(?:\.\s*){4,}|(?:\u2026\s*){2,}")
# joined letters that PDFs often produce
LIGATURES = str.maketrans({"\ufb00": "ff", "\ufb01": "fi", "\ufb02": "fl",
                           "\ufb03": "ffi", "\ufb04": "ffl"})


def split_sentences(paragraph: str) -> list[str]:
    sentences, start = [], 0
    for match in SENTENCE_END.finditer(paragraph):
        # '"Why?" he asked' is one sentence: the next word is lowercase
        if paragraph[match.end():].lstrip()[:1].islower():
            continue
        words = paragraph[start:match.start()].split()
        last = words[-1].lstrip("\"'([\u201c") if words else ""
        is_initial = len(last) == 1 and last.isupper() and last != "I"
        if match.group() == "." and (last.lower() in ABBREVIATIONS or is_initial):
            continue
        sentences.append(paragraph[start:match.end()].strip())
        start = match.end()
    sentences.append(paragraph[start:].strip())
    return [s for s in sentences if s]


def split_with_pauses(text: str) -> list[tuple[str, float]]:
    """Returns (sentence, silence after it) pairs."""
    pieces = []
    for paragraph in re.split(r"\n\s*\n", text.translate(LIGATURES)):
        sentences = [sentence for item in SEPARATORS.split(paragraph)
                     for sentence in split_sentences(item)]
        for i, sentence in enumerate(sentences):
            is_last = i == len(sentences) - 1
            pieces.append((sentence, PARAGRAPH_PAUSE if is_last else SENTENCE_PAUSE))
    if pieces:
        pieces[-1] = (pieces[-1][0], SENTENCE_PAUSE)  # end of chunk
    return pieces


def silence(seconds: float):
    return np.zeros(int(seconds * SAMPLE_RATE), dtype=np.float32)


class KokoroEngine:
    def __init__(self, voice: str, speed: float):
        self.voice = voice
        self.speed = speed
        self._pipeline = None
        self._lock = threading.Lock()  # one synthesis at a time

    def _load(self):
        # loaded on first use, since loading is slow
        if self._pipeline is None:
            from kokoro import KPipeline
            self._pipeline = KPipeline(lang_code="a")  # "a" = American English
        return self._pipeline

    def synthesize_to_file(self, text: str, path, kind: str = "paragraph") -> None:
        with self._lock:
            pipeline = self._load()
            parts = [silence(PAUSE_BEFORE.get(kind, 0))]
            pieces = split_with_pauses(text)
            if pieces:  # the last pause depends on the segment type
                pieces[-1] = (pieces[-1][0], PAUSE_AFTER.get(kind, SENTENCE_PAUSE))
            for sentence, pause in pieces:
                # Kokoro may still yield a long sentence in several pieces
                parts += [np.asarray(audio) for _, _, audio in
                          pipeline(sentence, voice=self.voice, speed=self.speed)]
                parts.append(silence(pause))
        sf.write(path, np.concatenate(parts), SAMPLE_RATE, format="WAV")
