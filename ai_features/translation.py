"""Arabic -> English query translation with NLLB-200 (facebook/nllb-200-distilled-600M).

Why this exists:
  - The catalog (chunks, descriptions, vectors) is English.
  - all-MiniLM-L6-v2 is English-only, so an Arabic question embedded directly
    retrieves nothing useful.
  - We translate ONLY the retrieval query. The LLM still receives the original
    Arabic question and answers in Arabic.

Used by:
  - semantic_search.search.semantic_search      (standalone search page)
  - book_assistant_chatbot.retrieval.retriever  (book page)
  - book_assistant_chatbot.retrieval.store      (homepage follow-ups)

Failure policy: translation is an optimisation, never a hard requirement.
If the model is missing or generation fails, the original text is returned
and a warning is logged, so retrieval keeps working.
"""

import logging  # warnings
import os  # env settings
import re  # Arabic-script detection
import threading  # one generation at a time (Django is multi-threaded)
from functools import lru_cache  # load model once + cache translations
from typing import Optional  # typing

logger = logging.getLogger(__name__)  # module logger

DEFAULT_MODEL = "facebook/nllb-200-distilled-600M"  # ~2.4 GB fp32, fits C: cache
SOURCE_LANGUAGE = "arb_Arab"  # NLLB code for Arabic
TARGET_LANGUAGE = "eng_Latn"  # NLLB code for English
MAX_INPUT_TOKENS = 256  # queries are short; longer text is truncated
DISABLED_VALUES = {"off", "none", "0", "false", "disabled", "no"}  # env switch

# Arabic letters in all the Unicode blocks NLLB handles (base, supplement,
# extended, presentation forms A/B).
_ARABIC_RE = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]")


class TranslationError(Exception):  # model missing / failed to load
    """The translation model is unavailable or failed to load."""


def detect_language(text: str) -> str:  # "ar" or "en"
    """Return 'ar' when the text contains Arabic letters, else 'en'."""
    if not text:  # empty input
        return "en"  # nothing to translate
    return "ar" if len(_ARABIC_RE.findall(text)) >= 2 else "en"  # 1 char = typo/noise


def _int_env(name: str, default: int, *, low: int, high: int) -> int:  # safe env int
    raw = (os.getenv(name) or "").strip()  # env value
    if not raw:  # missing
        return default  # default
    try:
        value = int(raw)  # parse
    except ValueError:  # junk
        logger.warning("%s=%r is not an integer; using %s.", name, raw, default)
        return default
    if not low <= value <= high:  # out of range
        logger.warning("%s=%s is outside [%s, %s]; using %s.", name, value, low, high, default)
        return default
    return value  # validated


class NLLBTranslator:  # lazy-loaded NLLB model
    def __init__(self, model_id: str = DEFAULT_MODEL, device: Optional[str] = None) -> None:
        try:
            import torch  # already installed with sentence-transformers
            from transformers import AutoModelForSeq2SeqLM, AutoTokenizer  # NLLB
        except ImportError as exc:  # not installed
            raise TranslationError(
                "NLLB needs 'transformers' and 'sentencepiece': "
                "pip install transformers sentencepiece"
            ) from exc

        self.model_id = model_id  # for logs
        self._torch = torch  # cached module
        self._lock = threading.Lock()  # serialise generate() calls
        self._max_input_tokens = _int_env(
            "CHATBOT_TRANSLATION_MAX_INPUT_TOKENS", MAX_INPUT_TOKENS, low=32, high=512
        )
        self._num_beams = _int_env("CHATBOT_TRANSLATION_BEAMS", 2, low=1, high=5)

        requested = (device or os.getenv("CHATBOT_TRANSLATION_DEVICE") or "auto").strip().lower()
        if requested in ("auto", "", "default"):  # pick automatically
            self.device = "cuda" if torch.cuda.is_available() else "cpu"
        else:  # explicit cpu / cuda / cuda:0
            self.device = requested

        try:  # heavy part: download + load
            self._tokenizer = AutoTokenizer.from_pretrained(model_id, src_lang=SOURCE_LANGUAGE)
            self._model = AutoModelForSeq2SeqLM.from_pretrained(model_id)
            self._model.to(self.device)
            self._model.eval()
        except Exception as exc:  # network / disk / version
            raise TranslationError(f"Could not load translation model {model_id!r}: {exc}") from exc

        # NLLB needs the target-language token forced as the first generated token.
        self._target_token_id = self._tokenizer.convert_tokens_to_ids(TARGET_LANGUAGE)

    def translate(self, text: str) -> str:  # Arabic -> English
        text = (text or "").strip()  # normalise
        if not text:  # nothing to do
            return ""
        with self._lock:  # transformers generate is not safe to run concurrently
            inputs = self._tokenizer(
                text,
                return_tensors="pt",
                truncation=True,
                max_length=self._max_input_tokens,
            ).to(self.device)
            input_tokens = int(inputs["input_ids"].shape[-1])  # prompt length
            max_new_tokens = max(32, min(256, input_tokens * 2 + 16))  # scale, capped
            with self._torch.inference_mode():  # no autograd
                output = self._model.generate(
                    **inputs,
                    forced_bos_token_id=self._target_token_id,  # force English
                    max_new_tokens=max_new_tokens,
                    num_beams=self._num_beams,
                )
            return self._tokenizer.batch_decode(output, skip_special_tokens=True)[0].strip()


@lru_cache(maxsize=1)  # one translator per process
def get_translator() -> Optional[NLLBTranslator]:  # None = translation disabled
    """Load NLLB once. Returns None when disabled or when loading fails."""
    model_id = (os.getenv("CHATBOT_TRANSLATION_MODEL") or DEFAULT_MODEL).strip()
    if model_id.lower() in DISABLED_VALUES:  # explicit opt-out
        logger.info("Query translation is disabled by CHATBOT_TRANSLATION_MODEL=%r.", model_id)
        return None
    try:
        translator = NLLBTranslator(model_id)  # downloads on first call
    except TranslationError as exc:  # missing package / weights
        logger.warning("Translation unavailable (%s); queries are used as-is.", exc)
        return None  # sticky: no retry storm
    logger.info("Loaded translation model %s on %s.", model_id, translator.device)
    return translator


@lru_cache(maxsize=1024)  # repeated follow-ups are free
def _translate_cached(text: str) -> str:  # raises on failure => failures are NOT cached
    translator = get_translator()  # may be None
    if translator is None:  # disabled
        raise TranslationError("Translation is disabled or unavailable.")
    return translator.translate(text)


def translate_to_english(text: str) -> str:  # public entry point
    """Translate Arabic text to English. English text is returned unchanged."""
    text = (text or "").strip()  # normalise
    if not text or detect_language(text) != "ar":  # English / empty
        return text  # no-op
    try:
        translated = _translate_cached(text)  # cached NLLB call
    except Exception as exc:  # model failure, OOM, tokenizer error
        logger.warning("Translation failed (%s); using the original query.", exc)
        return text  # graceful degradation
    return translated or text  # never return empty